"""Configuration YAML et client HTTP pour Bazarr (sous-titres Sonarr / Radarr).

Contrat verifie dans le code source de Bazarr 1.6.3 (`morpheus65535/bazarr`) :
- fichier de configuration : `<config_dir>/config/config.yaml` (`bazarr/app/config.py`) ;
- authentification API : en-tete `X-API-KEY` (`auth.apikey`) ;
- `GET /api/system/status` -> `{"data": {"bazarr_version", "sonarr_version", "radarr_version", ...}}` ;
- `GET /api/system/settings` -> JSON complet (`general`, `auth`, `sonarr`, `radarr`, ...) ;
- `POST /api/system/settings` -> formulaire `settings-<section>-<cle>`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Self
from urllib.parse import urlsplit

import httpx
import yaml

from .. import catalog
from ..i18n import t
from ..models import StackConfig
from .base import WiringError, new_client, wait_until

CONFIG_RELPATH = Path("config") / "config.yaml"


def _arr_target(cfg: StackConfig, arr_id: str) -> dict[str, Any] | None:
    """Coordonnees internes Sonarr ou Radarr telles que Bazarr les attend."""
    if not cfg.enabled(arr_id):
        return None
    spec = catalog.get(arr_id)
    inst = cfg.services[arr_id]
    if not inst.api_key:
        return None
    parsed = urlsplit(inst.internal_url(spec, cfg.host))
    return {
        "ip": parsed.hostname or arr_id,
        "port": parsed.port or spec.internal_port,
        "base_url": "/",
        "ssl": parsed.scheme == "https",
        "apikey": inst.api_key,
    }


def desired_config(cfg: StackConfig) -> dict[str, Any]:
    """Sections minimales posees par PlugArr dans `config/config.yaml`."""
    inst = cfg.services["bazarr"]
    sonarr = _arr_target(cfg, "sonarr")
    radarr = _arr_target(cfg, "radarr")
    data: dict[str, Any] = {
        "auth": {
            "apikey": inst.api_key or "",
        },
        "general": {
            "port": catalog.get("bazarr").internal_port,
            "use_sonarr": sonarr is not None,
            "use_radarr": radarr is not None,
        },
    }
    if sonarr is not None:
        data["sonarr"] = sonarr
    if radarr is not None:
        data["radarr"] = radarr
    return data


def seed_config(
    config_dir: Path,
    cfg: StackConfig,
    *,
    overwrite: bool = False,
) -> tuple[bool, str]:
    """Ecrit ou met a jour `config/config.yaml` sans effacer les reglages existants."""
    target = config_dir / CONFIG_RELPATH
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and not overwrite:
        return False, "config/config.yaml existant conserve"
    current: dict[str, Any] = {}
    if target.exists():
        loaded = yaml.safe_load(target.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            current = loaded
    merged: dict[str, Any] = {
        k: (dict(v) if isinstance(v, dict) else v) for k, v in current.items()
    }
    for section, values in desired_config(cfg).items():
        existing_section = merged.get(section)
        sec = dict(existing_section) if isinstance(existing_section, dict) else {}
        sec.update(values)
        merged[section] = sec
    rendered = yaml.safe_dump(merged, sort_keys=False, allow_unicode=True)
    if target.exists() and target.read_text(encoding="utf-8") == rendered:
        return False, "config/config.yaml deja a jour"
    target.write_text(rendered, encoding="utf-8")
    return True, "config/config.yaml ecrit"


class BazarrClient:
    """Client HTTP pour l'API REST Bazarr (`/api/system/*`)."""

    def __init__(self, base_url: str, api_key: str, *, name: str = "bazarr") -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self._http = new_client(self.base_url, headers={"X-API-KEY": api_key})

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _request(self, method: str, path: str, **kw: Any) -> Any:
        try:
            resp = self._http.request(method, f"/api{path}", **kw)
        except httpx.HTTPError as exc:
            raise WiringError(
                f"{self.name}: appel {method} {path} impossible",
                str(exc),
                f"verifiez que {self.base_url} repond",
            ) from exc
        if resp.status_code >= 400:
            raise WiringError(
                f"{self.name}: {method} {path} a echoue",
                f"HTTP {resp.status_code} - {resp.text[:300]}",
                t("verifiez la cle API dans config/config.yaml"),
            )
        if not resp.content:
            return None
        try:
            return resp.json()
        except ValueError:
            return resp.text

    def status(self) -> dict[str, Any]:
        payload = self._request("GET", "/system/status") or {}
        if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
            return payload["data"]
        return payload if isinstance(payload, dict) else {}

    @property
    def version(self) -> str:
        return str(self.status().get("bazarr_version") or "?")

    def wait_ready(self, timeout: float = 120.0) -> None:
        def probe() -> bool:
            try:
                return bool(self.status().get("bazarr_version"))
            except WiringError:
                return False

        result = wait_until(probe, label=self.name, timeout=timeout)
        if not result.ready:
            raise WiringError(
                t("{service} n'est jamais devenu disponible", service="Bazarr"),
                result.detail,
                "inspectez `docker logs plugarr-bazarr`",
            )

    def get_settings(self) -> dict[str, Any]:
        data = self._request("GET", "/system/settings") or {}
        return data if isinstance(data, dict) else {}

    def sync_arr_settings(self, cfg: StackConfig) -> bool:
        """Synchronise les liaisons Sonarr/Radarr via `POST /api/system/settings`."""
        current = self.get_settings()
        wanted = desired_config(cfg)
        form: dict[str, str] = {}
        changed = False
        for section in ("general", "sonarr", "radarr"):
            if section not in wanted:
                continue
            cur_sec = current.get(section) if isinstance(current.get(section), dict) else {}
            for key, value in wanted[section].items():
                if key == "port" and section == "general":
                    continue
                if cur_sec.get(key) != value:
                    changed = True
                form[f"settings-{section}-{key}"] = (
                    "true" if value is True else "false" if value is False else str(value)
                )
        if not changed:
            return False
        self._request("POST", "/system/settings", data=form)
        return True
