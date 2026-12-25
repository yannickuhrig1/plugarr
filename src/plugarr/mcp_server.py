"""Pure-stdlib MCP server (JSON-RPC 2.0) over `stdio`.

Targets MCP specification revision `2025-03-26`.
`MCPServer.handle_message(msg)` is intentionally transport-agnostic so PR 4 can
reuse the exact same handler on the optional Streamable HTTP `/mcp` endpoint.
"""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO

from . import __version__, ai_tools
from .ai_tools import ToolContext, ToolError
from .i18n import t

PROTOCOL_VERSION = "2025-03-26"
SERVER_NAME = "plugarr"

JSONRPC_PARSE_ERROR = -32700
JSONRPC_INVALID_REQUEST = -32600
JSONRPC_METHOD_NOT_FOUND = -32601
JSONRPC_INVALID_PARAMS = -32602
JSONRPC_INTERNAL_ERROR = -32603

PROMPTS: dict[str, dict[str, Any]] = {
    "diagnose_crash": {
        "name": "diagnose_crash",
        "description": "Diagnose a failed PlugArr installation or wiring step using redacted logs and checks.",
        "arguments": [
            {
                "name": "project_dir",
                "description": "Optional path to the local PlugArr instance directory.",
                "required": False,
            }
        ],
        "template": (
            "Diagnose why PlugArr failed{target}. Start by calling `read_install_log`, "
            "`run_doctor`, and `check_connections`. Summarize the root cause with concrete "
            "evidence, and propose safe targeted recovery steps (`rewire_stack`, "
            "`repair_connection`, or `service_action`) before executing any change."
        ),
    },
    "health_check": {
        "name": "health_check",
        "description": "Run a full read-only health report of the PlugArr stack.",
        "arguments": [
            {
                "name": "project_dir",
                "description": "Optional path to the local PlugArr instance directory.",
                "required": False,
            }
        ],
        "template": (
            "Run a complete health check{target} using `get_status`, `get_veille`, "
            "`run_doctor`, and `check_connections`. Report VPN status, storage/hardlinks, "
            "container health, and broken links with prioritized recommendations."
        ),
    },
    "safe_update": {
        "name": "safe_update",
        "description": "Check, plan, and safely apply updates after explicit user confirmation.",
        "arguments": [
            {
                "name": "project_dir",
                "description": "Optional path to the local PlugArr instance directory.",
                "required": False,
            }
        ],
        "template": (
            "Safely check updates{target}. Call `check_updates`, then `plan_update` to "
            "show the exact impact plan (backup, affected containers, downtime, rollback). "
            "Stop and wait for explicit user approval before calling `apply_update` with "
            "the single-use `confirmation_token`."
        ),
    },
}


def _error_response(msg_id: Any, code: int, message: str) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {"code": code, "message": ai_tools.redact_text(message)},
    }


def _result_response(msg_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


class MCPServer:
    """Transport-agnostic JSON-RPC 2.0 handler for PlugArr's MCP interface."""

    def __init__(self, ctx: ToolContext) -> None:
        self.ctx = ctx

    def handle_message(self, message: Any) -> dict[str, Any] | None:
        """Process one decoded JSON-RPC message. Returns `None` for notifications."""
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            return _error_response(None, JSONRPC_INVALID_REQUEST, "Invalid JSON-RPC 2.0 request.")
        method = message.get("method")
        if not isinstance(method, str) or not method:
            return _error_response(
                message.get("id"), JSONRPC_INVALID_REQUEST, "Missing or invalid method."
            )
        has_id = "id" in message
        msg_id = message.get("id")
        params = message.get("params")
        if params is None:
            params = {}
        elif not isinstance(params, dict):
            return (
                _error_response(msg_id, JSONRPC_INVALID_PARAMS, "params must be an object.")
                if has_id
                else None
            )

        # Notifications carry no id and expect no reply.
        if not has_id or method.startswith("notifications/"):
            return None

        try:
            result = self._dispatch(method, params)
        except _MethodNotFound as exc:
            return _error_response(msg_id, JSONRPC_METHOD_NOT_FOUND, str(exc))
        except _InvalidParams as exc:
            return _error_response(msg_id, JSONRPC_INVALID_PARAMS, str(exc))
        except Exception as exc:  # noqa: BLE001 - never leak raw tracebacks over RPC
            return _error_response(
                msg_id, JSONRPC_INTERNAL_ERROR, f"Internal error: {type(exc).__name__}"
            )
        return _result_response(msg_id, result)

    def _dispatch(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        if method == "initialize":
            return {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {
                    "tools": {"listChanged": False},
                    "prompts": {"listChanged": False},
                    "resources": {"listChanged": False},
                },
                "serverInfo": {"name": SERVER_NAME, "version": __version__},
            }
        if method == "ping":
            return {}
        if method == "tools/list":
            return {"tools": [spec.mcp_definition() for spec in ai_tools.list_tools(self.ctx)]}
        if method == "tools/call":
            return self._call_tool(params)
        if method == "prompts/list":
            return {
                "prompts": [
                    {
                        "name": p["name"],
                        "description": p["description"],
                        "arguments": p["arguments"],
                    }
                    for p in PROMPTS.values()
                ]
            }
        if method == "prompts/get":
            return self._get_prompt(params)
        if method == "resources/list":
            return {"resources": []}
        raise _MethodNotFound(f"Method not found: {method}")

    def _call_tool(self, params: dict[str, Any]) -> dict[str, Any]:
        name = params.get("name")
        if not isinstance(name, str) or not name:
            raise _InvalidParams("tools/call requires a string 'name'.")
        arguments = params.get("arguments")
        if arguments is not None and not isinstance(arguments, dict):
            raise _InvalidParams("tools/call 'arguments' must be an object.")
        try:
            payload = ai_tools.call_tool(name, arguments, self.ctx)
        except ToolError as exc:
            error_payload = {"error": ai_tools.redact_text(str(exc)), "code": exc.code}
            return {
                "content": [
                    {"type": "text", "text": json.dumps(error_payload, ensure_ascii=False)}
                ],
                "isError": True,
            }
        except Exception as exc:  # noqa: BLE001 - keep secrets out of MCP responses
            error_payload = {
                "error": ai_tools.redact_text(
                    t("Erreur interne lors de l'execution de l'outil ({type}).", type=type(exc).__name__)
                ),
                "code": "internal_error",
            }
            return {
                "content": [
                    {"type": "text", "text": json.dumps(error_payload, ensure_ascii=False)}
                ],
                "isError": True,
            }
        return {
            "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
            "isError": False,
        }

    def _get_prompt(self, params: dict[str, Any]) -> dict[str, Any]:
        name = params.get("name")
        if not isinstance(name, str) or name not in PROMPTS:
            raise _InvalidParams(f"Unknown prompt: {name!r}")
        prompt = PROMPTS[name]
        raw_args = params.get("arguments") or {}
        if not isinstance(raw_args, dict):
            raise _InvalidParams("prompts/get 'arguments' must be an object.")
        project_dir = raw_args.get("project_dir")
        if not project_dir and self.ctx.project_dir is not None:
            project_dir = str(self.ctx.project_dir)
        target = f" for `{project_dir}`" if isinstance(project_dir, str) and project_dir.strip() else ""
        return {
            "description": prompt["description"],
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": prompt["template"].format(target=target),
                    },
                }
            ],
        }


class _MethodNotFound(Exception):
    pass


class _InvalidParams(Exception):
    pass


def run_stdio(
    ctx: ToolContext,
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
) -> int:
    """Serve newline-delimited JSON-RPC 2.0 MCP messages on stdio."""
    reader = stdin if stdin is not None else sys.stdin
    writer = stdout if stdout is not None else sys.stdout
    server = MCPServer(ctx)
    for line in reader:
        stripped = line.strip()
        if not stripped:
            continue
        try:
            decoded = json.loads(stripped)
        except json.JSONDecodeError:
            response = _error_response(None, JSONRPC_PARSE_ERROR, "Parse error.")
            writer.write(json.dumps(response, ensure_ascii=False) + "\n")
            writer.flush()
            continue
        response = server.handle_message(decoded)
        if response is not None:
            writer.write(json.dumps(response, ensure_ascii=False) + "\n")
            writer.flush()
    return 0
