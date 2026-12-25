"""Multi-OS vault tests ensuring AI API keys are never written in plaintext or returned."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from plugarr import ai_vault


def test_ai_config_persists_only_non_sensitive_settings(tmp_path, monkeypatch):
    """ai.yml must store provider/model/base_url only, never any API key."""
    monkeypatch.setenv("PLUGARR_HOME", str(tmp_path))
    monkeypatch.delenv(ai_vault.ENV_KEY, raising=False)
    monkeypatch.setattr(ai_vault, "_active_backend", lambda: "memory")

    cfg = ai_vault.save_config(
        provider="deepseek",
        model="deepseek-chat",
        base_url="https://api.deepseek.com/v1",
    )
    assert cfg.provider == "deepseek"
    backend = ai_vault.save_api_key("sk-super-secret-value-123456")
    assert backend == "memory"

    yml_text = ai_vault.config_path().read_text(encoding="utf-8")
    assert "sk-super-secret-value-123456" not in yml_text
    assert all("sk-super-secret-value-123456" not in p.read_text(errors="ignore") for p in tmp_path.rglob("*") if p.is_file())

    pub = ai_vault.public_config()
    assert pub["configured"] is True
    assert "sk-super-secret-value-123456" not in str(pub)
    assert "api_key" not in pub

    ai_vault.delete_api_key()
    assert ai_vault.get_api_key() == ""
    assert ai_vault.public_config()["configured"] is False


def test_vault_rejects_invalid_base_url_and_embedded_credentials(tmp_path, monkeypatch):
    monkeypatch.setenv("PLUGARR_HOME", str(tmp_path))
    with pytest.raises(ValueError):
        ai_vault.save_config(provider="openai", base_url="file:///etc/passwd")
    with pytest.raises(ValueError):
        ai_vault.save_config(provider="openai", base_url="https://user:pass@example.com/v1")


def test_env_override_takes_precedence_and_is_reported(tmp_path, monkeypatch):
    monkeypatch.setenv("PLUGARR_HOME", str(tmp_path))
    monkeypatch.setenv(ai_vault.ENV_KEY, "sk-env-secret-999")
    monkeypatch.setattr(ai_vault, "_active_backend", lambda: "memory")

    assert ai_vault.get_api_key() == "sk-env-secret-999"
    status = ai_vault.storage_status("deepseek")
    assert status["backend"] == "env"
    assert status["env_override"] is True


def test_local_provider_requires_no_key():
    status = ai_vault.storage_status("ollama")
    assert status["backend"] == "local"
    cfg = ai_vault.AIConfig(provider="ollama")
    assert cfg.requires_key is False
    assert ai_vault.public_config(cfg)["configured"] is True


def test_dpapi_backend_uses_dedicated_entropy_and_no_plaintext(tmp_path, monkeypatch):
    monkeypatch.setenv("PLUGARR_HOME", str(tmp_path))
    monkeypatch.delenv(ai_vault.ENV_KEY, raising=False)
    monkeypatch.setattr(ai_vault, "_active_backend", lambda: "dpapi")
    monkeypatch.setattr(
        ai_vault,
        "_dpapi",
        lambda data, *, encrypt: (b"ENC:" + data[::-1]) if encrypt else data[4:][::-1],
    )

    assert ai_vault.save_api_key("sk-dpapi-secret") == "dpapi"
    blob = (tmp_path / "coffre" / ai_vault.DPAPI_FILE).read_bytes()
    assert b"sk-dpapi-secret" not in blob
    assert ai_vault.get_api_key() == "sk-dpapi-secret"
    ai_vault.delete_api_key()
    assert not (tmp_path / "coffre" / ai_vault.DPAPI_FILE).exists()
    assert ai_vault.DPAPI_ENTROPY == b"PlugArr/coffre-ia/1"


def test_macos_keychain_backend(tmp_path, monkeypatch):
    monkeypatch.setenv("PLUGARR_HOME", str(tmp_path))
    monkeypatch.delenv(ai_vault.ENV_KEY, raising=False)
    monkeypatch.setattr(ai_vault, "_active_backend", lambda: "keychain")
    monkeypatch.setattr(ai_vault, "_security_bin", lambda: "/usr/bin/security")

    store = {}

    def fake_run(args, **_kwargs):
        if "add-generic-password" in args:
            store["val"] = args[-1]
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")
        if "find-generic-password" in args:
            return subprocess.CompletedProcess(args, 0, stdout=store.get("val", "") + "\n", stderr="")
        if "delete-generic-password" in args:
            store.clear()
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")
        return subprocess.CompletedProcess(args, 1, stdout="", stderr="")

    monkeypatch.setattr(ai_vault.subprocess, "run", fake_run)
    assert ai_vault.save_api_key("sk-macos-secret") == "keychain"
    assert ai_vault.get_api_key() == "sk-macos-secret"
    ai_vault.delete_api_key()
    assert ai_vault.get_api_key() == ""


def test_libsecret_backend(tmp_path, monkeypatch):
    monkeypatch.setenv("PLUGARR_HOME", str(tmp_path))
    monkeypatch.delenv(ai_vault.ENV_KEY, raising=False)
    monkeypatch.setattr(ai_vault, "_active_backend", lambda: "libsecret")
    monkeypatch.setattr(ai_vault, "_secret_tool_bin", lambda: "/usr/bin/secret-tool")

    store = {}

    def fake_run(args, input=None, **_kwargs):
        if "store" in args:
            store["val"] = input
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")
        if "lookup" in args:
            return subprocess.CompletedProcess(args, 0, stdout=store.get("val", ""), stderr="")
        if "clear" in args:
            store.clear()
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")
        return subprocess.CompletedProcess(args, 1, stdout="", stderr="")

    monkeypatch.setattr(ai_vault.subprocess, "run", fake_run)
    assert ai_vault.save_api_key("sk-linux-secret") == "libsecret"
    assert ai_vault.get_api_key() == "sk-linux-secret"
    ai_vault.delete_api_key()
    assert ai_vault.get_api_key() == ""


def test_pr2_modules_declared_in_pyinstaller_spec():
    spec = (Path(__file__).resolve().parent.parent / "packaging" / "plugarr.spec").read_text(
        encoding="utf-8"
    )
    assert '"plugarr.ai_vault"' in spec
    assert '"plugarr.ai_client"' in spec
    assert '"plugarr.ai_http"' in spec
