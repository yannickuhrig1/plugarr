"""Pre-semis et client JSON-RPC pour Deluge (`lscr.io/linuxserver/deluge:2.2.0`).

Particularites verifiees de Deluge :
- ses fichiers de configuration (`core.conf`, `web.conf`, `label.conf`) utilisent
  le format Deluge : deux objets JSON concatenes (`{"file": 1, "format": 1}` puis
  le dictionnaire de reglages) ;
- les *arr exigent que les greffons **WebUI** et **Label** soient actifs ; sans
  Label, aucune categorie n'existe et le suivi des telechargements echoue ;
- l'interface web s'authentifie par **mot de passe seul** (`auth.login([password])`,
  empreinte SHA-1 `sha1(pwd_salt + password)` dans `web.conf`).
"""

from __future__ import annotations

import hashlib
import json
import secrets
from pathlib import Path
from typing import Any, Self

import httpx

from ..i18n import t
from ..layout import container_paths_for, resolve_libraries
from ..models import StackConfig
from .base import WiringError, new_client, wait_until

_DELUGE_HEADER = {"file": 1, "format": 1}


def _dump_deluge_conf(data: dict[str, Any]) -> str:
    return json.dumps(_DELUGE_HEADER, indent=4) + json.dumps(data, indent=4) + "\n"


def _load_deluge_conf(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return {}
    decoder = json.JSONDecoder()
    try:
        first, idx = decoder.raw_decode(raw)
        rest = raw[idx:].lstrip()
        if rest:
            second, _ = decoder.raw_decode(rest)
            if isinstance(second, dict):
                return second
        if isinstance(first, dict) and first != _DELUGE_HEADER:
            return first
    except ValueError:
        return {}
    return {}


def hash_web_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """Calcule `(pwd_salt, pwd_sha1)` au format attendu par `deluge-web` (`web.conf`)."""
    actual_salt = salt if salt is not None else secrets.token_hex(20)
    digest = hashlib.sha1((actual_salt + password).encode("utf-8")).hexdigest()
    return actual_salt, digest


def seed_config(
    config_dir: Path,
    cfg: StackConfig,
    *,
    password: str,
    overwrite: bool = False,
) -> tuple[bool, str]:
    """Pre-seme `core.conf`, `web.conf` et `label.conf` avant le demarrage de Deluge."""
    config_dir.mkdir(parents=True, exist_ok=True)
    paths = container_paths_for(cfg)
    torrents_root = paths["torrents_root"]

    core_path = config_dir / "core.conf"
    web_path = config_dir / "web.conf"
    label_path = config_dir / "label.conf"

    if core_path.exists() and web_path.exists() and label_path.exists() and not overwrite:
        return False, "configuration Deluge existante conservee"

    # 1. core.conf : active le greffon Label et fixe le repertoire /data/torrents.
    core = _load_deluge_conf(core_path)
    plugins = list(core.get("enabled_plugins") or [])
    if "Label" not in plugins:
        plugins.append("Label")
    core.update({
        "download_location": torrents_root,
        "move_completed": True,
        "move_completed_path": torrents_root,
        "enabled_plugins": plugins,
    })
    core_path.write_text(_dump_deluge_conf(core), encoding="utf-8")

    # 2. web.conf : mot de passe WebUI et port 8112.
    web = _load_deluge_conf(web_path)
    salt, sha1 = hash_web_password(password)
    web.update({
        "port": 8112,
        "pwd_salt": salt,
        "pwd_sha1": sha1,
        "first_login": False,
    })
    web_path.write_text(_dump_deluge_conf(web), encoding="utf-8")

    # 3. label.conf : un label par bibliotheque avec move_completed_path dedie.
    label_data = _load_deluge_conf(label_path)
    labels = dict(label_data.get("labels") or {})
    for lib in resolve_libraries(cfg):
        labels.setdefault(
            lib.category,
            {
                "apply_max": False,
                "max_download_speed": -1,
                "max_upload_speed": -1,
                "max_upload_slots": -1,
                "max_connections": -1,
                "apply_queue": False,
                "is_auto_managed": False,
                "stop_at_ratio": False,
                "stop_ratio": 2.0,
                "remove_at_ratio": False,
                "apply_move_completed": True,
                "move_completed": True,
                "move_completed_path": lib.torrents,
                "auto_add": False,
                "auto_add_trackers": [],
            },
        )
    label_data["labels"] = labels
    label_data.setdefault("torrent_labels", {})
    label_path.write_text(_dump_deluge_conf(label_data), encoding="utf-8")

    return True, "core.conf, web.conf et label.conf ecrits"


class DelugeClient:
    """Client JSON-RPC pour l'interface web Deluge (`POST /json`)."""

    def __init__(self, base_url: str, *, name: str = "deluge") -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self._http = new_client(self.base_url)
        self._req_id = 0

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _rpc(self, method: str, params: list[Any] | None = None) -> Any:
        self._req_id += 1
        try:
            resp = self._http.post(
                "/json",
                json={"method": method, "params": list(params or ()), "id": self._req_id},
            )
        except httpx.HTTPError as exc:
            raise WiringError(
                f"{self.name}: appel RPC {method} impossible",
                str(exc),
                f"verifiez que {self.base_url} repond",
            ) from exc
        if resp.status_code >= 400:
            raise WiringError(
                f"{self.name}: RPC {method} a echoue",
                f"HTTP {resp.status_code} - {resp.text[:300]}",
                "inspectez `docker logs plugarr-deluge`",
            )
        payload = resp.json()
        if payload.get("error"):
            raise WiringError(
                f"{self.name}: erreur RPC {method}",
                str(payload["error"]),
                t("verifiez que le greffon Label est actif dans Deluge"),
            )
        return payload.get("result")

    def login(self, password: str) -> None:
        ok = self._rpc("auth.login", [password])
        if not ok:
            raise WiringError(
                f"{self.name}: authentification WebUI refusee",
                "auth.login a renvoye False",
                t("les identifiants annonces sont-ils bien ceux du compte ?"),
            )

    def connect_daemon(self) -> None:
        """Relie `deluge-web` au daemon `deluged` local si ce n'est pas encore fait."""
        if self._rpc("web.connected"):
            return
        hosts = self._rpc("web.get_hosts") or []
        if not hosts:
            raise WiringError(
                f"{self.name}: aucun daemon deluged disponible",
                "web.get_hosts a renvoye une liste vide",
                "inspectez `docker logs plugarr-deluge`",
            )
        self._rpc("web.connect", [hosts[0][0]])

    def wait_ready(self, password: str, *, timeout: float = 120.0) -> None:
        def probe() -> bool:
            try:
                self.login(password)
                self.connect_daemon()
                return True
            except WiringError:
                return False

        result = wait_until(probe, label=self.name, timeout=timeout)
        if not result.ready:
            raise WiringError(
                t("{service} n'est jamais devenu disponible", service="Deluge"),
                result.detail,
                "inspectez `docker logs plugarr-deluge`",
            )

    def labels(self) -> list[str]:
        res = self._rpc("label.get_labels")
        return list(res) if isinstance(res, list) else []

    def ensure_label(self, name: str, save_path: str) -> bool:
        """Cree le label s'il manque et pose son dossier de destination."""
        existing = set(self.labels())
        created = False
        if name not in existing:
            self._rpc("label.add", [name])
            created = True
        self._rpc(
            "label.set_options",
            [
                name,
                {
                    "apply_move_completed": True,
                    "move_completed": True,
                    "move_completed_path": save_path,
                },
            ],
        )
        return created
