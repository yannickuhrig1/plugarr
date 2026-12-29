"""Pilotage de Gluetun depuis la console d'administration.

Deux operations distinctes, qui n'ont ni le meme cout ni les memes effets :

- **reconnecter** : `PUT /v1/vpn/status` (`stopped` puis `running`) via
  `exec_in` dans le conteneur Gluetun. Le conteneur n'est PAS recree et les
  clients proteges (`network_mode: service:gluetun`) ne sont pas coupes ;
- **changer de localisation** : reecriture de `stack.yml` et du compose, puis
  recreation de Gluetun ET de ses clients proteges non adoptes (sans quoi ces
  clients resteraient orphelins sur l'ancienne pile reseau).

Dans les deux cas, on rejoue ensuite la synchronisation du port entrant
(`vpncheck.reparer_port`) et le controle de fuite (`vpncheck.verifier`) afin de
rendre un verdict mesure plutot qu'un simple « commande envoyee ».
"""

from __future__ import annotations

import time
from pathlib import Path

from . import catalog, compose, diagnostics, gluetun_auth, vpncheck, vpnservers
from .i18n import t
from .models import StackConfig
from .runner import Compose, exec_in


def managed_protected(cfg: StackConfig) -> list[str]:
    """Clients proteges par Gluetun que PlugArr peut recreer (hors adoptes)."""
    return [
        sid
        for sid in vpncheck.clients_proteges(cfg)
        if not cfg.services[sid].adopted
    ]


def vpn_info(cfg: StackConfig) -> dict:
    """Etat de configuration VPN pour la console (sans aucun secret)."""
    if not cfg.vpn_enabled:
        return {"enabled": False}
    provider = cfg.vpn.provider
    pf = vpnservers.port_forward(provider)
    choices = vpnservers.pf_choices(provider) if pf else vpnservers.choices(provider)
    protected = [
        {
            "id": sid,
            "name": catalog.get(sid).display_name,
            "adopted": bool(cfg.services[sid].adopted),
        }
        for sid in vpncheck.clients_proteges(cfg)
    ]
    return {
        "enabled": True,
        "provider": provider,
        "vpn_type": cfg.vpn.vpn_type,
        "countries": cfg.vpn.countries,
        "filter_env": vpnservers.filter_env(provider),
        "filter_label": t(vpnservers.label(provider)),
        "port_forward": pf,
        "choices": choices,
        "protected": protected,
        "image": cfg.vpn.image or compose.GLUETUN_IMAGE,
    }


def normalize_locations(provider: str, raw: str) -> str:
    """Valide et normalise une liste de localisations separees par des virgules.

    Une chaine vide est autorisee : elle retire le filtre geographique.
    """
    items = [part.strip() for part in raw.split(",") if part.strip()]
    if not items:
        return ""
    pf = vpnservers.port_forward(provider)
    allowed = vpnservers.pf_choices(provider) if pf else vpnservers.choices(provider)
    by_lower = {entry.lower(): entry for entry in allowed}
    resolved: list[str] = []
    seen: set[str] = set()
    for item in items:
        if by_lower:
            canonical = by_lower.get(item.lower())
            if canonical is None:
                raise ValueError(
                    t(
                        "Localisation inconnue pour {fournisseur} : {lieu}",
                        fournisseur=provider,
                        lieu=item,
                    )
                )
        else:
            canonical = item
        key = canonical.lower()
        if key not in seen:
            seen.add(key)
            resolved.append(canonical)
    return ",".join(resolved)


_RECONNECT_SH = f"""
{gluetun_auth.LIRE_CLE_SH}
put_status() {{
  if [ -n "$K" ]; then
    wget -S -qO- --timeout=15 --method=PUT \
      --header="Content-Type: application/json" \
      --header="X-API-Key: $K" \
      --body-data="{{\\"status\\":\\"$1\\"}}" \
      http://127.0.0.1:8000/v1/vpn/status 2>&1
  else
    wget -S -qO- --timeout=15 --method=PUT \
      --header="Content-Type: application/json" \
      --body-data="{{\\"status\\":\\"$1\\"}}" \
      http://127.0.0.1:8000/v1/vpn/status 2>&1
  fi
}}
OUT=$(put_status stopped) || {{ echo "$OUT"; exit 1; }}
sleep 1
OUT=$(put_status running) || {{ echo "$OUT"; exit 1; }}
echo "reconnected"
"""


def _wait_and_verify(cfg: StackConfig, *, wait_seconds: float = 3.0) -> tuple[bool, list[dict]]:
    """Laisse le tunnel se stabiliser, rejoue le port entrant puis le controle de fuite."""
    if wait_seconds > 0:
        time.sleep(wait_seconds)
    # Rejoue la synchronisation du port entrant si un port est disponible :
    # VPN_PORT_FORWARDING_UP_COMMAND n'est pas toujours relance sur une
    # recreation rapide entre deux baux.
    if vpnservers.port_forward(cfg.vpn.provider) and compose.port_sync_clients(cfg):
        vpncheck.reparer_port(cfg)
    raw_checks = vpncheck.verifier(cfg)
    checks = [
        {
            "name": c.name,
            "ok": c.ok,
            "detail": c.detail,
            "partage": c.name.startswith(vpncheck.PREFIXE_PORT),
        }
        for c in raw_checks
    ]
    diagnostics.redact_checks(checks, cfg)
    leak_ok = all(c["ok"] for c in checks if not c["partage"])
    return leak_ok, checks


def reconnect(cfg: StackConfig, *, wait_seconds: float = 3.0) -> dict:
    """Reconnecte le tunnel VPN dans Gluetun sans recreer les conteneurs."""
    if not cfg.vpn_enabled:
        raise ValueError(t("Aucun VPN n'est configure sur cette pile."))
    routes_updated, _ = gluetun_auth.assurer(cfg, completer_routes=True)
    container = f"{cfg.project_name}-gluetun"
    ok, output = exec_in(container, ["/bin/sh", "-c", _RECONNECT_SH], timeout=40)
    if not ok:
        if "401" in output or "403" in output:
            hint = (
                t(
                    "Gluetun refuse encore PUT /v1/vpn/status : redemarrez Gluetun "
                    "une fois pour charger les nouvelles regles d'authentification."
                )
                if routes_updated
                else t(
                    "Le serveur de controle de Gluetun a refuse la reconnexion "
                    "(autorisation requise sur PUT /v1/vpn/status)."
                )
            )
            return {"ok": False, "message": hint, "checks": []}
        return {
            "ok": False,
            "message": t(
                "Reconnexion VPN echouee : {detail}",
                detail=(output or t("Gluetun injoignable")).splitlines()[-1][:200],
            ),
            "checks": [],
        }

    leak_ok, checks = _wait_and_verify(cfg, wait_seconds=wait_seconds)
    return {
        "ok": leak_ok,
        "message": (
            t("Tunnel VPN reconnecte et controle de fuite valide.")
            if leak_ok
            else t("Tunnel reconnecte mais le controle de fuite signale une anomalie.")
        ),
        "checks": checks,
    }


def change_location(
    cfg: StackConfig,
    project_dir: Path,
    runner: Compose,
    countries: str,
    *,
    wait_seconds: float = 4.0,
) -> dict:
    """Change la localisation Gluetun, recree Gluetun + clients proteges, puis verifie."""
    if not cfg.vpn_enabled:
        raise ValueError(t("Aucun VPN n'est configure sur cette pile."))
    normalized = normalize_locations(cfg.vpn.provider, countries)
    previous = cfg.vpn.countries
    cfg.vpn.countries = normalized
    gluetun_auth.assurer(cfg, completer_routes=True)
    compose.write_artifacts(cfg, project_dir)

    targets = ["gluetun", *managed_protected(cfg)]
    ok, output = runner.recreate_many(targets)
    if not ok:
        cfg.vpn.countries = previous
        compose.write_artifacts(cfg, project_dir)
        return {
            "ok": False,
            "countries": previous,
            "recreated": targets,
            "message": t(
                "Recreation de Gluetun echouee, localisation precedente retablie : {detail}",
                detail=(output or "")[:240],
            ),
            "checks": [],
        }

    leak_ok, checks = _wait_and_verify(cfg, wait_seconds=wait_seconds)
    return {
        "ok": leak_ok,
        "countries": cfg.vpn.countries,
        "recreated": targets,
        "message": (
            t("Localisation VPN appliquee et controle de fuite valide.")
            if leak_ok
            else t("Localisation appliquee mais le controle de fuite signale une anomalie.")
        ),
        "checks": checks,
    }
