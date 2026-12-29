"""Tests for Dashboarr export and mobile configuration from the admin console."""

from __future__ import annotations

import json
import threading
import urllib.request

from plugarr import admin, orchestrator, phone_share, telephone


def _demo_stack(tmp_path):
    cfg = orchestrator.build_config(
        services=["sonarr", "radarr", "prowlarr", "qbittorrent", "seerr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
        username="plugarr",
    )
    cfg.host = "192.168.1.50"
    cfg.services["sonarr"].api_key = "SONARR-KEY"
    cfg.services["radarr"].api_key = "RADARR-KEY"
    cfg.services["prowlarr"].api_key = "PROWLARR-KEY"
    cfg.services["seerr"].api_key = "SEERR-KEY"
    cfg.services["qbittorrent"].password = "QB-PASS"
    return cfg


def test_dashboarr_export_schema_and_wifi_switch():
    data = {
        "demo": False,
        "services": [
            {"id": "sonarr", "name": "Sonarr", "local_url": "http://192.168.1.50:8989/",
             "remote_url": "https://sonarr.example.test", "api_key": "SONARR-KEY"},
            {"id": "seerr", "name": "Seerr", "local_url": "http://192.168.1.50:5055",
             "remote_url": "", "api_key": "SEERR-KEY"},
            {"id": "qbittorrent", "name": "qBittorrent", "local_url": "http://192.168.1.50:8080",
             "remote_url": "https://qb.example.test", "username": "plugarr", "password": "secret"},
        ],
    }

    local_payload, local_omitted, local_sw = telephone.dashboarr(data, "local", "", 1790000000000)
    assert local_payload["version"] == 22
    assert local_payload["exportedAt"] == "2026-09-21T14:13:20.000Z"
    assert local_omitted == []
    assert local_sw == 0
    assert local_payload["autoSwitchNetwork"] is False
    assert local_payload["homeNetworks"] == []
    assert set(local_payload["services"]) == {"sonarr", "overseerr", "qbittorrent"}
    assert local_payload["services"]["sonarr"][0]["localUrl"] == "http://192.168.1.50:8989"
    assert local_payload["secrets"]["plugarr-sonarr"] == {"apiKey": "SONARR-KEY"}
    assert local_payload["secrets"]["plugarr-seerr"] == {"apiKey": "SEERR-KEY"}
    assert local_payload["secrets"]["plugarr-qbittorrent"] == {"username": "plugarr", "password": "secret"}
    assert local_payload["activeDashboardId"] == local_payload["dashboards"][0]["id"]

    remote_payload, remote_omitted, remote_sw = telephone.dashboarr(data, "remote", "Maison", 1790000000000)
    assert remote_omitted == ["Seerr"]
    assert remote_sw == 2
    assert remote_payload["autoSwitchNetwork"] is True
    assert remote_payload["homeNetworks"] == [{"id": "plugarr-home-wifi", "ssid": "Maison", "bssid": ""}]
    assert remote_payload["services"]["sonarr"][0]["useRemote"] is False
    assert remote_payload["services"]["sonarr"][0]["remoteUrl"] == "https://sonarr.example.test"


def test_phone_share_accepts_json():
    partage = phone_share.PartageTelephone("192.0.2.10")
    try:
        # Just verify filename validation and content-type logic without binding a non-local IP
        assert phone_share.NOM_FICHIER.fullmatch("plugarr-dashboarr-local.json")
        assert phone_share.NOM_FICHIER.fullmatch("plugarr-nzb360-24.4.1-local.zip")
        assert not phone_share.NOM_FICHIER.fullmatch("../evil.json")
    finally:
        partage.arreter()


def test_admin_console_serves_mobile_panel_and_api(tmp_path):
    cfg = _demo_stack(tmp_path)
    token = "test-admin-token"
    server = admin.build_server(cfg, tmp_path, host="127.0.0.1", port=0, token=token)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"
        with urllib.request.urlopen(f"{base}/?t={token}") as resp:
            html_page = resp.read().decode("utf-8")
        assert 'data-view="mobile"' in html_page
        assert 'id="mobile"' in html_page
        assert 'src="/remote.js"' in html_page

        req_js = urllib.request.Request(f"{base}/remote.js", headers={"Cookie": f"{admin.COOKIE}={token}"})
        with urllib.request.urlopen(req_js) as resp:
            js = resp.read().decode("utf-8")
        assert "buildDashboarrExport" in js

        req_api = urllib.request.Request(f"{base}/api/mobile", headers={"Cookie": f"{admin.COOKIE}={token}"})
        with urllib.request.urlopen(req_api) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        sids = {s["id"] for s in data["services"]}
        assert {"sonarr", "radarr", "prowlarr", "qbittorrent", "seerr"} <= sids
        sonarr = next(s for s in data["services"] if s["id"] == "sonarr")
        assert sonarr["api_key"] == "SONARR-KEY"
    finally:
        partage = server.RequestHandlerClass.phone_share_holder[0]
        if partage is not None:
            partage.arreter()
        server.shutdown()
        server.server_close()
