"""Client Plex Media Server : lecture du token, attente et creation de bibliotheques.

Contrairement a Jellyfin, Plex n'a pas de mot de passe local : le serveur est
revendique aupres de plex.tv (y compris avec un compte Google / Apple / SSO),
soit au demarrage via `PLEX_CLAIM`, soit manuellement sur `http://<hote>:32400/web`.

Une fois revendique, Plex ecrit un jeton permanent `PlexOnlineToken` dans
`Preferences.xml`. Toutes les integrations locales (bibliotheques, Sonarr,
Radarr, Lidarr, Tautulli, Seerr, Notifiarr, Dashboarr) utilisent ce jeton —
jamais le mot de passe du compte plex.tv ou Google.
"""

from __future__ import annotations

import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Self

import httpx

from ..i18n import t
from .base import WiringError, new_client, wait_until

#: Chemin relatif de Preferences.xml dans CONFIG_ROOT/plex (image LinuxServer).
PREFERENCES_REL = Path("Library/Application Support/Plex Media Server/Preferences.xml")

#: Agents et scanners modernes integres a Plex 1.30+ (verifies sur 1.43.6).
_SECTION_DEFAULTS: dict[str, tuple[str, str]] = {
    "movie": ("tv.plex.agents.movie", "Plex Movie"),
    "show": ("tv.plex.agents.series", "Plex TV Series"),
    "artist": ("tv.plex.agents.music", "Plex Music"),
}

_PLEX_LOCALES: dict[str, str] = {
    "fr": "fr-FR",
    "en": "en-US",
    "de": "de-DE",
    "es": "es-ES",
    "it": "it-IT",
    "pt": "pt-BR",
    "nl": "nl-NL",
}


def preferences_path(config_dir: Path) -> Path:
    return Path(config_dir) / PREFERENCES_REL


def _read_pref_attr(config_dir: Path, attr: str) -> str:
    path = preferences_path(config_dir)
    if not path.is_file():
        return ""
    try:
        root = ET.fromstring(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ET.ParseError):
        return ""
    return (root.attrib.get(attr) or "").strip()


def read_token(config_dir: Path) -> str:
    """Lit `PlexOnlineToken` dans Preferences.xml, ou chaine vide si non revendique."""
    return _read_pref_attr(config_dir, "PlexOnlineToken")


def read_machine_id(config_dir: Path) -> str:
    """Lit `ProcessedMachineIdentifier` dans Preferences.xml (utile a Tautulli)."""
    return _read_pref_attr(config_dir, "ProcessedMachineIdentifier")


def wait_for_token(config_dir: Path, *, timeout: float = 60.0) -> str:
    """Attend l'apparition de `PlexOnlineToken` apres un demarrage avec PLEX_CLAIM."""
    deadline = time.monotonic() + timeout
    while True:
        token = read_token(config_dir)
        if token:
            return token
        if time.monotonic() >= deadline:
            return ""
        time.sleep(2.0)


class PlexClient:
    def __init__(self, base_url: str, token: str = "", *, name: str = "plex"):
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.token = token
        self._http = new_client(self.base_url)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _headers(self, *, accept_json: bool = True) -> dict[str, str]:
        headers: dict[str, str] = {}
        if accept_json:
            headers["Accept"] = "application/json"
        if self.token:
            headers["X-Plex-Token"] = self.token
        return headers

    def _request(
        self, method: str, path: str, *, accept_json: bool = True, **kw: Any
    ) -> httpx.Response:
        headers = {**self._headers(accept_json=accept_json), **kw.pop("headers", {})}
        try:
            resp = self._http.request(method, path, headers=headers, **kw)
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
                t("verifiez que Plex est revendique et que le jeton PlexOnlineToken est valide"),
            )
        return resp

    def wait_ready(self, timeout: float = 120.0) -> None:
        """Attend que `/identity` reponde (marche meme avant revendication)."""

        def probe() -> bool:
            try:
                resp = self._http.get("/identity", timeout=5.0)
                return resp.status_code == 200 and "machineIdentifier" in resp.text
            except httpx.HTTPError:
                return False

        result = wait_until(probe, label=self.name, timeout=timeout)
        if not result.ready:
            raise WiringError(
                t("{service} n'est jamais devenu disponible", service="Plex"),
                result.detail,
                "inspectez `docker logs plugarr-plex`",
            )

    @property
    def identity(self) -> dict[str, str]:
        resp = self._request("GET", "/identity", accept_json=False)
        try:
            root = ET.fromstring(resp.text)
        except ET.ParseError:
            return {}
        return dict(root.attrib)

    @property
    def version(self) -> str:
        return self.identity.get("version", "?")

    def sections(self) -> list[dict]:
        """Liste des bibliotheques Plex existantes."""
        data = self._request("GET", "/library/sections").json()
        return list((data.get("MediaContainer") or {}).get("Directory") or [])

    def ensure_library(
        self,
        *,
        name: str,
        lib_type: str,
        location: str,
        language: str = "fr",
    ) -> bool:
        """Cree une bibliotheque Plex si absente. Renvoie True si creee."""
        if not self.token:
            raise WiringError(
                t("Plex : jeton absent pour creer les bibliotheques"),
                "PlexOnlineToken manquant",
                t("revendiquez Plex sur /web puis relancez `plugarr wire`"),
            )
        wanted_loc = location.rstrip("/")
        for sec in self.sections():
            if (sec.get("title") or "").strip().lower() == name.strip().lower():
                return False
            for loc in sec.get("Location") or []:
                if (loc.get("path") or "").rstrip("/") == wanted_loc:
                    return False

        agent, scanner = _SECTION_DEFAULTS[lib_type]
        raw_lang = (language or "fr").strip().replace("_", "-")
        if "-" in raw_lang:
            part_l, part_r = raw_lang.split("-", 1)
            lang = f"{part_l.lower()}-{part_r.upper()}"
        else:
            lang = _PLEX_LOCALES.get(raw_lang.lower(), "en-US")
        params = {
            "name": name,
            "type": lib_type,
            "agent": agent,
            "scanner": scanner,
            "language": lang,
            "location": wanted_loc,
        }
        self._request("POST", "/library/sections", params=params)
        return True
