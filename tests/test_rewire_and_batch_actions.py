"""Tests pour recablage, reparation automatique, filtres et actions groupees."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

from plugarr import admin, dashboard
from plugarr.models import ServiceInstance, StackConfig


def _make_cfg(tmp_path: Path) -> StackConfig:
    return StackConfig(
        project_name="plugarr-test",
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
        services={
            "sonarr": ServiceInstance(spec_id="sonarr", host_port=8989, api_key="k" * 16),
            "qbittorrent": ServiceInstance(spec_id="qbittorrent", host_port=8080, username="u", password="p"),
            "radarr": ServiceInstance(spec_id="radarr", host_port=7878, api_key="r" * 16, adopted=True),
        },
    )


def _post(url: str, token: str, payload: dict) -> tuple[int, dict]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Cookie": f"plugarr_token={token}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_dashboard_cards_have_category_and_service_attrs(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    html = dashboard.render(cfg, live=True)
    assert 'data-service="sonarr" data-category="arr"' in html
    assert 'data-service="qbittorrent" data-category="download"' in html
    assert 'id="btn-rewire"' in html
    assert 'id="btn-doctor-repair"' in html
    assert 'id="pa-service-cat"' in html
    assert 'data-batch="start"' in html


def test_action_all_and_rewire_and_repair_endpoints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    cfg = _make_cfg(tmp_path)
    token = admin.generate_token()
    httpd = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    base_url = f"http://127.0.0.1:{httpd.server_address[1]}"

    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(
        httpd.RequestHandlerClass.compose,
        "control",
        lambda action, sid: (calls.append((action, sid)) or True, ""),
    )
    monkeypatch.setattr(admin.orchestrator, "wait_for_arrs", lambda _c: None)
    monkeypatch.setattr(admin.orchestrator, "wait_for_download_clients", lambda _c: None)
    monkeypatch.setattr(admin.compose, "write_artifacts", lambda _c, _d: None)
    monkeypatch.setattr(admin.dashboard, "write", lambda _c, _d, failed=0: None)

    class _FakeWirer:
        def __init__(self, _c: StackConfig) -> None:
            pass

        def execute(self, on_step=None):
            return [SimpleNamespace(name="sonarr->qbt", ok=True, detail="ok")]

        def close(self) -> None:
            pass

    monkeypatch.setattr("plugarr.wiring.Wirer", _FakeWirer)
    monkeypatch.setattr(
        admin.connections,
        "entries",
        lambda _c: [{"id": "sonarr/downloadclient/qbittorrent", "source": "sonarr", "target": "qbittorrent", "kind": "downloadclient"}],
    )
    states = iter([{"state": "cassee", "detail": "ko"}, {"state": "verifiee", "detail": "ok"}])
    monkeypatch.setattr(admin.connections, "test", lambda _c, _e: next(states))
    monkeypatch.setattr(admin.connections, "repair", lambda _c, _e: True)

    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        # Stop all managed services (radarr is adopted -> skipped)
        code, body = _post(f"{base_url}/api/action-all", token, {"action": "stop"})
        assert code == 200 and body["ok"] is True
        assert set(body["services"]) == {"sonarr", "qbittorrent"}
        assert set(calls) == {("stop", "sonarr"), ("stop", "qbittorrent")}
        assert set(httpd.RequestHandlerClass.maintenance.snapshot()["intentional_stops"]) == {
            "sonarr",
            "qbittorrent",
        }

        # Invalid action rejected
        with pytest.raises(urllib.error.HTTPError) as exc:
            _post(f"{base_url}/api/action-all", token, {"action": "destroy"})
        assert exc.value.code == 400

        # Rewire
        code, rw = _post(f"{base_url}/api/rewire", token, {})
        assert code == 200 and rw["ok"] is True and rw["steps"] == 1

        # Auto-repair
        code, rp = _post(f"{base_url}/api/doctor/repair", token, {})
        assert code == 200 and rp["ok"] is True
        assert rp["repaired"] == ["sonarr/downloadclient/qbittorrent"]
    finally:
        httpd.shutdown()
        httpd.server_close()
