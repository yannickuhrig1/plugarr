"""Client HTTP pour Wizarr (invitations et onboarding Jellyfin).

Contrat verifie dans le code source de Wizarr `v2026.12.2` (`wizarrrr/wizarr`) :
- `GET  /setup/`        -> formulaire `AdminAccountForm` (si aucun admin), sinon 302 ;
- `POST /setup/`        -> `username`, `password`, `confirm`, `csrf_token` -> 302 `/setup/passkey` ;
- `POST /login`         -> `username`, `password`, `csrf_token` -> 302 ;
- `GET  /setup/server`  -> formulaire de connexion du premier serveur media ;
- `POST /setup/server`  -> `server_name`, `server_type=jellyfin`, `server_url`, `api_key`, `csrf_token`
                           -> 302 `/setup/libraries` (idempotent si un serveur existe deja).
"""

from __future__ import annotations

import re
from typing import Any, Self

import httpx

from ..i18n import t
from .base import WiringError, new_client, wait_until

_CSRF_RE = re.compile(
    r'<input[^>]+name=["\']csrf_token["\'][^>]+value=["\']([^"\']+)["\']'
    r'|<input[^>]+value=["\']([^"\']+)["\'][^>]+name=["\']csrf_token["\']',
    re.IGNORECASE,
)


def _extract_csrf(html_text: str) -> str:
    match = _CSRF_RE.search(html_text or "")
    if not match:
        return ""
    return match.group(1) or match.group(2) or ""


class WizarrClient:
    """Client HTTP base sur la session cookie Flask de Wizarr."""

    def __init__(self, base_url: str, *, name: str = "wizarr") -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self._http = new_client(self.base_url)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _request(self, method: str, path: str, **kw: Any) -> httpx.Response:
        try:
            resp = self._http.request(method, path, follow_redirects=False, **kw)
        except httpx.HTTPError as exc:
            raise WiringError(
                f"{self.name}: appel {method} {path} impossible",
                str(exc),
                f"verifiez que {self.base_url} repond",
            ) from exc
        if resp.status_code >= 500:
            raise WiringError(
                f"{self.name}: {method} {path} a echoue",
                f"HTTP {resp.status_code} - {resp.text[:300]}",
                "inspectez `docker logs plugarr-wizarr`",
            )
        return resp

    def wait_ready(self, timeout: float = 120.0) -> None:
        def probe() -> bool:
            try:
                resp = self._request("GET", "/setup/")
                return resp.status_code in (200, 302, 303)
            except WiringError:
                return False

        result = wait_until(probe, label=self.name, timeout=timeout)
        if not result.ready:
            raise WiringError(
                t("{service} n'est jamais devenu disponible", service="Wizarr"),
                result.detail,
                "inspectez `docker logs plugarr-wizarr`",
            )

    def setup_admin(self, *, username: str, password: str) -> bool:
        """Cree le premier compte administrateur si aucun n'existe. Renvoie True si cree."""
        page = self._request("GET", "/setup/")
        if page.status_code in (302, 303) or 'name="confirm"' not in page.text:
            return False
        data = {
            "username": username,
            "password": password,
            "confirm": password,
        }
        csrf = _extract_csrf(page.text)
        if csrf:
            data["csrf_token"] = csrf
        resp = self._request("POST", "/setup/", data=data)
        if resp.status_code not in (200, 302, 303):
            raise WiringError(
                f"{self.name}: creation du compte admin refusee",
                f"HTTP {resp.status_code}",
                t("verifiez que le mot de passe respecte les regles Wizarr (8+ car., majuscule, minuscule, chiffre)"),
            )
        location = resp.headers.get("location", "")
        if resp.status_code == 200 and 'name="confirm"' in resp.text:
            raise WiringError(
                f"{self.name}: formulaire d'accueil rejete",
                "Wizarr a renvoye le formulaire sans creer le compte",
                t("verifiez que le mot de passe respecte les regles Wizarr (8+ car., majuscule, minuscule, chiffre)"),
            )
        return "/setup/" in location or resp.status_code in (302, 303)

    def login(self, username: str, password: str) -> None:
        """Ouvre une session administrateur sur `/login`."""
        page = self._request("GET", "/login")
        data = {"username": username, "password": password}
        csrf = _extract_csrf(page.text)
        if csrf:
            data["csrf_token"] = csrf
        resp = self._request("POST", "/login", data=data)
        if resp.status_code not in (302, 303):
            raise WiringError(
                f"{self.name}: connexion admin refusee",
                f"HTTP {resp.status_code}",
                t("les identifiants annonces sont-ils bien ceux du compte ?"),
            )

    def ensure_jellyfin(self, *, url: str, api_key: str, name: str = "Jellyfin") -> bool:
        """Declare le serveur Jellyfin dans l'assistant `/setup/server`. Renvoie True si cree."""
        page = self._request("GET", "/setup/server")
        if page.status_code in (302, 303) or 'name="server_url"' not in page.text:
            return False
        data = {
            "server_name": name,
            "server_type": "jellyfin",
            "server_url": url,
            "api_key": api_key,
        }
        csrf = _extract_csrf(page.text)
        if csrf:
            data["csrf_token"] = csrf
        resp = self._request("POST", "/setup/server", data=data)
        if resp.status_code not in (302, 303):
            raise WiringError(
                f"{self.name}: connexion a Jellyfin refusee",
                f"HTTP {resp.status_code}",
                t("verifiez que Jellyfin est demarre et que sa cle API est valide"),
            )
        return True
