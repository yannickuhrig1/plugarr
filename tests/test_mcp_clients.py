"""Multi-OS MCP client auto-configuration and CLI tests (PR 4)."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest
from typer.testing import CliRunner

from plugarr import cli, mcp_clients


def test_resolve_mcp_command_prefers_plugarr_exe_never_admin_exe():
    """On frozen Windows builds, MCP must target plugarr.exe (console=True), never plugarr-admin.exe."""
    cmd = mcp_clients.resolve_mcp_command(
        executable=r"C:\Users\alice\AppData\Local\Programs\PlugArr\plugarr-admin.exe",
        frozen=True,
        platform="win32",
    )
    assert cmd[0].endswith("plugarr.exe")
    assert "plugarr-admin.exe" not in cmd[0]
    assert cmd[1:] == ["mcp"]

    linux_cmd = mcp_clients.resolve_mcp_command(
        executable="/opt/plugarr/plugarr",
        frozen=True,
        platform="linux",
    )
    assert linux_cmd == ["/usr/bin/plugarr", "mcp"]


def test_claude_desktop_classic_and_msix_preserve_other_servers(tmp_path):
    """Install/uninstall must be idempotent, create .bak, and preserve third-party MCP servers."""
    cmd = ["C:\\PlugArr\\plugarr.exe", "mcp"]

    # Classic Windows
    home = tmp_path / "home"
    appdata = tmp_path / "roaming"
    localappdata = tmp_path / "local"
    claude_dir = appdata / "Claude"
    claude_dir.mkdir(parents=True)
    cfg_file = claude_dir / "claude_desktop_config.json"
    cfg_file.write_text(
        json.dumps({"mcpServers": {"other": {"command": "node", "args": ["srv.js"]}}}),
        encoding="utf-8",
    )

    res1 = mcp_clients.install_client(
        "claude", home=home, appdata=appdata, localappdata=localappdata, platform="win32", command=cmd
    )
    assert res1["changed"] is True
    assert cfg_file.with_suffix(".json.bak").is_file()
    data = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert data["mcpServers"]["other"] == {"command": "node", "args": ["srv.js"]}
    assert data["mcpServers"]["plugarr"] == {"command": cmd[0], "args": ["mcp"]}

    # Idempotent second install
    res2 = mcp_clients.install_client(
        "claude", home=home, appdata=appdata, localappdata=localappdata, platform="win32", command=cmd
    )
    assert res2["changed"] is False

    # Uninstall leaves third-party server intact
    rem = mcp_clients.uninstall_client(
        "claude", home=home, appdata=appdata, localappdata=localappdata, platform="win32"
    )
    assert rem["changed"] is True
    data_after = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert "plugarr" not in data_after["mcpServers"]
    assert "other" in data_after["mcpServers"]

    # MSIX Windows Store overrides classic path when present
    msix_dir = (
        localappdata
        / "Packages"
        / "Claude_pzs8sxrjxfjjc"
        / "LocalCache"
        / "Roaming"
        / "Claude"
    )
    msix_dir.mkdir(parents=True)
    targets = mcp_clients.discover_targets(
        home=home, appdata=appdata, localappdata=localappdata, platform="win32"
    )
    assert targets["claude"].variant == "msix"
    assert targets["claude"].config_path == msix_dir / "claude_desktop_config.json"


def test_macos_and_linux_claude_and_antigravity_paths(tmp_path):
    cmd = ["/usr/bin/plugarr", "mcp"]
    mac_home = tmp_path / "mac"
    (mac_home / "Library" / "Application Support" / "Claude").mkdir(parents=True)
    mac_targets = mcp_clients.discover_targets(home=mac_home, platform="darwin")
    assert mac_targets["claude"].detected is True
    assert "Library/Application Support/Claude" in str(mac_targets["claude"].config_path).replace("\\", "/")

    linux_home = tmp_path / "linux"
    (linux_home / ".config" / "Claude").mkdir(parents=True)
    (linux_home / ".gemini" / "config").mkdir(parents=True)
    (linux_home / ".claude.json").write_text('{"mcpServers":{}}', encoding="utf-8")

    results = mcp_clients.install_many(
        "all", detected_only=True, home=linux_home, platform="linux", command=cmd
    )
    ids = {r["id"] for r in results}
    assert ids == {"claude", "claude_code", "antigravity"}

    ag_cfg = json.loads((linux_home / ".gemini" / "config" / "mcp_config.json").read_text(encoding="utf-8"))
    assert ag_cfg["mcpServers"]["plugarr"] == {"command": "/usr/bin/plugarr", "args": ["mcp"]}


def test_chatgpt_toml_patch_preserves_comments_and_refuses_invalid_toml(tmp_path):
    """Stdlib TOML patcher must validate with tomllib.loads() before writing and keep other sections."""
    home = tmp_path / "home"
    codex_dir = home / ".codex"
    codex_dir.mkdir(parents=True)
    toml_file = codex_dir / "config.toml"
    original = (
        "# User config comment\n"
        'model = "gpt-5"\n\n'
        "[mcp_servers.other]\n"
        'command = "npx"\n'
        'args = ["-y", "other-mcp"]\n'
    )
    toml_file.write_text(original, encoding="utf-8")
    cmd = ["/usr/bin/plugarr", "mcp"]

    res = mcp_clients.install_client("chatgpt", home=home, platform="linux", command=cmd)
    assert res["changed"] is True
    updated = toml_file.read_text(encoding="utf-8")
    assert "# User config comment" in updated
    parsed = tomllib.loads(updated)
    assert parsed["model"] == "gpt-5"
    assert parsed["mcp_servers"]["other"]["command"] == "npx"
    assert parsed["mcp_servers"]["plugarr"] == {"command": "/usr/bin/plugarr", "args": ["mcp"]}

    # Idempotent reinstall
    res2 = mcp_clients.install_client("chatgpt", home=home, platform="linux", command=cmd)
    assert res2["changed"] is False

    # Uninstall removes only plugarr section
    rem = mcp_clients.uninstall_client("chatgpt", home=home, platform="linux")
    assert rem["changed"] is True
    after_text = toml_file.read_text(encoding="utf-8")
    assert "# User config comment" in after_text
    after = tomllib.loads(after_text)
    assert "other" in after["mcp_servers"]
    assert "plugarr" not in after["mcp_servers"]

    # Refuse to overwrite corrupt TOML
    toml_file.write_text("this is = [broken toml", encoding="utf-8")
    with pytest.raises(tomllib.TOMLDecodeError):
        mcp_clients.install_client("chatgpt", home=home, platform="linux", command=cmd)


def test_deepseek_is_snippet_only_with_clear_note(tmp_path):
    items = mcp_clients.status(home=tmp_path, platform="linux", command=["plugarr", "mcp"])
    ds = next(i for i in items if i["id"] == "deepseek")
    assert ds["writable"] is False
    assert "chat.deepseek.com" in ds["note"]
    assert "plugarr" in ds["snippet"]


def test_cli_mcp_subcommands(tmp_path, monkeypatch):
    monkeypatch.setattr(
        mcp_clients,
        "status",
        lambda: [
            {
                "id": "claude",
                "label": "Claude Desktop",
                "detected": True,
                "configured": False,
                "writable": True,
                "variant": "classic",
                "config_path": str(tmp_path / "claude.json"),
                "note": "",
                "snippet": "{}",
            }
        ],
    )
    monkeypatch.setattr(
        mcp_clients,
        "install_many",
        lambda client, detected_only=False: [
            {
                "id": "claude",
                "label": "Claude Desktop",
                "changed": True,
                "configured": True,
                "config_path": str(tmp_path / "claude.json"),
                "note": "",
            }
        ],
    )
    monkeypatch.setattr(
        mcp_clients,
        "uninstall_all",
        lambda client=None: [{"id": "claude", "label": "Claude Desktop", "changed": True, "configured": False}],
    )

    runner = CliRunner()
    assert runner.invoke(cli.app, ["mcp", "status"]).exit_code == 0
    assert runner.invoke(cli.app, ["mcp", "install", "--detected"]).exit_code == 0
    assert runner.invoke(cli.app, ["mcp", "uninstall", "--all"]).exit_code == 0


def test_pr4_modules_declared_in_pyinstaller_spec():
    spec = (Path(__file__).resolve().parent.parent / "packaging" / "plugarr.spec").read_text(
        encoding="utf-8"
    )
    assert '"plugarr.mcp_clients"' in spec
    assert '"plugarr.mcp_http"' in spec
