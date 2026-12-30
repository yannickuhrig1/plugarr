"""Generateur d'exports Reverse Proxy (Caddy, Traefik, Nginx, Tailscale Serve)."""

from __future__ import annotations

import re
from typing import Any

import yaml

from . import catalog
from .i18n import t
from .models import StackConfig

FORMATS = ("caddy", "traefik", "nginx", "tailscale")
_API_ONLY = frozenset({"cross-seed"})
_DOMAIN_RE = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$"
)
_FILENAMES = {
    "caddy": "Caddyfile",
    "traefik": "plugarr-traefik.yml",
    "nginx": "plugarr-nginx.conf",
    "tailscale": "plugarr-tailscale.sh",
}


def validate_domain(domain: str) -> str:
    cleaned = (domain or "").strip().lower().rstrip(".")
    if not cleaned or len(cleaned) > 253 or not _DOMAIN_RE.fullmatch(cleaned):
        raise ValueError(t("Nom de domaine invalide."))
    return cleaned


def _web_services(cfg: StackConfig) -> list[dict[str, Any]]:
    host = (cfg.host or "127.0.0.1").strip()
    entries: list[dict[str, Any]] = []
    for sid in catalog.STARTUP_ORDER:
        if not cfg.enabled(sid) or sid in _API_ONLY:
            continue
        inst = cfg.services[sid]
        if not inst.has_web_ui:
            continue
        spec = catalog.get(sid)
        entries.append(
            {
                "id": sid,
                "name": spec.display_name,
                "host": host,
                "port": int(inst.host_port),
            }
        )
    return entries


def generate(cfg: StackConfig, fmt: str, domain: str) -> dict[str, Any]:
    """Genere une configuration prete a copier pour le reverse proxy choisi."""
    clean_fmt = (fmt or "").strip().lower()
    if clean_fmt not in FORMATS:
        raise ValueError(t("Format de reverse proxy inconnu."))
    clean_domain = validate_domain(domain)
    services = _web_services(cfg)

    if clean_fmt == "caddy":
        blocks = [
            f"{s['id']}.{clean_domain} {{\n    reverse_proxy {s['host']}:{s['port']}\n}}"
            for s in services
        ]
        content = "\n\n".join(blocks) + ("\n" if blocks else "")
    elif clean_fmt == "traefik":
        routers: dict[str, Any] = {}
        svc_map: dict[str, Any] = {}
        for s in services:
            sid = s["id"]
            routers[f"plugarr-{sid}"] = {
                "rule": f"Host(`{sid}.{clean_domain}`)",
                "service": f"plugarr-{sid}",
                "entryPoints": ["websecure"],
                "tls": {"certResolver": "letsencrypt"},
            }
            svc_map[f"plugarr-{sid}"] = {
                "loadBalancer": {
                    "servers": [{"url": f"http://{s['host']}:{s['port']}"}],
                }
            }
        content = yaml.safe_dump(
            {"http": {"routers": routers, "services": svc_map}},
            sort_keys=False,
        )
    elif clean_fmt == "nginx":
        blocks = [
            (
                f"server {{\n"
                f"    listen 443 ssl http2;\n"
                f"    server_name {s['id']}.{clean_domain};\n"
                f"    location / {{\n"
                f"        proxy_pass http://{s['host']}:{s['port']};\n"
                f"        proxy_http_version 1.1;\n"
                f"        proxy_set_header Upgrade $http_upgrade;\n"
                f"        proxy_set_header Connection \"upgrade\";\n"
                f"        proxy_set_header Host $host;\n"
                f"        proxy_set_header X-Real-IP $remote_addr;\n"
                f"        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;\n"
                f"        proxy_set_header X-Forwarded-Proto $scheme;\n"
                f"    }}\n"
                f"}}"
            )
            for s in services
        ]
        content = "\n\n".join(blocks) + ("\n" if blocks else "")
    else:  # tailscale
        lines = [
            "#!/bin/sh",
            f"# Tailscale Serve pour {cfg.project_name} ({clean_domain})",
            "# Remplacez les chemins/ports selon vos besoins :",
        ]
        for s in services:
            lines.append(
                f"tailscale serve --bg --https={s['port']} http://{s['host']}:{s['port']}"
            )
        content = "\n".join(lines) + "\n"

    return {
        "format": clean_fmt,
        "domain": clean_domain,
        "filename": _FILENAMES[clean_fmt],
        "services": [s["id"] for s in services],
        "content": content,
    }
