"""Configuration et client HTTP pour cross-seed v6.

Verifie contre `ghcr.io/cross-seed/cross-seed:6.13.10` :
- entrypoint : `catatonit -- cross-seed`, commande : `daemon`, port : `2468` ;
- `GET /api/ping` repond `200 OK` sans authentification ;
- `GET /api/status` exige `X-Api-Key` et repond `200 OK` ;
- la validation de `config.js` exige `apiKey` (24+ caracteres) et au moins un
  client torrent non-readonly lorsque `action: "inject"` et
  `useClientTorrents: true`.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Self
from urllib.parse import quote, urlsplit, urlunsplit

import httpx

from .. import catalog, layout
from ..models import StackConfig

LINK_CATEGORY = "cross-seed-link"
LINK_DIR = "/data/torrents/cross-seed"
CONFIG_FILENAME = "config.js"


def _with_credentials(url: str, username: str, password: str) -> str:
    parsed = urlsplit(url)
    user = quote(username, safe="")
    pwd = quote(password, safe="")
    auth = f"{user}:{pwd}@" if (username or password) else ""
    netloc = f"{auth}{parsed.hostname}:{parsed.port}" if parsed.port else f"{auth}{parsed.hostname}"
    return urlunsplit((parsed.scheme, netloc, parsed.path, parsed.query, parsed.fragment))


def build_torrent_client_urls(cfg: StackConfig) -> list[str]:
    """Construit les URL `torrentClients` pour cross-seed (VPN-aware)."""
    urls: list[str] = []
    for sid in catalog.TORRENT_CLIENTS:
        if not cfg.enabled(sid):
            continue
        spec = catalog.get(sid)
        inst = cfg.services[sid]
        base = inst.internal_url(spec, cfg.host, behind_vpn=cfg.vpn.protects(sid)).rstrip("/")
        if sid == "transmission":
            base = f"{base}/transmission/rpc"
        elif sid == "deluge":
            base = f"{base}/json"
        authed = _with_credentials(
            base,
            "" if sid == "deluge" else (inst.username or ""),
            inst.password or "",
        )
        urls.append(f"{sid}:{authed}")
    return urls


def build_arr_urls(cfg: StackConfig, arr_id: str) -> list[str]:
    """Construit l'URL Sonarr/Radarr avec `apikey` pour la recherche par ID."""
    if not cfg.enabled(arr_id):
        return []
    spec = catalog.get(arr_id)
    inst = cfg.services[arr_id]
    if not inst.api_key:
        return []
    base = inst.internal_url(spec, cfg.host).rstrip("/")
    return [f"{base}/?apikey={quote(inst.api_key, safe='')}"]


def build_prowlarr_torznab_urls(
    cfg: StackConfig, configured_indexers: list[dict[str, Any]]
) -> list[str]:
    """Extrait les flux Torznab des indexeurs torrent actifs de Prowlarr."""
    if not cfg.enabled("prowlarr"):
        return []
    spec = catalog.get("prowlarr")
    inst = cfg.services["prowlarr"]
    if not inst.api_key:
        return []
    base = inst.internal_url(spec, cfg.host).rstrip("/")
    urls: list[str] = []
    for entry in configured_indexers:
        if not entry.get("enable"):
            continue
        if str(entry.get("protocol") or "").lower() != "torrent":
            continue
        idx_id = entry.get("id")
        if not isinstance(idx_id, int) or isinstance(idx_id, bool):
            continue
        urls.append(f"{base}/{idx_id}/api?apikey={quote(inst.api_key, safe='')}")
    return urls


def render_config(cfg: StackConfig, *, torznab_urls: list[str] | None = None) -> str:
    """Genere un `config.js` CommonJS deterministe et valide pour cross-seed v6."""
    inst = cfg.services["cross-seed"]
    api_key = inst.api_key or ""
    link_dir = layout.container_paths_for(cfg)["torrents_cross_seed"]
    options = {
        "apiKey": api_key,
        "torznab": list(torznab_urls or ()),
        "sonarr": build_arr_urls(cfg, "sonarr"),
        "radarr": build_arr_urls(cfg, "radarr"),
        "host": "0.0.0.0",
        "port": catalog.get("cross-seed").internal_port,
        "torrentClients": build_torrent_client_urls(cfg),
        "useClientTorrents": True,
        "linkCategory": LINK_CATEGORY,
        "linkDirs": [link_dir],
        "linkType": "hardlink",
        "flatLinking": False,
        "matchMode": "flexible",
        "skipRecheck": True,
        "autoResumeMaxDownload": 52428800,
        "action": "inject",
        "rssCadence": "30 minutes",
        "searchCadence": "1 day",
        "excludeOlder": "2 weeks",
        "excludeRecentSearch": "3 days",
        "blockList": [],
    }
    body = json.dumps(options, indent=4)
    return (
        '"use strict";\n'
        "// Genere par PlugArr (cross-seed v6).\n"
        f"module.exports = {body};\n"
    )


def seed_config(
    config_dir: Path,
    cfg: StackConfig,
    *,
    overwrite: bool = False,
    torznab_urls: list[str] | None = None,
) -> tuple[bool, str]:
    """Ecrit `config.js` dans le dossier de configuration cross-seed."""
    config_dir.mkdir(parents=True, exist_ok=True)
    target = config_dir / CONFIG_FILENAME
    if target.exists() and not overwrite:
        return False, "config.js existant conserve"
    content = render_config(cfg, torznab_urls=torznab_urls)
    if target.exists() and target.read_text(encoding="utf-8") == content:
        return False, "config.js deja a jour"
    target.write_text(content, encoding="utf-8")
    return True, "config.js ecrit"


class CrossSeedClient:
    """Client HTTP minimal pour l'API daemon cross-seed v6."""

    def __init__(self, base_url: str, api_key: str, *, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self._http = httpx.Client(timeout=timeout)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    def ping(self) -> bool:
        try:
            resp = self._http.get(f"{self.base_url}/api/ping")
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    def status(self) -> bool:
        try:
            resp = self._http.get(
                f"{self.base_url}/api/status",
                headers={"X-Api-Key": self.api_key},
            )
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    def wait_ready(self, *, timeout: float = 45.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.ping():
                return True
            time.sleep(0.5)
        return False
