"""End-to-end stdio JSON-RPC 2.0 protocol tests for plugarr.mcp_server."""

from __future__ import annotations

import io
import json
import re
from pathlib import Path

from typer.testing import CliRunner

from plugarr import cli, compose, journal, mcp_server, orchestrator
from plugarr.ai_tools import ToolContext


def _make_project(tmp_path: Path) -> Path:
    cfg = orchestrator.build_config(
        services=["sonarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    project_dir = tmp_path / "stack"
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "stack.yml").write_text(compose.render_stack(cfg), encoding="utf-8")
    (project_dir / journal.FILENAME).write_text("install ok\n", encoding="utf-8")
    return project_dir


def _exchange(messages: list[str], ctx: ToolContext) -> list[dict]:
    stdin = io.StringIO("\n".join(messages) + "\n")
    stdout = io.StringIO()
    assert mcp_server.run_stdio(ctx, stdin=stdin, stdout=stdout) == 0
    return [json.loads(line) for line in stdout.getvalue().splitlines() if line.strip()]


def test_mcp_stdio_handshake_tools_prompts_and_errors(tmp_path):
    """Verify full MCP 2025-03-26 lifecycle, annotations, notifications, and error codes."""
    project_dir = _make_project(tmp_path)
    ctx = ToolContext(project_dir=project_dir, read_only=True, docker_available=False)

    responses = _exchange(
        [
            "{not-valid-json",
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}),
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/list"}),
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {"name": "read_install_log", "arguments": {"lines": 10}},
                }
            ),
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {"name": "service_action", "arguments": {"service": "sonarr", "action": "restart"}},
                }
            ),
            json.dumps({"jsonrpc": "2.0", "id": 6, "method": "prompts/list"}),
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 7,
                    "method": "prompts/get",
                    "params": {"name": "diagnose_crash", "arguments": {}},
                }
            ),
            json.dumps({"jsonrpc": "2.0", "id": 8, "method": "resources/list"}),
            json.dumps({"jsonrpc": "2.0", "id": 9, "method": "does/not/exist"}),
            json.dumps({"jsonrpc": "2.0", "id": 10, "method": "prompts/get", "params": {"name": "nope"}}),
        ],
        ctx,
    )

    # Notification produces no reply: 12 inputs -> 11 replies.
    assert len(responses) == 11

    by_id = {r["id"]: r for r in responses if r["id"] is not None}
    assert responses[0]["error"]["code"] == mcp_server.JSONRPC_PARSE_ERROR

    assert by_id[1]["result"]["protocolVersion"] == mcp_server.PROTOCOL_VERSION
    assert by_id[1]["result"]["serverInfo"]["name"] == "plugarr"
    assert by_id[2]["result"] == {}

    tools = by_id[3]["result"]["tools"]
    assert tools
    assert all("annotations" in tool for tool in tools)
    assert all(tool["annotations"]["readOnlyHint"] is True for tool in tools)

    call_ok = by_id[4]["result"]
    assert call_ok["isError"] is False
    parsed_log = json.loads(call_ok["content"][0]["text"])
    assert "install ok" in parsed_log["content"]

    call_refused = by_id[5]["result"]
    assert call_refused["isError"] is True
    assert json.loads(call_refused["content"][0]["text"])["code"] == "docker_unavailable"

    prompt_names = {p["name"] for p in by_id[6]["result"]["prompts"]}
    assert prompt_names == {"diagnose_crash", "health_check", "safe_update"}

    prompt_text = by_id[7]["result"]["messages"][0]["content"]["text"]
    assert str(project_dir) in prompt_text
    assert "read_install_log" in prompt_text

    assert by_id[8]["result"] == {"resources": []}
    assert by_id[9]["error"]["code"] == mcp_server.JSONRPC_METHOD_NOT_FOUND
    assert by_id[10]["error"]["code"] == mcp_server.JSONRPC_INVALID_PARAMS


def test_cli_mcp_help():
    """Verify the `plugarr mcp` command is registered with its expected flags."""
    result = CliRunner().invoke(
        cli.app, ["mcp", "--help"], env={"NO_COLOR": "1", "TERM": "dumb"}
    )
    assert result.exit_code == 0, result.output
    clean = re.sub(r"\x1b\[[0-9;]*m", "", result.output)
    assert "--project-dir" in clean
    assert "--read-only" in clean
