"""Repli sur les chemins standards de Docker Desktop sous Windows."""

from __future__ import annotations

from pathlib import Path

from plugarr import runner


def test_docker_binary_prefere_le_path(monkeypatch):
    monkeypatch.setattr(runner.shutil, "which", lambda name: "/usr/bin/docker")
    assert runner.docker_binary() == "/usr/bin/docker"


def test_docker_binary_repli_windows_program_files(tmp_path, monkeypatch):
    fake_exe = tmp_path / "Docker" / "Docker" / "resources" / "bin" / "docker.exe"
    fake_exe.parent.mkdir(parents=True)
    fake_exe.write_bytes(b"")

    monkeypatch.setattr(runner.shutil, "which", lambda name: None)
    monkeypatch.setattr(runner.sys, "platform", "win32")
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "nope"))

    assert runner.docker_binary() == str(fake_exe)


def test_docker_binary_repli_windows_localappdata(tmp_path, monkeypatch):
    fake_exe = (
        tmp_path / "Programs" / "Docker" / "Docker" / "resources" / "bin" / "docker.exe"
    )
    fake_exe.parent.mkdir(parents=True)
    fake_exe.write_bytes(b"")

    monkeypatch.setattr(runner.shutil, "which", lambda name: None)
    monkeypatch.setattr(runner.sys, "platform", "win32")
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "nope"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    assert runner.docker_binary() == str(fake_exe)


def test_docker_binary_absent_hors_windows(monkeypatch):
    monkeypatch.setattr(runner.shutil, "which", lambda name: None)
    monkeypatch.setattr(runner.sys, "platform", "linux")

    assert runner.docker_binary() is None


def test_run_resout_docker_avec_docker_binary(monkeypatch):
    seen: dict[str, list[str]] = {}

    class _FakeProc:
        returncode = 0
        stdout = "ok"
        stderr = ""

    def _fake_run(args, **_kw):
        seen["args"] = list(args)
        return _FakeProc()

    monkeypatch.setattr(runner, "docker_binary", lambda: "/custom/docker")
    monkeypatch.setattr(runner.subprocess, "run", _fake_run)

    runner._run(["docker", "info"])
    assert seen["args"] == ["/custom/docker", "info"]
    assert Path(seen["args"][0]).name == "docker"
