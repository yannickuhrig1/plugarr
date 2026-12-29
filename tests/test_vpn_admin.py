"""Tests du pilotage Gluetun dans la console d'administration."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from plugarr import admin, compose, dashboard, orchestrator, updates, vpn_admin
from plugarr.runner import Check


def _cfg(tmp_path: Path, *, vpn: bool = True, provider: str = "protonvpn"):
    cfg = orchestrator.build_config(
        services=["sonarr", "qbittorrent", "sabnzbd"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.vpn.enabled = vpn
    if vpn:
        cfg.vpn.provider = provider
        cfg.vpn.vpn_type = "wireguard"
        cfg.vpn.wireguard_private_key = "dGVzdC1rZXktMTIzNDU2Nzg5MDEyMzQ1Njc4OTAxMjM="
        cfg.vpn.countries = "Switzerland"
    return cfg


def test_gluetun_image_pin_default_and_override(tmp_path):
    cfg = _cfg(tmp_path)
    block = compose._gluetun_block(cfg)
    assert block["image"] == compose.GLUETUN_IMAGE

    cfg.vpn.image = "qmcgaw/gluetun:v3.42.0"
    assert compose._gluetun_block(cfg)["image"] == "qmcgaw/gluetun:v3.42.0"


def test_update_target_valid_accepts_gluetun(tmp_path):
    cfg = _cfg(tmp_path)
    assert admin.update_target_valid(cfg, "gluetun", None) is True
    assert admin.update_target_valid(cfg, "gluetun", "v3.99.0") is True
    assert admin.update_target_valid(cfg, "gluetun", "v3.0.0") is False
    assert admin.update_target_valid(cfg, "gluetun", "latest") is False

    cfg.vpn.enabled = False
    assert admin.update_target_valid(cfg, "gluetun", "v3.99.0") is False


def test_apply_update_gluetun_recreates_protected_clients_and_rolls_back(tmp_path):
    cfg = _cfg(tmp_path)
    project_dir = tmp_path / "proj"
    compose.write_artifacts(cfg, project_dir)

    runner = MagicMock()
    runner.pull.return_value = (True, "pulled")
    runner.recreate_many.return_value = (True, "recreated")

    ok, msg = admin.apply_update(cfg, runner, project_dir, "gluetun", "v3.42.0")
    assert ok is True
    assert "v3.42.0" in msg
    assert cfg.vpn.image == "qmcgaw/gluetun:v3.42.0"
    runner.pull.assert_called_once_with("gluetun")
    runner.recreate_many.assert_called_once_with(["gluetun", "qbittorrent"])

    # Rollback on pull failure
    runner2 = MagicMock()
    runner2.pull.return_value = (False, "network error")
    ok2, _ = admin.apply_update(cfg, runner2, project_dir, "gluetun", "v3.43.0")
    assert ok2 is False
    assert cfg.vpn.image == "qmcgaw/gluetun:v3.42.0"


def test_updates_check_includes_gluetun_when_vpn_enabled(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    seen = []

    def fake_check_service(image, *, check_tags=True):
        seen.append(image)
        return updates.UpdateInfo(service="", image=image, current_tag="v1")

    monkeypatch.setattr(updates, "check_service", fake_check_service)
    results = updates.check(cfg)
    assert any(r.service == "gluetun" for r in results)
    assert compose.GLUETUN_IMAGE in seen


def test_normalize_locations(tmp_path):
    assert vpn_admin.normalize_locations("protonvpn", "") == ""
    assert vpn_admin.normalize_locations("protonvpn", "switzerland, netherlands, Switzerland") == "Switzerland,Netherlands"
    with pytest.raises(ValueError):
        vpn_admin.normalize_locations("protonvpn", "Atlantis")
    # Custom provider accepts free-form locations
    assert vpn_admin.normalize_locations("custom", "MyRegion") == "MyRegion"


def test_reconnect_success_and_401_hint(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    monkeypatch.setattr(vpn_admin, "exec_in", lambda *a, **kw: (True, "reconnected"))
    monkeypatch.setattr(vpn_admin.vpncheck, "reparer_port", lambda _cfg: None)
    monkeypatch.setattr(
        vpn_admin.vpncheck,
        "verifier",
        lambda _cfg: [Check("VPN qbittorrent", True, "sortie par Switzerland, Proton")],
    )

    res = vpn_admin.reconnect(cfg, wait_seconds=0)
    assert res["ok"] is True
    assert len(res["checks"]) == 1

    # 401 returns actionable hint
    monkeypatch.setattr(vpn_admin, "exec_in", lambda *a, **kw: (False, "HTTP/1.1 401 Unauthorized"))
    res401 = vpn_admin.reconnect(cfg, wait_seconds=0)
    assert res401["ok"] is False
    assert "PUT /v1/vpn/status" in res401["message"]


def test_change_location_recreates_and_rolls_back_on_error(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    project_dir = tmp_path / "proj"
    compose.write_artifacts(cfg, project_dir)

    runner = MagicMock()
    runner.recreate_many.return_value = (True, "ok")
    monkeypatch.setattr(vpn_admin.vpncheck, "reparer_port", lambda _cfg: None)
    monkeypatch.setattr(
        vpn_admin.vpncheck,
        "verifier",
        lambda _cfg: [Check("VPN qbittorrent", True, "sortie par Netherlands, Proton")],
    )

    res = vpn_admin.change_location(cfg, project_dir, runner, "netherlands", wait_seconds=0)
    assert res["ok"] is True
    assert cfg.vpn.countries == "Netherlands"
    runner.recreate_many.assert_called_once_with(["gluetun", "qbittorrent"])

    # Failure rolls back previous location
    runner_fail = MagicMock()
    runner_fail.recreate_many.return_value = (False, "boom")
    res_fail = vpn_admin.change_location(cfg, project_dir, runner_fail, "Germany", wait_seconds=0)
    assert res_fail["ok"] is False
    assert cfg.vpn.countries == "Netherlands"


def test_dashboard_renders_gluetun_card_only_when_vpn_enabled(tmp_path):
    cfg_vpn = _cfg(tmp_path / "a", vpn=True)
    html_live = dashboard.render(cfg_vpn, live=True)
    assert 'data-service="gluetun"' in html_live
    assert "vpn-reconnect" in html_live
    assert "vpn-loc-save" in html_live

    cfg_no_vpn = _cfg(tmp_path / "b", vpn=False)
    html_no = dashboard.render(cfg_no_vpn, live=True)
    assert 'data-service="gluetun"' not in html_no


def test_admin_http_gluetun_routes(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    project_dir = tmp_path / "proj"
    compose.write_artifacts(cfg, project_dir)
    token = "test-vpn-token"
    server = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    port = server.server_address[1]
    fake_compose = MagicMock()
    fake_compose.control.return_value = (True, "restarted")
    server.RequestHandlerClass.compose = fake_compose
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def _req(method: str, path: str, body: dict | None = None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}{path}?t={token}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"} if data is not None else {},
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    try:
        st, info = _req("GET", "/api/vpn")
        assert st == 200
        assert info["enabled"] is True
        assert info["provider"] == "protonvpn"
        assert info["countries"] == "Switzerland"

        # Action restart allowed for gluetun
        st, act = _req("POST", "/api/action", {"service": "gluetun", "action": "restart"})
        assert st == 200
        assert act["ok"] is True
        fake_compose.control.assert_called_once_with("restart", "gluetun")

        # Location change without confirmation is rejected
        st, err = _req("POST", "/api/vpn/location", {"countries": "Netherlands"})
        assert st == 400
        assert "error" in err

        # Update plan for gluetun includes protected client in recreation list
        st, plan = _req("GET", "/api/update-plan")
        assert st == 400  # missing service
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/update-plan?service=gluetun&target=v3.99.0&t={token}"
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            plan = json.loads(resp.read().decode("utf-8"))
        assert plan["recreation"] == ["gluetun", "qbittorrent"]

        # Reconnect endpoint
        monkeypatch.setattr(
            vpn_admin, "reconnect", lambda _cfg: {"ok": True, "message": "ok", "checks": []}
        )
        st, rec = _req("POST", "/api/vpn/reconnect", {})
        assert st == 200
        assert rec["ok"] is True
    finally:
        server.shutdown()
        server.server_close()
