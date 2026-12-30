"""Tests pour la generation des manifestes WinGet et la politique SignPath."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _load_generator():
    path = ROOT / "scripts" / "generate_winget_manifests.py"
    spec = importlib.util.spec_from_file_location("generate_winget_manifests", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_generate_winget_manifests(tmp_path: Path) -> None:
    gen = _load_generator()
    sha = "a" * 64
    paths = gen.generate_manifests("v0.23.5", sha, tmp_path)
    assert len(paths) == 4

    ver = yaml.safe_load((tmp_path / "PlugArr.PlugArr.yaml").read_text(encoding="utf-8"))
    inst = yaml.safe_load((tmp_path / "PlugArr.PlugArr.installer.yaml").read_text(encoding="utf-8"))
    fr = yaml.safe_load((tmp_path / "PlugArr.PlugArr.locale.fr-FR.yaml").read_text(encoding="utf-8"))
    en = yaml.safe_load((tmp_path / "PlugArr.PlugArr.locale.en-US.yaml").read_text(encoding="utf-8"))

    assert ver["PackageVersion"] == "0.23.5"
    assert ver["DefaultLocale"] == "fr-FR"
    assert inst["Installers"][0]["InstallerSha256"] == sha.upper()
    assert inst["AppsAndFeaturesEntries"][0]["ProductCode"] == "{8C5B2E57-3E1F-4B8A-9D3A-6F1B2C7A9E41}_is1"
    assert fr["License"] == "MIT"
    assert en["PackageLocale"] == "en-US"


def test_security_policy_and_workflows_valid() -> None:
    sec = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    assert "Code Signing Policy" in sec
    assert "Privacy Policy" in sec
    assert "SignPath" in sec

    doc = (ROOT / "docs" / "WINDOWS_RELEASE_SIGNING.md").read_text(encoding="utf-8")
    assert "WINGET_TOKEN" in doc
    assert "SIGNPATH_API_TOKEN" in doc

    winget_wf = yaml.safe_load((ROOT / ".github" / "workflows" / "winget.yml").read_text(encoding="utf-8"))
    win_wf = yaml.safe_load((ROOT / ".github" / "workflows" / "windows-exe.yml").read_text(encoding="utf-8"))
    assert "manifest" in winget_wf["jobs"]
    assert "build" in win_wf["jobs"]
