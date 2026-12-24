"""Security, redaction, confirmation-token, and Phase 2 guard tests for ai_tools.

All tests run without Docker and without network access because PlugArr's AI/MCP
surface must enforce its safety boundaries strictly in core logic.
"""

from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from plugarr import (
    admin,
    ai_tools,
    compose,
    distantes,
    journal,
    orchestrator,
    registre,
)
from plugarr.ai_tools import TokenStore, ToolContext, ToolError


def _make_stack(tmp_path: Path, *, services=("sonarr", "prowlarr"), adopted=(), vpn=False):
    cfg = orchestrator.build_config(
        services=list(services),
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.services["sonarr"].api_key = "SUPER_SECRET_SONARR_KEY_999"
    if "prowlarr" in cfg.services:
        cfg.services["prowlarr"].api_key = "SUPER_SECRET_PROWLARR_KEY_888"
    cfg.admin_password_hash = "pbkdf2-sha256$600000$FAKE_SALT_123456$FAKE_HASH_ABCDEF"
    for sid in adopted:
        cfg.services[sid].adopted = True
    if vpn:
        cfg.vpn.enabled = True
        cfg.vpn.wireguard_private_key = "WG_PRIVATE_SECRET_KEY_7777777"
    project_dir = tmp_path / "stack"
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "stack.yml").write_text(compose.render_stack(cfg), encoding="utf-8")
    return project_dir, cfg


def test_double_redaction_strips_known_secrets_urls_and_bearer_tokens(tmp_path):
    """Logs and tool errors must never expose *arr keys, VPN secrets, hashes, URL keys, or Bearer tokens."""
    project_dir, cfg = _make_stack(tmp_path, vpn=True)
    raw = (
        "GET https://tracker.example/api?apikey=MY_INDEXER_KEY_42&t=search\n"
        f"sonarr={cfg.services['sonarr'].api_key}\n"
        f"wg={cfg.vpn.wireguard_private_key}\n"
        f"hash={cfg.admin_password_hash}\n"
        "Authorization: Bearer tok_super_secret_mcp_value\n"
    )
    (project_dir / journal.FILENAME).write_text(raw, encoding="utf-8")

    ctx = ToolContext(project_dir=project_dir, read_only=True, docker_available=False)
    result = ai_tools.call_tool("read_install_log", {"lines": 50}, ctx)
    content = result["content"]

    assert "MY_INDEXER_KEY_42" not in content
    assert cfg.services["sonarr"].api_key not in content
    assert cfg.vpn.wireguard_private_key not in content
    assert cfg.admin_password_hash not in content
    assert "tok_super_secret_mcp_value" not in content
    assert "<masque>" in content


def test_read_install_log_enforces_line_and_byte_caps(tmp_path):
    """Long single lines must still be truncated by UTF-8 byte cap to protect LLM context and cost."""
    project_dir, _cfg = _make_stack(tmp_path)
    long_lines = "\n".join(f"line-{i}-" + ("x" * 600) for i in range(60))
    (project_dir / journal.FILENAME).write_text(long_lines, encoding="utf-8")

    ctx = ToolContext(project_dir=project_dir, read_only=True, docker_available=False)
    result = ai_tools.call_tool("read_install_log", {"lines": 200}, ctx)

    assert result["truncated"] is True
    assert len(result["content"].encode("utf-8")) <= ai_tools.MAX_LOG_BYTES


def test_read_only_and_no_docker_hide_and_block_mutating_and_docker_tools(tmp_path):
    """Docker `veille` (no Docker binary) and `--read-only` must neither expose nor run forbidden tools."""
    project_dir, _cfg = _make_stack(tmp_path)

    veille_ctx = ToolContext(project_dir=project_dir, read_only=False, docker_available=False)
    names = {spec.name for spec in ai_tools.list_tools(veille_ctx)}
    assert "list_instances" in names
    assert "read_install_log" in names
    assert "get_service_logs" not in names
    assert "host_scan" not in names
    assert "service_action" not in names
    assert "apply_update" not in names
    assert "rewire_stack" not in names

    with pytest.raises(ToolError) as exc_info:
        ai_tools.call_tool("get_service_logs", {"service": "sonarr"}, veille_ctx)
    assert exc_info.value.code == "docker_unavailable"

    with pytest.raises(ToolError) as exc_info:
        ai_tools.call_tool("rewire_stack", {}, veille_ctx)
    assert exc_info.value.code == "read_only"

    ro_ctx = ToolContext(project_dir=project_dir, read_only=True, docker_available=True)
    ro_names = {spec.name for spec in ai_tools.list_tools(ro_ctx)}
    assert "get_service_logs" in ro_names
    assert "service_action" not in ro_names
    assert "repair_connection" not in ro_names
    with pytest.raises(ToolError) as exc_info:
        ai_tools.call_tool("service_action", {"service": "sonarr", "action": "restart"}, ro_ctx)
    assert exc_info.value.code == "read_only"


def test_get_service_logs_validates_service_and_redacts_output(tmp_path, monkeypatch):
    """Service logs must reject unconfigured services and redact secrets from container output."""
    project_dir, cfg = _make_stack(tmp_path)
    ctx = ToolContext(project_dir=project_dir, read_only=True, docker_available=True)

    with pytest.raises(ToolError) as exc_info:
        ai_tools.call_tool("get_service_logs", {"service": "radarr"}, ctx)
    assert exc_info.value.code == "invalid_service"

    captured = {}

    def fake_run(args, cwd=None, timeout=600):
        captured["args"] = args
        captured["timeout"] = timeout
        return subprocess.CompletedProcess(
            args,
            0,
            stdout=f"api call failed ?apikey=TRACKER_SECRET_123 key={cfg.services['sonarr'].api_key}\n",
            stderr="",
        )

    monkeypatch.setattr(ai_tools.runner, "_run", fake_run)
    res = ai_tools.call_tool("get_service_logs", {"service": "sonarr", "tail": 25}, ctx)

    assert "--no-color" in captured["args"]
    assert captured["timeout"] == 30
    assert res["ok"] is True
    assert "TRACKER_SECRET_123" not in res["content"]
    assert cfg.services["sonarr"].api_key not in res["content"]


def test_list_instances_marks_remote_metadata_read_only_without_secrets(tmp_path, monkeypatch):
    """V1 executes only against local instances; remote entries stay metadata-only."""
    monkeypatch.setenv("PLUGARR_HOME", str(tmp_path / "home"))
    project_dir, _cfg = _make_stack(tmp_path)
    registre.enregistrer(project_dir, str(tmp_path / "config"), "plugarr")
    distantes.enregistrer(
        distantes.Distante(
            host="nas.local",
            port=22,
            user="admin",
            empreinte="SHA256:abc123",
            project_dir="/opt/plugarr",
        )
    )

    ctx = ToolContext(read_only=True, docker_available=False)
    res = ai_tools.call_tool("list_instances", {}, ctx)

    assert len(res["local"]) == 1
    assert res["local"][0]["execution_supported"] is True
    assert len(res["remote"]) == 1
    assert res["remote"][0]["execution_supported"] is False
    assert "password" not in json.dumps(res)
    assert "private_key" not in json.dumps(res)


def test_service_action_enforces_closed_lists(tmp_path, monkeypatch):
    """service_action must refuse any action or service outside PlugArr's closed lists."""
    project_dir, _cfg = _make_stack(tmp_path)
    ctx = ToolContext(project_dir=project_dir, read_only=False, docker_available=True)

    with pytest.raises(ToolError) as exc_info:
        ai_tools.call_tool("service_action", {"service": "sonarr", "action": "rm"}, ctx)
    assert exc_info.value.code == "invalid_action"

    with pytest.raises(ToolError) as exc_info:
        ai_tools.call_tool("service_action", {"service": "nginx", "action": "restart"}, ctx)
    assert exc_info.value.code == "invalid_service"

    monkeypatch.setattr(ai_tools.Compose, "control", lambda self, action, service: (True, "ok"))
    res = ai_tools.call_tool("service_action", {"service": "sonarr", "action": "restart"}, ctx)
    assert res["ok"] is True


def test_repair_connection_refuses_adopted_and_verifies_after_write(tmp_path, monkeypatch):
    """Adopted sources must never be auto-repaired; managed repairs must always re-verify."""
    project_dir, _cfg = _make_stack(tmp_path, services=("sonarr", "prowlarr"), adopted=("prowlarr",))
    ctx = ToolContext(project_dir=project_dir, read_only=False, docker_available=True)

    fake_edge = {"id": "prowlarr->sonarr", "source": "prowlarr", "target": "sonarr", "label": "P -> S"}
    monkeypatch.setattr(ai_tools.connections, "entries", lambda _cfg: [fake_edge])

    with pytest.raises(ToolError) as exc_info:
        ai_tools.call_tool("repair_connection", {"edge_id": "prowlarr->sonarr"}, ctx)
    assert exc_info.value.code == "adopted_service"

    # Now test a non-adopted source: repair must be followed by connections.test().
    project_dir2, _cfg2 = _make_stack(tmp_path / "managed", services=("sonarr", "prowlarr"))
    ctx2 = ToolContext(project_dir=project_dir2, read_only=False, docker_available=True)
    calls = []
    monkeypatch.setattr(ai_tools.connections, "repair", lambda _cfg, _edge: calls.append("repair") or True)
    monkeypatch.setattr(
        ai_tools.connections,
        "test",
        lambda _cfg, _edge: calls.append("test") or {"state": "verifiee", "detail": "ok"},
    )
    res = ai_tools.call_tool("repair_connection", {"edge_id": "prowlarr->sonarr"}, ctx2)
    assert res["ok"] is True
    assert calls == ["repair", "test"]


def test_rewire_stack_does_not_overwrite_stack_yml(tmp_path, monkeypatch):
    """rewire_stack must replay wiring idempotently without modifying stack.yml."""
    project_dir, _cfg = _make_stack(tmp_path)
    stack_path = project_dir / "stack.yml"
    before = stack_path.read_bytes()

    class FakeWirer:
        def __init__(self, _cfg):
            pass

        def execute(self):
            return [SimpleNamespace(name="prowlarr->sonarr", ok=True, detail="synced")]

        def close(self):
            pass

    monkeypatch.setattr(ai_tools, "create_tree", lambda *a, **kw: [])
    monkeypatch.setattr(ai_tools, "Wirer", FakeWirer)

    ctx = ToolContext(project_dir=project_dir, read_only=False, docker_available=True)
    res = ai_tools.call_tool("rewire_stack", {}, ctx)

    assert res["ok"] is True
    assert stack_path.read_bytes() == before


def test_create_backup_rejects_traversal_and_data_root(tmp_path):
    """Backup filenames must stay inside project_dir/backups and never target DATA_ROOT."""
    project_dir, _cfg = _make_stack(tmp_path)
    ctx = ToolContext(project_dir=project_dir, read_only=False, docker_available=True)

    with pytest.raises(ToolError) as exc_info:
        ai_tools.call_tool("create_backup", {"filename": "../escape.tar.gz"}, ctx)
    assert exc_info.value.code == "invalid_params"


def test_apply_update_enforces_token_binding_expiry_and_single_use(tmp_path, monkeypatch):
    """apply_update must fail closed without a matching, unexpired, unused confirmation_token."""
    project_dir, _cfg = _make_stack(tmp_path)
    now = [100.0]
    store = TokenStore(ttl_seconds=300.0, clock=lambda: now[0])
    ctx = ToolContext(
        project_dir=project_dir,
        read_only=False,
        docker_available=True,
        token_store=store,
    )

    # 1. Missing token
    with pytest.raises(ToolError) as exc_info:
        ai_tools.call_tool("apply_update", {"services": ["sonarr"]}, ctx)
    assert exc_info.value.code == "invalid_params"

    # 2. Invalid token
    with pytest.raises(ToolError) as exc_info:
        ai_tools.call_tool(
            "apply_update",
            {"services": ["sonarr"], "confirmation_token": "bogus"},
            ctx,
        )
    assert exc_info.value.code == "invalid_token"

    # 3. Valid plan, mismatched service list
    plan = ai_tools.call_tool("plan_update", {"services": ["sonarr"]}, ctx)
    token = plan["confirmation_token"]
    with pytest.raises(ToolError) as exc_info:
        ai_tools.call_tool(
            "apply_update",
            {"services": ["prowlarr"], "confirmation_token": token},
            ctx,
        )
    assert exc_info.value.code == "token_mismatch"

    # 4. Expired token
    now[0] += 301.0
    with pytest.raises(ToolError) as exc_info:
        ai_tools.call_tool(
            "apply_update",
            {"services": ["sonarr"], "confirmation_token": token},
            ctx,
        )
    assert exc_info.value.code == "expired_token"

    # 5. Valid execution followed by single-use replay rejection
    plan2 = ai_tools.call_tool("plan_update", {"services": ["sonarr"]}, ctx)
    token2 = plan2["confirmation_token"]
    sequence = []

    monkeypatch.setattr(
        ai_tools.sauvegarde,
        "sauvegarder",
        lambda *a, **kw: sequence.append(("backup", kw.get("strict"))),
    )
    monkeypatch.setattr(
        ai_tools.sauvegarde,
        "verifier_archive",
        lambda *a, **kw: sequence.append(("verify_archive", True)),
    )
    monkeypatch.setattr(
        admin,
        "apply_update",
        lambda _cfg, _runner, _dir, sid, _target: sequence.append(("update", sid)) or (True, "ok"),
    )
    monkeypatch.setattr(
        ai_tools.update_operation,
        "verify",
        lambda *a, **kw: sequence.append(("verify_post", True)) or {"ok": True},
    )

    res = ai_tools.call_tool(
        "apply_update",
        {"services": ["sonarr"], "confirmation_token": token2},
        ctx,
    )
    assert res["ok"] is True
    assert sequence == [
        ("backup", True),
        ("verify_archive", True),
        ("update", "sonarr"),
        ("verify_post", True),
    ]

    with pytest.raises(ToolError) as exc_info:
        ai_tools.call_tool(
            "apply_update",
            {"services": ["sonarr"], "confirmation_token": token2},
            ctx,
        )
    assert exc_info.value.code == "invalid_token"


def test_bound_json_caps_oversized_payload():
    """Large list payloads must stay under MAX_JSON_BYTES."""
    huge = {"findings": [{"msg": "a" * 500} for _ in range(100)]}
    bounded = ai_tools.bound_json(huge)
    assert bounded.get("truncated") is True
    assert len(json.dumps(bounded).encode("utf-8")) <= ai_tools.MAX_JSON_BYTES


def test_mcp_modules_declared_in_pyinstaller_spec():
    """test_empaquetage.py checks non-Python datas only; guard hiddenimports explicitly."""
    spec = (Path(__file__).resolve().parent.parent / "packaging" / "plugarr.spec").read_text(
        encoding="utf-8"
    )
    assert '"plugarr.ai_tools"' in spec
    assert '"plugarr.mcp_server"' in spec


def test_stdio_smoke_preserves_stdout_framing(tmp_path):
    """Ensure run_stdio returns valid newline-delimited JSON-RPC without stray output."""
    project_dir, _cfg = _make_stack(tmp_path)
    ctx = ToolContext(project_dir=project_dir, read_only=True, docker_available=False)
    stdin = io.StringIO('{"jsonrpc":"2.0","id":1,"method":"ping"}\n')
    stdout = io.StringIO()
    assert __import__("plugarr.mcp_server", fromlist=["run_stdio"]).run_stdio(
        ctx, stdin=stdin, stdout=stdout
    ) == 0
    lines = stdout.getvalue().strip().splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0]) == {"jsonrpc": "2.0", "id": 1, "result": {}}
