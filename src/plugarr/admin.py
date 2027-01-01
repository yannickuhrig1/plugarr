"""Serveur d'administration local : etat des services, demarrer / arreter / redemarrer.

La page d'acces statique ne peut pas piloter Docker : un fichier HTML n'execute
rien. Il faut un serveur. Celui-ci est volontairement minuscule et repose
uniquement sur la bibliotheque standard.

Modele de securite, parce qu'une page capable d'arreter des conteneurs n'est pas
anodine :

- **ecoute sur 127.0.0.1 par defaut.** Exposer sur le reseau demande `--host`,
  et l'avertissement est explicite ;
- **jeton obligatoire**, tire au hasard a chaque demarrage, jamais ecrit sur
  disque. Il arrive par l'URL puis est stocke en cookie `HttpOnly` ;
- **mot de passe optionnel**, pour une console qui tourne en permanence : le
  jeton ne convient que si quelqu'un lit le terminal au demarrage. Empreinte
  seule dans `stack.yml`, sessions en memoire, tentatives limitees. Voir
  `adminauth` ;
- **comparaison a temps constant**, pour ne pas fuiter le jeton octet par octet ;
- **listes fermees** : le nom de service est valide contre la configuration et
  l'action contre trois valeurs, avant de rejoindre une ligne de commande.
"""

from __future__ import annotations

import hmac
import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from . import (
    admin_extensions,
    admin_indexers,
    adminauth,
    ai_client,
    ai_http,
    ai_tools,
    autoupdate,
    catalog,
    changelog,
    compose,
    connections,
    dashboard,
    diagnostics,
    i18n,
    imageref,
    journal,
    langues,
    mcp_http,
    orchestrator,
    phone_share,
    reverse_proxy_export,
    sauvegarde,
    storage_manager,
    telephone,
    update_operation,
    updates,
    vpn_admin,
    vpncheck,
)
from .clients.arr import ArrClient
from .clients.base import WiringError
from .clients.bazarr import BazarrClient
from .clients.cross_seed import CrossSeedClient
from .clients.sabnzbd import SabnzbdClient
from .clients.silo import SiloClient
from .i18n import t
from .maintenance import Maintenance
from .models import GPU_ACCEL_MODES, INTERFACES_QBITTORRENT, StackConfig
from .runner import Compose

ACTIONS = ("start", "stop", "restart")

#: Le controle interroge les registres : quelques secondes. On garde le resultat
#: brievement pour que l'ouverture de la page ne le relance pas a chaque fois.
UPDATE_CACHE_SECONDS = 300
COOKIE = "plugarr_token"


@dataclass
class ServiceState:
    service: str
    state: str  # running, exited, created, paused...
    status: str  # libelle lisible ("Up 3 minutes")
    health: str = ""

    @property
    def up(self) -> bool:
        # Docker dit encore `running` pendant qu'un healthcheck est en echec.
        # Pour une console d'administration, « processus vivant » n'est pas
        # synonyme de « service disponible ». Certaines versions de Compose ne
        # remplissent pas `Health` mais l'incluent dans `Status` : les deux
        # sources sont donc controlees.
        statut = self.status.lower()
        sante = self.health.lower()
        return (
            self.state.lower() == "running"
            and sante not in ("unhealthy", "starting")
            and "unhealthy" not in statut
            and "health: starting" not in statut
        )


def read_states(compose: Compose) -> dict[str, ServiceState]:
    """Etat par service, indexe par nom de service compose."""
    states: dict[str, ServiceState] = {}
    for entry in compose.ps_json():
        name = entry.get("Service")
        if not name:
            continue
        states[name] = ServiceState(
            service=name,
            state=str(entry.get("State", "")),
            status=str(entry.get("Status", "")),
            health=str(entry.get("Health", "") or ""),
        )
    return states


def status_payload(cfg: StackConfig, compose: Compose) -> dict:
    """Etat de chaque service SELECTIONNE, meme absent de docker : un service
    installe mais jamais demarre doit apparaitre, pas disparaitre."""
    try:
        states = read_states(compose)
        engine_error = False
    except OSError:
        states = {}
        engine_error = True
    services = []
    for sid in (*catalog.STARTUP_ORDER, *(("gluetun",) if cfg.vpn_enabled else ())):
        if sid != "gluetun" and not cfg.enabled(sid):
            continue
        found = states.get(sid)
        services.append(
            {
                "id": sid,
                "name": "Gluetun" if sid == "gluetun" else catalog.get(sid).display_name,
                "state": found.state if found else ("unknown" if engine_error else "absent"),
                "status": found.status if found else ("Docker inaccessible" if engine_error else "conteneur absent"),
                "health": found.health if found else "",
                "up": bool(found and found.up),
            }
        )
    return {"services": services, "engine_available": not engine_error}


def updates_payload(cfg: StackConfig) -> dict:
    """Etat des mises a jour, service par service."""
    entries = []
    for info in updates.check(cfg):
        entries.append(
            {
                "id": info.service,
                "name": "Gluetun" if info.service == "gluetun" else catalog.get(info.service).display_name,
                "current": info.current_tag,
                "latest": info.latest_tag,
                "rebuilt": info.rebuilt,
                "available": info.has_update,
                "problems": info.problems,
            }
        )
    # PlugArr lui-meme : le bouton « chercher les mises a jour » ne regardait
    # que les images des services. Quelqu'un pouvait donc tout avoir a jour
    # sauf l'outil qui lui dit que tout est a jour.
    sortie = autoupdate.derniere()
    return {
        "services": entries,
        "plugarr": {
            "current": sortie.courante,
            "latest": sortie.disponible,
            "available": bool(sortie.disponible),
            "url": sortie.url,
            "problem": sortie.probleme,
        },
    }


def update_target_valid(cfg: StackConfig, service: str, target: str | None) -> bool:
    if service == "gluetun":
        if not cfg.vpn_enabled:
            return False
        if target is None:
            return True
        current = imageref.tag(cfg.vpn.image or compose.GLUETUN_IMAGE)
        proposed, installed = updates.parse_version(target), updates.parse_version(current)
        return bool(
            proposed is not None and installed is not None
            and updates._same_shape(target, current) and proposed > installed
        )
    if not cfg.enabled(service) or cfg.services[service].adopted:
        return False
    if target is None:
        return True  # Re-pull of the same, possibly rebuilt, image.
    current = imageref.tag(cfg.services[service].image or catalog.get(service).image)
    proposed, installed = updates.parse_version(target), updates.parse_version(current)
    return bool(
        proposed is not None and installed is not None
        and updates._same_shape(target, current) and proposed > installed
    )


#: Controles qui n'ont de sens qu'AVANT d'installer, et qu'un diagnostic ne
#: doit donc pas rapporter. « Une configuration existe deja » est un
#: avertissement utile a qui s'apprete a en generer une nouvelle ; sur une
#: installation en marche c'est la situation normale, et l'annoncer en ECHEC
#: envoie chercher une panne qui n'existe pas.
_AVANT_INSTALLATION = ("configuration existante", "nom de projet")


def _silo_next_step(runner: Compose) -> str:
    """Piste courte issue des journaux Silo, sans recopier les journaux."""
    try:
        logs = "\n".join(
            runner.logs(sid, tail=100) for sid in ("silo", "silo-postgres", "silo-redis")
        ).lower()
    except (OSError, AttributeError):
        logs = ""
    if "password authentication failed" in logs or "authentication failed for user" in logs:
        return t(
            "La base conserve probablement un autre mot de passe que le .env. "
            "Sauvegardez d'abord, puis restaurez le couple .env/volume d'origine "
            "ou utilisez la remise a zero Silo en acceptant la perte de sa seule base."
        )
    if "database files are incompatible" in logs or "database version mismatch" in logs:
        return t(
            "La version PostgreSQL ne correspond pas au volume. Ne supprimez pas la base : "
            "restaurez l'image precedente ou migrez le volume apres sauvegarde."
        )
    if "migration" in logs and any(word in logs for word in ("failed", "fatal", "error")):
        return t(
            "Une migration Silo a echoue. Ne redemarrez pas en boucle et ne supprimez pas "
            "le volume : conservez la sauvegarde et revenez a l'image precedente."
        )
    if "connection refused" in logs and any(word in logs for word in ("postgres", "redis")):
        return t(
            "Silo n'atteint pas PostgreSQL ou Redis. Verifiez d'abord l'etat de ces deux "
            "dependances dans ce diagnostic."
        )
    return t(
        "Consultez `docker compose logs --tail 100 silo silo-postgres silo-redis`. "
        "Sauvegardez avant toute remise a zero ; le diagnostic ne supprime rien."
    )


def _runtime_checks(cfg: StackConfig, runner: Compose) -> tuple[list[dict], set[str]]:
    """Etat Docker reel et services qu'il est inutile de sonder par HTTP."""
    try:
        states = read_states(runner)
    except OSError as exc:
        return [
            {
                "name": t("Etat Docker"),
                "ok": False,
                "detail": t(
                    "Docker Compose est injoignable : {erreur}",
                    erreur=str(exc).splitlines()[0][:200],
                ),
                "blocking": False,
                "partage": False,
                "next_step": t("Demarrez Docker, puis relancez le diagnostic."),
                "service": "docker",
                "probe": "state",
            }
        ], {*cfg.services, "docker"}

    checks: list[dict] = []
    unavailable: set[str] = set()
    ids = [sid for sid in catalog.STARTUP_ORDER if cfg.enabled(sid)]
    if cfg.vpn_enabled:
        ids.append("gluetun")
    for sid in ids:
        if sid != "gluetun" and cfg.services[sid].adopted:
            continue
        state = states.get(sid)
        name = "Gluetun" if sid == "gluetun" else catalog.get(sid).display_name
        ok = bool(state and state.up)
        if ok:
            detail = state.status
            if state.health:
                detail += t(" ; sante {sante}", sante=state.health)
            next_step = t("Aucune action necessaire.")
        else:
            unavailable.add(sid)
            if state is None:
                detail = t("conteneur absent de cette pile Docker")
            else:
                detail = state.status or state.state or t("etat Docker inconnu")
                if state.health:
                    detail += t(" ; sante {sante}", sante=state.health)
            next_step = (
                _silo_next_step(runner)
                if sid in ("silo", "silo-postgres", "silo-redis")
                else t(
                    "Consultez `docker compose logs --tail 100 {service}`, corrigez "
                    "la cause puis redemarrez ce service.",
                    service=sid,
                )
            )
        checks.append(
            {
                "name": t("Etat {service}", service=name),
                "ok": ok,
                "detail": detail,
                "blocking": False,
                "partage": False,
                "next_step": next_step,
                "service": sid,
                "probe": "state",
            }
        )
    return checks, unavailable


def doctor_payload(
    cfg: StackConfig,
    project_dir: Path,
    runner: Compose | None = None,
    *,
    hardlink_audit: dict | None = None,
) -> dict:
    """Le diagnostic de `plugarr doctor`, pour la console ET la ligne de commande.

    Demande a l'usage : « un bouton pour lancer plugarr doctor ». Il n'existait
    qu'en ligne de commande, ce qui allait contre la regle du projet — tout ce
    que plugarr sait faire doit etre atteignable sans ouvrir un terminal.

    On reutilise `preflight` plutot que d'ecrire un second diagnostic : deux
    verifications du meme systeme finiraient par ne plus dire la meme chose.
    Pour la meme raison, `plugarr doctor` rend desormais CETTE charge.

    Lecture seule, de bout en bout. `checks` garde chaque controle brut ;
    `findings` en tire les constats qui comptent, avec leur consequence, leurs
    preuves et la correction proposee. Aucun secret n'y figure.
    """
    avant_installation = {*_AVANT_INSTALLATION, *(t(n) for n in _AVANT_INSTALLATION)}
    preliminaires = [
        c for c in orchestrator.diagnostic(cfg, project_dir) if c.name not in avant_installation
    ]
    controles: list[dict] = [
        {"name": c.name, "ok": c.ok, "detail": c.detail, "blocking": c.blocking, "partage": False}
        for c in preliminaires
    ]
    indisponibles: set[str] = set()
    runtime: list[dict] = []
    if runner is not None:
        runtime, indisponibles = _runtime_checks(cfg, runner)
        controles += runtime

    # La joignabilite reelle des API : un conteneur qui tourne n'est pas un
    # service qui repond, et c'est la distinction que `doctor` apporte.
    http_probe_paths = {
        "plex": "/identity",
        "tautulli": "/",
        "notifiarr": "/",
        "jellystat": "/",
        "tracearr": "/",
        "wizarr": "/",
    }
    probe_targets = [
        (sid, catalog.get(sid), inst)
        for sid, inst in orchestrator.iter_selected(cfg)
        if sid not in indisponibles
        and (
            catalog.get(sid).api_family in ("arr", "sabnzbd", "silo", "cross-seed", "bazarr")
            or sid in http_probe_paths
        )
    ]

    def _probe_one(target: tuple[str, object, object]) -> dict:
        sid, spec, inst = target
        try:
            if spec.api_family == "arr":
                with ArrClient(
                    inst.url(cfg.host), inst.api_key or "", api_version=spec.api_version, name=sid
                ) as client:
                    detail = t("repond, version {version}", version=client.version)
            elif spec.api_family == "sabnzbd":
                with SabnzbdClient(inst.url(cfg.host), inst.api_key or inst.password or "") as client:
                    detail = t("repond, version {version}", version=client.version)
            elif spec.api_family == "bazarr":
                with BazarrClient(inst.url(cfg.host), inst.api_key or "") as client:
                    detail = t("repond, version {version}", version=client.version)
            elif spec.api_family == "cross-seed":
                with CrossSeedClient(inst.url(cfg.host), inst.api_key or "") as client:
                    if not client.status():
                        raise WiringError(
                            "cross-seed API refusee ou injoignable",
                            "verification /api/status en echec",
                            "verifier config.js et la cle API",
                        )
                    detail = t("repond")
            elif sid in http_probe_paths:
                import httpx

                url = inst.url(cfg.host).rstrip("/") + http_probe_paths[sid]
                resp = httpx.get(url, timeout=5.0, follow_redirects=True)
                if resp.status_code >= 500:
                    raise WiringError(
                        f"{spec.display_name} HTTP {resp.status_code}",
                        "service en erreur",
                        "consulter les journaux du conteneur",
                    )
                detail = t("repond (HTTP {code})", code=resp.status_code)
            else:
                with SiloClient(inst.url(cfg.host)) as client:
                    # Endpoint eprouve contre la version epinglee : il prouve
                    # que l'API applicative repond, pas seulement que le port est ouvert.
                    _ = client.needs_setup
                    detail = t("repond")
            return {
                "name": t("API {service}", service=spec.display_name),
                "ok": True,
                "detail": detail,
                "blocking": False,
                "partage": False,
                "next_step": t("Aucune action necessaire."),
                "service": sid,
                "probe": "api",
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "name": t("API {service}", service=spec.display_name),
                "ok": False,
                "detail": Maintenance(cfg, project_dir, persistent=False).safe_error(exc),
                "blocking": False,
                "partage": False,
                "next_step": (
                    _silo_next_step(runner)
                    if sid == "silo" and runner is not None
                    else t(
                        "Verifiez que {service} repond sur {adresse}, puis relancez le diagnostic.",
                        service=spec.display_name,
                        adresse=inst.url(cfg.host),
                    )
                ),
                "service": sid,
                "probe": "api",
            }

    api: list[dict] = []
    if len(probe_targets) == 1:
        api.append(_probe_one(probe_targets[0]))
    elif probe_targets:
        with ThreadPoolExecutor(max_workers=min(8, len(probe_targets))) as pool:
            api = list(pool.map(_probe_one, probe_targets))
    controles += api
    liaisons = diagnostics.connection_checks(cfg)
    controles += liaisons
    drift = diagnostics.compose_drift(cfg, project_dir)
    if drift is not None:
        controles.append(drift)
    # La fuite VPN en DERNIER, pour qu'elle se lise en bas du rapport, la ou
    # l'oeil s'arrete. C'est le controle dont la reponse compte le plus.
    #
    # `partage` separe les controles de PORT ENTRANT des autres, exactement
    # comme l'installation separe ses deux verdicts. Les confondre serait
    # trompeur : un port desynchronise coute du partage, pas de l'exposition, et
    # l'annoncer comme « controle en echec » a cote d'un tunnel tombe ferait
    # craindre une fuite la ou il n'y en a aucune. L'installation faisait deja
    # cette distinction, la console non — meme systeme, deux verdicts differents.
    vpn = vpncheck.verifier(cfg)
    controles += [
        {
            "name": c.name,
            "ok": c.ok,
            "detail": c.detail,
            "blocking": c.blocking,
            "partage": c.name.startswith(vpncheck.PREFIXE_PORT),
        }
        for c in vpn
    ]
    diagnostics.redact_checks(controles, cfg)
    findings = diagnostics.build_findings(
        cfg,
        project_dir,
        preflight=preliminaires,
        services=runtime + api,
        links=liaisons,
        drift=drift,
        vpn=vpn,
        hardlink_audit=hardlink_audit,
    )
    echecs = sum(1 for c in controles if not c["ok"] and not c["partage"])
    partage = sum(1 for c in controles if not c["ok"] and c["partage"])
    return {
        "checks": controles,
        "failed": echecs,
        "partage": partage,
        "findings": findings,
        "labels": diagnostics.labels(),
    }


class _UpdateProgress:
    """Etat partage de la mise a jour de service en cours pour la modale web."""

    _MAX_LOGS = 60

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active = False
        self._kind = "update"
        self._service = ""
        self._service_name = ""
        self._target = ""
        self._steps: list[dict[str, str]] = []
        self._logs: list[str] = []
        self._ok: bool | None = None
        self._message = ""
        self._validation: dict | None = None
        self._started_at = 0.0
        self._finished_at = 0.0
        self._download_url = ""
        self._download_name = ""

    def begin(
        self,
        service: str,
        service_name: str,
        target: str,
        *,
        steps: list[tuple[str, str]] | None = None,
        kind: str = "update",
    ) -> None:
        with self._lock:
            self._active = True
            self._kind = kind
            self._service = service
            self._service_name = service_name
            self._target = target
            if steps is not None:
                self._steps = [
                    {"id": sid, "label": lbl, "status": "pending", "detail": ""}
                    for sid, lbl in steps
                ]
            else:
                self._steps = [
                    {"id": "backup", "label": t("Sauvegarde"), "status": "pending", "detail": ""},
                    {"id": "pull", "label": t("Téléchargement de l'image"), "status": "pending", "detail": ""},
                    {"id": "recreate", "label": t("Recréation du conteneur"), "status": "pending", "detail": ""},
                    {"id": "verify", "label": t("Vérification des services"), "status": "pending", "detail": ""},
                ]
            self._logs = []
            self._ok = None
            self._message = ""
            self._validation = None
            self._download_url = ""
            self._download_name = ""
            self._started_at = time.monotonic()
            self._finished_at = 0.0

    def step(self, step_id: str, status: str, detail: str = "") -> None:
        with self._lock:
            label = step_id
            for item in self._steps:
                if item["id"] == step_id:
                    item["status"] = status
                    if detail:
                        item["detail"] = detail
                    label = item["label"]
                    break
            if detail:
                stamp = time.strftime("%H:%M:%S")
                entry = f"{stamp}  {label} — {detail}"
                if not self._logs or self._logs[-1].split("  ", 1)[-1] != f"{label} — {detail}":
                    self._logs.append(entry)
                    if len(self._logs) > self._MAX_LOGS:
                        self._logs = self._logs[-self._MAX_LOGS:]

    def finish(
        self,
        ok: bool,
        message: str,
        validation: dict | None = None,
        *,
        download_url: str = "",
        download_name: str = "",
    ) -> None:
        with self._lock:
            self._active = False
            self._ok = bool(ok)
            self._message = message
            self._validation = validation
            self._download_url = download_url
            self._download_name = download_name
            self._finished_at = time.monotonic()

    def snapshot(self) -> dict:
        with self._lock:
            if not self._steps:
                percent = 0
            elif not self._active and self._ok is not None:
                percent = 100
            else:
                score = sum(
                    25 if s["status"] == "done" else (12 if s["status"] == "running" else 0)
                    for s in self._steps
                )
                percent = min(95, score)
            if self._started_at <= 0:
                elapsed_s = 0
            elif self._active:
                elapsed_s = max(0, int(time.monotonic() - self._started_at))
            else:
                elapsed_s = max(0, int(self._finished_at - self._started_at))
            return {
                "active": self._active,
                "kind": self._kind,
                "service": self._service,
                "service_name": self._service_name,
                "target": self._target,
                "percent": percent,
                "elapsed_s": elapsed_s,
                "steps": [dict(s) for s in self._steps],
                "logs": list(self._logs),
                "ok": self._ok,
                "message": self._message,
                "validation": self._validation,
                "download_url": self._download_url,
                "download_name": self._download_name,
            }


def _safe_backup_path(project_dir: Path, name: str) -> Path | None:
    """Valide un nom d'archive de sauvegarde avant lecture/telechargement."""
    if not re.fullmatch(r"plugarr-[A-Za-z0-9._-]+\.zip", name or ""):
        return None
    backups_dir = (project_dir / "backups").resolve()
    target = (backups_dir / name).resolve()
    if target.parent != backups_dir or not target.is_file():
        return None
    return target


def _display_tag(ref_str: str) -> str:
    return imageref.parse(ref_str).tag or ref_str.rpartition(":")[2]


def apply_update(
    cfg: StackConfig,
    runner: Compose,
    project_dir: Path,
    service: str,
    target: str | None,
    *,
    on_stage=None,
) -> tuple[bool, str]:
    """Met a jour UN service.

    Sans `target`, on retire la meme image reconstruite. Avec, on change le tag
    deploye : `stack.yml` et le compose sont reecrits AVANT le pull, sinon Docker
    retirerait l'ancienne version.
    """
    def emit(stage: str, status: str, detail: str = "") -> None:
        if on_stage is not None:
            on_stage(stage, status, detail)

    if service == "gluetun":
        previous = cfg.vpn.image or compose.GLUETUN_IMAGE
        if target:
            cfg.vpn.image = imageref.with_tag(previous, target)
            compose.write_artifacts(cfg, project_dir)
        emit("pull", "running", t("Téléchargement de {service}…", service="Gluetun"))
        ok, message = runner.pull("gluetun")
        if not ok:
            if target:
                cfg.vpn.image = previous
                compose.write_artifacts(cfg, project_dir)
            emit("pull", "error", t("Téléchargement échoué"))
            return False, f"telechargement echoue, version inchangee : {message[:300]}"
        emit("pull", "done", t("Image téléchargée"))
        targets = ["gluetun", *vpn_admin.managed_protected(cfg)]
        emit("recreate", "running", t("Recréation de {services}…", services=", ".join(targets)))
        ok, message = runner.recreate_many(targets)
        if not ok:
            emit("recreate", "error", t("Recréation échouée"))
            return False, f"image a jour mais recreation echouee : {message[:300]}"
        emit("recreate", "done", t("Conteneurs recréés"))
        final = cfg.vpn.image or compose.GLUETUN_IMAGE
        return True, f"{_display_tag(previous)} -> {_display_tag(final)}"

    inst = cfg.services[service]
    previous = inst.image or catalog.get(service).image

    if target:
        # `with_tag` laisse tomber un eventuel digest : garder l'ancien
        # condensat avec un nouveau tag donnerait une reference qui ment, Docker
        # retenant le digest.
        inst.image = imageref.with_tag(previous, target)
        compose.write_artifacts(cfg, project_dir)

    emit("pull", "running", t("Téléchargement de {service}…", service=catalog.get(service).display_name))
    ok, message = runner.pull(service)
    if not ok:
        if target:
            inst.image = previous
            compose.write_artifacts(cfg, project_dir)
        emit("pull", "error", t("Téléchargement échoué"))
        return False, f"telechargement echoue, version inchangee : {message[:300]}"
    emit("pull", "done", t("Image téléchargée"))

    emit("recreate", "running", t("Recréation de {service}…", service=catalog.get(service).display_name))
    ok, message = runner.recreate(service)
    if not ok:
        emit("recreate", "error", t("Recréation échouée"))
        return False, f"image a jour mais recreation echouee : {message[:300]}"
    emit("recreate", "done", t("Conteneur recréé"))
    return True, f"{_display_tag(previous)} -> {_display_tag(inst.image)}"


_DEFAULT_APPLY_UPDATE = apply_update
_DEFAULT_VERIFY = update_operation.verify
_DEFAULT_ADD_SERVICE = orchestrator.add_service
_DEFAULT_ADD_SERVICES = orchestrator.add_services
_DEFAULT_REMOVE_SERVICE = orchestrator.remove_service
_DEFAULT_MAINTENANCE_BACKUP = Maintenance.backup
_DEFAULT_MAINTENANCE_RESTORE = Maintenance.restore


_CONNEXION = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<title>PlugArr — connexion</title>
<style>
  :root {{
    --bg: #090a10; --panel: #131520; --line: #262a3e;
    --text: #f1f2f7; --muted: #8e92a8; --err: #e4485c;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
    background:
      radial-gradient(ellipse at 15% 10%, rgba(247, 155, 69, .08), transparent 28rem),
      radial-gradient(ellipse at 85% 90%, rgba(139, 54, 201, .12), transparent 32rem),
      var(--bg);
    color: var(--text);
    display: grid; place-items: center; min-height: 100vh; margin: 0; padding: 1.5rem;
  }}
  form {{
    width: min(24rem, 100%);
    background: var(--panel); border: 1px solid var(--line); border-radius: 16px;
    padding: 2rem; box-shadow: 0 24px 60px rgba(0, 0, 0, .45);
  }}
  .brand {{
    display: flex; align-items: center; gap: .65rem; margin-bottom: 1.6rem;
    font-size: 1.45rem; font-weight: 800; letter-spacing: -.04em;
  }}
  .brand svg {{ width: 32px; height: 32px; flex: none; }}
  .brand .arr {{
    background: linear-gradient(110deg, #f79b45, #e4638a 52%, #8b36c9);
    background-clip: text; -webkit-background-clip: text; color: transparent;
  }}
  h1 {{ font-size: 1.05rem; font-weight: 650; margin: 0 0 .4rem; }}
  .hint {{ color: var(--muted); font-size: .875rem; margin: 0 0 1.4rem; line-height: 1.5; }}
  label {{ display: block; font-size: .82rem; font-weight: 600; color: var(--muted); margin-bottom: .45rem; }}
  input {{
    width: 100%; padding: .72rem .85rem; font-size: .95rem; color: var(--text);
    background: #0d0f18; border: 1px solid #2e334a; border-radius: 10px;
    outline: none; transition: border-color .15s, box-shadow .15s;
  }}
  input:focus {{
    border-color: #9333ea; box-shadow: 0 0 0 3px rgba(139, 54, 201, .22);
  }}
  button {{
    margin-top: 1.1rem; width: 100%; min-height: 44px; padding: .7rem 1rem;
    font: inherit; font-size: .95rem; font-weight: 650; color: #fff; cursor: pointer;
    border: 0; border-radius: 10px;
    background: linear-gradient(110deg, #f79b45, #e4638a 48%, #8b36c9);
    transition: filter .15s, transform .1s;
  }}
  button:hover {{ filter: brightness(1.08); }}
  button:active {{ transform: translateY(1px); }}
  .erreur {{ color: #ff9da8; font-size: .86rem; margin: .85rem 0 0; min-height: 1.2em; }}
</style></head><body>
<form method="post" action="/login">
  <div class="brand">
    <svg viewBox="0 0 256 256" aria-hidden="true"><defs><linearGradient id="pg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#F79B45"/><stop offset="52%" stop-color="#E4638A"/><stop offset="100%" stop-color="#8B36C9"/></linearGradient></defs><path fill="url(#pg)" d="M128 30 h26 l62 172 h-44 l-13-38 h-19 l-11-32 h19 L128 92 100 202 H56 Z"/><g fill="none" stroke="url(#pg)" stroke-width="13" stroke-linecap="round"><path d="M74 178 C 104 150, 146 150, 172 122"/><path d="M182 152 C 152 180, 110 180, 84 208"/></g><g fill="url(#pg)"><path d="M172 122 l30 -6 -12 26 z"/><path d="M84 208 l-30 6 12 -26 z"/></g></svg>
    <span>Plug<span class="arr">Arr</span></span>
  </div>
  <h1>Administration plugarr</h1>
  <p class="hint">Saisissez le mot de passe de la console locale.</p>
  <label for="password">Mot de passe</label>
  <input id="password" type="password" name="password" placeholder="••••••••" autofocus
         autocomplete="current-password">
  <button type="submit">Se connecter</button>
  <p class="erreur">{erreur}</p>
</form></body></html>
"""


def _page_connexion(erreur: str = "") -> str:
    return _CONNEXION.format(erreur=erreur)


_ERREUR_TABLEAU_DE_BORD = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<title>PlugArr — administration indisponible</title>
<style>
  * { box-sizing: border-box; }
  body {
    font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
    background: #090a10; color: #f1f2f7;
    display: grid; place-items: center; min-height: 100vh; margin: 0; padding: 1.5rem;
  }
  main {
    width: min(38rem, 100%); background: #131520; border: 1px solid #262a3e;
    border-radius: 16px; padding: 2rem; box-shadow: 0 24px 60px rgba(0, 0, 0, .45);
  }
  h1 { margin: 0 0 .8rem; font-size: 1.3rem; letter-spacing: -.02em; }
  p { color: #8e92a8; line-height: 1.6; margin: .7rem 0; }
  code {
    background: #0d0f18; border: 1px solid #262a3e; border-radius: 6px;
    padding: .15rem .45rem; color: #f79b45; font-size: .88em;
  }
  a.btn {
    display: inline-flex; align-items: center; margin-top: 1rem; min-height: 42px;
    padding: .6rem 1.1rem; border-radius: 10px; color: #fff; text-decoration: none;
    font-weight: 650; background: linear-gradient(110deg, #f79b45, #e4638a 48%, #8b36c9);
  }
</style></head><body><main>
  <h1>La page d'administration n'a pas pu etre generee</h1>
  <p>Votre mot de passe a bien été accepté. PlugArr a rencontré une erreur interne
     en construisant le tableau de bord, mais la console continue de fonctionner.</p>
  <p>Rechargez cette page. Si le problème revient, relevez le diagnostic avec
     <code>docker logs --tail 200 plugarr-console</code>.</p>
  <a class="btn" href="/">Recharger la page d'administration</a>
</main></body></html>"""


class _Handler(BaseHTTPRequestHandler):
    # Renseignes par serve()
    cfg: StackConfig
    compose: Compose
    token: str
    project_dir: Path
    sessions: adminauth.Sessions
    maintenance: Maintenance
    updates_cache_lock: threading.Lock
    updates_cache: list

    server_version = "plugarr"
    sys_version = ""

    def log_message(self, fmt: str, *args: object) -> None:
        """Silence : le serveur tourne au premier plan dans le terminal de
        l'utilisateur, un journal d'acces n'y apporterait rien."""

    # -- authentification ---------------------------------------------------

    def _presented_token(self) -> str:
        query = parse_qs(urlparse(self.path).query)
        if query.get("t"):
            return query["t"][0]
        for part in (self.headers.get("Cookie") or "").split(";"):
            key, _, value = part.strip().partition("=")
            if key == COOKIE:
                return value
        return ""

    def _authorised(self) -> bool:
        """Deux voies, et la seconde n'existe que si un mot de passe est pose.

        Le jeton sert au lancement a la main : il s'affiche dans le terminal,
        juste au-dessus de l'URL. La session sert a une console qui tourne en
        permanence, ou personne n'ira lire un journal de conteneur pour
        retrouver un jeton a chaque redemarrage.
        """
        presente = self._presented_token()
        # Comparaison sur des OCTETS, pas sur des chaines. `compare_digest`
        # refuse les `str` non-ASCII et leve `TypeError` : un cookie contenant
        # un caractere accentue suffisait donc a tuer le fil de traitement,
        # sans la moindre authentification. Trouve en essayant un faux jeton
        # accentue.
        if hmac.compare_digest(presente.encode("utf-8"), self.token.encode("utf-8")):
            return True
        return bool(self.cfg.admin_password_hash) and self.sessions.valid(presente)

    def _deny(self) -> None:
        """Formulaire si un mot de passe existe, message sec sinon.

        Renvoyer un formulaire sans mot de passe configure serait cruel : il n'y
        aurait rien a y taper.
        """
        if self.cfg.admin_password_hash:
            page = _page_connexion().encode("utf-8")
            self._send(HTTPStatus.UNAUTHORIZED, page, "text/html; charset=utf-8")
            return
        body = b"Jeton absent ou invalide. Utilisez l'URL affichee par `plugarr serve`."
        self.send_response(HTTPStatus.UNAUTHORIZED)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _connexion(self) -> None:
        """Verifie le mot de passe et ouvre une session.

        La limitation des tentatives est indispensable des que la console sort
        de 127.0.0.1 : sans elle, un mot de passe se devine en quelques heures.
        """
        if not self.cfg.admin_password_hash:
            self._deny()
            return
        # L'adresse de la connexion, jamais `X-Forwarded-For`, qui se forge. Derriere
        # un mandataire, tout le monde partage donc le meme compteur.
        ip = self.client_address[0]
        if not self.sessions.reserve_attempt(ip):
            attente = self.sessions.retry_in(ip)
            page = _page_connexion(
                t("Trop de tentatives. Reessayez dans {secondes} s.", secondes=attente)
            )
            self._send(HTTPStatus.TOO_MANY_REQUESTS, page.encode("utf-8"),
                       "text/html; charset=utf-8")
            vider_corps_requete(self)
            return

        longueur = int(self.headers.get("Content-Length") or 0)
        # 4 Ko : un formulaire de connexion n'a aucune raison d'etre plus gros,
        # et lire ce qu'on nous annonce sans borne est une invitation.
        champs = parse_qs(self.rfile.read(min(longueur, 4096)).decode("utf-8", "replace"))
        propose = (champs.get("password") or [""])[0]

        if not adminauth.verify_password(propose, self.cfg.admin_password_hash):
            page = _page_connexion("Mot de passe refuse.")
            self._send(HTTPStatus.UNAUTHORIZED, page.encode("utf-8"), "text/html; charset=utf-8")
            return

        self.sessions.clear_failures(ip)
        jeton = self.sessions.open()
        self._send_dashboard(cookie_value=jeton)

    def _send_dashboard(self, *, cookie_value: str | None = None) -> None:
        """Rend la console sans jamais abandonner la connexion HTTP.

        Une exception non interceptee dans un ``BaseHTTPRequestHandler`` ferme
        la socket sans reponse. Chrome affiche alors ``ERR_EMPTY_RESPONSE`` et
        l'utilisateur ne peut ni comprendre la panne ni fournir son diagnostic.
        Le detail complet reste dans les journaux du conteneur, tandis que le
        navigateur recoit une page volontairement sans secret.
        """
        try:
            page = dashboard.render(self.cfg, live=True).encode("utf-8")
        except Exception:  # noqa: BLE001 - frontiere HTTP, aucune exception ne doit fermer la socket
            print(
                "ERREUR PlugArr : generation de la page d'administration impossible.",
                file=sys.stderr,
                flush=True,
            )
            traceback.print_exc()
            self._send(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                _ERREUR_TABLEAU_DE_BORD.encode("utf-8"),
                "text/html; charset=utf-8",
                cookie=True,
                cookie_value=cookie_value,
            )
            return
        self._send(
            HTTPStatus.OK,
            page,
            "text/html; charset=utf-8",
            cookie=True,
            cookie_value=cookie_value,
        )

    def _send(
        self,
        status: HTTPStatus,
        body: bytes,
        content_type: str,
        cookie: bool = False,
        cookie_value: str | None = None,
        extra_headers: dict[str, str] | None = None,
    ):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        # Une console qui affiche des mots de passe n'a rien a faire dans un
        # cadre : `frame-ancestors none` interdit le detournement de clic.
        self.send_header(
            "Content-Security-Policy", "default-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'"
        )
        self.send_header("Referrer-Policy", "no-referrer")
        if cookie:
            valeur = cookie_value if cookie_value is not None else self.token
            self.send_header(
                "Set-Cookie", f"{COOKIE}={valeur}; Path=/; HttpOnly; SameSite=Strict"
            )
        if extra_headers:
            for key, value in extra_headers.items():
                self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(
        self,
        payload: dict,
        status: HTTPStatus = HTTPStatus.OK,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self._send(
            status,
            json.dumps(payload).encode("utf-8"),
            "application/json; charset=utf-8",
            extra_headers=extra_headers,
        )

    def _handle_mcp(self, method: str) -> None:
        raw_body = b""
        if method == "POST":
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length < 0 or length > mcp_http.MCP_MAX_BODY:
                vider_corps_requete(self)
                self._json(
                    {"error": "MCP request body too large."},
                    HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                )
                return
            raw_body = self.rfile.read(length) if length > 0 else b""
        status, body, extra = mcp_http.handle_http(
            method,
            self.headers,
            raw_body,
            enabled=bool(self.enable_mcp or self.cfg.mcp_enabled),
            read_only=False,
            docker_available=None,
            project_dir=self.project_dir,
            stored_hash=self.cfg.mcp_token_hash,
            operation_lock=self.maintenance.operation,
            listening_host=self.listening_host,
            token_store=self.ai_token_store,
        )
        if body is None:
            self._send(status, b"", "application/json; charset=utf-8", extra_headers=extra)
        else:
            self._json(body, status, extra_headers=extra)

    # -- routes -------------------------------------------------------------

    def do_GET(self) -> None:
        if urlparse(self.path).path == "/mcp":
            self._handle_mcp("GET")
            return
        if not self._authorised():
            self._deny()
            return
        # Aucun verrou global ici : chaque methode de `Maintenance` protege
        # deja son etat, et la console doit continuer a repondre pendant une
        # sauvegarde ou une mise a jour, qui durent des minutes.
        self._get_authorised()

    def do_DELETE(self) -> None:
        if urlparse(self.path).path == "/mcp":
            self._handle_mcp("DELETE")
            return
        self._json({"error": "route inconnue"}, HTTPStatus.NOT_FOUND)

    def _get_authorised(self):
        route = urlparse(self.path).path
        if route == "/":
            self._send_dashboard()
        elif route in ("/ai-panel.css", "/ai-panel.js", "/remote.js"):
            asset_path = Path(__file__).resolve().parent / "web" / route.lstrip("/")
            mime = "text/css; charset=utf-8" if route.endswith(".css") else "text/javascript; charset=utf-8"
            self._send(HTTPStatus.OK, asset_path.read_bytes(), mime)
        elif route == "/api/mobile":
            self._json(telephone.donnees_rapport(self.cfg))
        elif route == "/api/vpn":
            self._json(vpn_admin.vpn_info(self.cfg))
        elif route == "/api/logs":
            query = parse_qs(urlparse(self.path).query)
            service = query.get("service", [""])[0]
            level_filter = query.get("level", ["ALL"])[0].upper()
            if level_filter not in ("ALL", "INFO", "WARN", "ERROR"):
                level_filter = "ALL"
            loggable = [
                sid
                for sid in catalog.STARTUP_ORDER
                if self.cfg.enabled(sid) and not self.cfg.services[sid].adopted
            ]
            if self.cfg.vpn_enabled:
                loggable.insert(0, "gluetun")
            is_all = service.lower() == "all"
            if not is_all and not (
                self.cfg.enabled(service) or (service == "gluetun" and self.cfg.vpn_enabled)
            ):
                self._json(
                    {"error": t("service inconnu : {service}", service=service)},
                    HTTPStatus.BAD_REQUEST,
                )
                return
            try:
                tail = int(query.get("tail", ["100"])[0])
            except (TypeError, ValueError):
                tail = 100
            tail = max(1, min(tail, ai_tools.MAX_LOG_LINES))

            def _log_level(text: str) -> str:
                upper = text.upper()
                if any(tok in upper for tok in ("ERROR", "FATAL", "CRIT", "EXCEPTION", "TRACEBACK")):
                    return "ERROR"
                if any(tok in upper for tok in ("WARN", "WARNING")):
                    return "WARN"
                return "INFO"

            if is_all:
                targets = loggable[:8]
                per_svc = max(5, min(30, tail // max(1, len(targets))))
                structured: list[dict[str, str]] = []
                raw_lines: list[str] = []
                truncated = False
                for sid in targets:
                    try:
                        chunk = self.compose.logs(sid, tail=per_svc)
                    except OSError:
                        continue
                    red = ai_tools.redact_text(chunk, self.cfg)
                    for raw_line in red.splitlines():
                        line = raw_line.strip()
                        if not line:
                            continue
                        lvl = _log_level(line)
                        if level_filter != "ALL" and lvl != level_filter:
                            continue
                        structured.append({"service": sid, "level": lvl, "text": line})
                        raw_lines.append(f"[{sid}] {line}")
                content, truncated = ai_tools.truncate_text(
                    "\n".join(raw_lines), max_lines=tail, max_bytes=ai_tools.MAX_LOG_BYTES
                )
                structured = structured[-tail:]
                self._json(
                    {
                        "ok": True,
                        "service": "all",
                        "content": content,
                        "lines": structured,
                        "truncated": truncated,
                        "services": loggable,
                    }
                )
                return

            try:
                raw = self.compose.logs(service, tail=tail)
            except OSError as exc:
                self._json(
                    {"ok": False, "error": self.maintenance.safe_error(exc)},
                    HTTPStatus.BAD_GATEWAY,
                )
                return
            redacted = ai_tools.redact_text(raw, self.cfg)
            filtered_lines: list[str] = []
            structured = []
            for raw_line in redacted.splitlines():
                lvl = _log_level(raw_line)
                if level_filter != "ALL" and lvl != level_filter:
                    continue
                filtered_lines.append(raw_line)
                if raw_line.strip():
                    structured.append({"service": service, "level": lvl, "text": raw_line.strip()})
            joined = "\n".join(filtered_lines) if level_filter != "ALL" else redacted
            content, truncated = ai_tools.truncate_text(
                joined, max_lines=tail, max_bytes=ai_tools.MAX_LOG_BYTES
            )
            self._json(
                {
                    "ok": True,
                    "service": service,
                    "content": content,
                    "lines": structured[-tail:],
                    "truncated": truncated,
                    "services": loggable,
                }
            )
        elif route == "/api/mcp/config":
            self._json(
                {
                    "enabled": bool(self.enable_mcp or self.cfg.mcp_enabled),
                    "token_configured": bool(self.cfg.mcp_token_hash),
                    "env_token_set": bool(os.environ.get(mcp_http.ENV_MCP_TOKEN, "").strip()),
                    "endpoint_path": "/mcp",
                    "read_only": False,
                }
            )
        elif route == "/api/settings/general":
            listening = str(getattr(self, "listening_host", "127.0.0.1"))
            self._json(
                {
                    "ui_language": self.cfg.ui_language,
                    "language": self.cfg.language,
                    "languages": [{"code": lang.code, "label": lang.nom} for lang in langues.PROPOSEES],
                    "qbittorrent_ui": self.cfg.qbittorrent_ui,
                    "gpu_accel": self.cfg.gpu_accel,
                    "gpu_hints": compose.detect_gpu_hints(),
                    "has_qbittorrent": self.cfg.enabled("qbittorrent"),
                    "has_media_transcoder": self.cfg.enabled("jellyfin") or self.cfg.enabled("plex"),
                    "has_admin_password": bool(self.cfg.admin_password_hash),
                    "loopback_only": listening in ("127.0.0.1", "localhost", "::1"),
                }
            )
        elif route == "/api/reverse-proxy":
            query = parse_qs(urlparse(self.path).query)
            fmt = query.get("format", ["caddy"])[0]
            domain = query.get("domain", [""])[0]
            try:
                self._json(reverse_proxy_export.generate(self.cfg, fmt, domain))
            except ValueError as exc:
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        elif route == "/api/storage":
            self._json(storage_manager.snapshot(self.cfg))
        elif route == "/api/indexers":
            self._json(self.indexer_session.overview(self.cfg))
        elif route in ai_http.GET_ROUTES:
            ctx = ai_tools.ToolContext(
                project_dir=self.project_dir,
                read_only=False,
                operation_lock=self.maintenance.operation,
                token_store=self.ai_token_store,
            )
            status, body = ai_http.handle_get(route, ctx)
            self._json(body, status)
        elif route in admin_extensions.GET_ROUTES:
            admin_extensions.get(self, route)
        elif route == "/api/status":
            # Echantillonner AVANT status_payload : un releve lance pendant la
            # sauvegarde et termine juste apres ne doit pas sonner l'alarme.
            avant_sauvegarde = self.maintenance.arret_pour_sauvegarde.is_set()
            avant_pause = self.maintenance.surveillance_en_pause()
            result = status_payload(self.cfg, self.compose)
            sauvegarde_en_cours = avant_sauvegarde or self.maintenance.arret_pour_sauvegarde.is_set()
            en_reprise = avant_pause or self.maintenance.surveillance_en_pause()
            volontaires = set(self.maintenance.snapshot()['intentional_stops'])
            tous_actifs = bool(result['services']) and all(
                entry['up'] or entry['id'] in volontaires
                for entry in result['services']
            )
            if tous_actifs and not sauvegarde_en_cours:
                self.maintenance.fin_pause_surveillance()
                en_reprise = False
            for entry in result['services']:
                volontaire = entry['id'] in volontaires or sauvegarde_en_cours
                entry['intentional_stop'] = volontaire
                self.maintenance.alert(
                    'services:' + entry['id'],
                    not entry['up'] and not volontaire and not en_reprise,
                    entry['name'] + ' indisponible',
                )
            self._json(result)
        elif route == "/api/updates":
            query = parse_qs(urlparse(self.path).query)
            force = query.get("force", ["0"])[0].lower() in ("1", "true", "yes")
            cached = None
            if not force:
                with self.updates_cache_lock:
                    ts, data = self.updates_cache
                    if data is not None and (time.monotonic() - ts) < UPDATE_CACHE_SECONDS:
                        cached = data
            if cached is None:
                cached = updates_payload(self.cfg)
                with self.updates_cache_lock:
                    self.updates_cache[0] = time.monotonic()
                    self.updates_cache[1] = cached
            self._json(cached)
        elif route == "/api/update/progress":
            self._json(self.update_progress.snapshot())
        elif route == "/api/backups":
            backups_dir = (self.project_dir / "backups").resolve()
            items = []
            if backups_dir.is_dir():
                zips = sorted(
                    (
                        p for p in backups_dir.glob("plugarr-*.zip")
                        if p.is_file() and _safe_backup_path(self.project_dir, p.name) is not None
                    ),
                    key=lambda p: p.stat().st_mtime,
                    reverse=True,
                )[:50]
                for p in zips:
                    st = p.stat()
                    items.append({
                        "name": p.name,
                        "size_bytes": st.st_size,
                        "mega": round(st.st_size / 1_048_576, 1),
                        "mtime": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(st.st_mtime)),
                        "download_url": f"/api/backup/download?name={quote(p.name)}",
                    })
            self._json({"archives": items})
        elif route == "/api/backup/inspect":
            query = parse_qs(urlparse(self.path).query)
            name = query.get("name", [""])[0]
            target = _safe_backup_path(self.project_dir, name)
            if target is None:
                self._json({"error": "Archive introuvable."}, HTTPStatus.NOT_FOUND)
                return
            try:
                manifest = sauvegarde.lire_manifeste(target)
            except ValueError as exc:
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return
            self._json(
                {
                    "ok": True,
                    "filename": target.name,
                    "mega": round(target.stat().st_size / 1_048_576, 1),
                    "manifest": manifest,
                }
            )
        elif route == "/api/backup/download":
            name = parse_qs(urlparse(self.path).query).get("name", [""])[0]
            if not re.fullmatch(r"plugarr-[A-Za-z0-9._-]+\.zip", name or ""):
                self._json({"error": "nom d'archive invalide"}, HTTPStatus.BAD_REQUEST)
                return
            target = _safe_backup_path(self.project_dir, name)
            if target is None:
                self._json({"error": "archive introuvable"}, HTTPStatus.NOT_FOUND)
                return
            size = target.stat().st_size
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="{target.name}"')
            self.send_header("Content-Length", str(size))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            with target.open("rb") as fh:
                while True:
                    chunk = fh.read(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        elif route == "/api/update-plan":
            query = parse_qs(urlparse(self.path).query)
            raw_services = query.get("services", [""])[0]
            if raw_services:
                requested = list(dict.fromkeys(
                    s.strip() for s in raw_services.split(",") if s.strip()
                ))
                if not requested or any(
                    (s == "gluetun" and not self.cfg.vpn_enabled)
                    or (s != "gluetun" and (not self.cfg.enabled(s) or self.cfg.services[s].adopted))
                    for s in requested
                ):
                    self._json({"error": "mise a jour invalide"}, HTTPStatus.BAD_REQUEST)
                    return
                recreate: list[str] = []
                for s in requested:
                    expand = (
                        ["gluetun", *vpn_admin.managed_protected(self.cfg)]
                        if s == "gluetun"
                        else [s]
                    )
                    for item in expand:
                        if item not in recreate:
                            recreate.append(item)
                self._json(update_operation.plan(
                    self.cfg, update_operation.affected_services(self.cfg),
                    wiring=False, recreate=recreate,
                ))
                return
            service = query.get("service", [""])[0]
            target = query.get("target", [""])[0]
            if not update_target_valid(self.cfg, service, target or None):
                self._json({"error": "mise a jour invalide"}, HTTPStatus.BAD_REQUEST)
            else:
                recreate = (
                    ["gluetun", *vpn_admin.managed_protected(self.cfg)]
                    if service == "gluetun"
                    else [service]
                )
                self._json(update_operation.plan(
                    self.cfg, update_operation.affected_services(self.cfg),
                    wiring=False, recreate=recreate,
                ))
        elif route == "/api/remove-plan":
            query = parse_qs(urlparse(self.path).query)
            service = query.get("service", [""])[0]
            try:
                self._json(orchestrator.remove_plan(self.cfg, service))
            except ValueError as exc:
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        elif route == "/api/doctor":
            result = doctor_payload(self.cfg, self.project_dir, self.compose)
            self.maintenance.event('diagnostic', result['failed'] == 0)
            # Les consequences vivent dans `findings`, une par constat reel :
            # une phrase generique collee a chaque controle n'apprenait rien.
            for check in result['checks']:
                check.setdefault('next_step', 'Aucune action necessaire.' if check['ok'] else 'Verifier le detail ci-dessous, puis relancer le diagnostic. La cause exacte reste a confirmer.')
                if 'vpn' in check['name'].lower():
                    self.maintenance.alert('vpn:' + check['name'], not check['ok'], check['name'])
            self._json(result)
        else:
            self._json({"error": "route inconnue"}, HTTPStatus.NOT_FOUND)

    def _origin_ok(self) -> bool:
        """Refuse les requetes POST inter-origines (defense en profondeur CSRF / DNS rebinding).

        Un client non navigateur (curl, CLI, tests) n'envoie pas d'en-tete `Origin` :
        l'absence d'en-tete reste autorisee. Des qu'un navigateur en envoie un, son
        hote (netloc) doit correspondre a l'en-tete `Host` de la requete.
        """
        origin = (self.headers.get("Origin") or "").strip()
        if not origin:
            return True
        host = (self.headers.get("Host") or "").strip().lower()
        if not host:
            return False
        parsed = urlparse(origin)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return False
        return parsed.netloc.lower() == host

    def do_POST(self) -> None:
        route_brute = urlparse(self.path).path
        if route_brute == "/mcp":
            # Execute OUTSIDE self.maintenance.operation; mutating MCP tools acquire
            # maintenance.operation via ToolContext.operation_lock.
            self._handle_mcp("POST")
            return
        if not self._origin_ok():
            vider_corps_requete(self)
            self._json({"error": "Origine refusee."}, HTTPStatus.FORBIDDEN)
            return
        if route_brute == "/login":
            self._connexion()
            return
        if route_brute == "/logout":
            self.sessions.close(self._presented_token())
            self._send(HTTPStatus.OK, _page_connexion("Deconnecte.").encode("utf-8"),
                       "text/html; charset=utf-8", cookie=True, cookie_value="")
            return
        if not self._authorised():
            self._deny()
            # Vider le corps avant de fermer : sinon la pile TCP repond un RST
            # et le client perd le refus qu'on vient d'ecrire.
            vider_corps_requete(self)
            return
        if route_brute in ai_http.POST_ROUTES:
            # Execute AI config/test/chat/reset OUTSIDE self.maintenance.operation
            # so slow LLM calls never block the console. Mutating tool execution
            # inside /api/ai/approve acquires maintenance.operation via ToolContext.
            self._post_ai_route(route_brute)
            return
        if route_brute == "/api/phone-share":
            self._post_phone_share()
            return
        if route_brute == "/api/backup/restore":
            self._post_backup_restore()
            return
        if route_brute in admin_indexers.POST_ROUTES:
            # Execute indexer searches, live tracker validations, and backup uploads
            # OUTSIDE self.maintenance.operation so slow tracker timeouts never freeze
            # status polling or maintenance actions.
            self._post_indexer_route(route_brute)
            return
        # Les actions qui touchent Docker ou les fichiers restent serialisees,
        # mais sous le verrou d'OPERATION : les lectures d'etat passent.
        with self.maintenance.operation:
            self._post_authorised()

    def _post_phone_share(self) -> None:
        try:
            ctype = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
            if ctype != "application/octet-stream" or self.headers.get("Transfer-Encoding"):
                raise ValueError("Fichier de configuration attendu.")
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= phone_share.TAILLE_MAX:
                raise ValueError("Taille de fichier refusee (1 Mo au plus).")
            nom = parse_qs(urlparse(self.path).query).get("name", [""])[0]
            contenu = self.rfile.read(length)
            if len(contenu) != length:
                raise ValueError("Televersement interrompu.")
            with self.phone_share_lock:
                hote = dashboard.resolve_host(self.cfg)[0]
                partage = self.phone_share_holder[0]
                if partage is None or partage.hote != hote:
                    if partage is not None:
                        partage.arreter()
                    partage = phone_share.PartageTelephone(hote)
                    self.phone_share_holder[0] = partage
                result = partage.publier(contenu, nom)
            self._json(result)
        except (ValueError, TypeError) as exc:
            vider_corps_requete(self)
            self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)

    def _run_restore(self, archive: Path, *, safety_backup: bool) -> None:
        steps = [
            ("validate", t("Validation de l'archive")),
            ("safety", t("Sauvegarde de sécurité préalable")),
            ("restore", t("Restauration des fichiers et volumes")),
            ("restart", t("Redémarrage des conteneurs")),
        ]
        self.update_progress.begin(
            "restore",
            t("Restauration de la configuration"),
            archive.name,
            steps=steps,
            kind="restore",
        )
        state = {"current": "validate", "done": set()}

        def _mark_before(stage_id: str) -> None:
            order = ("validate", "safety", "restore", "restart")
            for sid in order:
                if sid == stage_id:
                    break
                if sid not in state["done"]:
                    self.update_progress.step(sid, "done")
                    state["done"].add(sid)

        def _on_progress(stage: str, msg: str) -> None:
            stage_id = stage if stage in ("validate", "safety", "restore", "restart") else state["current"]
            _mark_before(stage_id)
            state["current"] = stage_id
            self.update_progress.step(stage_id, "running", msg)

        finished = False
        try:
            self.update_progress.step("validate", "running", archive.name)
            if (
                "restore" not in getattr(self.maintenance, "__dict__", {})
                and type(self.maintenance).restore is _DEFAULT_MAINTENANCE_RESTORE
            ):
                res = self.maintenance.restore(
                    archive, safety_backup=safety_backup, on_progress=_on_progress
                )
            else:
                res = self.maintenance.restore(archive, safety_backup=safety_backup)
            for sid, _lbl in steps:
                if sid not in state["done"]:
                    self.update_progress.step(sid, "done")
                    state["done"].add(sid)
            with self.updates_cache_lock:
                self.updates_cache[0] = 0.0
                self.updates_cache[1] = None
            safety_name = res.get("safety_archive") or ""
            summary = (
                t("Restauration terminée (sauvegarde de sécurité : {nom})", nom=safety_name)
                if safety_name
                else t("Restauration terminée")
            )
            self.update_progress.finish(True, summary)
            finished = True
            self._json(
                {
                    "ok": True,
                    "message": summary,
                    "manifest": res.get("manifest"),
                    "safety_archive": safety_name or None,
                }
            )
        except ValueError as exc:
            safe_err = self.maintenance.safe_error(exc)
            self.update_progress.step(state["current"], "error", safe_err)
            self.update_progress.finish(False, safe_err)
            finished = True
            self._json({"ok": False, "error": safe_err}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:  # noqa: BLE001
            journal.LOGGER.exception("restauration")
            safe_err = self.maintenance.safe_error(exc)
            self.update_progress.step(state["current"], "error", safe_err)
            self.update_progress.finish(False, safe_err)
            finished = True
            self._json({"ok": False, "error": safe_err}, HTTPStatus.INTERNAL_SERVER_ERROR)
        finally:
            if not finished:
                self.update_progress.finish(False, t("Restauration interrompue"))

    def _post_backup_restore(self) -> None:
        ctype = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
        if ctype == "application/octet-stream":
            try:
                if self.headers.get("Transfer-Encoding"):
                    raise ValueError("Fichier de sauvegarde attendu.")
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= admin_indexers.MAX_BACKUP_UPLOAD:
                    raise ValueError("Taille de fichier refusee (2 Go au plus).")
            except (ValueError, TypeError) as exc:
                vider_corps_requete(self)
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return
            query = parse_qs(urlparse(self.path).query)
            safety_backup = query.get("safety_backup", ["1"])[0] != "0"
            dossier = Path(tempfile.mkdtemp(prefix="plugarr-admin-restore-"))
            try:
                chemin = dossier / "upload.zip"
                reste = length
                with open(chemin, "wb") as fichier:
                    while reste > 0:
                        morceau = self.rfile.read(min(65536, reste))
                        if not morceau:
                            raise ValueError("Televersement interrompu.")
                        fichier.write(morceau)
                        reste -= len(morceau)
                self._run_restore(chemin, safety_backup=safety_backup)
            except ValueError as exc:
                self._json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)
            finally:
                shutil.rmtree(dossier, ignore_errors=True)
            return

        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= 16384:
                vider_corps_requete(self)
                raise ValueError("body too large")
            payload = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(payload, dict):
                raise TypeError("object expected")
        except (ValueError, TypeError, UnicodeDecodeError):
            self._json({"error": "corps JSON invalide"}, HTTPStatus.BAD_REQUEST)
            return
        filename = str(payload.get("filename") or "")
        safety_backup = bool(payload.get("safety_backup", True))
        target = _safe_backup_path(self.project_dir, filename)
        if target is None:
            self._json({"ok": False, "error": "Archive introuvable."}, HTTPStatus.NOT_FOUND)
            return
        self._run_restore(target, safety_backup=safety_backup)

    def _post_indexer_route(self, route: str) -> None:
        if route == "/api/indexers/backup":
            try:
                ctype = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
                if ctype != "application/octet-stream" or self.headers.get("Transfer-Encoding"):
                    raise ValueError("Fichier de sauvegarde attendu.")
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= admin_indexers.MAX_BACKUP_UPLOAD:
                    raise ValueError("Taille de fichier refusee (2 Go au plus).")
                self.indexer_session.prepare_backup(self.cfg)
            except (ValueError, TypeError) as exc:
                vider_corps_requete(self)
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return
            dossier = Path(tempfile.mkdtemp(prefix="plugarr-admin-idx-"))
            try:
                chemin = dossier / "sauvegarde"
                reste = length
                with open(chemin, "wb") as fichier:
                    while reste > 0:
                        morceau = self.rfile.read(min(65536, reste))
                        if not morceau:
                            raise ValueError("Televersement interrompu.")
                        fichier.write(morceau)
                        reste -= len(morceau)
                result = self.indexer_session.inspect_backup(self.cfg, chemin)
                self._json(result)
            except ValueError as exc:
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            except (WiringError, OSError) as exc:
                self._json(
                    {"error": self.indexer_session._redact(self.cfg, str(exc))},
                    HTTPStatus.BAD_GATEWAY,
                )
            finally:
                shutil.rmtree(dossier, ignore_errors=True)
            return

        limit = admin_indexers.body_limit(route)
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= limit:
                vider_corps_requete(self)
                raise ValueError("body too large")
            payload = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(payload, dict):
                raise TypeError("object expected")
        except (ValueError, TypeError, UnicodeDecodeError):
            self._json({"error": "requete invalide"}, HTTPStatus.BAD_REQUEST)
            return
        try:
            if route == "/api/indexers/search":
                self._json(self.indexer_session.search(self.cfg, payload))
            elif route == "/api/indexers/add":
                result = self.indexer_session.add(self.cfg, payload)
                self.maintenance.event("ajout indexeur", result["ok"], result["name"])
                self._json(result)
            elif route == "/api/indexers/backup/import":
                result = self.indexer_session.import_backup(self.cfg, payload)
                self.maintenance.event("import indexeur", result["ok"], result["name"])
                self._json(result)
            elif route == "/api/indexers/download-client":
                result = self.indexer_session.set_download_client(self.cfg, payload)
                self.maintenance.event("routage indexeur", result["ok"], str(result["indexer_id"]))
                self._json(result)
        except ValueError as exc:
            self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except (WiringError, OSError) as exc:
            self._json(
                {"error": self.indexer_session._redact(self.cfg, str(exc))},
                HTTPStatus.BAD_GATEWAY,
            )

    def _post_ai_route(self, route: str) -> None:
        limit = ai_http.body_limit(route)
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= limit:
                vider_corps_requete(self)
                raise ValueError("body too large")
            payload = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(payload, dict):
                raise TypeError("object expected")
        except (ValueError, TypeError, UnicodeDecodeError):
            self._json({"error": "corps JSON invalide"}, HTTPStatus.BAD_REQUEST)
            return
        ctx = ai_tools.ToolContext(
            project_dir=self.project_dir,
            read_only=False,
            operation_lock=self.maintenance.operation,
            token_store=self.ai_token_store,
        )
        status, body = ai_http.handle_post(route, payload, self.ai_service, ctx)
        self._json(body, status)

    def _post_authorised(self):
        route = urlparse(self.path).path
        if route not in (
            {
                "/api/action",
                "/api/action-all",
                "/api/rewire",
                "/api/doctor/repair",
                "/api/update",
                "/api/update-all",
                "/api/rotate",
                "/api/add",
                "/api/remove",
                "/api/backup",
                "/api/mcp/config",
                "/api/storage",
                "/api/settings/general",
                "/api/vpn/reconnect",
                "/api/vpn/location",
            }
            | admin_extensions.POST_ROUTES
        ):
            self._json({"error": "route inconnue"}, HTTPStatus.NOT_FOUND)
            vider_corps_requete(self)
            return

        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= 16384:
                vider_corps_requete(self)
                raise ValueError('body too large')
            payload = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(payload, dict):
                raise TypeError('object expected')
        except (ValueError, TypeError, UnicodeDecodeError):
            self._json({"error": "corps JSON invalide"}, HTTPStatus.BAD_REQUEST)
            return

        if route in admin_extensions.POST_ROUTES:
            admin_extensions.post(self, route, payload)
            return
        service = str(payload.get("service", ""))
        if route == "/api/settings/general":
            recreate: list[str] = []
            apply_live = bool(payload.get("apply_live", False))
            if "ui_language" in payload:
                ui_lang = str(payload["ui_language"]).strip().lower()
                if ui_lang not in ("fr", "en"):
                    self._json({"error": t("Langue non prise en charge.")}, HTTPStatus.BAD_REQUEST)
                    return
                self.cfg.ui_language = ui_lang
                i18n.utiliser(ui_lang)
                changelog.enregistrer_langue_preferee(ui_lang)
            if "language" in payload:
                app_lang = str(payload["language"]).strip().lower()
                if not langues.connue(app_lang):
                    self._json({"error": t("Langue non prise en charge.")}, HTTPStatus.BAD_REQUEST)
                    return
                self.cfg.language = app_lang
            if "qbittorrent_ui" in payload and self.cfg.enabled("qbittorrent"):
                qbt_ui = str(payload["qbittorrent_ui"] or "").strip().lower()
                if qbt_ui not in INTERFACES_QBITTORRENT:
                    self._json({"error": t("interface de qBittorrent inconnue : {valeur}", valeur=repr(qbt_ui))}, HTTPStatus.BAD_REQUEST)
                    return
                if qbt_ui != self.cfg.qbittorrent_ui:
                    self.cfg.qbittorrent_ui = qbt_ui
                    orchestrator.seed_all(self.cfg, only={"qbittorrent"})
                    if not self.cfg.services["qbittorrent"].adopted:
                        recreate.append("qbittorrent")
            if "gpu_accel" in payload:
                gpu_mode = str(payload["gpu_accel"] or "").strip().lower()
                if gpu_mode not in GPU_ACCEL_MODES:
                    self._json({"error": t("mode GPU inconnu : {valeur}", valeur=repr(gpu_mode))}, HTTPStatus.BAD_REQUEST)
                    return
                if gpu_mode != self.cfg.gpu_accel:
                    self.cfg.gpu_accel = gpu_mode
                    for msid in ("jellyfin", "plex"):
                        if self.cfg.enabled(msid) and not self.cfg.services[msid].adopted:
                            recreate.append(msid)
            listening = str(getattr(self, "listening_host", "127.0.0.1"))
            is_loopback = listening in ("127.0.0.1", "localhost", "::1")
            new_pw = payload.get("admin_password")
            if new_pw:
                pw_str = str(new_pw)
                if len(pw_str) < 8:
                    self._json({"error": t("Le mot de passe doit contenir au moins 8 caractères.")}, HTTPStatus.BAD_REQUEST)
                    return
                self.cfg.admin_password_hash = adminauth.hash_password(pw_str)
            elif payload.get("clear_admin_password") is True:
                if not is_loopback:
                    self._json({"error": t("Suppression du mot de passe interdite hors 127.0.0.1.")}, HTTPStatus.FORBIDDEN)
                    return
                self.cfg.admin_password_hash = ""
            compose.write_artifacts(self.cfg, self.project_dir)
            dashboard.write(self.cfg, self.project_dir)
            if apply_live and recreate:
                self.maintenance.pause_surveillance(60.0)
                self.compose.recreate_many(recreate)
            self.maintenance.event("parametres generaux", True)
            self._json(
                {
                    "ok": True,
                    "recreated": recreate if apply_live else [],
                    "message": t("Paramètres enregistrés."),
                }
            )
            return

        if route == "/api/storage":
            try:
                result = storage_manager.apply_changes(
                    self.cfg,
                    self.project_dir,
                    self.compose,
                    data_root=payload.get("data_root"),
                    storage=payload.get("storage"),
                    rewire=bool(payload.get("rewire", True)),
                    recreate_containers=bool(payload.get("recreate_containers", True)),
                )
            except (ValueError, TypeError) as exc:
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return
            self.maintenance.event("repertoires et categories", result["ok"])
            self._json(result)
            return
        if route == "/api/mcp/config":
            response = {}
            changed = False
            if isinstance(payload.get("enabled"), bool):
                self.cfg.mcp_enabled = payload["enabled"]
                self.enable_mcp = payload["enabled"]
                changed = True
            if payload.get("rotate_token") is True:
                raw_token, digest = mcp_http.generate_token()
                self.cfg.mcp_token_hash = digest
                response["token"] = raw_token
                changed = True
            if changed:
                compose.write_artifacts(self.cfg, self.project_dir)
                self.maintenance.event("configuration MCP", True)
            response.update(
                {
                    "enabled": bool(self.enable_mcp or self.cfg.mcp_enabled),
                    "token_configured": bool(self.cfg.mcp_token_hash),
                    "env_token_set": bool(os.environ.get(mcp_http.ENV_MCP_TOKEN, "").strip()),
                    "endpoint_path": "/mcp",
                    "read_only": False,
                }
            )
            self._json(response)
            return
        if route == "/api/add":
            # Accepte `services` (lot) ou `service` (historique). Liste fermee :
            # seuls les services ABSENTS sont installables.
            raw_services = payload.get("services")
            if raw_services is not None:
                if not isinstance(raw_services, list) or not raw_services or len(raw_services) > 50:
                    self._json({"error": "liste de services invalide"}, HTTPStatus.BAD_REQUEST)
                    return
                requested = list(dict.fromkeys(str(s).strip() for s in raw_services if str(s).strip()))
            else:
                requested = [service] if service else []
            installable = set(orchestrator.installable(self.cfg))
            if not requested:
                self._json({"error": "service manquant"}, HTTPStatus.BAD_REQUEST)
                return
            for sid in requested:
                if sid not in installable:
                    self._json(
                        {
                            "error": t(
                                "service inconnu ou deja installe : {service}",
                                service=sid,
                            )
                        },
                        HTTPStatus.BAD_REQUEST,
                    )
                    return

            raw_claim = str(payload.get("plex_claim") or "").strip()
            if raw_claim:
                if not re.fullmatch(r"claim-[A-Za-z0-9_-]{4,120}", raw_claim):
                    self._json(
                        {"error": t("Jeton Plex Claim invalide (doit commencer par claim-).")},
                        HTTPStatus.BAD_REQUEST,
                    )
                    return
                if "plex" in requested:
                    self.cfg.plex_claim = raw_claim

            nouveaux = [
                sid
                for sid in catalog.resolve_dependencies([*requested, *self.cfg.services])
                if not self.cfg.enabled(sid)
            ]
            target_label = ", ".join(catalog.get(s).display_name for s in nouveaux)
            title = (
                t("Installation : {service}", service=catalog.get(requested[0]).display_name)
                if len(requested) == 1
                else t("Installation ({n} services)", n=len(requested))
            )
            install_steps = [
                ("prepare", t("Préparation et pré-semis")),
                ("start", t("Téléchargement et démarrage Docker")),
                ("wait", t("Attente des services")),
                ("wire", t("Câblage des applications")),
            ]
            self.update_progress.begin(
                requested[0] if len(requested) == 1 else "add",
                title,
                target_label,
                steps=install_steps,
                kind="install",
            )
            step_state = {"current": "prepare", "done": set()}

            def _mark_done_before(stage_id: str) -> None:
                order = ("prepare", "start", "wait", "wire")
                for sid in order:
                    if sid == stage_id:
                        break
                    if sid not in step_state["done"]:
                        self.update_progress.step(sid, "done")
                        step_state["done"].add(sid)

            def _on_progress(etape) -> None:
                phase = getattr(etape, "phase", "")
                msg = getattr(etape, "message", "")
                if phase in ("ajout", "pre-semis"):
                    target_step = "prepare"
                elif phase == "demarrage":
                    target_step = "start"
                elif phase == "attente":
                    target_step = "wait"
                elif phase == "cablage":
                    target_step = "wire"
                else:
                    target_step = step_state["current"]
                _mark_done_before(target_step)
                step_state["current"] = target_step
                self.update_progress.step(target_step, "running", msg)

            finished = False
            try:
                self.update_progress.step("prepare", "running", target_label)
                if len(requested) == 1 and orchestrator.add_service is not _DEFAULT_ADD_SERVICE:
                    ok, message, ajoutes = orchestrator.add_service(
                        self.cfg, self.project_dir, requested[0]
                    )
                elif orchestrator.add_services is _DEFAULT_ADD_SERVICES:
                    ok, message, ajoutes = orchestrator.add_services(
                        self.cfg, self.project_dir, requested, on_progress=_on_progress
                    )
                else:
                    ok, message, ajoutes = orchestrator.add_services(
                        self.cfg, self.project_dir, requested
                    )
                if ok:
                    for sid, _lbl in install_steps:
                        if sid not in step_state["done"]:
                            self.update_progress.step(sid, "done")
                            step_state["done"].add(sid)
                    with self.updates_cache_lock:
                        self.updates_cache[0] = 0.0
                        self.updates_cache[1] = None
                else:
                    message = self.maintenance.safe_error(RuntimeError(message))
                    self.update_progress.step(step_state["current"], "error", message)
                self.maintenance.event("ajout service", ok, ", ".join(requested))
                self.update_progress.finish(ok, message)
                finished = True
                self._json(
                    {
                        "ok": ok,
                        "service": requested[0],
                        "services": requested,
                        "message": message,
                        "added": ajoutes,
                    },
                    HTTPStatus.OK if ok else HTTPStatus.INTERNAL_SERVER_ERROR,
                )
            finally:
                if raw_claim and self.cfg.enabled("plex") and self.cfg.services["plex"].api_key:
                    self.cfg.plex_claim = ""
                    compose.write_artifacts(self.cfg, self.project_dir)
                if not finished:
                    self.update_progress.finish(False, t("Installation interrompue"))
            return

        if route == "/api/action-all":
            action = str(payload.get("action") or "")
            if action not in ACTIONS:
                self._json({"error": "action invalide"}, HTTPStatus.BAD_REQUEST)
                return
            raw_services = payload.get("services")
            allowed = [
                sid
                for sid, inst in self.cfg.services.items()
                if not inst.adopted
            ]
            if self.cfg.vpn_enabled:
                allowed.append("gluetun")
            if raw_services is not None:
                if not isinstance(raw_services, list) or not raw_services:
                    self._json({"error": "liste de services invalide"}, HTTPStatus.BAD_REQUEST)
                    return
                targets = list(
                    dict.fromkeys(
                        str(s).strip() for s in raw_services if str(s).strip() in allowed
                    )
                )
                if not targets:
                    self._json({"error": "aucun service valide"}, HTTPStatus.BAD_REQUEST)
                    return
            else:
                targets = allowed

            self.maintenance.pause_surveillance(60.0)
            failed: list[str] = []
            with self.maintenance.lock:
                stops = set(self.maintenance.state["intentional_stops"])
            for sid in targets:
                ok, _detail = self.compose.control(action, sid)
                if ok:
                    if action == "stop":
                        stops.add(sid)
                    else:
                        stops.discard(sid)
                else:
                    failed.append(sid)
            with self.maintenance.lock:
                self.maintenance.state["intentional_stops"] = sorted(stops)
                self.maintenance.save()
            ok_all = not failed
            self.maintenance.event(f"{action} pile", ok_all, f"{len(targets) - len(failed)}/{len(targets)}")
            msg = (
                t("{n} service(s) : action {action} effectuée.", n=len(targets), action=action)
                if ok_all
                else t(
                    "{ok}/{total} service(s) ok, échec sur : {failed}",
                    ok=len(targets) - len(failed),
                    total=len(targets),
                    failed=", ".join(failed),
                )
            )
            self._json(
                {"ok": ok_all, "action": action, "services": targets, "failed": failed, "message": msg},
                HTTPStatus.OK if ok_all else HTTPStatus.INTERNAL_SERVER_ERROR,
            )
            return

        if route == "/api/rewire":
            from .wiring import Wirer

            steps = [
                ("wait", t("Attente des services")),
                ("wire", t("Câblage des applications")),
                ("done", t("Finalisation de la configuration")),
            ]
            self.update_progress.begin(
                "rewire",
                t("Recâblage complet de la pile"),
                self.cfg.project_name,
                steps=steps,
                kind="rewire",
            )
            self.maintenance.pause_surveillance(60.0)
            finished = False
            try:
                self.update_progress.step("wait", "running", t("Vérification des API…"))
                orchestrator.wait_for_arrs(self.cfg)
                orchestrator.wait_for_download_clients(self.cfg)
                self.update_progress.step("wait", "done")
                self.update_progress.step("wire", "running", t("Exécution du câblage…"))

                def _on_step(res) -> None:
                    detail = f"{res.name} : {res.detail}" if getattr(res, "detail", "") else res.name
                    self.update_progress.step("wire", "running", detail)

                from . import layout

                try:
                    layout.create_tree(
                        self.cfg.data_root,
                        self.cfg.config_root,
                        list(self.cfg.services),
                        owner=(self.cfg.puid, self.cfg.pgid),
                        subdirs=layout.data_subdirs_for(self.cfg),
                    )
                except OSError:
                    pass

                wirer = Wirer(self.cfg)
                try:
                    results = wirer.execute(on_step=_on_step)
                finally:
                    wirer.close()
                failed = [r.name for r in results if not r.ok]
                self.update_progress.step("wire", "done" if not failed else "error")
                self.update_progress.step("done", "running", t("Écriture des artefacts…"))
                compose.write_artifacts(self.cfg, self.project_dir)
                dashboard.write(self.cfg, self.project_dir, failed=len(failed))
                self.update_progress.step("done", "done")
                ok = not failed
                summary = (
                    t("{n} étape(s) de câblage réussie(s).", n=len(results))
                    if ok
                    else t("{ok}/{total} étape(s) OK — échec : {failed}", ok=len(results) - len(failed), total=len(results), failed=", ".join(failed[:5]))
                )
                self.maintenance.event("recablage", ok, f"{len(results) - len(failed)}/{len(results)}")
                self.update_progress.finish(ok, summary)
                finished = True
                self._json(
                    {"ok": ok, "steps": len(results), "failed": failed, "message": summary},
                    HTTPStatus.OK if ok else HTTPStatus.INTERNAL_SERVER_ERROR,
                )
            except Exception as exc:  # noqa: BLE001
                safe_err = self.maintenance.safe_error(exc)
                self.update_progress.step("wire", "error", safe_err)
                self.update_progress.finish(False, safe_err)
                finished = True
                self.maintenance.event("recablage", False)
                self._json({"ok": False, "error": safe_err}, HTTPStatus.INTERNAL_SERVER_ERROR)
            finally:
                if not finished:
                    self.update_progress.finish(False, t("Recâblage interrompu"))
            return

        if route == "/api/doctor/repair":
            steps = [
                ("links", t("Réparation des liaisons API")),
                ("vpn", t("Vérification du port entrant VPN")),
            ]
            self.update_progress.begin(
                "repair",
                t("Réparation automatique"),
                self.cfg.project_name,
                steps=steps,
                kind="repair",
            )
            self.maintenance.pause_surveillance(60.0)
            finished = False
            repaired: list[str] = []
            failed: list[str] = []
            try:
                self.update_progress.step("links", "running", t("Test des liaisons…"))
                for edge in connections.entries(self.cfg):
                    if self.cfg.services[edge["source"]].adopted:
                        continue
                    res = connections.test(self.cfg, edge)
                    self.maintenance.record_connection(edge["id"], res)
                    if res["state"] == "verifiee":
                        continue
                    try:
                        ok_rep = connections.repair(self.cfg, edge)
                    except Exception:  # noqa: BLE001
                        ok_rep = False
                    after = connections.test(self.cfg, edge)
                    self.maintenance.record_connection(edge["id"], after)
                    if ok_rep and after["state"] == "verifiee":
                        repaired.append(edge["id"])
                    else:
                        failed.append(edge["id"])
                self.update_progress.step("links", "done" if not failed else "error")

                self.update_progress.step("vpn", "running", t("Contrôle VPN…"))
                if self.cfg.vpn_enabled:
                    try:
                        vpncheck.reparer_port(self.cfg)
                    except Exception as exc:  # noqa: BLE001
                        journal.LOGGER.warning(
                            "reparation port VPN: %s", self.maintenance.safe_error(exc)
                        )
                self.update_progress.step("vpn", "done")

                ok = not failed
                summary = (
                    t("{n} liaison(s) réparée(s).", n=len(repaired))
                    if ok
                    else t("{rep} réparée(s), {fail} encore en échec.", rep=len(repaired), fail=len(failed))
                )
                self.maintenance.event("reparation", ok, f"{len(repaired)}/{len(repaired) + len(failed)}")
                self.update_progress.finish(ok, summary)
                finished = True
                self._json(
                    {"ok": ok, "repaired": repaired, "failed": failed, "message": summary},
                    HTTPStatus.OK if ok else HTTPStatus.INTERNAL_SERVER_ERROR,
                )
            except Exception as exc:  # noqa: BLE001
                safe_err = self.maintenance.safe_error(exc)
                self.update_progress.step("links", "error", safe_err)
                self.update_progress.finish(False, safe_err)
                finished = True
                self.maintenance.event("reparation", False)
                self._json({"ok": False, "error": safe_err}, HTTPStatus.INTERNAL_SERVER_ERROR)
            finally:
                if not finished:
                    self.update_progress.finish(False, t("Réparation interrompue"))
            return

        if route == "/api/remove":
            if not service or not self.cfg.enabled(service):
                self._json(
                    {"error": t("service inconnu ou non installe : {service}", service=service)},
                    HTTPStatus.BAD_REQUEST,
                )
                return
            delete_config = bool(payload.get("delete_config", False))
            try:
                plan = orchestrator.remove_plan(self.cfg, service)
            except ValueError as exc:
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return
            if plan["blocked_by"]:
                self._json(
                    {
                        "ok": False,
                        "error": t(
                            "Impossible de retirer {service} : requis par {deps}.",
                            service=plan["name"],
                            deps=", ".join(plan["blocked_by_names"]),
                        ),
                    },
                    HTTPStatus.CONFLICT,
                )
                return

            remove_steps = [
                ("stop", t("Arrêt et suppression des conteneurs")),
                ("clean", t("Nettoyage des fichiers de configuration")),
                ("wire", t("Recâblage des services restants")),
            ]
            self.update_progress.begin(
                service,
                t("Suppression : {service}", service=plan["name"]),
                plan["name"],
                steps=remove_steps,
                kind="remove",
            )
            rstate = {"current": "stop", "done": set()}

            def _mark_remove_before(stage_id: str) -> None:
                order = ("stop", "clean", "wire")
                for sid in order:
                    if sid == stage_id:
                        break
                    if sid not in rstate["done"]:
                        self.update_progress.step(sid, "done")
                        rstate["done"].add(sid)

            def _on_remove_progress(etape) -> None:
                phase = getattr(etape, "phase", "")
                msg = getattr(etape, "message", "")
                if phase == "arret":
                    stage = "stop"
                elif phase == "nettoyage":
                    stage = "clean"
                else:
                    stage = "wire"
                _mark_remove_before(stage)
                rstate["current"] = stage
                self.update_progress.step(stage, "running", msg)

            self.maintenance.pause_surveillance(60.0)
            finished = False
            try:
                self.update_progress.step("stop", "running", plan["name"])
                if orchestrator.remove_service is _DEFAULT_REMOVE_SERVICE:
                    ok, message, removed = orchestrator.remove_service(
                        self.cfg,
                        self.project_dir,
                        service,
                        delete_config=delete_config,
                        on_progress=_on_remove_progress,
                    )
                else:
                    ok, message, removed = orchestrator.remove_service(
                        self.cfg, self.project_dir, service, delete_config=delete_config
                    )
                if ok:
                    for sid, _lbl in remove_steps:
                        if sid not in rstate["done"]:
                            self.update_progress.step(sid, "done")
                            rstate["done"].add(sid)
                    with self.updates_cache_lock:
                        self.updates_cache[0] = 0.0
                        self.updates_cache[1] = None
                else:
                    message = self.maintenance.safe_error(RuntimeError(message))
                    self.update_progress.step(rstate["current"], "error", message)
                self.maintenance.event("suppression service", ok, service)
                self.update_progress.finish(ok, message)
                finished = True
                self._json(
                    {"ok": ok, "service": service, "removed": removed, "message": message},
                    HTTPStatus.OK if ok else HTTPStatus.INTERNAL_SERVER_ERROR,
                )
            finally:
                if not finished:
                    self.update_progress.finish(False, t("Suppression interrompue"))
            return

        if route == "/api/backup":
            backup_steps = [
                ("stop", t("Arrêt des conteneurs")),
                ("volumes", t("Copie des volumes Docker")),
                ("files", t("Archivage des configurations")),
                ("restart", t("Redémarrage des conteneurs")),
            ]
            self.update_progress.begin(
                "backup",
                t("Sauvegarde de la configuration"),
                self.cfg.project_name,
                steps=backup_steps,
                kind="backup",
            )
            bstate = {"current": "stop", "done": set()}

            def _mark_backup_before(stage_id: str) -> None:
                order = ("stop", "volumes", "files", "restart")
                for sid in order:
                    if sid == stage_id:
                        break
                    if sid not in bstate["done"]:
                        self.update_progress.step(sid, "done")
                        bstate["done"].add(sid)

            def _on_backup_progress(msg: str) -> None:
                low = (msg or "").lower()
                if "arret" in low:
                    stage = "stop"
                elif low.startswith("volume "):
                    stage = "volumes"
                elif "redemarrage" in low:
                    stage = "restart"
                else:
                    stage = "files"
                _mark_backup_before(stage)
                bstate["current"] = stage
                self.update_progress.step(stage, "running", msg)

            finished = False
            try:
                self.update_progress.step("stop", "running", t("Préparation de l'arrêt à froid…"))
                if (
                    "backup" not in getattr(self.maintenance, "__dict__", {})
                    and type(self.maintenance).backup is _DEFAULT_MAINTENANCE_BACKUP
                ):
                    rapport = self.maintenance.backup(on_progress=_on_backup_progress)
                else:
                    rapport = self.maintenance.backup()
                for sid, _lbl in backup_steps:
                    if sid not in bstate["done"]:
                        self.update_progress.step(sid, "done")
                        bstate["done"].add(sid)
                mega = round(rapport.archive.stat().st_size / 1_048_576, 1)
                filename = rapport.archive.name
                dl_url = f"/api/backup/download?name={quote(filename)}"
                summary = f"{rapport.fichiers} fichiers, {mega} Mo — {filename}"
                self.update_progress.finish(
                    True, summary, download_url=dl_url, download_name=filename
                )
                finished = True
                self._json(
                    {
                        "ok": True,
                        "archive": str(rapport.archive),
                        "filename": filename,
                        "download_url": dl_url,
                        "mega": mega,
                        "fichiers": rapport.fichiers,
                        "volumes": rapport.volumes,
                    }
                )
            except Exception as exc:  # noqa: BLE001
                journal.LOGGER.exception("sauvegarde")
                safe_err = self.maintenance.safe_error(exc)
                self.update_progress.step(bstate["current"], "error", safe_err)
                self.update_progress.finish(False, safe_err)
                finished = True
                self._json({"ok": False, "error": safe_err})
            finally:
                if not finished:
                    self.update_progress.finish(False, t("Sauvegarde interrompue"))
            return

        if route == "/api/rotate":
            if not self.cfg.enabled(service):
                self._json({"error": f"service inconnu: {service}"}, HTTPStatus.BAD_REQUEST)
                return
            quoi = str(payload.get("what", "password"))
            # Liste fermee : ce choix designe une fonction, pas une chaine libre.
            if quoi not in ("password", "api_key"):
                self._json({"error": f"secret inconnu: {quoi}"}, HTTPStatus.BAD_REQUEST)
                return
            rotation = (
                orchestrator.rotate_password if quoi == "password" else orchestrator.rotate_api_key
            )
            ok, message, secret = rotation(self.cfg, self.project_dir, service)
            self.maintenance.event('rotation identifiants', ok, service)
            # Le secret part vers la page qui vient de le demander, et nulle part
            # ailleurs : ni journal, ni sortie terminal.
            self._json(
                {"ok": ok, "service": service, "what": quoi, "message": message, "secret": secret},
                HTTPStatus.OK if ok else HTTPStatus.INTERNAL_SERVER_ERROR,
            )
            return

        if route == "/api/vpn/reconnect":
            try:
                result = vpn_admin.reconnect(self.cfg)
            except ValueError as exc:
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return
            self.maintenance.event("reconnexion VPN", result["ok"], "gluetun")
            self._json(result, HTTPStatus.OK if result["ok"] else HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        if route == "/api/vpn/location":
            if payload.get("confirmed") is not True:
                self._json(
                    {
                        "error": t(
                            "Confirmez le changement de serveur : Gluetun et les "
                            "clients proteges seront recrees."
                        )
                    },
                    HTTPStatus.BAD_REQUEST,
                )
                return
            try:
                result = vpn_admin.change_location(
                    self.cfg,
                    self.project_dir,
                    self.compose,
                    str(payload.get("countries", "")),
                )
            except ValueError as exc:
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return
            if result["ok"]:
                self.maintenance.pause_surveillance(60.0)
            self.maintenance.event("changement serveur VPN", result["ok"], "gluetun")
            self._json(result, HTTPStatus.OK if result["ok"] else HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        if route == "/api/update-all":
            raw_items = payload.get("items")
            if not isinstance(raw_items, list) or not raw_items or len(raw_items) > 50:
                self._json({"error": "liste de services invalide"}, HTTPStatus.BAD_REQUEST)
                return
            items: list[tuple[str, str | None, str]] = []
            seen: set[str] = set()
            for entry in raw_items:
                if not isinstance(entry, dict):
                    self._json({"error": "element de mise a jour invalide"}, HTTPStatus.BAD_REQUEST)
                    return
                svc = str(entry.get("service", "")).strip()
                tgt_raw = entry.get("target")
                tgt = str(tgt_raw).strip() if tgt_raw not in (None, "") else None
                if not svc:
                    self._json({"error": "service manquant"}, HTTPStatus.BAD_REQUEST)
                    return
                if svc == "gluetun":
                    if not self.cfg.vpn_enabled:
                        self._json({"error": f"service inconnu: {svc}"}, HTTPStatus.BAD_REQUEST)
                        return
                elif not self.cfg.enabled(svc):
                    self._json({"error": f"service inconnu: {svc}"}, HTTPStatus.BAD_REQUEST)
                    return
                elif self.cfg.services[svc].adopted:
                    self._json(
                        {"error": "Service adopte : mise a jour externe requise."},
                        HTTPStatus.BAD_REQUEST,
                    )
                    return
                if tgt is not None and not update_target_valid(self.cfg, svc, tgt):
                    self._json({"error": f"tag refuse: {tgt}"}, HTTPStatus.BAD_REQUEST)
                    return
                if svc in seen:
                    continue
                seen.add(svc)
                name = "Gluetun" if svc == "gluetun" else catalog.get(svc).display_name
                items.append((svc, tgt, name))

            total = len(items)
            self.update_progress.begin(
                "all",
                t("Tous les services ({n})", n=total),
                ", ".join(name for _, _, name in items),
            )
            finished = False
            try:
                self.update_progress.step(
                    "backup", "running",
                    t("Arrêt temporaire de la pile et copie de sécurité…"),
                )
                try:
                    self.maintenance.backup(strict=True)
                except Exception as exc:  # noqa: BLE001 - keep failures contained and secrets out of responses
                    journal.LOGGER.error(
                        "sauvegarde avant mise a jour groupee : %s", type(exc).__name__
                    )
                    detail = self.maintenance.safe_error(exc)
                    error_msg = (
                        "Sauvegarde echouee. Mise a jour annulee. "
                        f"Detail : {detail}"
                    )
                    self.update_progress.step("backup", "error", detail)
                    self.update_progress.finish(False, error_msg)
                    finished = True
                    self._json({"error": error_msg}, HTTPStatus.INTERNAL_SERVER_ERROR)
                    return
                self.update_progress.step("backup", "done", t("Sauvegarde vérifiée"))

                results: list[dict] = []
                any_ok = False
                failed_names: list[str] = []
                for idx, (svc, tgt, name) in enumerate(items, 1):
                    prefix = f"[{idx}/{total}] {name} — "

                    def _stage(stage: str, _status: str, detail: str = "", _p: str = prefix) -> None:
                        self.update_progress.step(stage, "running", _p + detail if detail else _p)

                    if apply_update is _DEFAULT_APPLY_UPDATE:
                        ok_i, msg_i = apply_update(
                            self.cfg, self.compose, self.project_dir, svc, tgt,
                            on_stage=_stage,
                        )
                    else:
                        self.update_progress.step(
                            "pull", "running", prefix + t("Mise à jour de {service}…", service=name)
                        )
                        ok_i, msg_i = apply_update(
                            self.cfg, self.compose, self.project_dir, svc, tgt
                        )
                        if ok_i:
                            self.update_progress.step(
                                "recreate", "running", prefix + t("Conteneur recréé")
                            )
                    if not ok_i:
                        msg_i = self.maintenance.safe_error(RuntimeError(msg_i))
                        failed_names.append(name)
                    else:
                        any_ok = True
                    results.append({"service": svc, "name": name, "ok": ok_i, "message": msg_i})

                ok_count = total - len(failed_names)
                count_label = t("{ok}/{total} service(s) mis à jour", ok=ok_count, total=total)
                if not failed_names:
                    self.update_progress.step("pull", "done", count_label)
                    self.update_progress.step("recreate", "done", count_label)
                else:
                    fail_detail = ", ".join(failed_names)
                    self.update_progress.step("pull", "error", fail_detail)
                    self.update_progress.step("recreate", "error", fail_detail)

                if any_ok:
                    self.maintenance.pause_surveillance(60.0)
                    self.update_progress.step(
                        "verify", "running", t("Contrôle de l'état Docker et des API…")
                    )
                    affected = update_operation.affected_services(self.cfg)
                    if update_operation.verify is _DEFAULT_VERIFY:
                        validation = update_operation.verify(
                            self.cfg, self.project_dir, self.compose, affected,
                            on_attempt=lambda cur, tot, passed, count: self.update_progress.step(
                                "verify", "running",
                                t(
                                    "Tentative {cur}/{tot} : {passed}/{count} contrôles OK",
                                    cur=cur, tot=tot, passed=passed, count=count,
                                ),
                            ),
                        )
                    else:
                        validation = update_operation.verify(
                            self.cfg, self.project_dir, self.compose, affected
                        )
                    if validation["ok"]:
                        self.update_progress.step(
                            "verify", "done", t("Services et liaisons vérifiés")
                        )
                    else:
                        bad_checks = [
                            c["name"] for c in validation.get("checks", []) if not c.get("ok")
                        ]
                        self.update_progress.step(
                            "verify", "error",
                            ", ".join(bad_checks[:4]) or t("Contrôles en échec"),
                        )
                else:
                    validation = {"ok": False, "checks": []}

                all_ok = (not failed_names) and validation["ok"]
                if any_ok:
                    with self.updates_cache_lock:
                        self.updates_cache[0] = 0.0
                        self.updates_cache[1] = None
                summary = count_label if not failed_names else (
                    count_label + " (" + ", ".join(failed_names) + ")"
                )
                self.maintenance.event(
                    "mise a jour groupee", all_ok, ", ".join(s for s, _, _ in items)
                )
                self.update_progress.finish(all_ok, summary, validation)
                finished = True
                self._json(
                    {
                        "ok": all_ok,
                        "results": results,
                        "message": summary,
                        "backup_first": True,
                        "validation": validation,
                    },
                    HTTPStatus.OK if all_ok else HTTPStatus.INTERNAL_SERVER_ERROR,
                )
            finally:
                if not finished:
                    self.update_progress.finish(False, t("Mise à jour interrompue"))
            return

        if route == "/api/update":
            if service == "gluetun":
                if not self.cfg.vpn_enabled:
                    self._json({"error": f"service inconnu: {service}"}, HTTPStatus.BAD_REQUEST)
                    return
            elif not self.cfg.enabled(service):
                self._json({"error": f"service inconnu: {service}"}, HTTPStatus.BAD_REQUEST)
                return
            target = payload.get("target")
            if target is not None and not update_target_valid(self.cfg, service, str(target)):
                # Le tag finit dans une image Docker : il doit ressembler a une
                # version, jamais a ce que le client veut bien envoyer.
                self._json(
                    {"error": f"tag refuse: {target}"}, HTTPStatus.BAD_REQUEST
                )
                return
            if service != "gluetun" and self.cfg.services[service].adopted:
                self._json({'error': 'Service adopte : mise a jour externe requise.'}, HTTPStatus.BAD_REQUEST)
                return
            # Une migration peut aussi etre introduite par un autre service.
            # L'API ne permet pas de contourner cette barriere.
            backup_first = True
            display_name = "Gluetun" if service == "gluetun" else catalog.get(service).display_name
            target_label = str(target) if target else t("image reconstruite")
            self.update_progress.begin(service, display_name, target_label)
            finished = False
            try:
                if backup_first:
                    self.update_progress.step(
                        "backup", "running",
                        t("Arrêt temporaire de la pile et copie de sécurité…"),
                    )
                    try:
                        self.maintenance.backup(strict=True)
                    except Exception as exc:  # noqa: BLE001 - keep failures contained and secrets out of responses
                        journal.LOGGER.error(
                            "sauvegarde avant mise a jour de %s : %s",
                            service, type(exc).__name__,
                        )
                        detail = self.maintenance.safe_error(exc)
                        error_msg = (
                            "Sauvegarde echouee. Mise a jour annulee. "
                            f"Detail : {detail}"
                        )
                        self.update_progress.step("backup", "error", detail)
                        self.update_progress.finish(False, error_msg)
                        finished = True
                        self._json(
                            {"error": error_msg},
                            HTTPStatus.INTERNAL_SERVER_ERROR,
                        )
                        return
                    self.update_progress.step("backup", "done", t("Sauvegarde vérifiée"))

                if apply_update is _DEFAULT_APPLY_UPDATE:
                    ok, message = apply_update(
                        self.cfg, self.compose, self.project_dir, service,
                        str(target) if target else None,
                        on_stage=self.update_progress.step,
                    )
                else:
                    self.update_progress.step(
                        "pull", "running",
                        t("Mise à jour de {service}…", service=display_name),
                    )
                    ok, message = apply_update(
                        self.cfg, self.compose, self.project_dir, service,
                        str(target) if target else None,
                    )
                    if ok:
                        self.update_progress.step("pull", "done", t("Image téléchargée"))
                        self.update_progress.step("recreate", "done", t("Conteneur recréé"))
                    else:
                        self.update_progress.step("pull", "error", self.maintenance.safe_error(RuntimeError(message)))

                if not ok:
                    message = self.maintenance.safe_error(RuntimeError(message))

                if ok:
                    self.maintenance.pause_surveillance(60.0)
                    self.update_progress.step(
                        "verify", "running", t("Contrôle de l'état Docker et des API…")
                    )
                    affected = update_operation.affected_services(self.cfg)
                    if update_operation.verify is _DEFAULT_VERIFY:
                        validation = update_operation.verify(
                            self.cfg, self.project_dir, self.compose, affected,
                            on_attempt=lambda cur, tot, passed, count: self.update_progress.step(
                                "verify", "running",
                                t(
                                    "Tentative {cur}/{tot} : {passed}/{count} contrôles OK",
                                    cur=cur, tot=tot, passed=passed, count=count,
                                ),
                            ),
                        )
                    else:
                        validation = update_operation.verify(
                            self.cfg, self.project_dir, self.compose, affected
                        )
                    if validation["ok"]:
                        self.update_progress.step(
                            "verify", "done", t("Services et liaisons vérifiés")
                        )
                    else:
                        failed_names = [
                            c["name"] for c in validation.get("checks", []) if not c.get("ok")
                        ]
                        self.update_progress.step(
                            "verify", "error",
                            ", ".join(failed_names[:4]) or t("Contrôles en échec"),
                        )
                else:
                    validation = {"ok": False, "checks": []}

                ok = ok and validation["ok"]
                if ok:
                    with self.updates_cache_lock:
                        self.updates_cache[0] = 0.0
                        self.updates_cache[1] = None
                self.maintenance.event('mise a jour service', ok, service)
                self.update_progress.finish(ok, message, validation)
                finished = True
                self._json(
                    {
                        "ok": ok,
                        "service": service,
                        "message": message,
                        "backup_first": backup_first,
                        "validation": validation,
                    },
                    HTTPStatus.OK if ok else HTTPStatus.INTERNAL_SERVER_ERROR,
                )
            finally:
                if not finished:
                    self.update_progress.finish(False, t("Mise à jour interrompue"))
            return

        action = str(payload.get("action", ""))

        # Listes fermees : ces deux valeurs finissent dans une ligne de commande.
        if action not in ACTIONS:
            self._json({"error": f"action refusee: {action}"}, HTTPStatus.BAD_REQUEST)
            return
        if service == "gluetun":
            if not self.cfg.vpn_enabled:
                self._json({"error": f"service inconnu: {service}"}, HTTPStatus.BAD_REQUEST)
                return
        elif not self.cfg.enabled(service):
            self._json({"error": f"service inconnu: {service}"}, HTTPStatus.BAD_REQUEST)
            return

        ok, message = self.compose.control(action, service)
        if ok:
            if action in ("start", "restart"):
                self.maintenance.pause_surveillance(60.0)
            stopped = self.maintenance.state['intentional_stops']
            if action == 'stop' and service not in stopped:
                stopped.append(service)
            elif action != 'stop' and service in stopped:
                stopped.remove(service)
        self.maintenance.event(action, ok, service)
        self._json(
            {"ok": ok, "service": service, "action": action, "message": message[:400]},
            HTTPStatus.OK if ok else HTTPStatus.INTERNAL_SERVER_ERROR,
        )


#: Plafond de vidange d'un corps refuse. Au-dela, on accepte la coupure nette :
#: aucun client legitime n'envoie autant, et les deux serveurs n'ecoutent que
#: sur 127.0.0.1 derriere un jeton.
VIDANGE_MAX = 8 * 1024 * 1024


def vider_corps_requete(handler, limite: int = VIDANGE_MAX) -> None:
    """Lit et jette le corps d'une requete qu'on refuse, AVANT de fermer.

    Panne reproduite : un POST de 5 Mo recevait
    « [WinError 10053] Une connexion etablie a ete abandonnee » au lieu du 400
    annonce. Refuser sans lire laisse des octets non lus dans la socket ; la
    fermer dans cet etat fait repondre un RST a la pile TCP, et le client perd
    la reponse deja ecrite.

    Elle se montrait comme une instabilite plutot que comme un defaut : a
    65 537 octets le corps tient souvent dans les tampons, et la suite de tests
    echouait environ une fois sur trois, sur un test different a chaque fois.
    Dans un navigateur, cela donne un « Failed to fetch » la ou l'assistant
    avait une phrase a dire.
    """
    try:
        reste = int(handler.headers.get("Content-Length") or 0)
    except (TypeError, ValueError):
        return
    reste = min(max(reste, 0), limite)
    while reste > 0:
        morceau = handler.rfile.read(min(reste, 65536))
        if not morceau:
            return
        reste -= len(morceau)


class _Server(ThreadingHTTPServer):
    """Serveur qui refuse de partager son port.

    `HTTPServer` active `allow_reuse_address`. Sous Linux, SO_REUSEADDR n'autorise
    pas deux ecoutes simultanees. Sous Windows, SI : un second `bind` reussit en
    silence et les requetes partent au hasard vers l'un ou l'autre processus.

    Constate en conditions reelles — deux `plugarr serve` lances de suite, et la
    page renvoyait « jeton invalide » une fois sur deux, chaque processus ayant
    tire son propre jeton. Mieux vaut un echec net au demarrage, que la CLI sait
    deja rapporter.
    """

    allow_reuse_address = sys.platform != "win32"


def build_server(
    cfg: StackConfig,
    project_dir: Path,
    *,
    host: str,
    port: int,
    token: str,
    enable_mcp: bool = False,
) -> ThreadingHTTPServer:
    handler = type(
        "BoundHandler",
        (_Handler,),
        {
            "cfg": cfg,
            "compose": Compose(project_dir, cfg.project_name),
            "token": token,
            "project_dir": project_dir,
            # UNE instance partagee par toutes les requetes : les sessions et le
            # compteur de tentatives n'ont aucun sens s'ils sont par connexion.
            "sessions": adminauth.Sessions(),
            "maintenance": Maintenance(cfg, project_dir),
            "ai_service": ai_client.AssistantService(),
            "ai_token_store": ai_tools.TokenStore(),
            "indexer_session": admin_indexers.AdminIndexerSession(),
            "phone_share_lock": threading.Lock(),
            "phone_share_holder": [None],
            "updates_cache_lock": threading.Lock(),
            "updates_cache": [0.0, None],
            "update_progress": _UpdateProgress(),
            "enable_mcp": enable_mcp,
            "listening_host": host,
        },
    )
    server = _Server((host, port), handler)
    # Closing the console must wait for a backup/update request to finish.
    server.daemon_threads = False
    return server


def generate_token() -> str:
    return secrets.token_urlsafe(24)


def serve(
    cfg: StackConfig,
    project_dir: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 7373,
    token: str | None = None,
    enable_mcp: bool = False,
    on_ready=None,
) -> None:
    """Sert la page d'administration jusqu'a interruption."""
    token = token or generate_token()
    server = build_server(
        cfg, project_dir, host=host, port=port, token=token, enable_mcp=enable_mcp
    )
    url = f"http://{host if host != '0.0.0.0' else '127.0.0.1'}:{port}/?t={token}"
    if on_ready:
        on_ready(url, token)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    worker = threading.Thread(target=server.RequestHandlerClass.maintenance.run, daemon=False)
    worker.start()
    try:
        thread.join()
    except KeyboardInterrupt:
        pass
    finally:
        partage = server.RequestHandlerClass.phone_share_holder[0]
        if partage is not None:
            partage.arreter()
        server.RequestHandlerClass.maintenance.stop.set()
        server.shutdown()
        server.server_close()
        worker.join()
