"""Multi-OS secure storage for embedded AI API keys and non-sensitive AI settings.

Rules (aligned with `src/plugarr/coffre.py`):
- Never write an API key in plaintext to `stack.yml`, `.env`, or `ai.yml`.
- Non-sensitive configuration (provider, model, optional base_url) lives in
  `registre.dossier() / "ai.yml"`.
- Backends in order:
  - Local providers (`ollama`, `lmstudio`): no key required.
  - Windows: DPAPI with dedicated entropy `b"PlugArr/coffre-ia/1"`.
  - macOS: Keychain via `/usr/bin/security`.
  - Linux Desktop: `secret-tool` (libsecret / GNOME Keyring / KWallet).
  - Headless Linux / NAS / Docker / fallback: `PLUGARR_AI_API_KEY` environment
    variable, or volatile in-memory session storage only.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml

from . import registre, runner
from .i18n import t

CONFIG_FILE = "ai.yml"
DPAPI_FILE = "ai-key.bin"
DPAPI_ENTROPY = b"PlugArr/coffre-ia/1"
ENV_KEY = "PLUGARR_AI_API_KEY"
KEYCHAIN_SERVICE = "PlugArr.AI"
KEYCHAIN_ACCOUNT = "api_key"
LIBSECRET_ATTRS = ("service", "plugarr-ai", "key", "api-key")

DEFAULT_PROVIDER = "deepseek"
LOCAL_PROVIDERS = frozenset({"ollama", "lmstudio"})

PROVIDER_PRESETS: dict[str, dict[str, Any]] = {
    "deepseek": {
        "label": "DeepSeek",
        "adapter": "openai",
        "base_url": "https://api.deepseek.com/v1",
        "default_model": "deepseek-chat",
        "requires_key": True,
    },
    "openai": {
        "label": "OpenAI (ChatGPT)",
        "adapter": "openai",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "requires_key": True,
    },
    "claude": {
        "label": "Claude (Anthropic)",
        "adapter": "anthropic",
        "base_url": "https://api.anthropic.com",
        "default_model": "claude-sonnet-4-5",
        "requires_key": True,
    },
    "gemini": {
        "label": "Gemini (Google)",
        "adapter": "openai",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "default_model": "gemini-2.5-flash",
        "requires_key": True,
    },
    "openrouter": {
        "label": "OpenRouter",
        "adapter": "openai",
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": "openai/gpt-4o-mini",
        "requires_key": True,
    },
    "ollama": {
        "label": "Ollama (local)",
        "adapter": "openai",
        "base_url": "http://127.0.0.1:11434/v1",
        "default_model": "llama3.1",
        "requires_key": False,
    },
    "lmstudio": {
        "label": "LM Studio (local)",
        "adapter": "openai",
        "base_url": "http://127.0.0.1:1234/v1",
        "default_model": "local-model",
        "requires_key": False,
    },
}

_MEMORY_LOCK = threading.Lock()
_MEMORY_KEYS: dict[str, str] = {}


@dataclass(frozen=True)
class AIConfig:
    """Non-sensitive AI provider configuration stored in `ai.yml`."""

    provider: str = DEFAULT_PROVIDER
    model: str = ""
    base_url: str = ""

    @property
    def preset(self) -> dict[str, Any]:
        return PROVIDER_PRESETS[self.provider]

    @property
    def effective_model(self) -> str:
        return self.model or self.preset["default_model"]

    @property
    def effective_base_url(self) -> str:
        return (self.base_url or self.preset["base_url"]).rstrip("/")

    @property
    def requires_key(self) -> bool:
        return bool(self.preset["requires_key"])


def config_path() -> Path:
    return registre.dossier() / CONFIG_FILE


def _dpapi_path() -> Path:
    return registre.dossier() / "coffre" / DPAPI_FILE


def _validate_base_url(raw: str) -> str:
    cleaned = raw.strip()
    if not cleaned:
        return ""
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(t("URL de serveur IA invalide (http ou https attendu)."))
    if parsed.username or parsed.password:
        raise ValueError(t("Les identifiants dans base_url ne sont pas autorises."))
    return cleaned.rstrip("/")


def load_config() -> AIConfig:
    """Load non-sensitive settings from `ai.yml`, falling back to safe defaults."""
    path = config_path()
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return AIConfig()
    if not isinstance(data, dict):
        return AIConfig()
    provider = str(data.get("provider") or DEFAULT_PROVIDER).strip().lower()
    if provider not in PROVIDER_PRESETS:
        provider = DEFAULT_PROVIDER
    model = str(data.get("model") or "").strip()[:120]
    try:
        base_url = _validate_base_url(str(data.get("base_url") or ""))
    except ValueError:
        base_url = ""
    return AIConfig(provider=provider, model=model, base_url=base_url)


def save_config(*, provider: str, model: str = "", base_url: str = "") -> AIConfig:
    """Validate and atomically save non-sensitive settings to `ai.yml`."""
    normalized = str(provider or "").strip().lower()
    if normalized not in PROVIDER_PRESETS:
        raise ValueError(t("Fournisseur IA inconnu : {fournisseur}", fournisseur=provider))
    clean_model = str(model or "").strip()[:120]
    clean_url = _validate_base_url(str(base_url or ""))
    cfg = AIConfig(provider=normalized, model=clean_model, base_url=clean_url)
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    payload = {
        "provider": cfg.provider,
        "model": cfg.model,
        "base_url": cfg.base_url,
    }
    tmp.write_text(
        "# Configuration IA non sensible. Ne jamais ecrire de cle API ici.\n"
        + yaml.safe_dump(payload, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    os.replace(tmp, path)
    return cfg


# -- OS backends -------------------------------------------------------------


def _dpapi(data: bytes, *, encrypt: bool) -> bytes:
    """Encrypt/decrypt with Windows DPAPI using dedicated AI vault entropy."""
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def _blob(octets: bytes):
        buf = ctypes.create_string_buffer(octets, len(octets))
        return DATA_BLOB(len(octets), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    fn = crypt32.CryptProtectData if encrypt else crypt32.CryptUnprotectData
    fn.argtypes = [
        ctypes.POINTER(DATA_BLOB),
        ctypes.c_void_p,
        ctypes.POINTER(DATA_BLOB),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(DATA_BLOB),
    ]
    fn.restype = wintypes.BOOL

    in_blob, _keep_in = _blob(data)
    ent_blob, _keep_ent = _blob(DPAPI_ENTROPY)
    out_blob = DATA_BLOB()
    # 0x1 = CRYPTPROTECT_UI_FORBIDDEN
    if not fn(
        ctypes.byref(in_blob), None, ctypes.byref(ent_blob), None, None, 0x1, ctypes.byref(out_blob)
    ):
        raise OSError(ctypes.get_last_error(), "DPAPI refused AI vault operation")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def _security_bin() -> str | None:
    if sys.platform != "darwin":
        return None
    candidate = "/usr/bin/security"
    return candidate if os.path.isfile(candidate) and os.access(candidate, os.X_OK) else None


def _secret_tool_bin() -> str | None:
    if not sys.platform.startswith("linux"):
        return None
    return shutil.which("secret-tool")


def _active_backend() -> str:
    if sys.platform == "win32":
        return "dpapi"
    if _security_bin():
        return "keychain"
    if _secret_tool_bin():
        return "libsecret"
    return "memory"


def storage_status(provider: str | None = None) -> dict[str, Any]:
    """Describe the active key storage backend without exposing any secret."""
    if provider in LOCAL_PROVIDERS:
        return {
            "backend": "local",
            "persistent": False,
            "writable": False,
            "env_override": False,
            "label": t("Aucune cle requise (serveur local)"),
        }
    env_set = bool(os.environ.get(ENV_KEY, "").strip())
    backend = _active_backend()
    labels = {
        "dpapi": t("Windows DPAPI (chiffre pour ce compte)"),
        "keychain": t("Trousseau macOS (security)"),
        "libsecret": t("Trousseau Linux (libsecret / secret-tool)"),
        "memory": t("Memoire vive de session uniquement"),
    }
    return {
        "backend": "env" if env_set else backend,
        "persistent": False if env_set else backend in ("dpapi", "keychain", "libsecret"),
        "writable": backend in ("dpapi", "keychain", "libsecret", "memory"),
        "env_override": env_set,
        "label": t("Variable d'environnement PLUGARR_AI_API_KEY") if env_set else labels[backend],
    }


def _memory_slot() -> str:
    return str(registre.dossier())


def _store_macos(api_key: str) -> bool:
    bin_path = _security_bin()
    if not bin_path:
        return False
    proc = subprocess.run(
        [
            bin_path,
            "add-generic-password",
            "-U",
            "-s",
            KEYCHAIN_SERVICE,
            "-a",
            KEYCHAIN_ACCOUNT,
            "-w",
            api_key,
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
        **runner.sans_fenetre(),
    )
    return proc.returncode == 0


def _read_macos() -> str:
    bin_path = _security_bin()
    if not bin_path:
        return ""
    proc = subprocess.run(
        [
            bin_path,
            "find-generic-password",
            "-s",
            KEYCHAIN_SERVICE,
            "-a",
            KEYCHAIN_ACCOUNT,
            "-w",
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
        **runner.sans_fenetre(),
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _delete_macos() -> None:
    bin_path = _security_bin()
    if not bin_path:
        return
    subprocess.run(
        [bin_path, "delete-generic-password", "-s", KEYCHAIN_SERVICE, "-a", KEYCHAIN_ACCOUNT],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
        **runner.sans_fenetre(),
    )


def _store_libsecret(api_key: str) -> bool:
    bin_path = _secret_tool_bin()
    if not bin_path:
        return False
    proc = subprocess.run(
        [bin_path, "store", "--label=PlugArr AI API Key", *LIBSECRET_ATTRS],
        input=api_key,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
        **runner.sans_fenetre(),
    )
    return proc.returncode == 0


def _read_libsecret() -> str:
    bin_path = _secret_tool_bin()
    if not bin_path:
        return ""
    proc = subprocess.run(
        [bin_path, "lookup", *LIBSECRET_ATTRS],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
        **runner.sans_fenetre(),
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _delete_libsecret() -> None:
    bin_path = _secret_tool_bin()
    if not bin_path:
        return
    subprocess.run(
        [bin_path, "clear", *LIBSECRET_ATTRS],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
        **runner.sans_fenetre(),
    )


def save_api_key(api_key: str) -> str:
    """Persist API key using the strongest available OS backend, or session RAM."""
    cleaned = str(api_key or "").strip()
    if not cleaned:
        delete_api_key()
        return _active_backend()

    backend = _active_backend()
    if backend == "dpapi":
        target = _dpapi_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        encrypted = _dpapi(cleaned.encode("utf-8"), encrypt=True)
        tmp = target.with_suffix(".tmp")
        tmp.write_bytes(encrypted)
        os.replace(tmp, target)
        with _MEMORY_LOCK:
            _MEMORY_KEYS.pop(_memory_slot(), None)
        return "dpapi"

    if backend == "keychain" and _store_macos(cleaned):
        with _MEMORY_LOCK:
            _MEMORY_KEYS.pop(_memory_slot(), None)
        return "keychain"

    if backend == "libsecret" and _store_libsecret(cleaned):
        with _MEMORY_LOCK:
            _MEMORY_KEYS.pop(_memory_slot(), None)
        return "libsecret"

    # Never write plaintext to disk: fallback to volatile session memory.
    with _MEMORY_LOCK:
        _MEMORY_KEYS[_memory_slot()] = cleaned
    return "memory"


def get_api_key() -> str:
    """Read API key from env override, OS keyring, or volatile session memory."""
    env_val = os.environ.get(ENV_KEY, "").strip()
    if env_val:
        return env_val

    backend = _active_backend()
    if backend == "dpapi":
        path = _dpapi_path()
        try:
            raw = path.read_bytes()
            return _dpapi(raw, encrypt=False).decode("utf-8").strip()
        except (OSError, ValueError):
            pass
    elif backend == "keychain":
        val = _read_macos()
        if val:
            return val
    elif backend == "libsecret":
        val = _read_libsecret()
        if val:
            return val

    with _MEMORY_LOCK:
        return _MEMORY_KEYS.get(_memory_slot(), "")


def delete_api_key() -> None:
    """Remove stored API key from OS backend and volatile session memory."""
    backend = _active_backend()
    if backend == "dpapi":
        try:
            _dpapi_path().unlink(missing_ok=True)
        except OSError:
            pass
    elif backend == "keychain":
        _delete_macos()
    elif backend == "libsecret":
        _delete_libsecret()
    with _MEMORY_LOCK:
        _MEMORY_KEYS.pop(_memory_slot(), None)


def public_config(cfg: AIConfig | None = None) -> dict[str, Any]:
    """Return safe config snapshot for HTTP APIs — NEVER includes the API key."""
    current = cfg if cfg is not None else load_config()
    configured = (not current.requires_key) or bool(get_api_key())
    return {
        "provider": current.provider,
        "model": current.effective_model,
        "base_url": current.effective_base_url,
        "requires_key": current.requires_key,
        "configured": configured,
        "storage": storage_status(current.provider),
        "providers": [
            {
                "id": pid,
                "label": meta["label"],
                "adapter": meta["adapter"],
                "base_url": meta["base_url"],
                "default_model": meta["default_model"],
                "requires_key": meta["requires_key"],
            }
            for pid, meta in PROVIDER_PRESETS.items()
        ],
    }
