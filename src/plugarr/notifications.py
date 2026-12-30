"""Notifications externes pour les alertes de la console PlugArr.

Prend en charge cinq canaux sans dependance supplementaire (httpx uniquement) :
Discord, Telegram, ntfy, Gotify et Webhook generique. Les secrets ne sont
jamais renvoyes en clair au navigateur ni ecrits dans les journaux.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

import httpx

from .i18n import t

PROVIDERS = ("discord", "telegram", "ntfy", "gotify", "webhook")

SECRET_FIELDS: dict[str, tuple[str, ...]] = {
    "discord": ("webhook_url",),
    "telegram": ("bot_token",),
    "ntfy": ("token",),
    "gotify": ("token",),
    "webhook": ("secret_header",),
}

PLAIN_FIELDS: dict[str, tuple[str, ...]] = {
    "discord": (),
    "telegram": ("chat_id",),
    "ntfy": ("url", "topic"),
    "gotify": ("url",),
    "webhook": ("url",),
}

TIMEOUT_SECONDS = 8.0
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")


def _valid_http_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw or _CONTROL_RE.search(raw):
        raise ValueError(t("URL de notification invalide."))
    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(t("L'URL doit commencer par http:// ou https://."))
    return raw


def _clean_text(value: Any, *, max_len: int = 512) -> str:
    s = str(value if value is not None else "").strip()
    if _CONTROL_RE.search(s) or len(s) > max_len:
        raise ValueError(t("Valeur de notification invalide."))
    return s


def redact_channels(channels: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Renvoie une vue sans secret exploitable pour l'interface web."""
    source = channels if isinstance(channels, dict) else {}
    out: dict[str, dict[str, Any]] = {}
    for provider in PROVIDERS:
        raw = source.get(provider) if isinstance(source.get(provider), dict) else {}
        entry: dict[str, Any] = {"enabled": bool(raw.get("enabled", False))}
        for field in PLAIN_FIELDS[provider]:
            entry[field] = str(raw.get(field) or "")
        for field in SECRET_FIELDS[provider]:
            val = str(raw.get(field) or "")
            entry[field] = ""
            entry[f"has_{field}"] = bool(val)
        out[provider] = entry
    return out


def merge_channels(
    existing: dict[str, Any] | None, incoming: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    """Valide et fusionne les reglages de canaux en preservant les secrets vides."""
    if not isinstance(incoming, dict):
        raise TypeError(t("Configuration de notifications invalide."))
    unknown = set(incoming) - set(PROVIDERS)
    if unknown:
        raise ValueError(t("Fournisseur de notification inconnu."))
    base = existing if isinstance(existing, dict) else {}
    merged: dict[str, dict[str, Any]] = {
        p: dict(base[p]) for p in PROVIDERS if isinstance(base.get(p), dict)
    }
    for provider, raw in incoming.items():
        if not isinstance(raw, dict):
            raise TypeError(t("Configuration de notifications invalide."))
        prev = merged.get(provider, {})
        updated: dict[str, Any] = {"enabled": bool(raw.get("enabled", prev.get("enabled", False)))}
        for field in PLAIN_FIELDS[provider]:
            if field in raw:
                val = _clean_text(raw[field], max_len=1024)
                if field == "url" and val:
                    val = _valid_http_url(val)
                updated[field] = val
            else:
                updated[field] = str(prev.get(field) or "")
        for field in SECRET_FIELDS[provider]:
            clear_key = f"clear_{field}"
            if raw.get(clear_key) is True:
                updated[field] = ""
            elif field in raw and str(raw[field] or "").strip():
                val = _clean_text(raw[field], max_len=1024)
                if field == "webhook_url":
                    val = _valid_http_url(val)
                updated[field] = val
            else:
                updated[field] = str(prev.get(field) or "")
        merged[provider] = updated
    return merged


def collect_secrets(channels: dict[str, Any] | None) -> list[str]:
    """Liste les valeurs sensibles a caviarder dans les erreurs/journaux."""
    source = channels if isinstance(channels, dict) else {}
    secrets: list[str] = []
    for provider in PROVIDERS:
        raw = source.get(provider)
        if not isinstance(raw, dict):
            continue
        for field in SECRET_FIELDS[provider]:
            val = str(raw.get(field) or "")
            if val:
                secrets.append(val)
    return secrets


def _format_message(project: str, key: str, active: bool, title: str) -> str:
    prefix = "ALERTE" if active else "OK"
    return f"[PlugArr / {project}] {prefix} — {title} ({key})"


def send_provider(
    provider: str,
    config: dict[str, Any],
    *,
    project: str,
    key: str,
    active: bool,
    title: str,
) -> tuple[bool, str]:
    """Envoie une notification vers un fournisseur unique."""
    if provider not in PROVIDERS:
        return False, t("Fournisseur de notification inconnu.")
    text = _format_message(project, key, active, title)
    try:
        with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
            if provider == "discord":
                url = _valid_http_url(str(config.get("webhook_url") or ""))
                resp = client.post(url, json={"content": text})
            elif provider == "telegram":
                token = _clean_text(config.get("bot_token") or "", max_len=256)
                chat_id = _clean_text(config.get("chat_id") or "", max_len=128)
                if not token or not chat_id:
                    return False, t("Jeton Telegram ou chat_id manquant.")
                url = f"https://api.telegram.org/bot{token}/sendMessage"
                resp = client.post(url, json={"chat_id": chat_id, "text": text})
            elif provider == "ntfy":
                base = _valid_http_url(str(config.get("url") or "https://ntfy.sh"))
                topic = _clean_text(config.get("topic") or "", max_len=128)
                if not topic:
                    return False, t("Topic ntfy manquant.")
                headers = {"Title": f"PlugArr ({project})"}
                token = str(config.get("token") or "").strip()
                if token:
                    headers["Authorization"] = f"Bearer {token}"
                resp = client.post(
                    f"{base.rstrip('/')}/{topic.lstrip('/')}",
                    content=text.encode("utf-8"),
                    headers=headers,
                )
            elif provider == "gotify":
                base = _valid_http_url(str(config.get("url") or ""))
                token = _clean_text(config.get("token") or "", max_len=256)
                if not token:
                    return False, t("Jeton Gotify manquant.")
                resp = client.post(
                    f"{base.rstrip('/')}/message",
                    params={"token": token},
                    json={"title": f"PlugArr ({project})", "message": text, "priority": 7 if active else 3},
                )
            else:  # webhook
                url = _valid_http_url(str(config.get("url") or ""))
                headers = {"Content-Type": "application/json"}
                secret_hdr = str(config.get("secret_header") or "").strip()
                if secret_hdr:
                    headers["X-PlugArr-Secret"] = secret_hdr
                resp = client.post(
                    url,
                    json={
                        "source": "plugarr",
                        "project": project,
                        "key": key,
                        "active": bool(active),
                        "title": title,
                        "message": text,
                    },
                    headers=headers,
                )
    except ValueError as exc:
        return False, str(exc)
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}"
    if 200 <= resp.status_code < 300:
        return True, t("Notification envoyée ({code}).", code=resp.status_code)
    return False, t("Refus du serveur ({code}).", code=resp.status_code)


def dispatch_alert(
    channels: dict[str, Any] | None,
    *,
    project: str,
    key: str,
    active: bool,
    title: str,
) -> list[dict[str, Any]]:
    """Envoie l'alerte sur tous les canaux actives."""
    source = channels if isinstance(channels, dict) else {}
    results: list[dict[str, Any]] = []
    for provider in PROVIDERS:
        cfg = source.get(provider)
        if not isinstance(cfg, dict) or not cfg.get("enabled"):
            continue
        ok, msg = send_provider(
            provider, cfg, project=project, key=key, active=active, title=title
        )
        results.append({"provider": provider, "ok": ok, "message": msg})
    return results


def test_channel(
    provider: str,
    config: dict[str, Any],
    *,
    project: str,
) -> tuple[bool, str]:
    """Envoie un message de test immediat vers un canal donne."""
    return send_provider(
        provider,
        config,
        project=project,
        key="test",
        active=False,
        title=t("Message de test PlugArr"),
    )
