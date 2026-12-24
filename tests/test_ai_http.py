"""HTTP route tests for `/api/ai/*` across admin, veille, and gestionnaire."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

from plugarr import admin, ai_client, ai_vault, compose, journal, orchestrator, veille_serveur


def _make_stack(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["sonarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.services["sonarr"].api_key = "SONARR_HTTP_SECRET_999"
    project_dir = tmp_path / "stack"
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "stack.yml").write_text(compose.render_stack(cfg), encoding="utf-8")
    (project_dir / journal.FILENAME).write_text(
        f"secret={cfg.services['sonarr'].api_key} ?apikey=URL_SECRET_777\n",
        encoding="utf-8",
    )
    return project_dir, cfg


def _req(url: str, *, method: str = "GET", headers=None, data: dict | None = None):
    body = json.dumps(data).encode("utf-8") if data is not None else None
    hdrs = dict(headers or {})
    if body is not None:
        hdrs.setdefault("Content-Type", "application/json")
    request = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(request, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            parsed = {"raw": raw}
        return exc.code, parsed


def test_admin_ai_routes_auth_redaction_and_non_blocking_lock(tmp_path, monkeypatch):
    """Unauthenticated requests get 401; GET config never returns keys; chat does NOT hold operation lock."""
    monkeypatch.setenv("PLUGARR_HOME", str(tmp_path / "home"))
    monkeypatch.delenv(ai_vault.ENV_KEY, raising=False)
    monkeypatch.setattr(ai_vault, "_active_backend", lambda: "memory")
    monkeypatch.setattr(ai_client, "detect_local_servers", list)
    monkeypatch.setattr(
        admin,
        "doctor_payload",
        lambda *a, **kw: {"findings": [], "checks": [], "failed": 0},
    )

    project_dir, cfg = _make_stack(tmp_path)
    token = "admin-test-token-123"
    server = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    auth = {"Cookie": f"{admin.COOKIE}={token}"}
    try:
        status, _ = _req(f"{base}/api/ai/config")
        assert status == 401

        status, body = _req(
            f"{base}/api/ai/config",
            method="POST",
            headers=auth,
            data={"provider": "deepseek", "api_key": "sk-admin-secret-555"},
        )
        assert status == 200
        assert body["configured"] is True
        assert "sk-admin-secret-555" not in json.dumps(body)

        status, get_body = _req(f"{base}/api/ai/config", headers=auth)
        assert status == 200
        assert "sk-admin-secret-555" not in json.dumps(get_body)

        # Hold maintenance.operation on another thread to prove /api/ai/chat does NOT deadlock on it!
        maint = server.RequestHandlerClass.maintenance
        lock_acquired = maint.operation.acquire(blocking=False)
        assert lock_acquired is True
        try:
            monkeypatch.setattr(
                server.RequestHandlerClass.ai_service,
                "chat",
                lambda msg, ctx, conversation_id=None: {
                    "status": "completed",
                    "conversation_id": "c1",
                    "assistant": f"echo:{len(msg)}",
                    "steps": [],
                    "pending_action": None,
                },
            )
            # Also send > 16 KiB to prove the dedicated 128 KiB limit works on /api/ai/chat.
            big_msg = "x" * 20000
            status, chat_body = _req(
                f"{base}/api/ai/chat",
                method="POST",
                headers=auth,
                data={"message": big_msg},
            )
            assert status == 200
            assert chat_body["assistant"] == "echo:20000"
        finally:
            maint.operation.release()

        status, bundle = _req(f"{base}/api/ai/diagnostic-bundle", headers=auth)
        assert status == 200
        assert "SONARR_HTTP_SECRET_999" not in bundle["markdown"]
        assert "URL_SECRET_777" not in bundle["markdown"]
        assert "sk-admin-secret-555" not in bundle["markdown"]
    finally:
        server.shutdown()
        server.server_close()


def test_veille_ai_routes_force_read_only_and_reject_approve(tmp_path, monkeypatch):
    """Veille server must always report read_only=True and refuse POST /api/ai/approve with 403."""
    monkeypatch.setenv("PLUGARR_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(ai_client, "detect_local_servers", list)
    project_dir, cfg = _make_stack(tmp_path)
    server, token = veille_serveur.construire(
        cfg, hote="127.0.0.1", port=0, interne=False, project_dir=project_dir
    )
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    auth = {"Cookie": f"{veille_serveur.COOKIE}={token}"}
    try:
        status, _ = _req(f"{base}/api/ai/config")
        assert status == 401

        status, body = _req(f"{base}/api/ai/config", headers=auth)
        assert status == 200
        assert body["read_only"] is True
        assert body["docker_available"] is False

        status, approve_body = _req(
            f"{base}/api/ai/approve",
            method="POST",
            headers=auth,
            data={"approval_id": "any", "approved": True},
        )
        assert status == 403
        assert "error" in approve_body
    finally:
        server.shutdown()
        server.server_close()
