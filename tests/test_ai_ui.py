"""UI rendering, packaging, crash-recovery, and webwizard `/api/ai/*` tests (PR 3)."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

from plugarr import (
    admin,
    ai_client,
    ai_vault,
    compose,
    dashboard,
    gestionnaire,
    journal,
    orchestrator,
    veille_serveur,
    webwizard,
)


def _make_stack(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["sonarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.services["sonarr"].api_key = "SONARR_UI_SECRET_8888"
    project_dir = tmp_path / "stack"
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "stack.yml").write_text(compose.render_stack(cfg), encoding="utf-8")
    (project_dir / journal.FILENAME).write_text(
        f"InstallAborted: api={cfg.services['sonarr'].api_key}\n",
        encoding="utf-8",
    )
    return project_dir, cfg


def _http(url: str, *, method: str = "GET", headers=None, data: dict | None = None):
    body = json.dumps(data).encode("utf-8") if data is not None else None
    hdrs = dict(headers or {})
    if body is not None:
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")


def test_dashboard_embeds_ai_panel_only_in_live_mode(tmp_path):
    """Static offline HTML reports must stay unchanged; live console mounts the AI panel."""
    _project_dir, cfg = _make_stack(tmp_path)
    static_html = dashboard.render(cfg, live=False)
    live_html = dashboard.render(cfg, live=True)

    assert "ai-panel.js" not in static_html
    assert "plugarr-ai-root" not in static_html

    assert "/ai-panel.css" in live_html
    assert "/ai-panel.js" in live_html
    assert 'id="plugarr-ai-root"' in live_html


def test_admin_and_veille_serve_ai_panel_assets(tmp_path, monkeypatch):
    """Both `admin.py` and `veille_serveur.py` must serve ai-panel assets behind auth."""
    monkeypatch.setenv("PLUGARR_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(ai_client, "detect_local_servers", list)
    project_dir, cfg = _make_stack(tmp_path)

    # Admin console
    token = "tok-ui-admin"
    srv = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        status, _ = _http(f"http://127.0.0.1:{port}/ai-panel.js")
        assert status == 401
        status, js = _http(
            f"http://127.0.0.1:{port}/ai-panel.js",
            headers={"Cookie": f"{admin.COOKIE}={token}"},
        )
        assert status == 200
        assert "PlugArrAI" in js
        status, css = _http(
            f"http://127.0.0.1:{port}/ai-panel.css",
            headers={"Cookie": f"{admin.COOKIE}={token}"},
        )
        assert status == 200
        assert ".pai-panel" in css
    finally:
        srv.shutdown()
        srv.server_close()

    # Veille read-only server
    vsrv, vtok = veille_serveur.construire(
        cfg, hote="127.0.0.1", port=0, interne=False, project_dir=project_dir
    )
    vport = vsrv.server_address[1]
    vt = threading.Thread(target=vsrv.serve_forever, daemon=True)
    vt.start()
    try:
        status, page = _http(
            f"http://127.0.0.1:{vport}/",
            headers={"Cookie": f"{veille_serveur.COOKIE}={vtok}"},
        )
        assert status == 200
        assert 'data-read-only="true"' in page
        status, js = _http(
            f"http://127.0.0.1:{vport}/ai-panel.js",
            headers={"Cookie": f"{veille_serveur.COOKIE}={vtok}"},
        )
        assert status == 200
        assert "PlugArrAI" in js
    finally:
        vsrv.shutdown()
        vsrv.server_close()


def test_ai_panel_hidden_fix_auto_preset_and_overlay():
    """Verify `[hidden]` override, provider auto-preset, and floating overlay drawer."""
    web_dir = Path(__file__).resolve().parent.parent / "src" / "plugarr" / "web"
    css = (web_dir / "ai-panel.css").read_text(encoding="utf-8")
    js = (web_dir / "ai-panel.js").read_text(encoding="utf-8")

    assert ".pai-panel [hidden]" in css
    assert ".pai-fab" in css
    assert ".pai-drawer" in css
    assert "display: none !important" in css

    assert "applyProviderPreset" in js
    assert "providerSelect.addEventListener('change'" in js
    assert "openOverlay" in js
    assert "closeOverlay" in js
    assert "pai-fab" in js
    assert "createAgentAvatar" in js
    assert "setThinking" in js
    assert "is-thinking" in js
    assert "pai-msg-thinking" in js
    assert "innerHTML" not in js
    assert "pai-orbit" in css
    assert "pai-a-think" in css
    assert ".pai-drawer .pai-panel > *" in css
    assert "flex-shrink: 0" in css
    assert "max-height: 150px" in css
    assert "word-break: break-word" in css
    assert "100dvh" in css


def test_gestionnaire_exposes_ai_panel_markup_and_assets():
    """PlugArr Administration HTML/static map must load ai-panel.css and ai-panel.js."""
    assert "/ai-panel.css" in gestionnaire._STATIQUES
    assert "/ai-panel.js" in gestionnaire._STATIQUES
    web_dir = Path(__file__).resolve().parent.parent / "src" / "plugarr" / "web"
    html = (web_dir / "gestionnaire.html").read_text(encoding="utf-8")
    assert 'href="/ai-panel.css"' in html
    assert 'src="/ai-panel.js"' in html
    assert 'id="plugarr-ai-root"' in html


def test_webwizard_error_recovery_ui_and_no_key_diagnostic_bundle(tmp_path, monkeypatch):
    """Wizard error screens must expose AI + free redacted copy fallback (works with no API key)."""
    monkeypatch.setenv("PLUGARR_HOME", str(tmp_path / "home"))
    monkeypatch.delenv(ai_vault.ENV_KEY, raising=False)
    monkeypatch.setattr(ai_vault, "_active_backend", lambda: "memory")
    ai_vault.delete_api_key()
    monkeypatch.setattr(ai_client, "detect_local_servers", list)
    monkeypatch.setattr(
        admin,
        "doctor_payload",
        lambda *a, **kw: {"findings": [], "checks": [], "failed": 0},
    )

    project_dir, _cfg = _make_stack(tmp_path)
    srv = webwizard.WizardServer(project_dir, port=0, demo=False)
    port = srv.server_address[1]
    token = srv.token
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    headers = {"Authorization": f"Bearer {token}", "Host": f"127.0.0.1:{port}"}
    try:
        # HTML & static assets
        status, html = _http(f"{base}/", headers={"Host": f"127.0.0.1:{port}"})
        assert status == 200
        assert 'id="error-ai-diagnose"' in html
        assert 'id="error-copy-bundle"' in html
        assert 'id="progress-ai-diagnose"' in html
        assert 'id="progress-copy-bundle"' in html
        assert 'id="ai-modal"' in html

        status, js = _http(f"{base}/ai-panel.js", headers={"Host": f"127.0.0.1:{port}"})
        assert status == 200
        assert "PlugArrAI" in js

        # Diagnostic bundle works with NO API key configured and redacts secrets!
        status, raw = _http(f"{base}/api/ai/diagnostic-bundle", headers=headers)
        assert status == 200
        bundle = json.loads(raw)
        assert "# Diagnostic PlugArr" in bundle["markdown"]
        assert "SONARR_UI_SECRET_8888" not in bundle["markdown"]

        # Unauthenticated call rejected with 401
        status, _ = _http(f"{base}/api/ai/config", headers={"Host": f"127.0.0.1:{port}"})
        assert status == 401

        # Approval endpoint rejects missing approval_id cleanly
        status, err_raw = _http(
            f"{base}/api/ai/approve",
            method="POST",
            headers=headers,
            data={"approval_id": "unknown-id", "approved": True},
        )
        assert status == 404
        assert "error" in json.loads(err_raw)
    finally:
        srv.shutdown()
        srv.server_close()


def test_admin_persists_ai_token_store_across_http_requests(tmp_path: Path):
    """Regression: plan_update in request 1 must stay valid for apply_update in request 2."""
    from plugarr import ai_tools, mcp_http

    proj, cfg = _make_stack(tmp_path)
    mcp_tok = "test-mcp-bearer-token-123456"
    cfg.mcp_enabled = True
    cfg.mcp_token_hash = mcp_http.hash_token(mcp_tok)
    compose.write_artifacts(cfg, proj)
    srv = admin.build_server(
        cfg, proj, host="127.0.0.1", port=0, token="tok-persist", enable_mcp=True
    )
    port = srv.server_address[1]
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()

    try:
        store = srv.RequestHandlerClass.ai_token_store
        assert isinstance(store, ai_tools.TokenStore)

        payload = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "plan_update",
                    "arguments": {"project_dir": str(proj), "services": ["sonarr"]},
                },
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/mcp",
            data=payload,
            method="POST",
            headers={
                "Authorization": f"Bearer {mcp_tok}",
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            plan_resp = json.loads(resp.read().decode("utf-8"))

        plan_data = json.loads(plan_resp["result"]["content"][0]["text"])
        token = plan_data["confirmation_token"]
        assert token

        # Token issued in request 1 survives into the shared server TokenStore
        # so request 2 (/api/ai/approve or /mcp apply_update) can consume it.
        store.consume(
            token,
            project_dir=proj,
            services=["sonarr"],
            targets={},
            wiring=False,
        )
    finally:
        srv.shutdown()
        srv.server_close()
