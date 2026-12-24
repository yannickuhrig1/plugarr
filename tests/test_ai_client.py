"""Agent loop, adapter, approval interruption, and diagnostic bundle tests."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from plugarr import admin, ai_client, ai_tools, ai_vault, compose, journal, orchestrator
from plugarr.ai_tools import ToolContext


def _make_project(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["sonarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.services["sonarr"].api_key = "SONARR_SECRET_KEY_123456"
    project_dir = tmp_path / "stack"
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "stack.yml").write_text(compose.render_stack(cfg), encoding="utf-8")
    (project_dir / journal.FILENAME).write_text(
        f"crash sonarr={cfg.services['sonarr'].api_key} ?apikey=TRACKER_KEY_999\n",
        encoding="utf-8",
    )
    return project_dir, cfg


def _configure_memory_provider(tmp_path: Path, monkeypatch, provider: str, key: str = "sk-test-key"):
    monkeypatch.setenv("PLUGARR_HOME", str(tmp_path / "home"))
    monkeypatch.delenv(ai_vault.ENV_KEY, raising=False)
    monkeypatch.setattr(ai_vault, "_active_backend", lambda: "memory")
    ai_vault.save_config(provider=provider)
    if key:
        ai_vault.save_api_key(key)


def test_openai_adapter_chains_read_only_then_pauses_on_mutation(tmp_path, monkeypatch, httpx_mock):
    """Read-only tools run automatically; mutating tools MUST stop for explicit approval."""
    project_dir, _cfg = _make_project(tmp_path)
    _configure_memory_provider(tmp_path, monkeypatch, "deepseek", "sk-deepseek-test")
    service = ai_client.AssistantService()
    ctx = ToolContext(project_dir=project_dir, read_only=False, docker_available=True)

    # Turn 1: LLM calls read_install_log (auto-executed)
    httpx_mock.add_response(
        method="POST",
        url="https://api.deepseek.com/v1/chat/completions",
        json={
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "type": "function",
                                "function": {"name": "read_install_log", "arguments": '{"lines": 10}'},
                            }
                        ],
                    }
                }
            ]
        },
    )
    # Turn 2: LLM asks to restart sonarr (MUST pause!)
    httpx_mock.add_response(
        method="POST",
        url="https://api.deepseek.com/v1/chat/completions",
        json={
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "I recommend restarting sonarr.",
                        "tool_calls": [
                            {
                                "id": "call_2",
                                "type": "function",
                                "function": {
                                    "name": "service_action",
                                    "arguments": json.dumps({"service": "sonarr", "action": "restart"}),
                                },
                            }
                        ],
                    }
                }
            ]
        },
    )
    # Turn 3 (after approval): final message
    httpx_mock.add_response(
        method="POST",
        url="https://api.deepseek.com/v1/chat/completions",
        json={
            "choices": [
                {"message": {"role": "assistant", "content": "Sonarr restarted cleanly."}}
            ]
        },
    )

    executed = []
    monkeypatch.setattr(
        ai_tools.Compose,
        "control",
        lambda self, action, svc: executed.append((action, svc)) or (True, "ok"),
    )

    first = service.chat("Diagnose and fix", ctx)
    assert first["status"] == "approval_required"
    assert first["steps"] == [{"tool": "read_install_log", "read_only": True, "ok": True}]
    assert first["pending_action"]["tool"] == "service_action"
    # Mutating tool MUST NOT have executed yet.
    assert executed == []

    second = service.approve_action(first["pending_action"]["approval_id"], True, ctx)
    assert second["status"] == "completed"
    assert executed == [("restart", "sonarr")]
    assert "restarted cleanly" in second["assistant"]

    # Replay must fail.
    with pytest.raises(ai_client.AIClientError) as exc_info:
        service.approve_action(first["pending_action"]["approval_id"], True, ctx)
    assert exc_info.value.code == "approval_not_found"


def test_anthropic_adapter_respects_rejection_without_executing_mutation(tmp_path, monkeypatch, httpx_mock):
    """Rejecting a pending_action skips execution and resumes the conversation cleanly."""
    project_dir, _cfg = _make_project(tmp_path)
    _configure_memory_provider(tmp_path, monkeypatch, "claude", "sk-ant-secret")
    service = ai_client.AssistantService()
    ctx = ToolContext(project_dir=project_dir, read_only=False, docker_available=True)

    httpx_mock.add_response(
        method="POST",
        url="https://api.anthropic.com/v1/messages",
        json={
            "content": [
                {"type": "text", "text": "Let me restart sonarr."},
                {
                    "type": "tool_use",
                    "id": "toolu_1",
                    "name": "service_action",
                    "input": {"service": "sonarr", "action": "restart"},
                },
            ]
        },
    )
    httpx_mock.add_response(
        method="POST",
        url="https://api.anthropic.com/v1/messages",
        json={"content": [{"type": "text", "text": "Understood, no action taken."}]},
    )

    called = []
    monkeypatch.setattr(ai_tools.Compose, "control", lambda *a: called.append(a) or (True, "ok"))

    first = service.chat("Fix it", ctx)
    assert first["status"] == "approval_required"
    assert called == []

    second = service.approve_action(first["pending_action"]["approval_id"], False, ctx)
    assert second["status"] == "completed"
    assert called == []
    assert second["steps"] == [{"tool": "service_action", "read_only": False, "cancelled": True}]


def test_provider_errors_never_leak_api_key(tmp_path, monkeypatch, httpx_mock):
    project_dir, _cfg = _make_project(tmp_path)
    secret = "sk-never-leak-this-key-999"
    _configure_memory_provider(tmp_path, monkeypatch, "openai", secret)
    service = ai_client.AssistantService()
    ctx = ToolContext(project_dir=project_dir, read_only=True, docker_available=False)

    httpx_mock.add_response(
        method="POST",
        url="https://api.openai.com/v1/chat/completions",
        status_code=401,
        text=f"invalid key {secret}",
    )
    with pytest.raises(ai_client.AIClientError) as exc_info:
        service.chat("hello", ctx)
    assert exc_info.value.status_code == 401
    assert secret not in str(exc_info.value)


def test_detect_local_servers_handles_offline_and_online(httpx_mock):
    httpx_mock.add_response(
        method="GET",
        url="http://127.0.0.1:11434/api/tags",
        json={"models": [{"name": "llama3.1:8b"}]},
    )
    httpx_mock.add_exception(httpx.ConnectError("refused"), url="http://127.0.0.1:1234/v1/models")
    found = ai_client.detect_local_servers(timeout=0.1)
    assert len(found) == 1
    assert found[0]["id"] == "ollama"
    assert found[0]["models"] == ["llama3.1:8b"]


def test_read_only_context_never_sends_mutating_tools_to_llm(tmp_path, monkeypatch, httpx_mock):
    project_dir, _cfg = _make_project(tmp_path)
    _configure_memory_provider(tmp_path, monkeypatch, "deepseek", "sk-test-ro")
    service = ai_client.AssistantService()
    ctx = ToolContext(project_dir=project_dir, read_only=True, docker_available=False)

    httpx_mock.add_response(
        method="POST",
        url="https://api.deepseek.com/v1/chat/completions",
        json={"choices": [{"message": {"role": "assistant", "content": "ok"}}]},
    )
    res = service.chat("status?", ctx)
    assert res["status"] == "completed"
    sent_body = json.loads(httpx_mock.get_request().read())
    sent_names = {item["function"]["name"] for item in sent_body["tools"]}
    assert "service_action" not in sent_names
    assert "apply_update" not in sent_names
    assert "get_service_logs" not in sent_names


def test_diagnostic_bundle_redacts_stack_and_ai_secrets(tmp_path, monkeypatch):
    project_dir, cfg = _make_project(tmp_path)
    ai_secret = "sk-bundle-ai-secret-456"
    _configure_memory_provider(tmp_path, monkeypatch, "deepseek", ai_secret)
    monkeypatch.setattr(
        admin,
        "doctor_payload",
        lambda *a, **kw: {"findings": [], "checks": [], "failed": 0},
    )
    ctx = ToolContext(project_dir=project_dir, read_only=True, docker_available=False)
    bundle = ai_client.build_diagnostic_bundle(ctx)
    assert "# Diagnostic PlugArr" in bundle["markdown"]
    assert cfg.services["sonarr"].api_key not in bundle["markdown"]
    assert "TRACKER_KEY_999" not in bundle["markdown"]
    assert ai_secret not in bundle["markdown"]
