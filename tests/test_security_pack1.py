"""Tests du Pack 1 (securite console et caviardage)."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

from plugarr import admin, compose, dashboard, diagnostics, orchestrator


def test_dashboard_live_script_has_no_innerhtml(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["sonarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    page = dashboard.render(cfg, live=True)
    # No innerHTML assignment in the live console script
    assert "etat.innerHTML" not in page
    assert "zone.innerHTML" not in page
    # URL scheme check before constructing link
    assert r"/^https:\/\//i.test(moi.url)" in page


def test_diagnostics_known_secrets_masks_all_tokens(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["plex"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
        plex_claim="claim-PLEXSECRET123456",
    )
    cfg.remote_access.tunnel_token = "cf-tunnel-TOKEN1234567890"
    cfg.remote_access.dns_token = "ts-dns-TOKEN1234567890"
    cfg.mcp_token_hash = "sha256:MCPHASH1234567890abcdef"

    checks = [
        {
            "name": "test",
            "ok": False,
            "detail": (
                "cf=cf-tunnel-TOKEN1234567890 "
                "dns=ts-dns-TOKEN1234567890 "
                "claim=claim-PLEXSECRET123456 "
                "mcp=sha256:MCPHASH1234567890abcdef"
            ),
        }
    ]
    diagnostics.redact_checks(checks, cfg)
    detail = checks[0]["detail"]
    assert "cf-tunnel-TOKEN1234567890" not in detail
    assert "ts-dns-TOKEN1234567890" not in detail
    assert "claim-PLEXSECRET123456" not in detail
    assert "sha256:MCPHASH1234567890abcdef" not in detail
    assert "<masque>" in detail


def test_admin_post_enforces_origin_header(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["sonarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    project_dir = tmp_path / "proj"
    compose.write_artifacts(cfg, project_dir)
    token = "test-origin-token"
    server = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def _post(origin: str | None):
        headers = {"Content-Type": "application/json"}
        if origin is not None:
            headers["Origin"] = origin
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/action?t={token}",
            data=json.dumps({"service": "unknown", "action": "restart"}).encode("utf-8"),
            method="POST",
            headers=headers,
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    try:
        # Cross-origin POST rejected with 403
        st_evil, body_evil = _post("https://evil.example")
        assert st_evil == 403
        assert "Origine" in body_evil["error"]

        # Same-origin POST passes origin check (hits 400 unknown service)
        st_ok, _ = _post(f"http://127.0.0.1:{port}")
        assert st_ok == 400

        # Non-browser POST without Origin passes origin check
        st_none, _ = _post(None)
        assert st_none == 400
    finally:
        server.shutdown()
        server.server_close()
