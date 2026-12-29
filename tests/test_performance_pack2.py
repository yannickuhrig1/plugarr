"""Tests du Pack 2 (parallelisation et cache des mises a jour)."""

from __future__ import annotations

import json
import threading
import time
import urllib.request
from pathlib import Path
from unittest.mock import MagicMock

from plugarr import admin, compose, orchestrator, updates


def test_updates_check_runs_in_parallel_and_preserves_order(tmp_path: Path, monkeypatch):
    cfg = orchestrator.build_config(
        services=["sonarr", "radarr", "lidarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )

    def slow_check(image: str, *, check_tags: bool = True):
        time.sleep(0.25)
        return updates.UpdateInfo(service="", image=image, current_tag="1.0")

    monkeypatch.setattr(updates, "check_service", slow_check)
    start = time.monotonic()
    results = updates.check(cfg)
    elapsed = time.monotonic() - start

    assert [r.service for r in results] == ["sonarr", "radarr", "lidarr"]
    # Sequential would be >= 0.75s; parallel completes well under 0.6s
    assert elapsed < 0.6


def test_local_digests_batch_and_fallback(monkeypatch):
    calls = []

    def fake_docker(*args, timeout=60):
        calls.append(args)
        if len(args) > 4:
            return 0, "repo/a@sha256:aaa\nrepo/b@sha256:bbb\n"
        return 1, "missing"

    monkeypatch.setattr(updates, "_docker", fake_docker)
    res = updates.local_digests(["repo/a:1", "repo/b:2"])
    assert res == {"repo/a:1": "sha256:aaa", "repo/b:2": "sha256:bbb"}
    assert len(calls) == 1

    # When batch fails, falls back per image
    monkeypatch.setattr(updates, "_docker", lambda *a, **kw: (1, "not found"))
    res_fail = updates.local_digests(["repo/x:1", "repo/y:2"])
    assert res_fail == {"repo/x:1": None, "repo/y:2": None}


def test_admin_updates_endpoint_caches_and_supports_force(tmp_path: Path, monkeypatch):
    cfg = orchestrator.build_config(
        services=["sonarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    project_dir = tmp_path / "proj"
    compose.write_artifacts(cfg, project_dir)

    counter = {"calls": 0}

    def fake_payload(_cfg):
        counter["calls"] += 1
        return {"services": [{"id": "sonarr", "call": counter["calls"]}], "plugarr": {}}

    monkeypatch.setattr(admin, "updates_payload", fake_payload)
    token = "test-cache-token"
    server = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def _get(path: str):
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8"))

    try:
        r1 = _get(f"/api/updates?t={token}")
        r2 = _get(f"/api/updates?t={token}")
        assert counter["calls"] == 1
        assert r1 == r2

        r3 = _get(f"/api/updates?force=1&t={token}")
        assert counter["calls"] == 2
        assert r3["services"][0]["call"] == 2
    finally:
        server.shutdown()
        server.server_close()


def test_wait_for_arrs_and_download_clients_run_in_parallel(tmp_path: Path, monkeypatch):
    cfg = orchestrator.build_config(
        services=["sonarr", "radarr", "qbittorrent", "transmission"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )

    class SlowArr:
        def __init__(self, *a, **kw):
            self.version = "4.0"

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def wait_ready(self):
            time.sleep(0.25)

    monkeypatch.setattr(orchestrator, "ArrClient", SlowArr)
    arr_events = []
    t0 = time.monotonic()
    orchestrator.wait_for_arrs(cfg, arr_events.append)
    assert time.monotonic() - t0 < 0.45
    assert any("Sonarr 4.0" in e.message for e in arr_events)
    assert any("Radarr 4.0" in e.message for e in arr_events)

    def slow_dl(sid, url, *, api_key=""):
        time.sleep(0.25)
        return True

    monkeypatch.setattr(orchestrator, "_download_client_responds", slow_dl)
    monkeypatch.setattr(orchestrator, "_lift_qbittorrent_ban", lambda _cfg: False)
    dl_events = []
    t1 = time.monotonic()
    orchestrator.wait_for_download_clients(cfg, dl_events.append)
    assert time.monotonic() - t1 < 0.45
    assert any("qBittorrent pret" in e.message for e in dl_events)
    assert any("Transmission pret" in e.message for e in dl_events)


def test_doctor_payload_probes_new_services_in_parallel(tmp_path: Path, monkeypatch):
    cfg = orchestrator.build_config(
        services=["plex", "tautulli", "notifiarr", "jellystat", "tracearr", "wizarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    import httpx

    def fake_get(url, timeout=5.0, follow_redirects=True):
        time.sleep(0.15)
        resp = MagicMock()
        resp.status_code = 200
        return resp

    monkeypatch.setattr(httpx, "get", fake_get)
    monkeypatch.setattr(orchestrator, "diagnostic", lambda *_a, **_kw: [])
    monkeypatch.setattr(admin.diagnostics, "connection_checks", lambda _cfg: [])
    monkeypatch.setattr(admin.diagnostics, "compose_drift", lambda *_a, **_kw: None)
    monkeypatch.setattr(admin.vpncheck, "verifier", lambda _cfg: [])

    t0 = time.monotonic()
    payload = admin.doctor_payload(cfg, tmp_path / "proj", runner=None)
    elapsed = time.monotonic() - t0

    api_checks = [c for c in payload["checks"] if c.get("probe") == "api"]
    http_ids = {"plex", "tautulli", "notifiarr", "jellystat", "tracearr", "wizarr"}
    http_checks = [c for c in api_checks if c["service"] in http_ids]
    assert len(http_checks) == 6
    assert all(c["ok"] for c in http_checks)
    # 6 * 0.15s = 0.9s sequentially; parallel < 0.55s
    assert elapsed < 0.55


def test_connection_checks_run_in_parallel_and_preserve_order(tmp_path: Path, monkeypatch):
    from plugarr import connections, diagnostics

    cfg = orchestrator.build_config(
        services=["sonarr", "radarr", "lidarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    fake_edges = [
        {"id": f"e{i}", "source": "sonarr", "target": f"t{i}", "kind": "k"}
        for i in range(3)
    ]
    monkeypatch.setattr(connections, "entries", lambda _cfg: fake_edges)

    def slow_test(_cfg, edge):
        time.sleep(0.2)
        return {"state": "verifiee", "detail": f"ok-{edge['id']}"}

    monkeypatch.setattr(connections, "test", slow_test)
    t0 = time.monotonic()
    checks = diagnostics.connection_checks(cfg)
    elapsed = time.monotonic() - t0

    assert [c["edge_id"] for c in checks] == ["e0", "e1", "e2"]
    assert elapsed < 0.5


def test_updates_check_uses_batch_local_digests_for_unpinned_images(tmp_path: Path, monkeypatch):
    cfg = orchestrator.build_config(
        services=["sonarr", "radarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    inspect_calls = []

    def fake_docker(*args, timeout=60):
        if args[:2] == ("image", "inspect"):
            inspect_calls.append(args)
            return 0, "repo/sonarr@sha256:aaa\nrepo/radarr@sha256:bbb\n"
        return 1, "unavailable"

    monkeypatch.setattr(updates, "_docker", fake_docker)
    monkeypatch.setattr(updates, "remote_digest", lambda _img: "sha256:aaa")
    results = updates.check(cfg, check_tags=False)

    assert len(inspect_calls) == 1
    assert len(results) == 2
    assert results[0].rebuilt is False
    assert results[1].rebuilt is True


def test_welcome_screen_render_docker_ignores_unmounted():
    from plugarr.tui.screens import WelcomeScreen

    screen = WelcomeScreen()
    # Not mounted: must return cleanly without raising NoMatches
    screen._render_docker("ok", True)
