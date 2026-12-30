"""Tests pour les notifications externes et les alertes d'espace disque."""

from __future__ import annotations

import json
import threading
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

from plugarr import admin, notifications
from plugarr.maintenance import Maintenance
from plugarr.models import ServiceInstance, StackConfig


def _make_cfg(tmp_path: Path) -> StackConfig:
    return StackConfig(
        project_name="plugarr-notif",
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
        services={
            "sonarr": ServiceInstance(spec_id="sonarr", host_port=8989, api_key="k" * 16),
        },
    )


def test_merge_redact_and_collect_secrets() -> None:
    merged = notifications.merge_channels(
        {},
        {
            "discord": {"enabled": True, "webhook_url": "https://discord.com/api/webhooks/1/secret"},
            "telegram": {"enabled": True, "bot_token": "123:SECRET", "chat_id": "42"},
            "ntfy": {"enabled": False, "url": "https://ntfy.sh", "topic": "plugarr", "token": "tk_ntfy"},
        },
    )
    # Preserves existing secret when blank string submitted
    merged2 = notifications.merge_channels(
        merged,
        {"discord": {"enabled": True, "webhook_url": ""}},
    )
    assert merged2["discord"]["webhook_url"] == "https://discord.com/api/webhooks/1/secret"

    redacted = notifications.redact_channels(merged2)
    assert redacted["discord"]["webhook_url"] == ""
    assert redacted["discord"]["has_webhook_url"] is True
    assert redacted["telegram"]["bot_token"] == ""
    assert redacted["telegram"]["has_bot_token"] is True
    assert redacted["telegram"]["chat_id"] == "42"

    secrets = notifications.collect_secrets(merged2)
    assert "https://discord.com/api/webhooks/1/secret" in secrets
    assert "123:SECRET" in secrets
    assert "tk_ntfy" in secrets


def test_url_validation_rejects_bad_schemes() -> None:
    with pytest.raises(ValueError):
        notifications.merge_channels({}, {"discord": {"enabled": True, "webhook_url": "file:///etc/passwd"}})
    with pytest.raises(ValueError):
        notifications.merge_channels({}, {"gotify": {"enabled": True, "url": "javascript:alert(1)"}})


def test_dispatch_all_five_providers(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, dict]] = []

    class _FakeResp:
        status_code = 200

    class _FakeClient:
        def __init__(self, timeout: float = 8.0) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def post(self, url: str, **kwargs):
            calls.append((url, kwargs))
            return _FakeResp()

    monkeypatch.setattr(notifications.httpx, "Client", _FakeClient)

    channels = {
        "discord": {"enabled": True, "webhook_url": "https://discord.com/api/webhooks/1/a"},
        "telegram": {"enabled": True, "bot_token": "tok", "chat_id": "99"},
        "ntfy": {"enabled": True, "url": "https://ntfy.sh", "topic": "mytopic", "token": "ntfytok"},
        "gotify": {"enabled": True, "url": "https://gotify.example", "token": "gtok"},
        "webhook": {"enabled": True, "url": "https://hook.example/in", "secret_header": "shhh"},
    }
    res = notifications.dispatch_alert(
        channels, project="demo", key="services:sonarr", active=True, title="Sonarr down"
    )
    assert len(res) == 5
    assert all(r["ok"] for r in res)
    assert len(calls) == 5


def test_maintenance_disk_alert_and_redaction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (tmp_path / "data").mkdir()
    (tmp_path / "config").mkdir()

    cfg = _make_cfg(tmp_path)
    maint = Maintenance(cfg, project_dir)
    maint.configure({
        "notifications": {"disk": True, "disk_threshold_gb": 50, "disk_threshold_pct": 15},
        "channels": {"discord": {"enabled": True, "webhook_url": "https://discord.com/api/webhooks/9/secretval"}},
    })

    snap = maint.snapshot()
    assert snap["notification_channels"]["discord"]["webhook_url"] == ""
    assert snap["notification_channels"]["discord"]["has_webhook_url"] is True
    assert "<masque>" in maint.safe_error(RuntimeError("boom https://discord.com/api/webhooks/9/secretval"))

    monkeypatch.setattr(
        "plugarr.maintenance.shutil.disk_usage",
        lambda _p: SimpleNamespace(total=100 * 1_073_741_824, free=10 * 1_073_741_824),
    )
    checks = maint.check_disk_space()
    assert checks and checks[0]["low"] is True
    assert maint.snapshot()["alerts"][f"disk:{checks[0]['label']}"]["active"] is True


def test_admin_notifications_test_endpoint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    cfg = _make_cfg(tmp_path)
    token = admin.generate_token()
    httpd = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    base_url = f"http://127.0.0.1:{httpd.server_address[1]}"

    monkeypatch.setattr(
        notifications,
        "test_channel",
        lambda provider, _c, project: (True, f"sent {provider} for {project}"),
    )

    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        req = urllib.request.Request(
            f"{base_url}/api/notifications/test",
            data=json.dumps({"provider": "discord", "config": {"enabled": True, "webhook_url": "https://discord.com/api/webhooks/1/x"}}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Cookie": f"plugarr_token={token}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        assert body["ok"] is True
        assert "discord" in body["message"]
    finally:
        httpd.shutdown()
        httpd.server_close()
