"""Tests pour Deluge sous VPN, caviardage plex_claim et journaux console."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import MagicMock

from plugarr import admin, ai_tools, compose, dashboard, i18n, orchestrator


def test_deluge_protected_by_gluetun_vpn(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["deluge"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.vpn.enabled = True
    cfg.vpn.provider = "protonvpn"
    cfg.vpn.vpn_type = "wireguard"
    cfg.vpn.wireguard_private_key = "dGVzdC1rZXktMTIzNDU2Nzg5MDEyMzQ1Njc4OTAxMjM="

    assert cfg.vpn.protects("deluge") is True
    doc = compose.build_compose(cfg)
    assert doc["services"]["deluge"]["network_mode"] == "service:gluetun"
    assert "8112:8112" in doc["services"]["gluetun"]["ports"]


def test_plex_claim_is_redacted_in_ai_tools(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["plex"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
        plex_claim="claim-SUPERSECRETTOKEN1234",
    )
    raw = "starting plex with PLEX_CLAIM=claim-SUPERSECRETTOKEN1234 ok"
    redacted = ai_tools.redact_text(raw, cfg)
    assert "claim-SUPERSECRETTOKEN1234" not in redacted
    assert "<masque>" in redacted


def test_dashboard_renders_logs_button_and_panel_in_fr_and_en(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["sonarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    prev = i18n.langue()
    try:
        i18n.utiliser("fr")
        fr_html = dashboard.render(cfg, live=True)
        assert 'class="logs"' in fr_html
        assert 'id="logs-panel"' in fr_html
        assert "journaux" in fr_html

        i18n.utiliser("en")
        en_html = dashboard.render(cfg, live=True)
        assert '"logs_title": "Redacted logs: "' in en_html
        assert "refresh" in en_html
    finally:
        i18n.utiliser(prev)


def test_admin_api_logs_redacts_secrets_and_validates_service(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["sonarr", "qbittorrent"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
        plex_claim="claim-VERYSECRETCLAIM5678",
    )
    cfg.vpn.enabled = True
    cfg.vpn.provider = "protonvpn"
    cfg.vpn.vpn_type = "wireguard"
    cfg.vpn.wireguard_private_key = "WGSECRETKEY_1234567890_ABCDEFGH"

    project_dir = tmp_path / "proj"
    compose.write_artifacts(cfg, project_dir)
    token = "test-logs-token"
    server = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    port = server.server_address[1]
    sonarr_key = cfg.services["sonarr"].api_key or ""
    qbt_pass = cfg.services["qbittorrent"].password or ""
    fake_compose = MagicMock()
    fake_compose.logs.return_value = (
        f"line1 api={sonarr_key}\n"
        f"line2 pass={qbt_pass}\n"
        f"line3 wg=WGSECRETKEY_1234567890_ABCDEFGH\n"
        f"line4 claim=claim-VERYSECRETCLAIM5678\n"
    )
    server.RequestHandlerClass.compose = fake_compose
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def _get(path: str):
        req = urllib.request.Request(f"http://127.0.0.1:{port}{path}&t={token}")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    try:
        st, body = _get("/api/logs?service=sonarr&tail=50")
        assert st == 200
        assert body["ok"] is True
        assert sonarr_key not in body["content"]
        assert qbt_pass not in body["content"]
        assert "WGSECRETKEY_1234567890_ABCDEFGH" not in body["content"]
        assert "claim-VERYSECRETCLAIM5678" not in body["content"]
        assert "<masque>" in body["content"]

        # Gluetun allowed when VPN enabled
        st_g, body_g = _get("/api/logs?service=gluetun&tail=20")
        assert st_g == 200
        assert body_g["service"] == "gluetun"

        # Unknown service rejected
        st_bad, _ = _get("/api/logs?service=unknown_svc&tail=20")
        assert st_bad == 400
    finally:
        server.shutdown()
        server.server_close()
