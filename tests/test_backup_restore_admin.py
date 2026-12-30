"""Tests pour la restauration d'une sauvegarde depuis la console."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import pytest
import yaml

from plugarr import admin, sauvegarde
from plugarr.maintenance import Maintenance
from plugarr.models import ServiceInstance, StackConfig


def _make_cfg(tmp_path: Path, project_name: str = "plugarr-test") -> StackConfig:
    return StackConfig(
        project_name=project_name,
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
        services={
            "sonarr": ServiceInstance(spec_id="sonarr", host_port=8989, api_key="k" * 16),
        },
    )


def _create_backup_zip(archive: Path, cfg: StackConfig, *, host: str = "restored.local") -> Path:
    archive.parent.mkdir(parents=True, exist_ok=True)
    restored_cfg = cfg.model_copy(update={"host": host})
    data = restored_cfg.model_dump(mode="json", exclude={"project_dir"})
    manifest = {
        "format": sauvegarde.FORMAT,
        "date": "2026-12-30T12:00:00+00:00",
        "project_name": cfg.project_name,
        "config_root": cfg.config_root,
        "data_root": cfg.data_root,
        "services": sorted(cfg.services),
        "volumes": [],
        "a_chaud": False,
    }
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr(sauvegarde.MANIFESTE, json.dumps(manifest))
        zf.writestr("projet/stack.yml", yaml.safe_dump(data, sort_keys=False))
        zf.writestr("config/sonarr/config.xml", "<Config><Port>8989</Port></Config>")
    return archive


def test_maintenance_restore_reloads_cfg_and_sets_grace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    cfg = _make_cfg(tmp_path)
    archive = _create_backup_zip(project_dir / "backups" / "plugarr-demo.zip", cfg, host="nas.local")

    class _FakeCompose:
        def __init__(self, _d: Path, _n: str) -> None:
            pass

        def stop(self, timeout: int = 300, *, sauf: tuple[str, ...] = ()):
            return True, ""

        def up(self, timeout: int = 1800):
            return True, ""

    monkeypatch.setattr("plugarr.runner.Compose", _FakeCompose)
    monkeypatch.setattr("plugarr.dashboard.write", lambda _c, _d, failed=0: None)

    safety_calls: list[Path] = []

    def _fake_save(c, p, dest, on_progress=None):
        safety_calls.append(dest)
        return _create_backup_zip(dest, c, host=c.host)

    monkeypatch.setattr(sauvegarde, "sauvegarder", _fake_save)

    maint = Maintenance(cfg, project_dir)
    res = maint.restore(archive, safety_backup=True)
    assert res["safety_archive"] is not None
    assert len(safety_calls) == 1
    assert cfg.host == "nas.local"
    assert (tmp_path / "config" / "sonarr" / "config.xml").is_file()
    assert maint.surveillance_en_pause() is True
    assert maint.arret_pour_sauvegarde.is_set() is False


def test_maintenance_restore_rejects_bad_archive(tmp_path: Path) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    bad = project_dir / "backups" / "plugarr-bad.zip"
    bad.parent.mkdir(parents=True)
    bad.write_bytes(b"not-a-zip")

    maint = Maintenance(_make_cfg(tmp_path), project_dir)
    with pytest.raises(ValueError):
        maint.restore(bad, safety_backup=False)


def test_admin_backup_inspect_and_restore_endpoints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    cfg = _make_cfg(tmp_path)
    archive = _create_backup_zip(project_dir / "backups" / "plugarr-ok.zip", cfg, host="box.local")

    token = admin.generate_token()
    httpd = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    base_url = f"http://127.0.0.1:{httpd.server_address[1]}"

    monkeypatch.setattr(
        httpd.RequestHandlerClass.maintenance,
        "restore",
        lambda path, safety_backup=True: {
            "manifest": sauvegarde.lire_manifeste(path),
            "safety_archive": "safety.zip" if safety_backup else None,
        },
    )

    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        # Path traversal must be rejected
        req_bad = urllib.request.Request(
            f"{base_url}/api/backup/inspect?name=../secret.zip",
            headers={"Cookie": f"plugarr_token={token}"},
        )
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(req_bad, timeout=5)
        assert exc.value.code == 404

        # Inspect valid archive
        req_ins = urllib.request.Request(
            f"{base_url}/api/backup/inspect?name=plugarr-ok.zip",
            headers={"Cookie": f"plugarr_token={token}"},
        )
        with urllib.request.urlopen(req_ins, timeout=5) as resp:
            info = json.loads(resp.read().decode("utf-8"))
        assert info["ok"] is True
        assert info["manifest"]["services"] == ["sonarr"]

        # Restore by JSON filename
        req_rst = urllib.request.Request(
            f"{base_url}/api/backup/restore",
            data=json.dumps({"filename": "plugarr-ok.zip", "safety_backup": True}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Cookie": f"plugarr_token={token}"},
            method="POST",
        )
        with urllib.request.urlopen(req_rst, timeout=5) as resp:
            res = json.loads(resp.read().decode("utf-8"))
        assert res["ok"] is True
        assert res["safety_archive"] == "safety.zip"

        # Restore by binary upload
        req_up = urllib.request.Request(
            f"{base_url}/api/backup/restore?safety_backup=0",
            data=archive.read_bytes(),
            headers={
                "Content-Type": "application/octet-stream",
                "Cookie": f"plugarr_token={token}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req_up, timeout=5) as resp:
            res_up = json.loads(resp.read().decode("utf-8"))
        assert res_up["ok"] is True
        assert res_up["safety_archive"] is None
    finally:
        httpd.shutdown()
        httpd.server_close()
