"""Unified AI/MCP tool catalogue shared by `mcp_server` and the future embedded AI client.

All business guards live here, independent from Typer, Textual, and HTTP servers:
- Zero new third-party dependencies.
- Double redaction on every text/error/log output (`journal.caviarder` + exact
  secret values from `diagnostics._known_secrets`).
- Strict line AND UTF-8 byte caps on logs and structured JSON payloads.
- Single-use, short-lived `confirmation_token` (under `threading.Lock`) required
  by `apply_update` and bound to the exact instance, services, targets, and wiring flag.
- Hard exclusions: never exposes `uninstall`, `restore`, `admin-password`, fresh
  `install`, or automatic repair of adopted services.
- V1 scope: remote installations (`distantes.yml`) are returned as read-only
  metadata by `list_instances`; all other tools operate on local instances only.
"""

from __future__ import annotations

import hmac
import json
import re
import secrets
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import (
    catalog,
    connections,
    diagnostics,
    discovery,
    distantes,
    journal,
    migrations,
    registre,
    runner,
    sauvegarde,
    update_operation,
    veille,
)
from .clients import recyclarr as recyclarr_cfg
from .clients.arr import ArrClient
from .clients.prowlarr import ProwlarrIndexers
from .i18n import t
from .layout import create_tree
from .models import StackConfig
from .runner import Compose
from .wiring import Wirer

MAX_LOG_LINES = 200
MAX_LOG_BYTES = 12 * 1024
MAX_JSON_BYTES = 16 * 1024
DEFAULT_TOKEN_TTL_SECONDS = 300.0
MAX_TOKENS = 100
_SERVICE_ACTIONS = ("start", "stop", "restart")

_AUTH_HEADER_RE = re.compile(r"(Bearer\s+)([A-Za-z0-9._~+/=-]{4,})", re.IGNORECASE)
_SAFE_BACKUP_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}\.tar\.gz$")


class ToolError(RuntimeError):
    """Structured, redacted error raised when a tool call is refused or fails."""

    def __init__(self, message: str, *, code: str = "tool_error") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class _PendingUpdatePlan:
    token: str
    project_dir: str
    services: tuple[str, ...]
    targets: tuple[tuple[str, str], ...]
    wiring: bool
    expires_at: float


class TokenStore:
    """Thread-safe, in-memory store for single-use update confirmation tokens."""

    def __init__(
        self,
        *,
        ttl_seconds: float = DEFAULT_TOKEN_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        max_tokens: int = MAX_TOKENS,
    ) -> None:
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._max_tokens = max_tokens
        self._lock = threading.Lock()
        self._tokens: dict[str, _PendingUpdatePlan] = {}

    def _prune_locked(self, now: float) -> None:
        expired = [tok for tok, entry in self._tokens.items() if entry.expires_at <= now]
        for tok in expired:
            del self._tokens[tok]
        while len(self._tokens) >= self._max_tokens:
            oldest = next(iter(self._tokens))
            del self._tokens[oldest]

    def issue(
        self,
        *,
        project_dir: Path,
        services: list[str],
        targets: dict[str, str] | None = None,
        wiring: bool = False,
    ) -> tuple[str, int]:
        canonical_dir = _canonical_dir(project_dir)
        normalized_services = tuple(sorted(set(services)))
        normalized_targets = tuple(sorted((k, v) for k, v in (targets or {}).items()))
        token = secrets.token_urlsafe(24)
        now = self._clock()
        with self._lock:
            self._prune_locked(now)
            self._tokens[token] = _PendingUpdatePlan(
                token=token,
                project_dir=canonical_dir,
                services=normalized_services,
                targets=normalized_targets,
                wiring=bool(wiring),
                expires_at=now + self._ttl_seconds,
            )
        return token, int(self._ttl_seconds)

    def consume(
        self,
        token: str,
        *,
        project_dir: Path,
        services: list[str],
        targets: dict[str, str] | None = None,
        wiring: bool = False,
    ) -> None:
        if not token or not isinstance(token, str):
            raise ToolError(
                t("Jeton de confirmation manquant. Appelez d'abord plan_update."),
                code="confirmation_required",
            )
        canonical_dir = _canonical_dir(project_dir)
        normalized_services = tuple(sorted(set(services)))
        normalized_targets = tuple(sorted((k, v) for k, v in (targets or {}).items()))
        now = self._clock()
        with self._lock:
            matched_key: str | None = None
            for key in list(self._tokens):
                if hmac.compare_digest(key.encode("utf-8"), token.encode("utf-8")):
                    matched_key = key
                    break
            if matched_key is None:
                raise ToolError(
                    t("Jeton de confirmation invalide ou deja utilise. Relancez plan_update."),
                    code="invalid_token",
                )
            entry = self._tokens[matched_key]
            if entry.expires_at <= now:
                del self._tokens[matched_key]
                raise ToolError(
                    t("Jeton de confirmation expire. Relancez plan_update."),
                    code="expired_token",
                )
            if (
                entry.project_dir != canonical_dir
                or entry.services != normalized_services
                or entry.targets != normalized_targets
                or entry.wiring != bool(wiring)
            ):
                raise ToolError(
                    t(
                        "Le jeton de confirmation ne correspond pas a cette instance "
                        "ni a cette liste de services."
                    ),
                    code="token_mismatch",
                )
            # Single-use: consume only once the exact binding matches.
            del self._tokens[matched_key]


@dataclass
class ToolContext:
    """Execution context shared across MCP stdio, Streamable HTTP, and embedded AI."""

    project_dir: Path | None = None
    read_only: bool = False
    docker_available: bool | None = None
    operation_lock: threading.Lock | None = None
    token_store: TokenStore = field(default_factory=TokenStore)

    @property
    def has_docker(self) -> bool:
        if self.docker_available is not None:
            return bool(self.docker_available)
        return runner.docker_binary() is not None

    @property
    def effective_read_only(self) -> bool:
        return bool(self.read_only) or not self.has_docker


@dataclass(frozen=True)
class ToolSpec:
    """Declarative specification for one AI/MCP tool."""

    name: str
    description: str
    input_schema: dict[str, Any]
    read_only: bool
    destructive: bool
    idempotent: bool
    requires_docker: bool
    handler: Callable[[dict[str, Any], ToolContext], dict[str, Any]]

    def mcp_definition(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
            "annotations": {
                "readOnlyHint": self.read_only,
                "destructiveHint": self.destructive,
                "idempotentHint": self.idempotent,
            },
        }


# -- redaction and bounding helpers ------------------------------------------


def _canonical_dir(path: Path) -> str:
    try:
        return str(path.expanduser().resolve())
    except OSError:
        return str(path.expanduser())


def _known_secrets(cfg: StackConfig | None) -> list[str]:
    if cfg is None:
        return []
    values = list(diagnostics._known_secrets(cfg))
    admin_hash = getattr(cfg, "admin_password_hash", None)
    if admin_hash and len(admin_hash) >= journal.MIN_SECRET:
        values.append(admin_hash)
    mcp_hash = getattr(cfg, "mcp_token_hash", None)
    if mcp_hash and len(mcp_hash) >= journal.MIN_SECRET:
        values.append(mcp_hash)
    plex_claim = getattr(cfg, "plex_claim", None)
    if plex_claim and len(plex_claim) >= journal.MIN_SECRET:
        values.append(plex_claim)
    return values


def redact_text(text: str, cfg: StackConfig | None = None) -> str:
    """Apply double redaction: URL/Bearer patterns + exact known stack secrets."""
    cleaned = journal.caviarder(str(text))
    cleaned = _AUTH_HEADER_RE.sub(r"\1<masque>", cleaned)
    secrets_list = _known_secrets(cfg)
    if secrets_list:
        cleaned = diagnostics.redact(cleaned, secrets_list)
    return cleaned


def redact_value(value: Any, cfg: StackConfig | None = None) -> Any:
    """Recursively redact every string in a JSON-compatible value."""
    if isinstance(value, str):
        return redact_text(value, cfg)
    if isinstance(value, list):
        return [redact_value(item, cfg) for item in value]
    if isinstance(value, dict):
        return {str(k): redact_value(v, cfg) for k, v in value.items()}
    return value


def truncate_text(
    text: str, *, max_lines: int = MAX_LOG_LINES, max_bytes: int = MAX_LOG_BYTES
) -> tuple[str, bool]:
    """Keep the tail of `text` within both line and UTF-8 byte limits."""
    lines = text.splitlines()
    truncated = False
    if len(lines) > max_lines:
        lines = lines[-max_lines:]
        truncated = True
    joined = "\n".join(lines)
    encoded = joined.encode("utf-8")
    if len(encoded) > max_bytes:
        # Slice from the end and drop any partial leading UTF-8 codepoint.
        joined = encoded[-max_bytes:].decode("utf-8", errors="ignore")
        if "\n" in joined:
            joined = joined.split("\n", 1)[1]
        truncated = True
    return joined, truncated


def bound_json(payload: dict[str, Any], *, max_bytes: int = MAX_JSON_BYTES) -> dict[str, Any]:
    """Ensure a serialized JSON payload never exceeds `max_bytes`."""
    serialized = json.dumps(payload, ensure_ascii=False)
    if len(serialized.encode("utf-8")) <= max_bytes:
        return payload
    trimmed: dict[str, Any] = dict(payload)
    # Progressively shrink known list fields before falling back to preview mode.
    for key in ("findings", "checks", "services", "results", "matches", "lines", "links"):
        items = trimmed.get(key)
        if not isinstance(items, list):
            continue
        while items and len(json.dumps(trimmed, ensure_ascii=False).encode("utf-8")) > max_bytes:
            items = items[:-1]
            trimmed[key] = items
            trimmed["truncated"] = True
        if len(json.dumps(trimmed, ensure_ascii=False).encode("utf-8")) <= max_bytes:
            return trimmed
    preview, _ = truncate_text(serialized, max_lines=MAX_LOG_LINES, max_bytes=max_bytes - 256)
    return {"truncated": True, "preview": preview}


# -- validation and loading helpers ------------------------------------------


def _check_allowed_keys(args: dict[str, Any], allowed: set[str]) -> None:
    extra = sorted(set(args) - allowed)
    if extra:
        raise ToolError(
            t("Parametre(s) non autorise(s) : {params}", params=", ".join(extra)),
            code="invalid_params",
        )


def _resolve_project_dir(args: dict[str, Any], ctx: ToolContext) -> Path:
    raw = args.get("project_dir")
    if raw is not None:
        if not isinstance(raw, str) or not raw.strip():
            raise ToolError(t("project_dir doit etre un chemin non vide."), code="invalid_params")
        candidate = Path(raw).expanduser()
    elif ctx.project_dir is not None:
        candidate = ctx.project_dir.expanduser()
    else:
        found = registre.retrouver()
        if found is None:
            raise ToolError(
                t("Aucune instance locale trouvee. Precisez project_dir."),
                code="instance_not_found",
            )
        candidate = found.project_dir
    if not (candidate / "stack.yml").is_file():
        raise ToolError(
            t("stack.yml introuvable dans {dossier}.", dossier=str(candidate)),
            code="instance_not_found",
        )
    return candidate.resolve()


def _load_local_stack(args: dict[str, Any], ctx: ToolContext) -> tuple[Path, StackConfig]:
    project_dir = _resolve_project_dir(args, ctx)
    try:
        cfg, _notes = migrations.lire(project_dir / "stack.yml")
    except Exception as exc:
        raise ToolError(
            redact_text(f"Impossible de lire stack.yml : {type(exc).__name__}"),
            code="invalid_stack",
        ) from exc
    cfg.project_dir = project_dir
    journal.remember_secrets(cfg)
    return project_dir, cfg


def _configured_services(cfg: StackConfig) -> set[str]:
    names = {sid for sid in cfg.services if cfg.enabled(sid)}
    if cfg.vpn_enabled:
        names.add("gluetun")
    return names


def _require_int(
    args: dict[str, Any], key: str, default: int, *, minimum: int, maximum: int
) -> int:
    value = args.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ToolError(
            t("{cle} doit etre un entier.", cle=key),
            code="invalid_params",
        )
    return max(minimum, min(maximum, value))


def _require_bool(args: dict[str, Any], key: str, default: bool = False) -> bool:
    value = args.get(key, default)
    if not isinstance(value, bool):
        raise ToolError(t("{cle} doit etre un booleen.", cle=key), code="invalid_params")
    return value


def _require_str(args: dict[str, Any], key: str) -> str:
    value = args.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ToolError(
            t("{cle} doit etre une chaine non vide.", cle=key),
            code="invalid_params",
        )
    return value.strip()


def _audit(action: str, ok: bool, detail: str, cfg: StackConfig | None = None) -> None:
    journal.LOGGER.info(
        "ai_tool %s ok=%s %s",
        action,
        ok,
        redact_text(detail, cfg),
    )


def _with_operation_lock(ctx: ToolContext):
    return ctx.operation_lock if ctx.operation_lock is not None else nullcontext()


def _safe_error_message(exc: Exception, cfg: StackConfig | None = None) -> str:
    return redact_text(f"{type(exc).__name__}: {exc}", cfg)[:400]


# -- read-only tools ---------------------------------------------------------


def _tool_list_instances(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    _check_allowed_keys(args, set())
    local_items = []
    for inst in registre.lire():
        local_items.append(
            {
                "id": inst.ident,
                "project_dir": str(inst.project_dir),
                "project_name": inst.project_name,
                "config_root": inst.config_root,
                "date": inst.date,
                "exists": inst.vivante,
                "execution_supported": True,
            }
        )
    if ctx.project_dir is not None and (ctx.project_dir / "stack.yml").is_file():
        canonical = _canonical_dir(ctx.project_dir)
        if not any(_canonical_dir(Path(item["project_dir"])) == canonical for item in local_items):
            local_items.insert(
                0,
                {
                    "id": "current",
                    "project_dir": str(ctx.project_dir.resolve()),
                    "project_name": "",
                    "config_root": "",
                    "date": "",
                    "exists": True,
                    "execution_supported": True,
                },
            )
    remote_items = [
        {
            "id": d.ident,
            "label": d.libelle,
            "host": d.host,
            "port": d.port,
            "project_dir": d.project_dir,
            "project_name": d.project_name,
            "console_port": d.console_port,
            "date": d.date,
            "execution_supported": False,
        }
        for d in distantes.lire()
    ]
    return bound_json(
        redact_value(
            {
                "local": local_items,
                "remote": remote_items,
                "note": "In V1, execution tools target local instances only.",
            }
        )
    )


def _tool_get_status(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    from . import admin

    _check_allowed_keys(args, {"project_dir"})
    project_dir, cfg = _load_local_stack(args, ctx)
    compose = Compose(project_dir, cfg.project_name)
    payload = admin.status_payload(cfg, compose)
    return bound_json(redact_value({"project_dir": str(project_dir), **payload}, cfg))


def _tool_get_veille(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    _check_allowed_keys(args, {"project_dir", "include_states"})
    project_dir, cfg = _load_local_stack(args, ctx)
    include_states = _require_bool(args, "include_states", False)
    payload = veille.payload(cfg, avec_etats=include_states)
    return bound_json(redact_value({"project_dir": str(project_dir), **payload}, cfg))


def _tool_run_doctor(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    from . import admin

    _check_allowed_keys(args, {"project_dir", "deep_hardlinks"})
    project_dir, cfg = _load_local_stack(args, ctx)
    deep_hardlinks = _require_bool(args, "deep_hardlinks", False)
    hardlink_audit = (
        diagnostics.existing_hardlinks(cfg.data_root) if deep_hardlinks else None
    )
    compose = Compose(project_dir, cfg.project_name) if ctx.has_docker else None
    payload = admin.doctor_payload(cfg, project_dir, compose, hardlink_audit=hardlink_audit)
    return bound_json(redact_value({"project_dir": str(project_dir), **payload}, cfg))


def _tool_read_install_log(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    _check_allowed_keys(args, {"project_dir", "lines"})
    project_dir, cfg = _load_local_stack(args, ctx)
    max_lines = _require_int(args, "lines", 100, minimum=1, maximum=MAX_LOG_LINES)
    log_path = project_dir / journal.FILENAME
    if not log_path.is_file():
        return {
            "project_dir": str(project_dir),
            "exists": False,
            "content": "",
            "truncated": False,
        }
    try:
        raw = log_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise ToolError(_safe_error_message(exc, cfg), code="io_error") from exc
    redacted = redact_text(raw, cfg)
    content, truncated = truncate_text(redacted, max_lines=max_lines, max_bytes=MAX_LOG_BYTES)
    return {
        "project_dir": str(project_dir),
        "exists": True,
        "content": content,
        "truncated": truncated,
    }


def _tool_get_service_logs(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    _check_allowed_keys(args, {"project_dir", "service", "tail"})
    project_dir, cfg = _load_local_stack(args, ctx)
    service = _require_str(args, "service")
    if service not in _configured_services(cfg):
        raise ToolError(
            t("Service inconnu ou non configure : {service}", service=service),
            code="invalid_service",
        )
    tail = _require_int(args, "tail", 50, minimum=1, maximum=MAX_LOG_LINES)
    compose = Compose(project_dir, cfg.project_name)
    proc = runner._run(
        compose._cmd("logs", "--no-color", "--tail", str(tail), service),
        cwd=project_dir,
        timeout=30,
    )
    raw = (proc.stdout or "") + ("\n" + proc.stderr if proc.returncode != 0 and proc.stderr else "")
    redacted = redact_text(raw, cfg)
    content, truncated = truncate_text(redacted, max_lines=tail, max_bytes=MAX_LOG_BYTES)
    return {
        "project_dir": str(project_dir),
        "service": service,
        "ok": proc.returncode == 0,
        "content": content,
        "truncated": truncated,
    }


def _tool_check_connections(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    _check_allowed_keys(args, {"project_dir"})
    project_dir, cfg = _load_local_stack(args, ctx)
    edges = connections.entries(cfg)

    def _probe(edge: dict[str, Any]) -> dict[str, Any]:
        probe = connections.test(cfg, edge)
        return {
            "id": edge["id"],
            "source": edge["source"],
            "target": edge["target"],
            "label": edge.get("label", edge["id"]),
            "adopted_source": bool(cfg.services[edge["source"]].adopted)
            if edge["source"] in cfg.services
            else False,
            **probe,
        }

    if len(edges) <= 1:
        results = [_probe(e) for e in edges]
    else:
        with ThreadPoolExecutor(max_workers=min(8, len(edges))) as pool:
            results = list(pool.map(_probe, edges))
    return bound_json(redact_value({"project_dir": str(project_dir), "links": results}, cfg))


def _tool_check_updates(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    from . import admin

    _check_allowed_keys(args, {"project_dir"})
    project_dir, cfg = _load_local_stack(args, ctx)
    payload = admin.updates_payload(cfg)
    return bound_json(redact_value({"project_dir": str(project_dir), **payload}, cfg))


def _parse_services_and_targets(
    args: dict[str, Any], cfg: StackConfig
) -> tuple[list[str], dict[str, str], bool]:
    from . import admin

    allowed_services = _configured_services(cfg)
    raw_services = args.get("services")
    if raw_services is None:
        services = sorted(update_operation.affected_services(cfg))
    elif isinstance(raw_services, list) and all(isinstance(s, str) and s.strip() for s in raw_services):
        services = sorted({s.strip() for s in raw_services})
    else:
        raise ToolError(
            t("services doit etre une liste de noms de services."),
            code="invalid_params",
        )
    unknown = [s for s in services if s not in allowed_services]
    if unknown:
        raise ToolError(
            t("Service(s) inconnu(s) ou non configure(s) : {services}", services=", ".join(unknown)),
            code="invalid_service",
        )
    raw_targets = args.get("targets") or {}
    if not isinstance(raw_targets, dict):
        raise ToolError(t("targets doit etre un objet service -> tag."), code="invalid_params")
    targets: dict[str, str] = {}
    for sid, tag in raw_targets.items():
        if not isinstance(sid, str) or not isinstance(tag, str) or not tag.strip():
            raise ToolError(t("Entree targets invalide."), code="invalid_params")
        if sid not in services or sid == "gluetun" or not admin.update_target_valid(cfg, sid, tag):
            raise ToolError(
                t("Cible de mise a jour refusee pour {service}.", service=sid),
                code="invalid_target",
            )
        targets[sid] = tag.strip()
    wiring = _require_bool(args, "wiring", False)
    return services, targets, wiring


def _tool_plan_update(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    _check_allowed_keys(args, {"project_dir", "services", "targets", "wiring"})
    project_dir, cfg = _load_local_stack(args, ctx)
    services, targets, wiring = _parse_services_and_targets(args, cfg)
    affected = update_operation.affected_services(cfg)
    plan = update_operation.plan(cfg, affected, wiring=wiring, recreate=services)
    token, ttl_seconds = ctx.token_store.issue(
        project_dir=project_dir,
        services=services,
        targets=targets,
        wiring=wiring,
    )
    return bound_json(
        redact_value(
            {
                "project_dir": str(project_dir),
                "plan": plan,
                "selected_services": services,
                "targets": targets,
                "confirmation_token": token,
                "expires_in_seconds": ttl_seconds,
            },
            cfg,
        )
    )


def _tool_host_scan(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    _check_allowed_keys(args, {"include_stopped"})
    include_stopped = _require_bool(args, "include_stopped", False)
    found = discovery.scan(include_stopped=include_stopped)
    items = [
        {
            "service": entry.service,
            "container": entry.container,
            "image": entry.image,
            "state": entry.state,
            "host_port": entry.host_port,
            "host_ip": entry.host_ip,
            "network_mode": entry.network_mode,
            "config_dir": entry.config_dir,
            "api_key_masked": discovery.mask_key(entry.api_key),
            "managed_by_plugarr": discovery.looks_like_plugarr(entry),
        }
        for entry in found
    ]
    return bound_json(redact_value({"services": items}))


def _tool_list_templates(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    _check_allowed_keys(args, {"project_dir", "config_root"})
    config_dir: Path | None = None
    raw_root = args.get("config_root")
    if raw_root is not None:
        if not isinstance(raw_root, str) or not raw_root.strip():
            raise ToolError(t("config_root doit etre un chemin non vide."), code="invalid_params")
        config_dir = Path(raw_root).expanduser() / "recyclarr"
    elif args.get("project_dir") is not None or ctx.project_dir is not None:
        _project_dir, cfg = _load_local_stack(
            {"project_dir": args["project_dir"]} if args.get("project_dir") is not None else {},
            ctx,
        )
        if cfg.config_root:
            config_dir = Path(cfg.config_root) / "recyclarr"
    names, problem = recyclarr_cfg.available_templates(config_dir)
    if problem:
        raise ToolError(redact_text(problem), code="templates_unavailable")
    return bound_json(
        redact_value(
            {
                "templates": names,
                "defaults": dict(recyclarr_cfg.DEFAULT_TEMPLATES),
            }
        )
    )


def _tool_search_indexers(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    _check_allowed_keys(args, {"project_dir", "term", "limit"})
    project_dir, cfg = _load_local_stack(args, ctx)
    term = _require_str(args, "term")
    limit = _require_int(args, "limit", 25, minimum=1, maximum=50)
    if not cfg.enabled("prowlarr"):
        raise ToolError(
            t("Prowlarr n'est pas installe dans cette stack."),
            code="service_not_installed",
        )
    spec, inst = catalog.get("prowlarr"), cfg.services["prowlarr"]
    client = ArrClient(
        inst.url(cfg.host), inst.api_key or "", api_version=spec.api_version, name="prowlarr"
    )
    try:
        matches = ProwlarrIndexers(client).search(term, limit)
    except Exception as exc:
        raise ToolError(_safe_error_message(exc, cfg), code="prowlarr_error") from exc
    finally:
        client.close()
    items = [
        {
            "name": definition.name,
            "privacy": definition.privacy,
            "protocol": definition.protocol,
            "required_fields": [
                f.name for f in definition.editable_fields() if f.name != "baseUrl"
            ],
        }
        for definition in matches
    ]
    return bound_json(redact_value({"project_dir": str(project_dir), "matches": items}, cfg))


# -- Phase 2 mutating tools --------------------------------------------------


def _tool_service_action(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    from . import admin

    _check_allowed_keys(args, {"project_dir", "service", "action"})
    project_dir, cfg = _load_local_stack(args, ctx)
    service = _require_str(args, "service")
    action = _require_str(args, "action")
    if action not in admin.ACTIONS:
        raise ToolError(
            t("Action refusee : {action}", action=action),
            code="invalid_action",
        )
    if service not in _configured_services(cfg):
        raise ToolError(
            t("Service inconnu ou non configure : {service}", service=service),
            code="invalid_service",
        )
    compose = Compose(project_dir, cfg.project_name)
    with _with_operation_lock(ctx):
        ok, message = compose.control(action, service)
    clean_message = redact_text(message, cfg)[:400]
    _audit(f"service_action:{action}:{service}", ok, clean_message, cfg)
    return {
        "ok": ok,
        "project_dir": str(project_dir),
        "service": service,
        "action": action,
        "message": clean_message,
    }


def _tool_repair_connection(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    _check_allowed_keys(args, {"project_dir", "edge_id"})
    project_dir, cfg = _load_local_stack(args, ctx)
    edge_id = _require_str(args, "edge_id")
    edge = next((e for e in connections.entries(cfg) if e["id"] == edge_id), None)
    if edge is None:
        raise ToolError(t("Liaison inconnue : {edge_id}", edge_id=edge_id), code="invalid_edge")
    if edge["source"] in cfg.services and cfg.services[edge["source"]].adopted:
        raise ToolError(
            t("Reparation automatique refusee pour un service adopte."),
            code="adopted_service",
        )
    with _with_operation_lock(ctx):
        try:
            repaired = bool(connections.repair(cfg, edge))
        except Exception as exc:  # noqa: BLE001
            _audit(f"repair_connection:{edge_id}", False, _safe_error_message(exc, cfg), cfg)
            repaired = False
        # Mandatory read-after-write verification.
        verification = connections.test(cfg, edge)
    ok = repaired and verification.get("state") == "verifiee"
    _audit(f"repair_connection:{edge_id}", ok, str(verification.get("detail", "")), cfg)
    return bound_json(
        redact_value(
            {
                "ok": ok,
                "project_dir": str(project_dir),
                "edge_id": edge_id,
                "repaired": repaired,
                "verification": verification,
            },
            cfg,
        )
    )


def _tool_rewire_stack(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    _check_allowed_keys(args, {"project_dir"})
    project_dir, cfg = _load_local_stack(args, ctx)
    # Never overwrite stack.yml: create_tree + Wirer are strictly idempotent.
    with _with_operation_lock(ctx):
        create_tree(
            cfg.data_root, cfg.config_root, list(cfg.services), owner=(cfg.puid, cfg.pgid)
        )
        wirer = Wirer(cfg)
        try:
            step_results = wirer.execute()
        finally:
            wirer.close()
    items = [
        {
            "step": getattr(res, "name", str(res)),
            "ok": bool(getattr(res, "ok", False)),
            "detail": redact_text(str(getattr(res, "detail", "")), cfg)[:300],
        }
        for res in step_results
    ]
    ok = all(item["ok"] for item in items)
    _audit("rewire_stack", ok, f"{sum(1 for i in items if i['ok'])}/{len(items)} steps", cfg)
    return bound_json(
        redact_value(
            {"ok": ok, "project_dir": str(project_dir), "results": items},
            cfg,
        )
    )


def _tool_create_backup(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    _check_allowed_keys(args, {"project_dir", "filename", "live"})
    project_dir, cfg = _load_local_stack(args, ctx)
    live = _require_bool(args, "live", False)
    raw_name = args.get("filename")
    if raw_name is None:
        filename = sauvegarde.nom_par_defaut(cfg)
    elif isinstance(raw_name, str) and _SAFE_BACKUP_NAME_RE.fullmatch(raw_name.strip()):
        filename = raw_name.strip()
    else:
        raise ToolError(
            t("Nom de sauvegarde invalide (attendu : fichier .tar.gz simple)."),
            code="invalid_params",
        )
    backup_dir = project_dir / "backups"
    destination = (backup_dir / filename).resolve()
    if destination.parent != backup_dir.resolve():
        raise ToolError(t("Destination de sauvegarde refusee."), code="invalid_params")
    if cfg.data_root:
        try:
            destination.relative_to(Path(cfg.data_root).resolve())
        except ValueError:
            pass
        else:
            raise ToolError(
                t("La sauvegarde ne peut pas ecrire dans DATA_ROOT."),
                code="invalid_params",
            )
    with _with_operation_lock(ctx):
        backup_dir.mkdir(parents=True, exist_ok=True)
        rapport = sauvegarde.sauvegarder(
            cfg, project_dir, destination, live=live, strict=not live
        )
    _audit("create_backup", True, destination.name, cfg)
    return bound_json(
        redact_value(
            {
                "ok": True,
                "project_dir": str(project_dir),
                "archive": str(destination),
                "live": live,
                "files": len(getattr(rapport, "fichiers", []) or []),
                "volumes": list(getattr(rapport, "volumes", []) or []),
            },
            cfg,
        )
    )


def _tool_apply_update(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    from . import admin

    _check_allowed_keys(args, {"project_dir", "services", "targets", "wiring", "confirmation_token"})
    project_dir, cfg = _load_local_stack(args, ctx)
    services, targets, wiring = _parse_services_and_targets(args, cfg)
    token = _require_str(args, "confirmation_token")
    # Strict single-use verification BEFORE touching Docker or files.
    ctx.token_store.consume(
        token,
        project_dir=project_dir,
        services=services,
        targets=targets,
        wiring=wiring,
    )
    compose = Compose(project_dir, cfg.project_name)
    backup_dir = project_dir / "backups"
    archive = backup_dir / sauvegarde.nom_par_defaut(cfg)
    updated: dict[str, dict[str, Any]] = {}
    with _with_operation_lock(ctx):
        backup_dir.mkdir(parents=True, exist_ok=True)
        sauvegarde.sauvegarder(cfg, project_dir, archive, live=False, strict=True)
        sauvegarde.verifier_archive(archive, cfg, sauvegarde.volumes_du_projet(cfg))
        for sid in services:
            if sid == "gluetun":
                continue
            ok, message = admin.apply_update(cfg, compose, project_dir, sid, targets.get(sid))
            updated[sid] = {"ok": ok, "message": redact_text(message, cfg)[:300]}
            if not ok:
                _audit(f"apply_update:{sid}", False, message, cfg)
                return bound_json(
                    redact_value(
                        {
                            "ok": False,
                            "project_dir": str(project_dir),
                            "backup": str(archive),
                            "updated": updated,
                            "verified": None,
                        },
                        cfg,
                    )
                )
        if wiring:
            wirer = Wirer(cfg)
            try:
                wirer.execute()
            finally:
                wirer.close()
        verdict = update_operation.verify(cfg, project_dir, compose, services)
    ok = all(item["ok"] for item in updated.values()) and bool(verdict.get("ok", False))
    _audit("apply_update", ok, f"services={','.join(services)}", cfg)
    return bound_json(
        redact_value(
            {
                "ok": ok,
                "project_dir": str(project_dir),
                "backup": str(archive),
                "updated": updated,
                "verified": verdict,
            },
            cfg,
        )
    )


# -- registry ----------------------------------------------------------------


_PROJECT_DIR_PROP = {
    "type": "string",
    "description": "Path to the local PlugArr instance directory containing stack.yml.",
}

TOOLS: dict[str, ToolSpec] = {
    spec.name: spec
    for spec in (
        ToolSpec(
            name="list_instances",
            description=(
                "List registered local PlugArr instances and read-only metadata for remote "
                "instances (no secrets). In V1, execution tools target local instances only."
            ),
            input_schema={"type": "object", "properties": {}, "additionalProperties": False},
            read_only=True,
            destructive=False,
            idempotent=True,
            requires_docker=False,
            handler=_tool_list_instances,
        ),
        ToolSpec(
            name="get_status",
            description="Return Docker container status and health for each configured service.",
            input_schema={
                "type": "object",
                "properties": {"project_dir": _PROJECT_DIR_PROP},
                "additionalProperties": False,
            },
            read_only=True,
            destructive=False,
            idempotent=True,
            requires_docker=False,
            handler=_tool_get_status,
        ),
        ToolSpec(
            name="get_veille",
            description="Return read-only monitoring metrics: disks, download speeds, VPN egress, containers.",
            input_schema={
                "type": "object",
                "properties": {
                    "project_dir": _PROJECT_DIR_PROP,
                    "include_states": {"type": "boolean", "description": "Include live service API states."},
                },
                "additionalProperties": False,
            },
            read_only=True,
            destructive=False,
            idempotent=True,
            requires_docker=False,
            handler=_tool_get_veille,
        ),
        ToolSpec(
            name="run_doctor",
            description="Run a read-only diagnostic returning findings, redacted evidence, and remediations.",
            input_schema={
                "type": "object",
                "properties": {
                    "project_dir": _PROJECT_DIR_PROP,
                    "deep_hardlinks": {
                        "type": "boolean",
                        "description": "Sample existing hardlinks under DATA_ROOT (read-only).",
                    },
                },
                "additionalProperties": False,
            },
            read_only=True,
            destructive=False,
            idempotent=True,
            requires_docker=False,
            handler=_tool_run_doctor,
        ),
        ToolSpec(
            name="read_install_log",
            description="Read the tail of plugarr.log (double-redacted, max 200 lines and 12 KiB).",
            input_schema={
                "type": "object",
                "properties": {
                    "project_dir": _PROJECT_DIR_PROP,
                    "lines": {"type": "integer", "minimum": 1, "maximum": MAX_LOG_LINES},
                },
                "additionalProperties": False,
            },
            read_only=True,
            destructive=False,
            idempotent=True,
            requires_docker=False,
            handler=_tool_read_install_log,
        ),
        ToolSpec(
            name="get_service_logs",
            description=(
                "Read recent docker compose logs for a single configured service "
                "(double-redacted, max 200 lines and 12 KiB)."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "project_dir": _PROJECT_DIR_PROP,
                    "service": {"type": "string", "description": "Configured service ID."},
                    "tail": {"type": "integer", "minimum": 1, "maximum": MAX_LOG_LINES},
                },
                "required": ["service"],
                "additionalProperties": False,
            },
            read_only=True,
            destructive=False,
            idempotent=True,
            requires_docker=True,
            handler=_tool_get_service_logs,
        ),
        ToolSpec(
            name="check_connections",
            description="Test each *arr application link without modifying configuration.",
            input_schema={
                "type": "object",
                "properties": {"project_dir": _PROJECT_DIR_PROP},
                "additionalProperties": False,
            },
            read_only=True,
            destructive=False,
            idempotent=True,
            requires_docker=False,
            handler=_tool_check_connections,
        ),
        ToolSpec(
            name="check_updates",
            description="Check available container image updates and PlugArr release updates.",
            input_schema={
                "type": "object",
                "properties": {"project_dir": _PROJECT_DIR_PROP},
                "additionalProperties": False,
            },
            read_only=True,
            destructive=False,
            idempotent=True,
            requires_docker=False,
            handler=_tool_check_updates,
        ),
        ToolSpec(
            name="plan_update",
            description=(
                "Build a read-only update impact plan and issue a single-use confirmation_token "
                "(TTL 5 min) bound to the exact instance and services."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "project_dir": _PROJECT_DIR_PROP,
                    "services": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Services to update (defaults to all managed services).",
                    },
                    "targets": {
                        "type": "object",
                        "additionalProperties": {"type": "string"},
                        "description": "Optional mapping of service ID to target image tag.",
                    },
                    "wiring": {"type": "boolean", "description": "Replay wiring after update."},
                },
                "additionalProperties": False,
            },
            read_only=True,
            destructive=False,
            idempotent=True,
            requires_docker=False,
            handler=_tool_plan_update,
        ),
        ToolSpec(
            name="host_scan",
            description="Scan Docker for existing media stack containers (read-only, keys masked).",
            input_schema={
                "type": "object",
                "properties": {"include_stopped": {"type": "boolean"}},
                "additionalProperties": False,
            },
            read_only=True,
            destructive=False,
            idempotent=True,
            requires_docker=True,
            handler=_tool_host_scan,
        ),
        ToolSpec(
            name="list_templates",
            description="List available TRaSH quality templates for Recyclarr.",
            input_schema={
                "type": "object",
                "properties": {
                    "project_dir": _PROJECT_DIR_PROP,
                    "config_root": {"type": "string"},
                },
                "additionalProperties": False,
            },
            read_only=True,
            destructive=False,
            idempotent=True,
            requires_docker=False,
            handler=_tool_list_templates,
        ),
        ToolSpec(
            name="search_indexers",
            description="Search Prowlarr indexer definitions in the local stack (no credentials returned).",
            input_schema={
                "type": "object",
                "properties": {
                    "project_dir": _PROJECT_DIR_PROP,
                    "term": {"type": "string"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 50},
                },
                "required": ["term"],
                "additionalProperties": False,
            },
            read_only=True,
            destructive=False,
            idempotent=True,
            requires_docker=False,
            handler=_tool_search_indexers,
        ),
        ToolSpec(
            name="service_action",
            description="Start, stop, or restart a single configured Docker service.",
            input_schema={
                "type": "object",
                "properties": {
                    "project_dir": _PROJECT_DIR_PROP,
                    "service": {"type": "string"},
                    "action": {"type": "string", "enum": list(_SERVICE_ACTIONS)},
                },
                "required": ["service", "action"],
                "additionalProperties": False,
            },
            read_only=False,
            destructive=False,
            idempotent=False,
            requires_docker=True,
            handler=_tool_service_action,
        ),
        ToolSpec(
            name="repair_connection",
            description=(
                "Repair one broken *arr connection (refused for adopted services) "
                "and verify it immediately after."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "project_dir": _PROJECT_DIR_PROP,
                    "edge_id": {"type": "string"},
                },
                "required": ["edge_id"],
                "additionalProperties": False,
            },
            read_only=False,
            destructive=False,
            idempotent=True,
            requires_docker=False,
            handler=_tool_repair_connection,
        ),
        ToolSpec(
            name="rewire_stack",
            description=(
                "Replay idempotent *arr wiring to recover from an incomplete setup "
                "without overwriting stack.yml."
            ),
            input_schema={
                "type": "object",
                "properties": {"project_dir": _PROJECT_DIR_PROP},
                "additionalProperties": False,
            },
            read_only=False,
            destructive=False,
            idempotent=True,
            requires_docker=False,
            handler=_tool_rewire_stack,
        ),
        ToolSpec(
            name="create_backup",
            description="Create a configuration/volumes backup archive without touching DATA_ROOT.",
            input_schema={
                "type": "object",
                "properties": {
                    "project_dir": _PROJECT_DIR_PROP,
                    "filename": {"type": "string"},
                    "live": {"type": "boolean"},
                },
                "additionalProperties": False,
            },
            read_only=False,
            destructive=False,
            idempotent=False,
            requires_docker=True,
            handler=_tool_create_backup,
        ),
        ToolSpec(
            name="apply_update",
            description=(
                "Apply container updates after strict cold backup and integrity check. "
                "Requires a valid single-use confirmation_token from plan_update."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "project_dir": _PROJECT_DIR_PROP,
                    "services": {"type": "array", "items": {"type": "string"}},
                    "targets": {"type": "object", "additionalProperties": {"type": "string"}},
                    "wiring": {"type": "boolean"},
                    "confirmation_token": {"type": "string"},
                },
                "required": ["confirmation_token"],
                "additionalProperties": False,
            },
            read_only=False,
            destructive=True,
            idempotent=False,
            requires_docker=True,
            handler=_tool_apply_update,
        ),
    )
}


def is_tool_allowed(spec: ToolSpec, ctx: ToolContext) -> bool:
    if spec.requires_docker and not ctx.has_docker:
        return False
    return spec.read_only or not ctx.effective_read_only


def list_tools(ctx: ToolContext) -> list[ToolSpec]:
    """Return tools available under `ctx` (read-only and Docker availability enforced)."""
    return [spec for spec in TOOLS.values() if is_tool_allowed(spec, ctx)]


def call_tool(name: str, arguments: dict[str, Any] | None, ctx: ToolContext) -> dict[str, Any]:
    """Validate availability and execute a tool, returning a redacted JSON-safe dict."""
    spec = TOOLS.get(name)
    if spec is None:
        raise ToolError(t("Outil inconnu : {nom}", nom=name), code="unknown_tool")
    if spec.requires_docker and not ctx.has_docker:
        raise ToolError(
            t("Outil indisponible sans Docker : {nom}", nom=name),
            code="docker_unavailable",
        )
    if not spec.read_only and ctx.effective_read_only:
        raise ToolError(
            t("Outil d'ecriture desactive en mode lecture seule : {nom}", nom=name),
            code="read_only",
        )
    if arguments is None:
        args: dict[str, Any] = {}
    elif isinstance(arguments, dict):
        args = arguments
    else:
        raise ToolError(t("Les arguments doivent etre un objet JSON."), code="invalid_params")
    return spec.handler(args, ctx)
