"""Streamable HTTP `/mcp` endpoint and token-management tests (PR 4)."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

from plugarr import (
    admin,
    adminauth,
    compose,
    gestionnaire,
    mcp_clients,
    mcp_http,
    orchestrator,
    veille_serveur,
)


def _make_stack(tmp_path: Path, *, admin_password: str = "", enable_mcp: bool = False):
    cfg = orchestrator.build_config(
        services=["sonarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    if admin_password:
        cfg.admin_password_hash = adminauth.hash_password(admin_password)
    cfg.mcp_enabled = enable_mcp
    raw_token, digest = mcp_http.generate_token()
    cfg.mcp_token_hash = digest
    project_dir = tmp_path / "stack"
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "stack.yml").write_text(compose.render_stack(cfg), encoding="utf-8")
    return project_dir, cfg, raw_token


def _http(url: str, *, method: str = "GET", headers=None, data: dict | None = None):
    body = json.dumps(data).encode("utf-8") if data is not None else None
    hdrs = dict(headers or {})
    if body is not None:
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            parsed = {"raw": raw}
        return exc.code, parsed


def test_admin_mcp_http_security_and_lifecycle(tmp_path):
    """Verify 404 disabled, 401 no/wrong/admin-pw token, 403 bad Origin, 405 GET/DELETE, 200 POST, 202 notify."""
    project_dir, cfg, mcp_token = _make_stack(
        tmp_path, admin_password="console-password-123", enable_mcp=False
    )
    admin_tok = "admin-cookie-tok"
    srv = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=admin_tok, enable_mcp=False)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"
    try:
        # 1. Disabled by default -> 404
        status, _ = _http(
            f"{base}/mcp",
            method="POST",
            headers={"Authorization": f"Bearer {mcp_token}"},
            data={"jsonrpc": "2.0", "id": 1, "method": "ping"},
        )
        assert status == 404

        # Enable via authenticated console API + rotate token (shown once!)
        cookie = {"Cookie": f"{admin.COOKIE}={admin_tok}"}
        status, cfg_res = _http(
            f"{base}/api/mcp/config",
            method="POST",
            headers=cookie,
            data={"enabled": True, "rotate_token": True},
        )
        assert status == 200
        assert cfg_res["enabled"] is True
        rotated = cfg_res["token"]
        assert rotated != mcp_token

        # Subsequent GET must NEVER return plaintext token
        status, get_res = _http(f"{base}/api/mcp/config", headers=cookie)
        assert status == 200
        assert "token" not in get_res
        assert get_res["token_configured"] is True

        # 2. Missing Bearer -> 401
        status, _ = _http(
            f"{base}/mcp",
            method="POST",
            data={"jsonrpc": "2.0", "id": 1, "method": "ping"},
        )
        assert status == 401

        # 3. Admin password MUST NEVER be accepted as Bearer token -> 401
        status, _ = _http(
            f"{base}/mcp",
            method="POST",
            headers={"Authorization": "Bearer console-password-123"},
            data={"jsonrpc": "2.0", "id": 1, "method": "ping"},
        )
        assert status == 401

        # 4. External Origin on loopback -> 403 (DNS rebinding guard)
        status, _ = _http(
            f"{base}/mcp",
            method="POST",
            headers={
                "Authorization": f"Bearer {rotated}",
                "Origin": "https://evil.example",
            },
            data={"jsonrpc": "2.0", "id": 1, "method": "ping"},
        )
        assert status == 403

        bearer = {"Authorization": f"Bearer {rotated}"}

        # 5. GET / DELETE -> 405
        status, _ = _http(f"{base}/mcp", method="GET", headers=bearer)
        assert status == 405
        status, _ = _http(f"{base}/mcp", method="DELETE", headers=bearer)
        assert status == 405

        # 6. initialize / tools/list / notification
        status, init_res = _http(
            f"{base}/mcp",
            method="POST",
            headers=bearer,
            data={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        )
        assert status == 200
        assert init_res["result"]["serverInfo"]["name"] == "plugarr"

        status, tools_res = _http(
            f"{base}/mcp",
            method="POST",
            headers=bearer,
            data={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        assert status == 200
        assert len(tools_res["result"]["tools"]) > 0

        status, notif_res = _http(
            f"{base}/mcp",
            method="POST",
            headers=bearer,
            data={"jsonrpc": "2.0", "method": "notifications/initialized"},
        )
        assert status == 202
        assert notif_res is None
    finally:
        srv.shutdown()
        srv.server_close()


def test_veille_mcp_http_forces_read_only(tmp_path, monkeypatch):
    """Veille server must force read_only=True and docker_available=False even with valid Bearer."""
    project_dir, cfg, mcp_token = _make_stack(tmp_path, enable_mcp=True)
    monkeypatch.setenv(mcp_http.ENV_MCP_TOKEN, "env-override-tok")
    srv, _jeton = veille_serveur.construire(
        cfg, hote="127.0.0.1", port=0, interne=False, project_dir=project_dir, enable_mcp=True
    )
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"
    try:
        # Old stored token is ignored when PLUGARR_MCP_TOKEN is set.
        status, _ = _http(
            f"{base}/mcp",
            method="POST",
            headers={"Authorization": f"Bearer {mcp_token}"},
            data={"jsonrpc": "2.0", "id": 1, "method": "ping"},
        )
        assert status == 401

        bearer = {"Authorization": "Bearer env-override-tok"}
        status, tools_res = _http(
            f"{base}/mcp",
            method="POST",
            headers=bearer,
            data={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert status == 200
        names = {tool["name"] for tool in tools_res["result"]["tools"]}
        assert "service_action" not in names
        assert "apply_update" not in names
        assert "get_service_logs" not in names
    finally:
        srv.shutdown()
        srv.server_close()


def test_gestionnaire_mcp_clients_routes_require_bearer_auth(tmp_path, monkeypatch):
    monkeypatch.setattr(
        mcp_clients,
        "status",
        lambda: [{"id": "claude", "label": "Claude Desktop", "detected": True, "configured": False}],
    )
    gestion = gestionnaire.Gestionnaire(verifier_maj=False)
    handler = type("BoundGestion", (gestionnaire._Gestion,), {"gestion": gestion})
    srv = gestionnaire._Serveur(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    srv.origine = f"http://127.0.0.1:{port}"
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"
    try:
        status, _ = _http(f"{base}/api/mcp/clients", headers={"Host": f"127.0.0.1:{port}"})
        assert status == 401

        status, body = _http(
            f"{base}/api/mcp/clients",
            headers={
                "Host": f"127.0.0.1:{port}",
                "Authorization": f"Bearer {gestion.jeton}",
            },
        )
        assert status == 200
        assert body["clients"][0]["id"] == "claude"
    finally:
        srv.shutdown()
        srv.server_close()
