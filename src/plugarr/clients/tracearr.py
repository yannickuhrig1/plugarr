"""Client Tracearr : creation du compte proprietaire et liaison Jellyfin / Plex.

Routes verifiees sur connorgallopo/Tracearr (`apps/server/src/routes/setup.ts`,
`apps/server/src/routes/auth/jellyfin.ts` et `apps/server/src/routes/servers.ts`) :

- `GET  /api/setup/status`               : `{needsSetup, requiresClaimCode, hasServers}`
- `POST /api/auth/sign-up/email`         : inscription Better Auth du compte proprietaire
- `POST /api/auth/sign-in/username`      : connexion d'un compte existant
- `GET  /api/servers`                    : liste des serveurs media connectes
- `POST /api/auth/jellyfin/connect-api-key` : liaison Jellyfin `{serverName, serverUrl, apiKey}`
- `POST /api/servers`                    : liaison Plex `{name, type: "plex", url, token}`
"""

from __future__ import annotations

from typing import Any, Self

import httpx

from ..i18n import t
from .base import WiringError, new_client, wait_until


class TracearrClient:
    def __init__(self, base_url: str, *, name: str = "tracearr"):
        self.name = name
        self.base_url = base_url.rstrip("/")
        self._http = new_client(self.base_url)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _origin_headers(self) -> dict[str, str]:
        return {"Origin": self.base_url}

    def wait_ready(self, timeout: float = 150.0) -> None:
        def probe() -> bool:
            try:
                resp = self._http.get("/api/setup/status", timeout=5.0)
                if resp.status_code != 200:
                    return False
                body = resp.json()
                return isinstance(body, dict) and "needsSetup" in body
            except (httpx.HTTPError, ValueError):
                return False

        result = wait_until(probe, label=self.name, timeout=timeout)
        if not result.ready:
            raise WiringError(
                t("{service} n'est jamais devenu disponible", service="Tracearr"),
                result.detail,
                "inspectez `docker logs plugarr-tracearr`",
            )

    def _request(self, method: str, path: str, **kw: Any) -> httpx.Response:
        headers = {**self._origin_headers(), **kw.pop("headers", {})}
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
                "inspectez `docker logs plugarr-tracearr`",
            )
        return resp

    def setup_status(self) -> dict[str, Any]:
        return dict(self._request("GET", "/api/setup/status").json())

    def ensure_owner(self, username: str, password: str) -> bool:
        """Cree le compte proprietaire Tracearr si absent, sinon se connecte.

        Renvoie True si le compte vient d'etre cree.
        """
        status = self.setup_status()
        email = f"{username}@plugarr.local"
        if status.get("needsSetup"):
            self._request(
                "POST",
                "/api/auth/sign-up/email",
                json={
                    "email": email,
                    "password": password,
                    "name": username,
                    "username": username,
                },
            )
            return True

        # Compte deja present : ouvrir une session pour verifier/ajouter les serveurs.
        try:
            self._request(
                "POST",
                "/api/auth/sign-in/username",
                json={"username": username, "password": password},
            )
        except WiringError:
            self._request(
                "POST",
                "/api/auth/sign-in/email",
                json={"email": email, "password": password},
            )
        return False

    def servers(self) -> list[dict[str, Any]]:
        data = self._request("GET", "/api/servers").json()
        return list(data.get("data") or []) if isinstance(data, dict) else []

    def ensure_jellyfin(self, *, name: str, url: str, api_key: str) -> bool:
        """Connecte Jellyfin a Tracearr si absent. Renvoie True si ajoute."""
        wanted = url.rstrip("/")
        for srv in self.servers():
            if srv.get("type") == "jellyfin" and str(srv.get("url") or "").rstrip("/") == wanted:
                return False
        self._request(
            "POST",
            "/api/auth/jellyfin/connect-api-key",
            json={"serverName": name, "serverUrl": wanted, "apiKey": api_key},
        )
        return True

    def ensure_plex(self, *, name: str, url: str, token: str) -> bool:
        """Connecte Plex a Tracearr si absent. Renvoie True si ajoute."""
        wanted = url.rstrip("/")
        for srv in self.servers():
            if srv.get("type") == "plex" and str(srv.get("url") or "").rstrip("/") == wanted:
                return False
        self._request(
            "POST",
            "/api/servers",
            json={"name": name, "type": "plex", "url": wanted, "token": token},
        )
        return True
