"""Client Jellystat : creation du compte administrateur et liaison a Jellyfin.

Routes verifiees sur CyferShepard/Jellystat (`backend/routes/auth.js` et
`src/pages/signup.jsx`, image `cyfershepard/jellystat:1.1.12`) :

- `GET  /auth/isConfigured` : etat `0` (vierge), `1` (compte cree), `2` (compte + Jellyfin)
- `POST /auth/createuser`   : `{username, password}` ou `password` est hache par
                              `CryptoJS.SHA3(password).toString()` (= Keccak-512,
                              separateur de domaine 0x01, different de NIST SHA3-512)
- `POST /auth/configSetup`  : `{JF_HOST, JF_API_KEY}` valide et relie Jellyfin.
"""

from __future__ import annotations

from typing import Any, Self

import httpx

from ..i18n import t
from .base import WiringError, new_client, wait_until

# Constantes de tour Keccak-f[1600] (24 tours) pour Keccak-512 (CryptoJS.SHA3).
_RC = (
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
    0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
    0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
    0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
    0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
)
_ROT = (
    (0, 36, 3, 41, 18),
    (1, 44, 10, 45, 2),
    (62, 6, 43, 15, 61),
    (28, 55, 25, 21, 56),
    (27, 20, 39, 8, 14),
)
_MASK64 = (1 << 64) - 1


def _rotl64(val: int, shift: int) -> int:
    return ((val << shift) | (val >> (64 - shift))) & _MASK64


def _keccak_f1600(state: list[int]) -> None:
    for rc in _RC:
        c = [state[x] ^ state[x + 5] ^ state[x + 10] ^ state[x + 15] ^ state[x + 20] for x in range(5)]
        d = [c[(x - 1) % 5] ^ _rotl64(c[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                state[x + 5 * y] ^= d[x]
        b = [0] * 25
        for x in range(5):
            for y in range(5):
                b[y + 5 * ((2 * x + 3 * y) % 5)] = _rotl64(state[x + 5 * y], _ROT[x][y])
        for x in range(5):
            for y in range(5):
                i = x + 5 * y
                state[i] = b[i] ^ ((~b[((x + 1) % 5) + 5 * y] & _MASK64) & b[((x + 2) % 5) + 5 * y])
        state[0] ^= rc


def keccak512_hex(text: str) -> str:
    """Calcule l'empreinte Keccak-512 hexadecimale, identique a `CryptoJS.SHA3(text).toString()`."""
    rate = 72  # 576 bits pour Keccak-512 (capacite 1024 bits)
    data = bytearray(text.encode("utf-8"))
    # Padding Keccak original (0x01 ... 0x80) utilise par crypto-js.
    data.append(0x01)
    while len(data) % rate != 0:
        data.append(0x00)
    data[-1] |= 0x80

    state = [0] * 25
    for off in range(0, len(data), rate):
        block = data[off : off + rate]
        for i in range(rate // 8):
            state[i] ^= int.from_bytes(block[i * 8 : (i + 1) * 8], "little")
        _keccak_f1600(state)

    out = bytearray()
    for i in range(8):  # 64 octets = 512 bits
        out.extend(state[i].to_bytes(8, "little"))
    return out.hex()


class JellystatClient:
    def __init__(self, base_url: str, *, name: str = "jellystat"):
        self.name = name
        self.base_url = base_url.rstrip("/")
        self._http = new_client(self.base_url)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def wait_ready(self, timeout: float = 90.0) -> None:
        def probe() -> bool:
            try:
                resp = self._http.get("/auth/isConfigured", timeout=5.0)
                if resp.status_code != 200:
                    return False
                body = resp.json()
                return isinstance(body, dict) and "state" in body
            except (httpx.HTTPError, ValueError):
                return False

        result = wait_until(probe, label=self.name, timeout=timeout)
        if not result.ready:
            raise WiringError(
                t("{service} n'est jamais devenu disponible", service="Jellystat"),
                result.detail,
                "inspectez `docker logs plugarr-jellystat`",
            )

    def _request(self, method: str, path: str, **kw: Any) -> httpx.Response:
        try:
            resp = self._http.request(method, path, **kw)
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
                "inspectez `docker logs plugarr-jellystat`",
            )
        return resp

    def config_state(self) -> int:
        data = self._request("GET", "/auth/isConfigured").json()
        return int(data.get("state") or 0)

    def ensure_user(self, username: str, password: str) -> bool:
        """Cree le compte administrateur initial (etat 0 -> 1). Renvoie True si cree."""
        if self.config_state() >= 1:
            return False
        self._request(
            "POST",
            "/auth/createuser",
            json={"username": username, "password": keccak512_hex(password)},
        )
        return True

    def ensure_jellyfin(self, url: str, api_key: str) -> bool:
        """Relie Jellystat au serveur Jellyfin (etat < 2 -> 2). Renvoie True si relie."""
        if self.config_state() >= 2:
            return False
        self._request(
            "POST",
            "/auth/configSetup",
            json={"JF_HOST": url.rstrip("/"), "JF_API_KEY": api_key},
        )
        return True
