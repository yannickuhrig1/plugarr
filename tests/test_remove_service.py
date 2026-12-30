"""Tests pour la desinstallation propre d'un service depuis la console."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

from plugarr import admin, orchestrator
from plugarr.models import ServiceInstance, StackConfig


def _make_cfg(tmp_path: Path, services: dict[str, ServiceInstance]) -> StackConfig:
    return StackConfig(
        project_name="plugarr-test",
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
        services=services,
    )


def _inst(sid: str, port: int = 8989, *, adopted: bool = False) -> ServiceInstance:
    return ServiceInstance(spec_id=sid, host_port=port, api_key="k" * 16, adopted=adopted)


def test_remove_plan_detects_internal_companions_and_blocks_deps(tmp_path: Path) -> None:
    cfg = _make_cfg(
        tmp_path,
        {
            "qbittorrent": _inst("qbittorrent", 8080),
            "flood": _inst("flood", 3000),
            "silo": _inst("silo", 8081),
            "silo-postgres": _inst("silo-postgres", 0),
            "silo-redis": _inst("silo-redis", 0),
        },
    )
    plan_qbt = orchestrator.remove_plan(cfg, "qbittorrent")
    assert "flood" in plan_qbt["blocked_by"]

    plan_silo = orchestrator.remove_plan(cfg, "silo")
    assert not plan_silo["blocked_by"]
    assert set(plan_silo["also_removed"]) == {"silo-postgres", "silo-redis"}

    with pytest.raises(ValueError):
        orchestrator.remove_plan(cfg, "silo-postgres")

    with pytest.raises(ValueError):
        orchestrator.remove_plan(cfg, "gluetun")


def test_remove_service_preserves_data_and_respects_delete_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    media_file = tmp_path / "data" / "media" / "movie.mkv"
    media_file.parent.mkdir(parents=True)
    media_file.write_text("video", encoding="utf-8")

    radarr_cfg = tmp_path / "config" / "radarr"
    radarr_cfg.mkdir(parents=True)
    (radarr_cfg / "config.xml").write_text("<Config/>", encoding="utf-8")

    cfg = _make_cfg(
        tmp_path,
        {
            "sonarr": _inst("sonarr", 8989),
            "radarr": _inst("radarr", 7878),
        },
    )

    removed_calls: list[tuple[list[str], bool]] = []

    class _FakeCompose:
        def __init__(self, _d: Path, _n: str) -> None:
            pass

        def remove(self, services: list[str], *, remove_volumes: bool = False, timeout: int = 300):
            removed_calls.append((list(services), remove_volumes))
            return True, ""

    class _FakeWirer:
        def __init__(self, _c: StackConfig) -> None:
            pass

        def execute(self, on_step=None):
            return [SimpleNamespace(name="ok", ok=True, detail="wired")]

        def close(self) -> None:
            pass

    monkeypatch.setattr(orchestrator, "Compose", _FakeCompose)
    monkeypatch.setattr("plugarr.wiring.Wirer", _FakeWirer)
    monkeypatch.setattr(orchestrator.compose, "write_artifacts", lambda _c, _d: None)
    monkeypatch.setattr(orchestrator.dashboard, "write", lambda _c, _d, failed=0: None)
    monkeypatch.setattr(orchestrator, "volume_exists", lambda _v: False)

    ok, msg, removed = orchestrator.remove_service(
        cfg, project_dir, "radarr", delete_config=True
    )
    assert ok, msg
    assert removed == ["radarr"]
    assert removed_calls == [(["radarr"], True)]
    assert "radarr" not in cfg.services
    assert "sonarr" in cfg.services
    assert not radarr_cfg.exists()
    assert media_file.exists()


def test_remove_service_refuses_when_blocked(tmp_path: Path) -> None:
    cfg = _make_cfg(
        tmp_path,
        {
            "qbittorrent": _inst("qbittorrent", 8080),
            "flood": _inst("flood", 3000),
        },
    )
    ok, msg, removed = orchestrator.remove_service(cfg, tmp_path / "project", "qbittorrent")
    assert not ok
    assert removed == []
    assert "Flood" in msg


def test_admin_remove_endpoints(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    cfg = _make_cfg(
        tmp_path,
        {
            "sonarr": _inst("sonarr", 8989),
            "radarr": _inst("radarr", 7878),
        },
    )

    def _fake_remove(c: StackConfig, d: Path, sid: str, *, delete_config: bool = False):
        assert sid == "radarr"
        assert delete_config is True
        c.services.pop(sid, None)
        return True, "Radarr retire proprement", ["radarr"]

    monkeypatch.setattr(orchestrator, "remove_service", _fake_remove)

    token = admin.generate_token()
    httpd = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    port = httpd.server_address[1]
    base_url = f"http://127.0.0.1:{port}"
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        req = urllib.request.Request(
            f"{base_url}/api/remove-plan?service=radarr",
            headers={"Cookie": f"plugarr_token={token}"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            plan = json.loads(resp.read().decode("utf-8"))
        assert plan["service"] == "radarr"
        assert plan["blocked_by"] == []

        post = urllib.request.Request(
            f"{base_url}/api/remove",
            data=json.dumps({"service": "radarr", "delete_config": True}).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Cookie": f"plugarr_token={token}",
            },
            method="POST",
        )
        with urllib.request.urlopen(post, timeout=5) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        assert body["ok"] is True
        assert body["removed"] == ["radarr"]
    finally:
        httpd.shutdown()
        httpd.server_close()
