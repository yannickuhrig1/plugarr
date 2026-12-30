"""Controlled update preview and live verification boundaries."""

from types import SimpleNamespace

from typer.testing import CliRunner

from plugarr import cli, compose, maintenance, orchestrator, update_operation


def test_upgrade_preview_does_not_write_or_start_operations(tmp_path, monkeypatch):
    cfg = orchestrator.build_config(
        services=["sonarr"], config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.services["sonarr"].image = "lscr.io/linuxserver/sonarr:0.0.1"
    stack = tmp_path / "stack.yml"
    stack.write_text(compose.render_stack(cfg), encoding="utf-8")
    before = stack.read_bytes()
    monkeypatch.setattr(cli, "_annoncer_nouvelle_version", lambda: None)
    monkeypatch.setattr(
        cli.journal, "start",
        lambda *_args: (_ for _ in ()).throw(AssertionError("preview started journal")),
    )
    monkeypatch.setattr(
        cli.sauvegarde, "sauvegarder",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("preview wrote backup")),
    )

    result = CliRunner().invoke(cli.app, ["upgrade", "--project-dir", str(tmp_path),
                                           "--dry-run", "--skip-wire"])
    assert result.exit_code == 0, result.output
    assert "Pré-rapport" in result.output
    assert stack.read_bytes() == before
    assert sorted(path.name for path in tmp_path.iterdir()) == ["stack.yml"]


def test_upgrade_blocks_wiring_unbacked_adopted_service(tmp_path, monkeypatch):
    cfg = orchestrator.build_config(
        services=["sonarr"], config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.services["sonarr"].adopted = True
    stack = tmp_path / "stack.yml"
    stack.write_text(compose.render_stack(cfg), encoding="utf-8")
    before = stack.read_bytes()
    monkeypatch.setattr(cli, "_annoncer_nouvelle_version", lambda: None)
    result = CliRunner().invoke(cli.app, ["upgrade", "--project-dir", str(tmp_path),
                                           "--dry-run"])
    assert result.exit_code == 2
    assert "--skip-wire" in result.output
    assert stack.read_bytes() == before


def test_post_validation_fails_on_unhealthy_service_or_broken_link(tmp_path, monkeypatch):
    from plugarr import admin

    cfg = orchestrator.build_config(
        services=["sonarr"], config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    monkeypatch.setattr(
        admin, "doctor_payload",
        lambda *_args: {"checks": [
            {"name": "Etat Sonarr", "ok": False},
            {"name": "API Sonarr", "ok": True},
            {"name": "Liaison Sonarr -> Prowlarr", "ok": False},
        ]},
    )
    result = update_operation.verify(cfg, tmp_path, object(), ["sonarr"], attempts=1)
    assert result["ok"] is False
    assert len(result["checks"]) == 3


def test_failed_probe_is_reported_as_failed_validation(tmp_path, monkeypatch):
    from plugarr import admin

    monkeypatch.setattr(
        admin, "doctor_payload",
        lambda *_args: (_ for _ in ()).throw(OSError("token=private")),
    )
    result = update_operation.verify(object(), tmp_path, object(), ["sonarr"], attempts=1)
    assert result["ok"] is False
    assert result["checks"][0]["detail"] == "OSError"


def test_strict_preupdate_backup_keeps_older_archives(tmp_path, monkeypatch):
    cfg = orchestrator.build_config(
        services=["sonarr"], config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    worker = maintenance.Maintenance(cfg, tmp_path, persistent=False)
    directory = tmp_path / "backups"
    directory.mkdir()
    old = directory / "plugarr-older.zip"
    old.write_bytes(b"older archive")
    worker.state["archives"] = [old.name]
    worker.state["schedule"]["keep"] = 1

    def fake_backup(_cfg, _project_dir, destination, *, strict):
        assert strict
        destination.write_bytes(b"new archive")
        return SimpleNamespace(archive=destination)

    monkeypatch.setattr(maintenance.sauvegarde, "sauvegarder", fake_backup)
    worker.backup(strict=True)
    assert old.read_bytes() == b"older archive"
    assert old.name in worker.state["archives"]


def test_upgrade_replays_wiring_with_real_wirer(tmp_path, monkeypatch):
    from plugarr import journal, wiring

    cfg = orchestrator.build_config(
        services=["sonarr"], config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.services["sonarr"].image = "lscr.io/linuxserver/sonarr:0.0.1"
    stack = tmp_path / "stack.yml"
    stack.write_text(compose.render_stack(cfg), encoding="utf-8")

    monkeypatch.setattr(cli, "_annoncer_nouvelle_version", lambda: None)
    monkeypatch.setattr(cli.sauvegarde, "sauvegarder", lambda *_a, **_kw: None)
    monkeypatch.setattr(cli.Compose, "pull", lambda self, _sid: (True, "ok"))
    monkeypatch.setattr(cli.Compose, "recreate", lambda self, _sid: (True, "ok"))

    events = []
    monkeypatch.setattr(
        cli.orchestrator, "wait_for_arrs", lambda *_a, **_kw: events.append("wait_arrs")
    )
    monkeypatch.setattr(
        cli.orchestrator, "wait_for_download_clients", lambda *_a, **_kw: events.append("wait_dl")
    )
    monkeypatch.setattr(
        cli.update_operation,
        "verify",
        lambda *_a, **_kw: {"ok": True, "checks": []},
    )

    real_write_artifacts = compose.write_artifacts

    def spy_write_artifacts(cfg_arg, project_dir_arg):
        events.append("write_artifacts")
        return real_write_artifacts(cfg_arg, project_dir_arg)

    monkeypatch.setattr(cli.compose, "write_artifacts", spy_write_artifacts)

    def synthetic_plan(self):
        return [
            wiring.WiringStep(
                name="sonarr_synthetic",
                run=lambda: (
                    events.append("step_ran")
                    or wiring.StepResult(name="sonarr_synthetic", ok=True, detail="ok")
                ),
            )
        ]

    # Do NOT mock Wirer.execute or replace Wirer: a wrong method name must raise AttributeError.
    monkeypatch.setattr(wiring.Wirer, "build_plan", synthetic_plan)

    result = CliRunner().invoke(
        cli.app, ["upgrade", "--project-dir", str(tmp_path), "--yes"]
    )
    try:
        assert result.exit_code == 0, result.output
        assert "step_ran" in events
        assert events.index("wait_arrs") < events.index("step_ran")
        assert events.index("wait_dl") < events.index("step_ran")
        assert events[-1] == "write_artifacts"
        assert stack.exists()
    finally:
        journal.LOGGER.handlers.clear()


def test_journal_exception_masks_remembered_secrets_and_url_keys(tmp_path):
    from plugarr import journal

    cfg = orchestrator.build_config(
        services=["sonarr"], config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    secret_key = "SUPER_SECRET_API_KEY_123456"
    url_key = "TRACKER_KEY_987654"
    cfg.services["sonarr"].api_key = secret_key

    log_path = journal.start(tmp_path, "test")
    journal.remember_secrets(cfg)
    try:
        try:
            raise RuntimeError(
                f"boom key={secret_key} url=https://example.org/api?apikey={url_key}&t=search"
            )
        except RuntimeError:
            journal.LOGGER.exception("cablage apres upgrade")
        for handler in journal.LOGGER.handlers:
            handler.flush()
    finally:
        journal.LOGGER.handlers.clear()
        journal._MASKER._secrets.pop(secret_key, None)

    content = log_path.read_text(encoding="utf-8")
    assert secret_key not in content
    assert url_key not in content
    assert "<cle-api-sonarr>" in content
    assert "apikey=<masque>" in content
