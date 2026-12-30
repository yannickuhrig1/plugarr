"""Gestion des indexeurs Prowlarr depuis la console d'administration.

Reutilise integralement `ProwlarrIndexers` et `import_prowlarr` sans dupliquer
leur logique metier. Les identifiants issus des sauvegardes restent strictement
en memoire cote serveur et ne sont jamais renvoyes au navigateur.
"""

from __future__ import annotations

import secrets
import threading
from pathlib import Path
from typing import Any

from . import catalog, diagnostics, import_prowlarr, journal
from .clients import prowlarr as prowlarr_mod
from .clients.arr import ArrClient
from .clients.base import WiringError
from .clients.prowlarr import IndexerDefinition, ProwlarrIndexers
from .models import StackConfig

MAX_RESULTS = 40
MAX_BACKUP_UPLOAD = 2 * 1024 * 1024 * 1024

JSON_ROUTES = frozenset(
    {
        "/api/indexers/search",
        "/api/indexers/add",
        "/api/indexers/backup/import",
        "/api/indexers/download-client",
    }
)
POST_ROUTES = JSON_ROUTES | frozenset({"/api/indexers/backup"})


def body_limit(route: str) -> int:
    if route == "/api/indexers/add":
        return 64 * 1024
    return 16 * 1024


class AdminIndexerSession:
    """Etat thread-safe d'une session d'administration des indexeurs Prowlarr."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._client: ArrClient | None = None
        self._indexers: ProwlarrIndexers | None = None
        self._client_sig: tuple[str, str] | None = None
        self._matches: dict[str, IndexerDefinition] = {}
        self._backup_entries: dict[str, import_prowlarr.IndexeurSauvegarde] = {}

    def close(self) -> None:
        with self._lock:
            client = self._client
            self._client = None
            self._indexers = None
            self._client_sig = None
        if client is not None:
            client.close()

    def _open(self, cfg: StackConfig) -> ProwlarrIndexers:
        if not cfg.enabled("prowlarr"):
            raise ValueError("Prowlarr n'est pas installe dans cette stack.")
        spec = catalog.get("prowlarr")
        inst = cfg.services["prowlarr"]
        url = inst.url(cfg.host)
        api_key = inst.api_key or ""
        sig = (url, api_key)
        stale: ArrClient | None = None
        with self._lock:
            if self._indexers is None or self._client_sig != sig:
                stale = self._client
                self._client = ArrClient(
                    url, api_key, api_version=spec.api_version, name="prowlarr"
                )
                self._indexers = ProwlarrIndexers(self._client)
                self._client_sig = sig
            indexers = self._indexers
        if stale is not None:
            stale.close()
        return indexers

    @staticmethod
    def _redact(cfg: StackConfig, text: str) -> str:
        cleaned = journal.caviarder(prowlarr_mod.redact(str(text)))
        if cfg.enabled("prowlarr"):
            prowlarr_key = cfg.services["prowlarr"].api_key or ""
            if prowlarr_key and len(prowlarr_key) >= 4:
                cleaned = cleaned.replace(prowlarr_key, "<secret-masque>")
        for secret in diagnostics._known_secrets(cfg):
            if secret and len(secret) >= 4:
                cleaned = cleaned.replace(secret, "<secret-masque>")
        return cleaned

    @staticmethod
    def _configured_rows(indexers: ProwlarrIndexers) -> list[dict[str, Any]]:
        rows = [
            {
                "id": entry.get("id"),
                "name": str(entry.get("name", "?")),
                "protocol": str(entry.get("protocol", "")),
                "enable": bool(entry.get("enable", True)),
                "download_client_id": int(entry.get("downloadClientId") or 0),
            }
            for entry in indexers.configured()
        ]
        rows.sort(key=lambda r: r["name"].casefold())
        return rows

    @staticmethod
    def _download_clients(client: ArrClient | None) -> list[dict[str, Any]]:
        if client is None:
            return []
        try:
            raw = client.get("/downloadclient")
        except (WiringError, OSError, ValueError):
            return []
        if not isinstance(raw, list):
            return []
        out: list[dict[str, Any]] = []
        for entry in raw:
            if not isinstance(entry, dict) or entry.get("id") is None:
                continue
            out.append(
                {
                    "id": int(entry["id"]),
                    "name": str(entry.get("name", "?")),
                    "protocol": str(entry.get("protocol", "")),
                }
            )
        return out

    def overview(self, cfg: StackConfig) -> dict[str, Any]:
        if not cfg.enabled("prowlarr"):
            return {
                "available": False,
                "reachable": False,
                "count": 0,
                "configured": [],
                "download_clients": [],
            }
        try:
            indexers = self._open(cfg)
            configured = self._configured_rows(indexers)
            count = len(indexers.definitions())
            return {
                "available": True,
                "reachable": True,
                "count": count,
                "configured": configured,
                "download_clients": self._download_clients(self._client),
            }
        except (WiringError, OSError, ValueError) as exc:
            return {
                "available": True,
                "reachable": False,
                "error": self._redact(cfg, str(exc)),
                "count": 0,
                "configured": [],
                "download_clients": [],
            }

    def set_download_client(self, cfg: StackConfig, payload: dict[str, Any]) -> dict[str, Any]:
        indexer_id = payload.get("indexer_id")
        download_client_id = payload.get("download_client_id", 0)
        if type(indexer_id) is not int or indexer_id <= 0:
            raise ValueError("Identifiant d'indexeur invalide.")
        if type(download_client_id) is not int or download_client_id < 0:
            raise ValueError("Identifiant de client invalide.")
        indexers = self._open(cfg)
        client = self._client
        if client is None:
            raise ValueError("Prowlarr est indisponible.")
        entry = client.get(f"/indexer/{indexer_id}")
        if not isinstance(entry, dict):
            raise ValueError("Indexeur introuvable.")  # noqa: TRY004
        entry["downloadClientId"] = download_client_id
        client.put(f"/indexer/{indexer_id}", entry)
        return {
            "ok": True,
            "indexer_id": indexer_id,
            "download_client_id": download_client_id,
            "configured": self._configured_rows(indexers),
        }

    def search(self, cfg: StackConfig, payload: dict[str, Any]) -> dict[str, Any]:
        query = str(payload.get("query", "")).strip()
        if len(query) < 2 or len(query) > 100:
            raise ValueError("Saisissez au moins deux caracteres.")
        indexers = self._open(cfg)
        definitions = indexers.search(query, MAX_RESULTS)
        new_matches: dict[str, IndexerDefinition] = {}
        results: list[dict[str, Any]] = []
        for definition in definitions:
            key = secrets.token_urlsafe(12)
            new_matches[key] = definition
            results.append(
                {
                    "key": key,
                    "name": definition.name,
                    "privacy": definition.privacy,
                    "private": definition.is_private,
                    "protocol": definition.protocol,
                    "description": definition.description[:300],
                    "mirrors": definition.urls[:4],
                    "fields": [
                        {
                            "name": field.name,
                            "label": field.label,
                            "secret": field.secret,
                            "prefill": field.prefill,
                        }
                        for field in definition.editable_fields()
                    ],
                }
            )
        with self._lock:
            self._matches = new_matches
        return {"results": results}

    def add(self, cfg: StackConfig, payload: dict[str, Any]) -> dict[str, Any]:
        key = str(payload.get("key", ""))
        values = payload.get("values")
        with self._lock:
            definition = self._matches.get(key)
        if definition is None or not isinstance(values, dict):
            raise ValueError("Selection d'indexeur invalide ou expiree.")
        allowed = {field.name for field in definition.editable_fields()}
        if (
            set(values) - allowed
            or len(values) > 30
            or not all(
                isinstance(k, str) and isinstance(v, str) and len(v) <= 4096
                for k, v in values.items()
            )
        ):
            raise ValueError("Champs d'indexeur invalides.")
        indexers = self._open(cfg)
        ok, message = indexers.add(definition, values)
        configured = self._configured_rows(indexers)
        return {
            "ok": ok,
            "name": definition.name,
            "message": self._redact(cfg, message),
            "configured": configured,
        }

    def prepare_backup(self, cfg: StackConfig) -> None:
        if not cfg.enabled("prowlarr"):
            raise ValueError("Prowlarr n'est pas installe dans cette stack.")

    def inspect_backup(self, cfg: StackConfig, path: Path) -> dict[str, Any]:
        self.prepare_backup(cfg)
        sauvegarde = import_prowlarr.lire(path)
        indexers = self._open(cfg)
        statuts = import_prowlarr.examiner(sauvegarde, indexers)
        new_entries: dict[str, import_prowlarr.IndexeurSauvegarde] = {}
        rows: list[dict[str, Any]] = []
        for entree, statut in statuts:
            key: str | None = None
            if statut == import_prowlarr.IMPORTABLE:
                key = secrets.token_urlsafe(12)
                new_entries[key] = entree
            rows.append(
                {
                    "key": key,
                    "name": entree.name,
                    "definition": entree.definition_file or entree.implementation,
                    "enabled": entree.enable,
                    "status": statut,
                }
            )
        with self._lock:
            self._backup_entries = new_entries
        return {
            "source": sauvegarde.source,
            "indexers": rows,
            "ignored": sauvegarde.ignores,
        }

    def import_backup(self, cfg: StackConfig, payload: dict[str, Any]) -> dict[str, Any]:
        self.prepare_backup(cfg)
        key = str(payload.get("key", ""))
        with self._lock:
            entree = self._backup_entries.get(key)
        if entree is None:
            raise ValueError("Indexeur de sauvegarde invalide, expire ou deja importe.")
        indexers = self._open(cfg)
        ok, message, warnings = import_prowlarr.importer(entree, indexers)
        if ok:
            with self._lock:
                self._backup_entries.pop(key, None)
        configured = self._configured_rows(indexers)
        return {
            "ok": ok,
            "name": entree.name,
            "message": self._redact(cfg, message),
            "warnings": [self._redact(cfg, w) for w in warnings],
            "configured": configured,
        }
