"""Tests pour le transcodage materiel GPU et les parametres generaux."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from plugarr import admin, compose, migrations
from plugarr.models import ServiceInstance, StackConfig


def _make_cfg(tmp_path: Path, *, gpu_accel: str = "") -> StackConfig:
    return StackConfig(
        project_name="plugarr-gpu",
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
        gpu_accel=gpu_accel,
        services={
            "jellyfin": ServiceInstance(spec_id="jellyfin", host_port=8096, api_key="j" * 16),
            "plex": ServiceInstance(spec_id="plex", host_port=32400),
            "qbittorrent": ServiceInstance(spec_id="qbittorrent", host_port=8080, username="u", password="p"),
        },
    )


def test_compose_gpu_blocks_for_jellyfin_and_plex(tmp_path: Path) -> None:
    cpu = compose.build_compose(_make_cfg(tmp_path, gpu_accel=""))
    assert "devices" not in cpu["services"]["jellyfin"]
    assert "deploy" not in cpu["services"]["plex"]

    intel = compose.build_compose(_make_cfg(tmp_path, gpu_accel="intel"))
    assert "/dev/dri:/dev/dri" in intel["services"]["jellyfin"]["devices"]
    assert "/dev/dri:/dev/dri" in intel["services"]["plex"]["devices"]

    amd = compose.build_compose(_make_cfg(tmp_path, gpu_accel="amd"))
    assert "/dev/dri:/dev/dri" in amd["services"]["jellyfin"]["devices"]

    nv = compose.build_compose(_make_cfg(tmp_path, gpu_accel="nvidia"))
    assert nv["services"]["jellyfin"]["environment"]["NVIDIA_VISIBLE_DEVICES"] == "all"
    assert nv["services"]["plex"]["deploy"]["resources"]["reservations"]["devices"][0]["driver"] == "nvidia"


def test_migration_v7_to_v8() -> None:
    raw = {
        "version": 7,
        "config_root": "/c",
        "data_root": "/d",
        "services": {"sonarr": {"spec_id": "sonarr", "host_port": 8989}},
    }
    migre, notes = migrations.migrer(raw)
    assert migre["version"] == 8
    assert "stack.yml migre en version 8" in notes


def test_general_settings_endpoints(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    cfg = _make_cfg(tmp_path)
    token = admin.generate_token()
    httpd = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    base_url = f"http://127.0.0.1:{httpd.server_address[1]}"

    monkeypatch.setattr(admin.orchestrator, "seed_all", lambda _c, only=None: [])
    monkeypatch.setattr(admin.compose, "write_artifacts", lambda _c, _d: None)
    monkeypatch.setattr(admin.dashboard, "write", lambda _c, _d, failed=0: None)
    recreated: list[list[str]] = []
    monkeypatch.setattr(
        httpd.RequestHandlerClass.compose,
        "recreate_many",
        lambda svcs: (recreated.append(list(svcs)) or True, ""),
    )

    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        req = urllib.request.Request(
            f"{base_url}/api/settings/general",
            headers={"Cookie": f"plugarr_token={token}"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            info = json.loads(resp.read().decode("utf-8"))
        assert info["has_qbittorrent"] is True
        assert info["has_media_transcoder"] is True

        post = urllib.request.Request(
            f"{base_url}/api/settings/general",
            data=json.dumps({
                "ui_language": "en",
                "language": "fr",
                "qbittorrent_ui": "vuetorrent",
                "gpu_accel": "intel",
                "apply_live": True,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json", "Cookie": f"plugarr_token={token}"},
            method="POST",
        )
        with urllib.request.urlopen(post, timeout=5) as resp:
            res = json.loads(resp.read().decode("utf-8"))
        assert res["ok"] is True
        assert cfg.ui_language == "en"
        assert cfg.language == "fr"
        assert cfg.qbittorrent_ui == "vuetorrent"
        assert cfg.gpu_accel == "intel"
        assert set(res["recreated"]) == {"qbittorrent", "jellyfin", "plex"}

        # Restore global i18n to French for subsequent tests
        admin.i18n.utiliser("fr")
    finally:
        httpd.shutdown()
        httpd.server_close()
