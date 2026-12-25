"""Embedded AI client on `httpx` with OpenAI-compatible and Anthropic adapters.

Safety invariants:
- Zero new dependencies (`httpx` + Python stdlib only).
- API keys never appear in exceptions, logs, or returned payloads.
- Reuses `plugarr.ai_tools` exclusively; read-only contexts never expose
  mutating tools to the LLM.
- Automatic tool execution is strictly restricted to `read_only=True` tools.
- Every mutating tool pauses the agent loop and returns a structured
  `pending_action` requiring explicit user approval via `approve_action(...)`.
- Server-side conversation and pending-approval state is thread-safe and bounded.
"""

from __future__ import annotations

import json
import platform
import secrets
import threading
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from . import __version__, ai_tools, ai_vault, journal
from .ai_tools import ToolContext, ToolError
from .ai_vault import AIConfig
from .i18n import t

MAX_TURNS = 8
MAX_CONVERSATIONS = 20
CONVERSATION_TTL_SECONDS = 3600.0
MAX_MESSAGES_PER_CONV = 40
HTTP_TIMEOUT_SECONDS = 45.0
LOCAL_PROBE_TIMEOUT_SECONDS = 0.5
ANTHROPIC_VERSION = "2023-06-01"

SYSTEM_PROMPT = (
    "You are PlugArr's embedded maintenance assistant. "
    "Use read-only tools first to gather evidence before drawing conclusions. "
    "Never ask users to paste API keys or passwords. "
    "For updates, call `plan_update` first and wait for user approval before `apply_update`. "
    "Be concise, clear, and explain concrete findings and next steps."
)


class AIClientError(RuntimeError):
    """User-safe error from an LLM provider call (never contains raw API keys)."""

    def __init__(self, message: str, *, code: str = "ai_error", status_code: int = 502) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def _scrub_key(text: str, api_key: str) -> str:
    cleaned = ai_tools.redact_text(text)
    if api_key and len(api_key) >= 4:
        cleaned = cleaned.replace(api_key, "<cle-ia-masquee>")
    return cleaned


def _http_error(response: httpx.Response, api_key: str) -> AIClientError:
    status = response.status_code
    if status == 401 or status == 403:
        return AIClientError(
            t("Cle API IA refusee ou invalide (HTTP {code}).", code=status),
            code="auth_error",
            status_code=401,
        )
    if status == 429:
        return AIClientError(
            t("Limite de requetes du fournisseur IA atteinte (HTTP 429). Reessayez plus tard."),
            code="rate_limited",
            status_code=429,
        )
    return AIClientError(
        _scrub_key(
            t("Le fournisseur IA a repondu HTTP {code}.", code=status),
            api_key,
        ),
        code="provider_error",
        status_code=502,
    )


def detect_local_servers(
    *,
    timeout: float = LOCAL_PROBE_TIMEOUT_SECONDS,
    client: httpx.Client | None = None,
) -> list[dict[str, Any]]:
    """Quick, non-blocking probe for local Ollama and LM Studio servers."""
    detected: list[dict[str, Any]] = []
    probes = (
        ("ollama", "Ollama", "http://127.0.0.1:11434/api/tags", "http://127.0.0.1:11434/v1"),
        ("lmstudio", "LM Studio", "http://127.0.0.1:1234/v1/models", "http://127.0.0.1:1234/v1"),
    )
    own_client = client is None
    http = client if client is not None else httpx.Client(timeout=timeout)
    try:
        for pid, label, probe_url, base_url in probes:
            try:
                resp = http.get(probe_url, timeout=timeout)
                if resp.status_code != 200:
                    continue
                data = resp.json()
            except (httpx.HTTPError, ValueError):
                continue
            models: list[str] = []
            if pid == "ollama" and isinstance(data, dict):
                models = [
                    str(m["name"])
                    for m in data.get("models", [])
                    if isinstance(m, dict) and m.get("name")
                ]
            elif isinstance(data, dict):
                models = [
                    str(m["id"])
                    for m in data.get("data", [])
                    if isinstance(m, dict) and m.get("id")
                ]
            detected.append(
                {
                    "id": pid,
                    "label": label,
                    "base_url": base_url,
                    "models": models[:20],
                }
            )
    finally:
        if own_client:
            http.close()
    return detected


def _openai_tools(specs: list[ai_tools.ToolSpec]) -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": spec.name,
                "description": spec.description,
                "parameters": spec.input_schema,
            },
        }
        for spec in specs
    ]


def _anthropic_tools(specs: list[ai_tools.ToolSpec]) -> list[dict[str, Any]]:
    return [
        {
            "name": spec.name,
            "description": spec.description,
            "input_schema": spec.input_schema,
        }
        for spec in specs
    ]


def _call_openai(
    cfg: AIConfig,
    api_key: str,
    messages: list[dict[str, Any]],
    tools: list[ai_tools.ToolSpec],
    *,
    client: httpx.Client | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    url = f"{cfg.effective_base_url}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    body: dict[str, Any] = {
        "model": cfg.effective_model,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}, *messages],
    }
    if tools:
        body["tools"] = _openai_tools(tools)

    own_client = client is None
    http = client if client is not None else httpx.Client(timeout=HTTP_TIMEOUT_SECONDS)
    try:
        resp = http.post(url, headers=headers, json=body, timeout=HTTP_TIMEOUT_SECONDS)
    except httpx.TimeoutException as exc:
        raise AIClientError(
            t("Delai depasse lors de l'appel au fournisseur IA."),
            code="timeout",
            status_code=504,
        ) from exc
    except httpx.HTTPError as exc:
        raise AIClientError(
            _scrub_key(
                t("Erreur reseau vers le fournisseur IA ({type}).", type=type(exc).__name__),
                api_key,
            ),
            code="network_error",
            status_code=502,
        ) from exc
    finally:
        if own_client:
            http.close()

    if resp.status_code >= 400:
        raise _http_error(resp, api_key)
    try:
        data = resp.json()
        choice = data["choices"][0]["message"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise AIClientError(
            t("Reponse inattendue du fournisseur IA."),
            code="invalid_response",
            status_code=502,
        ) from exc

    text = str(choice.get("content") or "")
    tool_calls: list[dict[str, Any]] = []
    for raw_call in choice.get("tool_calls") or []:
        if not isinstance(raw_call, dict):
            continue
        fn = raw_call.get("function") or {}
        raw_args = fn.get("arguments")
        if isinstance(raw_args, str):
            try:
                parsed_args = json.loads(raw_args) if raw_args.strip() else {}
            except json.JSONDecodeError:
                parsed_args = {}
        elif isinstance(raw_args, dict):
            parsed_args = raw_args
        else:
            parsed_args = {}
        tool_calls.append(
            {
                "id": str(raw_call.get("id") or f"call_{secrets.token_hex(6)}"),
                "name": str(fn.get("name") or ""),
                "arguments": parsed_args if isinstance(parsed_args, dict) else {},
            }
        )
    return _scrub_key(text, api_key), tool_calls


def _call_anthropic(
    cfg: AIConfig,
    api_key: str,
    messages: list[dict[str, Any]],
    tools: list[ai_tools.ToolSpec],
    *,
    client: httpx.Client | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    url = f"{cfg.effective_base_url}/v1/messages"
    headers = {
        "Content-Type": "application/json",
        "anthropic-version": ANTHROPIC_VERSION,
        "x-api-key": api_key,
    }
    body: dict[str, Any] = {
        "model": cfg.effective_model,
        "max_tokens": 1024,
        "system": SYSTEM_PROMPT,
        "messages": messages,
    }
    if tools:
        body["tools"] = _anthropic_tools(tools)

    own_client = client is None
    http = client if client is not None else httpx.Client(timeout=HTTP_TIMEOUT_SECONDS)
    try:
        resp = http.post(url, headers=headers, json=body, timeout=HTTP_TIMEOUT_SECONDS)
    except httpx.TimeoutException as exc:
        raise AIClientError(
            t("Delai depasse lors de l'appel au fournisseur IA."),
            code="timeout",
            status_code=504,
        ) from exc
    except httpx.HTTPError as exc:
        raise AIClientError(
            _scrub_key(
                t("Erreur reseau vers le fournisseur IA ({type}).", type=type(exc).__name__),
                api_key,
            ),
            code="network_error",
            status_code=502,
        ) from exc
    finally:
        if own_client:
            http.close()

    if resp.status_code >= 400:
        raise _http_error(resp, api_key)
    try:
        data = resp.json()
        blocks = data["content"]
    except (ValueError, KeyError, TypeError) as exc:
        raise AIClientError(
            t("Reponse inattendue du fournisseur IA."),
            code="invalid_response",
            status_code=502,
        ) from exc

    text_parts: list[str] = []
    tool_calls: list[dict[str, Any]] = []
    for block in blocks if isinstance(blocks, list) else []:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "text":
            text_parts.append(str(block.get("text") or ""))
        elif block.get("type") == "tool_use":
            args = block.get("input")
            tool_calls.append(
                {
                    "id": str(block.get("id") or f"toolu_{secrets.token_hex(6)}"),
                    "name": str(block.get("name") or ""),
                    "arguments": args if isinstance(args, dict) else {},
                }
            )
    return _scrub_key("\n".join(text_parts), api_key), tool_calls


def _invoke_provider(
    cfg: AIConfig,
    api_key: str,
    adapter_messages: list[dict[str, Any]],
    tools: list[ai_tools.ToolSpec],
    *,
    client: httpx.Client | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    if cfg.requires_key and not api_key:
        raise AIClientError(
            t("Aucune cle API IA configuree."),
            code="not_configured",
            status_code=400,
        )
    if cfg.preset["adapter"] == "anthropic":
        return _call_anthropic(cfg, api_key, adapter_messages, tools, client=client)
    return _call_openai(cfg, api_key, adapter_messages, tools, client=client)


def _format_impact(tool: str, arguments: dict[str, Any]) -> str:
    if tool == "service_action":
        return t(
            "Action {action} sur le service {service}.",
            action=str(arguments.get("action") or ""),
            service=str(arguments.get("service") or ""),
        )
    if tool == "repair_connection":
        return t(
            "Reapplique le cablage de la liaison {edge} puis verifie son fonctionnement.",
            edge=str(arguments.get("edge_id") or ""),
        )
    if tool == "rewire_stack":
        return t("Rejoue le cablage idempotent de la stack sans ecraser stack.yml.")
    if tool == "create_backup":
        return t("Cree une archive de sauvegarde (sans toucher DATA_ROOT).")
    if tool == "apply_update":
        services = ", ".join(str(s) for s in (arguments.get("services") or [])) or "stack"
        return t(
            "Sauvegarde a froid, verification d'integrite et mise a jour de : {services}.",
            services=services,
        )
    return t("Execution de l'outil {outil}.", outil=tool)


def _format_assistant_turn_for_adapter(
    adapter: str, text: str, tool_calls: list[dict[str, Any]]
) -> dict[str, Any]:
    if adapter == "anthropic":
        content: list[dict[str, Any]] = []
        if text:
            content.append({"type": "text", "text": text})
        for call in tool_calls:
            content.append(
                {
                    "type": "tool_use",
                    "id": call["id"],
                    "name": call["name"],
                    "input": call["arguments"],
                }
            )
        return {"role": "assistant", "content": content}
    msg: dict[str, Any] = {"role": "assistant", "content": text or ""}
    if tool_calls:
        msg["tool_calls"] = [
            {
                "id": call["id"],
                "type": "function",
                "function": {
                    "name": call["name"],
                    "arguments": json.dumps(call["arguments"], ensure_ascii=False),
                },
            }
            for call in tool_calls
        ]
    return msg


def _append_tool_result(
    adapter: str,
    messages: list[dict[str, Any]],
    call_id: str,
    tool_name: str,
    result_payload: dict[str, Any],
) -> None:
    serialized = json.dumps(result_payload, ensure_ascii=False)
    if adapter == "anthropic":
        block = {
            "type": "tool_result",
            "tool_use_id": call_id,
            "content": serialized,
        }
        if (
            messages
            and messages[-1].get("role") == "user"
            and isinstance(messages[-1].get("content"), list)
        ):
            messages[-1]["content"].append(block)
        else:
            messages.append({"role": "user", "content": [block]})
    else:
        messages.append(
            {
                "role": "tool",
                "tool_call_id": call_id,
                "name": tool_name,
                "content": serialized,
            }
        )


def _trim_messages(messages: list[dict[str, Any]]) -> None:
    if len(messages) > MAX_MESSAGES_PER_CONV:
        del messages[: len(messages) - MAX_MESSAGES_PER_CONV]


@dataclass
class _PendingApproval:
    approval_id: str
    conversation_id: str
    adapter: str
    call_id: str
    tool: str
    arguments: dict[str, Any]
    remaining_calls: list[dict[str, Any]]
    impact: str
    created_at: float


@dataclass
class _Conversation:
    conversation_id: str
    adapter: str
    messages: list[dict[str, Any]] = field(default_factory=list)
    updated_at: float = field(default_factory=time.monotonic)


class AssistantService:
    """Thread-safe embedded AI orchestrator with mandatory human approval."""

    def __init__(
        self,
        *,
        clock=time.monotonic,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._clock = clock
        self._http_client = http_client
        self._lock = threading.Lock()
        self._conversations: dict[str, _Conversation] = {}
        self._pending: dict[str, _PendingApproval] = {}

    def _prune_locked(self, now: float) -> None:
        stale = [
            cid
            for cid, conv in self._conversations.items()
            if now - conv.updated_at > CONVERSATION_TTL_SECONDS
        ]
        for cid in stale:
            self._conversations.pop(cid, None)
        while len(self._conversations) > MAX_CONVERSATIONS:
            oldest_cid = min(self._conversations, key=lambda c: self._conversations[c].updated_at)
            self._conversations.pop(oldest_cid, None)
        expired_approvals = [
            aid
            for aid, item in self._pending.items()
            if item.conversation_id not in self._conversations
            or now - item.created_at > CONVERSATION_TTL_SECONDS
        ]
        for aid in expired_approvals:
            self._pending.pop(aid, None)

    def _get_or_create_conv(self, conversation_id: str | None, adapter: str) -> _Conversation:
        now = self._clock()
        with self._lock:
            self._prune_locked(now)
            if conversation_id and conversation_id in self._conversations:
                conv = self._conversations[conversation_id]
                if conv.adapter != adapter:
                    # Reset adapter message shape when provider family changes.
                    conv.adapter = adapter
                    conv.messages.clear()
                conv.updated_at = now
                return conv
            cid = conversation_id or secrets.token_urlsafe(12)
            conv = _Conversation(conversation_id=cid, adapter=adapter, updated_at=now)
            self._conversations[cid] = conv
            return conv

    def reset(self, conversation_id: str | None = None) -> None:
        with self._lock:
            if conversation_id:
                self._conversations.pop(conversation_id, None)
                for aid in [k for k, v in self._pending.items() if v.conversation_id == conversation_id]:
                    self._pending.pop(aid, None)
            else:
                self._conversations.clear()
                self._pending.clear()

    def test_connection(self) -> dict[str, Any]:
        cfg = ai_vault.load_config()
        api_key = "" if not cfg.requires_key else ai_vault.get_api_key()
        text, _calls = _invoke_provider(
            cfg,
            api_key,
            [{"role": "user", "content": "Reply with OK only."}],
            [],
            client=self._http_client,
        )
        return {
            "ok": True,
            "provider": cfg.provider,
            "model": cfg.effective_model,
            "reply": text[:120],
        }

    def chat(
        self,
        message: str,
        ctx: ToolContext,
        *,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        prompt = str(message or "").strip()
        if not prompt:
            raise AIClientError(t("Le message est vide."), code="invalid_params", status_code=400)
        cfg = ai_vault.load_config()
        api_key = "" if not cfg.requires_key else ai_vault.get_api_key()
        adapter = cfg.preset["adapter"]
        conv = self._get_or_create_conv(conversation_id, adapter)
        with self._lock:
            conv.messages.append({"role": "user", "content": prompt})
            _trim_messages(conv.messages)
            conv.updated_at = self._clock()
        return self._run_loop(conv, cfg, api_key, ctx, steps=[], remaining_calls=[])

    def approve_action(
        self,
        approval_id: str,
        approved: bool,
        ctx: ToolContext,
    ) -> dict[str, Any]:
        if ctx.effective_read_only:
            raise AIClientError(
                t("Actions refusees en mode lecture seule."),
                code="read_only",
                status_code=403,
            )
        with self._lock:
            pending = self._pending.pop(approval_id, None)
            if pending is None:
                raise AIClientError(
                    t("Demande d'approbation introuvable ou deja traitee."),
                    code="approval_not_found",
                    status_code=404,
                )
            conv = self._conversations.get(pending.conversation_id)
            if conv is None:
                raise AIClientError(
                    t("Conversation expiree."),
                    code="conversation_expired",
                    status_code=404,
                )

        steps: list[dict[str, Any]] = []
        if approved:
            try:
                result = ai_tools.call_tool(pending.tool, pending.arguments, ctx)
                steps.append({"tool": pending.tool, "read_only": False, "ok": True})
            except ToolError as exc:
                result = {"error": str(exc), "code": exc.code}
                steps.append({"tool": pending.tool, "read_only": False, "ok": False})
        else:
            result = {"cancelled_by_user": True, "tool": pending.tool}
            steps.append({"tool": pending.tool, "read_only": False, "cancelled": True})

        with self._lock:
            _append_tool_result(conv.adapter, conv.messages, pending.call_id, pending.tool, result)
            _trim_messages(conv.messages)
            conv.updated_at = self._clock()

        cfg = ai_vault.load_config()
        api_key = "" if not cfg.requires_key else ai_vault.get_api_key()
        return self._run_loop(
            conv, cfg, api_key, ctx, steps=steps, remaining_calls=pending.remaining_calls
        )

    def _run_loop(
        self,
        conv: _Conversation,
        cfg: AIConfig,
        api_key: str,
        ctx: ToolContext,
        *,
        steps: list[dict[str, Any]],
        remaining_calls: list[dict[str, Any]],
    ) -> dict[str, Any]:
        allowed_tools = ai_tools.list_tools(ctx)
        by_name = {spec.name: spec for spec in allowed_tools}
        adapter = conv.adapter

        for _turn in range(MAX_TURNS):
            if remaining_calls:
                calls = list(remaining_calls)
                remaining_calls = []
                assistant_text = ""
            else:
                with self._lock:
                    snapshot = json.loads(json.dumps(conv.messages))
                assistant_text, calls = _invoke_provider(
                    cfg, api_key, snapshot, allowed_tools, client=self._http_client
                )
                with self._lock:
                    conv.messages.append(
                        _format_assistant_turn_for_adapter(adapter, assistant_text, calls)
                    )
                    _trim_messages(conv.messages)
                    conv.updated_at = self._clock()
                if not calls:
                    return {
                        "status": "completed",
                        "conversation_id": conv.conversation_id,
                        "assistant": assistant_text,
                        "steps": steps,
                        "pending_action": None,
                    }

            for idx, call in enumerate(calls):
                name = call["name"]
                args = call["arguments"]
                spec = by_name.get(name)
                if spec is None:
                    result = {"error": f"Tool not allowed: {name}", "code": "tool_not_allowed"}
                    steps.append({"tool": name, "ok": False})
                    with self._lock:
                        _append_tool_result(adapter, conv.messages, call["id"], name, result)
                    continue

                if not spec.read_only:
                    approval_id = secrets.token_urlsafe(16)
                    impact = _format_impact(name, args)
                    pending = _PendingApproval(
                        approval_id=approval_id,
                        conversation_id=conv.conversation_id,
                        adapter=adapter,
                        call_id=call["id"],
                        tool=name,
                        arguments=args,
                        remaining_calls=calls[idx + 1 :],
                        impact=impact,
                        created_at=self._clock(),
                    )
                    with self._lock:
                        self._pending[approval_id] = pending
                        conv.updated_at = self._clock()
                    return {
                        "status": "approval_required",
                        "conversation_id": conv.conversation_id,
                        "assistant": assistant_text,
                        "steps": steps,
                        "pending_action": {
                            "approval_id": approval_id,
                            "tool": name,
                            "arguments": ai_tools.redact_value(args),
                            "impact": impact,
                            "destructive": spec.destructive,
                        },
                    }

                try:
                    result = ai_tools.call_tool(name, args, ctx)
                    steps.append({"tool": name, "read_only": True, "ok": True})
                except ToolError as exc:
                    result = {"error": str(exc), "code": exc.code}
                    steps.append({"tool": name, "read_only": True, "ok": False})
                with self._lock:
                    _append_tool_result(adapter, conv.messages, call["id"], name, result)
                    _trim_messages(conv.messages)

        return {
            "status": "max_turns_reached",
            "conversation_id": conv.conversation_id,
            "assistant": t("Nombre maximal d'etapes atteint sans reponse finale."),
            "steps": steps,
            "pending_action": None,
        }


def build_diagnostic_bundle(ctx: ToolContext) -> dict[str, Any]:
    """Build a double-redacted Markdown diagnostic report for copy-paste fallback."""
    sections = [
        "# Diagnostic PlugArr",
        "",
        f"- Version PlugArr : `{__version__}`",
        f"- OS : `{platform.system()} {platform.release()}`",
        f"- Mode lecture seule : `{ctx.effective_read_only}`",
        f"- Docker disponible : `{ctx.has_docker}`",
    ]
    doctor_ok = False
    try:
        doctor = ai_tools.call_tool("run_doctor", {}, ctx)
        doctor_ok = True
        findings = doctor.get("findings") or []
        sections.extend(["", "## Constats diagnostic"])
        if not findings:
            sections.append("- Aucun constat d'anomalie signale.")
        else:
            for item in findings[:20]:
                title = str(item.get("title") or item.get("kind") or "constat")
                severity = str(item.get("severity") or "info")
                detail = str(item.get("summary") or item.get("detail") or "")
                sections.append(f"- **[{severity}] {title}** : {detail}")
    except ToolError as exc:
        sections.extend(["", "## Diagnostic", f"- Indisponible : {exc}"])

    try:
        log_data = ai_tools.call_tool("read_install_log", {"lines": 100}, ctx)
        content = str(log_data.get("content") or "").strip()
        if content:
            trimmed, truncated = ai_tools.truncate_text(content, max_lines=100, max_bytes=8192)
            sections.extend(["", "## Extrait plugarr.log (caviarde)", "```text", trimmed, "```"])
            if truncated:
                sections.append("_Extrait tronque pour rester concis._")
    except ToolError:
        pass

    markdown = ai_tools.redact_text("\n".join(sections))
    # Scrub any active AI API key just in case it ever showed up in an error string.
    try:
        active_key = ai_vault.get_api_key()
    except Exception:  # noqa: BLE001
        active_key = ""
    markdown = _scrub_key(markdown, active_key)
    journal.LOGGER.info("ai diagnostic bundle generated doctor_ok=%s", doctor_ok)
    return {
        "markdown": markdown,
        "bytes": len(markdown.encode("utf-8")),
    }
