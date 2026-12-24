"""Shared HTTP route dispatch for `/api/ai/*` across admin, veille, and gestionnaire.

All callers must authenticate the request BEFORE invoking these helpers.
Body limits are route-specific so chat payloads can exceed the console's 16 KiB
default without raising limits on unrelated routes.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Any

from . import ai_client, ai_tools, ai_vault
from .ai_tools import ToolContext
from .i18n import t

GET_ROUTES = frozenset({"/api/ai/config", "/api/ai/diagnostic-bundle"})
POST_ROUTES = frozenset(
    {"/api/ai/config", "/api/ai/test", "/api/ai/chat", "/api/ai/approve", "/api/ai/reset"}
)

BODY_LIMITS: dict[str, int] = {
    "/api/ai/config": 64 * 1024,
    "/api/ai/chat": 128 * 1024,
    "/api/ai/approve": 16 * 1024,
    "/api/ai/test": 4 * 1024,
    "/api/ai/reset": 4 * 1024,
}


def body_limit(route: str) -> int:
    return BODY_LIMITS.get(route, 16 * 1024)


def handle_get(route: str, ctx: ToolContext) -> tuple[HTTPStatus, dict[str, Any]]:
    if route == "/api/ai/config":
        data = ai_vault.public_config()
        data["local_servers"] = ai_client.detect_local_servers()
        data["read_only"] = ctx.effective_read_only
        data["docker_available"] = ctx.has_docker
        return HTTPStatus.OK, data
    if route == "/api/ai/diagnostic-bundle":
        return HTTPStatus.OK, ai_client.build_diagnostic_bundle(ctx)
    return HTTPStatus.NOT_FOUND, {"error": t("Route IA inconnue.")}


def handle_post(
    route: str,
    payload: dict[str, Any],
    service: ai_client.AssistantService,
    ctx: ToolContext,
) -> tuple[HTTPStatus, dict[str, Any]]:
    try:
        if route == "/api/ai/config":
            provider = payload.get("provider", ai_vault.load_config().provider)
            model = payload.get("model", "")
            base_url = payload.get("base_url", "")
            try:
                cfg = ai_vault.save_config(
                    provider=str(provider),
                    model=str(model or ""),
                    base_url=str(base_url or ""),
                )
            except ValueError as exc:
                return HTTPStatus.BAD_REQUEST, {"error": str(exc)}
            if payload.get("clear_key") is True:
                ai_vault.delete_api_key()
            elif "api_key" in payload and payload["api_key"] is not None:
                api_key = str(payload["api_key"])
                if api_key.strip():
                    ai_vault.save_api_key(api_key)
            data = ai_vault.public_config(cfg)
            data["local_servers"] = ai_client.detect_local_servers()
            data["read_only"] = ctx.effective_read_only
            data["docker_available"] = ctx.has_docker
            return HTTPStatus.OK, data

        if route == "/api/ai/test":
            return HTTPStatus.OK, service.test_connection()

        if route == "/api/ai/chat":
            message = str(payload.get("message") or "")
            conv_id = payload.get("conversation_id")
            result = service.chat(
                message,
                ctx,
                conversation_id=str(conv_id) if isinstance(conv_id, str) and conv_id else None,
            )
            return HTTPStatus.OK, result

        if route == "/api/ai/approve":
            if ctx.effective_read_only:
                return HTTPStatus.FORBIDDEN, {
                    "error": t("Actions refusees en mode lecture seule.")
                }
            approval_id = str(payload.get("approval_id") or "").strip()
            if not approval_id:
                return HTTPStatus.BAD_REQUEST, {"error": t("approval_id manquant.")}
            approved = payload.get("approved")
            if not isinstance(approved, bool):
                return HTTPStatus.BAD_REQUEST, {"error": t("approved doit etre un booleen.")}
            return HTTPStatus.OK, service.approve_action(approval_id, approved, ctx)

        if route == "/api/ai/reset":
            conv_id = payload.get("conversation_id")
            service.reset(str(conv_id) if isinstance(conv_id, str) and conv_id else None)
            return HTTPStatus.OK, {"ok": True}

    except ai_client.AIClientError as exc:
        status = HTTPStatus(exc.status_code) if exc.status_code in HTTPStatus._value2member_map_ else HTTPStatus.BAD_GATEWAY
        return status, {"error": ai_tools.redact_text(str(exc)), "code": exc.code}

    return HTTPStatus.NOT_FOUND, {"error": t("Route IA inconnue.")}
