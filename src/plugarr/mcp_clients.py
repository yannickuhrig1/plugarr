"""Idempotent multi-OS auto-configuration for MCP clients (pure stdlib).

Supported clients:
- Claude Desktop (Windows classic + Windows MSIX, macOS, Linux)
- Claude Code (`~/.claude.json`, detected when file exists)
- Antigravity (`~/.gemini/config/mcp_config.json`)
- ChatGPT Desktop / Codex (`~/.codex/config.toml`, stdlib text patch validated
  with `tomllib.loads()` — zero extra dependencies)
- DeepSeek (`dsh` / Cherry Studio / Open WebUI): read-only copyable snippet
  with explicit note that `chat.deepseek.com` does not support MCP.

All file updates are atomic (`.bak` backup + `.tmp` + `os.replace`) and never
overwrite or corrupt other third-party MCP servers already configured.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .i18n import t

SERVER_KEY = "plugarr"
_TOML_SECTION_HEADER_RE = re.compile(r"^\s*\[([^\]]+)\]\s*(?:#.*)?$")
_WRITABLE_CLIENTS = ("claude", "claude_code", "antigravity", "chatgpt")
ALL_CLIENTS = (*_WRITABLE_CLIENTS, "deepseek")


@dataclass(frozen=True)
class ClientTarget:
    id: str
    label: str
    config_path: Path | None
    fmt: str  # "json" | "toml" | "snippet"
    detected: bool
    writable: bool
    variant: str = ""
    note: str = ""


def resolve_mcp_command(
    *,
    executable: str | None = None,
    frozen: bool | None = None,
    platform: str | None = None,
    which=None,
) -> list[str]:
    """Return the exact CLI command invoking `plugarr mcp` on the current platform."""
    is_frozen = bool(getattr(sys, "frozen", False)) if frozen is None else frozen
    plat = sys.platform if platform is None else platform
    exe = sys.executable if executable is None else executable
    finder = shutil.which if which is None else which

    if is_frozen:
        exe_path = Path(exe)
        if plat == "win32":
            # Always target plugarr.exe (console=True), NEVER plugarr-admin.exe (console=False).
            # TODO(verify): verify no console window flash under Windows Claude Desktop.
            return [str(exe_path.with_name("plugarr.exe")), "mcp"]
        if plat.startswith("linux") and str(exe_path).replace("\\", "/").startswith("/opt/plugarr/"):
            return ["/usr/bin/plugarr", "mcp"]
        return [str(exe_path.with_name("plugarr")), "mcp"]

    found = finder("plugarr")
    if found:
        return [found, "mcp"]
    return [exe, "-m", "plugarr", "mcp"]


def _resolve_paths(
    *,
    home: Path | None = None,
    appdata: Path | None = None,
    localappdata: Path | None = None,
    platform: str | None = None,
) -> tuple[Path, Path | None, Path | None, str]:
    plat = sys.platform if platform is None else platform
    user_home = Path.home() if home is None else home
    win_appdata = appdata
    win_local = localappdata
    if plat == "win32":
        if win_appdata is None and os.environ.get("APPDATA"):
            win_appdata = Path(os.environ["APPDATA"])
        if win_local is None and os.environ.get("LOCALAPPDATA"):
            win_local = Path(os.environ["LOCALAPPDATA"])
    return user_home, win_appdata, win_local, plat


def _claude_desktop_target(
    home: Path, appdata: Path | None, localappdata: Path | None, plat: str
) -> ClientTarget:
    if plat == "win32":
        # TODO(verify): verify real Windows Store MSIX package prefix for Claude Desktop.
        if localappdata is not None:
            packages = localappdata / "Packages"
            if packages.is_dir():
                for pkg in sorted(packages.glob("Claude_*")):
                    cfg_path = pkg / "LocalCache" / "Roaming" / "Claude" / "claude_desktop_config.json"
                    if cfg_path.parent.is_dir() or cfg_path.is_file():
                        return ClientTarget(
                            id="claude",
                            label="Claude Desktop",
                            config_path=cfg_path,
                            fmt="json",
                            detected=True,
                            writable=True,
                            variant="msix",
                        )
        base = appdata if appdata is not None else (home / "AppData" / "Roaming")
        cfg_path = base / "Claude" / "claude_desktop_config.json"
        return ClientTarget(
            id="claude",
            label="Claude Desktop",
            config_path=cfg_path,
            fmt="json",
            detected=cfg_path.parent.is_dir() or cfg_path.is_file(),
            writable=True,
            variant="classic",
        )
    if plat == "darwin":
        cfg_path = home / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    else:
        cfg_path = home / ".config" / "Claude" / "claude_desktop_config.json"
    return ClientTarget(
        id="claude",
        label="Claude Desktop",
        config_path=cfg_path,
        fmt="json",
        detected=cfg_path.parent.is_dir() or cfg_path.is_file(),
        writable=True,
    )


def discover_targets(
    *,
    home: Path | None = None,
    appdata: Path | None = None,
    localappdata: Path | None = None,
    platform: str | None = None,
) -> dict[str, ClientTarget]:
    """Discover all known MCP client configuration paths without writing anything."""
    user_home, win_appdata, win_local, plat = _resolve_paths(
        home=home, appdata=appdata, localappdata=localappdata, platform=platform
    )
    claude_code_path = user_home / ".claude.json"
    antigravity_path = user_home / ".gemini" / "config" / "mcp_config.json"
    codex_path = user_home / ".codex" / "config.toml"

    return {
        "claude": _claude_desktop_target(user_home, win_appdata, win_local, plat),
        "claude_code": ClientTarget(
            id="claude_code",
            label="Claude Code",
            config_path=claude_code_path,
            fmt="json",
            detected=claude_code_path.is_file(),
            writable=True,
        ),
        "antigravity": ClientTarget(
            id="antigravity",
            label="Antigravity",
            config_path=antigravity_path,
            fmt="json",
            detected=antigravity_path.parent.is_dir() or antigravity_path.is_file(),
            writable=True,
        ),
        "chatgpt": ClientTarget(
            id="chatgpt",
            label="ChatGPT Desktop / Codex",
            config_path=codex_path,
            fmt="toml",
            detected=codex_path.parent.is_dir() or codex_path.is_file(),
            writable=True,
            note=t(
                "Activez ensuite PlugArr dans Settings -> MCP servers (modes Work / Codex)."
            ),
        ),
        "deepseek": ClientTarget(
            id="deepseek",
            label="DeepSeek (dsh / Cherry Studio / Open WebUI)",
            config_path=None,
            fmt="snippet",
            detected=False,
            writable=False,
            note=t(
                "chat.deepseek.com ne supporte pas MCP. Utilisez l'IA integree avec votre cle "
                "DeepSeek ou le bouton Copier le diagnostic caviarde."
            ),
        ),
    }


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        bak = path.with_suffix(path.suffix + ".bak")
        shutil.copy2(path, bak)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def _json_snippet(command: list[str]) -> str:
    payload = {"mcpServers": {SERVER_KEY: {"command": command[0], "args": command[1:]}}}
    return json.dumps(payload, indent=2, ensure_ascii=False)


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    raw = path.read_text(encoding="utf-8")
    if not raw.strip():
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise TypeError(t("Configuration JSON invalide : objet attendu dans {chemin}.", chemin=str(path)))
    return data


def _is_json_configured(path: Path) -> bool:
    try:
        data = _read_json(path)
    except (OSError, ValueError, json.JSONDecodeError):
        return False
    servers = data.get("mcpServers")
    return isinstance(servers, dict) and SERVER_KEY in servers


def _install_json(path: Path, command: list[str]) -> bool:
    data = _read_json(path)
    servers = data.get("mcpServers")
    if servers is None:
        servers = {}
        data["mcpServers"] = servers
    elif not isinstance(servers, dict):
        raise ValueError(t("Champ mcpServers invalide dans {chemin}.", chemin=str(path)))
    entry = {"command": command[0], "args": command[1:]}
    if servers.get(SERVER_KEY) == entry:
        return False
    servers[SERVER_KEY] = entry
    _atomic_write(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return True


def _uninstall_json(path: Path) -> bool:
    if not path.is_file():
        return False
    data = _read_json(path)
    servers = data.get("mcpServers")
    if not isinstance(servers, dict) or SERVER_KEY not in servers:
        return False
    del servers[SERVER_KEY]
    _atomic_write(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return True


# -- pure-stdlib TOML patcher for ~/.codex/config.toml -----------------------


def _toml_section_block(command: list[str]) -> str:
    cmd_str = json.dumps(command[0], ensure_ascii=False)
    args_str = ", ".join(json.dumps(arg, ensure_ascii=False) for arg in command[1:])
    return f"[mcp_servers.{SERVER_KEY}]\ncommand = {cmd_str}\nargs = [{args_str}]\n"


def _find_toml_section_bounds(lines: list[str], section_name: str) -> tuple[int, int] | None:
    target = section_name.strip()
    start: int | None = None
    for idx, line in enumerate(lines):
        match = _TOML_SECTION_HEADER_RE.match(line)
        if not match:
            continue
        header = match.group(1).strip()
        if start is None and header == target:
            start = idx
        elif start is not None:
            return start, idx
    if start is not None:
        return start, len(lines)
    return None


def _patch_toml_text(existing: str, command: list[str] | None) -> str:
    if existing.strip():
        # Refuse to corrupt an already-invalid TOML file.
        tomllib.loads(existing)
    lines = existing.splitlines(keepends=True)
    bounds = _find_toml_section_bounds(lines, f"mcp_servers.{SERVER_KEY}")
    if command is None:
        if bounds is None:
            return existing
        start, end = bounds
        updated = "".join(lines[:start] + lines[end:])
        # Trim redundant blank lines left at the seam.
        updated = re.sub(r"\n{3,}", "\n\n", updated)
        if updated.strip():
            tomllib.loads(updated)
        return updated

    block = _toml_section_block(command)
    if bounds is not None:
        start, end = bounds
        prefix = "".join(lines[:start])
        suffix = "".join(lines[end:])
        if suffix and not suffix.startswith("\n"):
            block += "\n"
        updated = prefix + block + suffix
    else:
        sep = ""
        if existing and not existing.endswith("\n"):
            sep = "\n\n"
        elif existing and not existing.endswith("\n\n"):
            sep = "\n"
        updated = existing + sep + block

    # Validate final TOML before touching disk.
    tomllib.loads(updated)
    return updated


def _is_toml_configured(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        parsed = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return False
    servers = parsed.get("mcp_servers")
    return isinstance(servers, dict) and SERVER_KEY in servers


def _install_toml(path: Path, command: list[str]) -> bool:
    existing = path.read_text(encoding="utf-8") if path.is_file() else ""
    updated = _patch_toml_text(existing, command)
    if updated == existing:
        return False
    _atomic_write(path, updated)
    return True


def _uninstall_toml(path: Path) -> bool:
    if not path.is_file():
        return False
    existing = path.read_text(encoding="utf-8")
    updated = _patch_toml_text(existing, None)
    if updated == existing:
        return False
    _atomic_write(path, updated)
    return True


# -- public API --------------------------------------------------------------


def status(
    *,
    home: Path | None = None,
    appdata: Path | None = None,
    localappdata: Path | None = None,
    platform: str | None = None,
    command: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Return status records for every supported MCP client."""
    cmd = command if command is not None else resolve_mcp_command(platform=platform)
    targets = discover_targets(
        home=home, appdata=appdata, localappdata=localappdata, platform=platform
    )
    items: list[dict[str, Any]] = []
    for target in targets.values():
        configured = False
        if target.config_path is not None:
            configured = (
                _is_json_configured(target.config_path)
                if target.fmt == "json"
                else _is_toml_configured(target.config_path)
            )
        snippet = (
            _toml_section_block(cmd) if target.fmt == "toml" else _json_snippet(cmd)
        )
        items.append(
            {
                "id": target.id,
                "label": target.label,
                "detected": target.detected,
                "configured": configured,
                "writable": target.writable,
                "variant": target.variant,
                "config_path": str(target.config_path) if target.config_path else "",
                "note": target.note,
                "snippet": snippet,
            }
        )
    return items


def install_client(
    client_id: str,
    *,
    home: Path | None = None,
    appdata: Path | None = None,
    localappdata: Path | None = None,
    platform: str | None = None,
    command: list[str] | None = None,
) -> dict[str, Any]:
    """Idempotently register PlugArr MCP in one client configuration."""
    targets = discover_targets(
        home=home, appdata=appdata, localappdata=localappdata, platform=platform
    )
    target = targets.get(client_id)
    if target is None or not target.writable or target.config_path is None:
        raise ValueError(t("Client MCP non pris en charge pour l'ecriture : {client}", client=client_id))
    cmd = command if command is not None else resolve_mcp_command(platform=platform)
    changed = (
        _install_json(target.config_path, cmd)
        if target.fmt == "json"
        else _install_toml(target.config_path, cmd)
    )
    return {
        "id": target.id,
        "label": target.label,
        "changed": changed,
        "configured": True,
        "config_path": str(target.config_path),
        "note": target.note,
    }


def uninstall_client(
    client_id: str,
    *,
    home: Path | None = None,
    appdata: Path | None = None,
    localappdata: Path | None = None,
    platform: str | None = None,
) -> dict[str, Any]:
    """Idempotently remove PlugArr MCP from one client configuration."""
    targets = discover_targets(
        home=home, appdata=appdata, localappdata=localappdata, platform=platform
    )
    target = targets.get(client_id)
    if target is None or not target.writable or target.config_path is None:
        raise ValueError(t("Client MCP non pris en charge pour l'ecriture : {client}", client=client_id))
    changed = (
        _uninstall_json(target.config_path)
        if target.fmt == "json"
        else _uninstall_toml(target.config_path)
    )
    return {
        "id": target.id,
        "label": target.label,
        "changed": changed,
        "configured": False,
        "config_path": str(target.config_path),
    }


def install_many(
    client: str = "all",
    *,
    detected_only: bool = False,
    home: Path | None = None,
    appdata: Path | None = None,
    localappdata: Path | None = None,
    platform: str | None = None,
    command: list[str] | None = None,
) -> list[dict[str, Any]]:
    targets = discover_targets(
        home=home, appdata=appdata, localappdata=localappdata, platform=platform
    )
    if client == "all":
        selected = [cid for cid in _WRITABLE_CLIENTS if (not detected_only or targets[cid].detected)]
    else:
        selected = [client]
    results = []
    for cid in selected:
        results.append(
            install_client(
                cid,
                home=home,
                appdata=appdata,
                localappdata=localappdata,
                platform=platform,
                command=command,
            )
        )
    return results


def uninstall_all(
    client: str | None = None,
    *,
    home: Path | None = None,
    appdata: Path | None = None,
    localappdata: Path | None = None,
    platform: str | None = None,
) -> list[dict[str, Any]]:
    selected = list(_WRITABLE_CLIENTS) if (client is None or client == "all") else [client]
    results = []
    for cid in selected:
        results.append(
            uninstall_client(
                cid,
                home=home,
                appdata=appdata,
                localappdata=localappdata,
                platform=platform,
            )
        )
    return results
