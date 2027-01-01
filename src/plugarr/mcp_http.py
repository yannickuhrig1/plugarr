"""Stateless Streamable HTTP transport for MCP (`/mcp`, pure stdlib).

Security model:
- Disabled by default (`enable_mcp=False` or `cfg.mcp_enabled=False`) -> HTTP 404.
- Dedicated Bearer token (`PLUGARR_MCP_TOKEN` or SHA-256 hash in `cfg.mcp_token_hash`).
  NEVER accepts `admin_password` (PBKDF2 600k iterations + exposes console password).
- `Origin` header validation (blocks DNS rebinding on loopback).
- Stateless `POST /mcp` returning JSON (`application/json`); `GET` / `DELETE` -> 405.
- Mutating tool execution acquires `operation_lock`; read-only tools and handshake
  never block `maintenance.operation`.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import threading
from http import HTTPStatus
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from . import mcp_server
from .ai_tools import TokenStore, ToolContext

ENV_MCP_TOKEN = "PLUGARR_MCP_TOKEN"
MCP_MAX_BODY = 128 * 1024
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_ALLOWED_REMOTE_ORIGINS = frozenset({"https://chatgpt.com", "https://claude.ai"})


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_token() -> tuple[str, str]:
    """Return `(plaintext_token, sha256_hex_digest)`."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


def verify_bearer(
    auth_header: str | None,
    *,
    stored_hash: str,
    env_token: str | None = None,
) -> bool:
    """Validate `Authorization: Bearer <token>` against env override or SHA-256 hash."""
    if not auth_header:
        return False
    scheme, _, token = auth_header.strip().partition(" ")
    if scheme.lower() != "bearer" or not token:
        return False
    override = env_token if env_token is not None else os.environ.get(ENV_MCP_TOKEN, "").strip()
    if override:
        return hmac.compare_digest(token.encode("utf-8"), override.encode("utf-8"))
    if not stored_hash:
        return False
    candidate_hash = hash_token(token)
    return hmac.compare_digest(candidate_hash.encode("utf-8"), stored_hash.encode("utf-8"))


def origin_allowed(
    origin: str | None,
    host: str | None,
    *,
    listening_host: str,
) -> bool:
    """Validate Origin header to mitigate DNS rebinding on local endpoints."""
    if not origin:
        return True
    parsed = urlparse(origin)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    origin_host = (parsed.hostname or "").lower()
    if listening_host in _LOOPBACK_HOSTS:
        return origin_host in _LOOPBACK_HOSTS
    if origin in _ALLOWED_REMOTE_ORIGINS:
        return True
    return bool(host and parsed.netloc.lower() == host.lower())


def handle_http(
    method: str,
    headers: Any,
    raw_body: bytes,
    *,
    enabled: bool,
    read_only: bool,
    docker_available: bool | None,
    project_dir: Path | None,
    stored_hash: str,
    operation_lock: threading.Lock | None,
    listening_host: str,
    token_store: TokenStore | None = None,
) -> tuple[HTTPStatus, dict[str, Any] | None, dict[str, str]]:
    """Process one HTTP request targeting `/mcp`."""
    if not enabled:
        return HTTPStatus.NOT_FOUND, {"error": "MCP endpoint disabled."}, {}

    origin = headers.get("Origin") if headers else None
    host = headers.get("Host") if headers else None
    if not origin_allowed(origin, host, listening_host=listening_host):
        return HTTPStatus.FORBIDDEN, {"error": "Origin refused."}, {}

    auth_header = headers.get("Authorization") if headers else None
    if not verify_bearer(auth_header, stored_hash=stored_hash):
        return (
            HTTPStatus.UNAUTHORIZED,
            {"error": "Valid Bearer MCP token required."},
            {"WWW-Authenticate": "Bearer"},
        )

    if method != "POST":
        return (
            HTTPStatus.METHOD_NOT_ALLOWED,
            {"error": "Method not allowed; use stateless POST /mcp."},
            {"Allow": "POST"},
        )

    if len(raw_body) > MCP_MAX_BODY:
        return HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "MCP request body too large."}, {}

    try:
        decoded = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return (
            HTTPStatus.BAD_REQUEST,
            {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": mcp_server.JSONRPC_PARSE_ERROR, "message": "Parse error."},
            },
            {},
        )

    ctx = ToolContext(
        project_dir=project_dir,
        read_only=read_only,
        docker_available=docker_available,
        operation_lock=operation_lock,
        token_store=token_store if token_store is not None else TokenStore(),
    )
    server = mcp_server.MCPServer(ctx)
    response = server.handle_message(decoded)
    if response is None:
        return HTTPStatus.ACCEPTED, None, {}
    return HTTPStatus.OK, response, {}
