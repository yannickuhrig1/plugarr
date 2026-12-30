"""Tests pour le routage par indexeur, l'export reverse proxy et le script Proxmox."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from plugarr import admin, admin_indexers, reverse_proxy_export
from plugarr.models import ServiceInstance, StackConfig


def _make_cfg(tmp_path: Path) -> StackConfig:
    return StackConfig(
        project_name="plugarr-rp",
        host="192.168.1.10",
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
        services={
            "prowlarr": ServiceInstance(spec_id="prowlarr", host_port=9696, api_key="p" * 16),
            "sonarr": ServiceInstance(spec_id="sonarr", host_port=8989, api_key="s" * 16),
            "radarr": ServiceInstance(spec_id="radarr", host_port=7878, api_key="r" * 16),
            "cross-seed": ServiceInstance(spec_id="cross-seed", host_port=2468, api_key="c" * 16),
        },
    )


def test_reverse_proxy_export_all_formats_and_validation(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    for fmt in ("caddy", "traefik", "nginx", "tailscale"):
        res = reverse_proxy_export.generate(cfg, fmt, "media.example.org")
        assert res["format"] == fmt
        assert "sonarr" in res["services"]
        assert "cross-seed" not in res["services"]
        assert res["content"].strip()

    tr = reverse_proxy_export.generate(cfg, "traefik", "media.example.org")
    parsed = yaml.safe_load(tr["content"])
    assert "plugarr-sonarr" in parsed["http"]["routers"]

    with pytest.raises(ValueError):
        reverse_proxy_export.generate(cfg, "caddy", "bad domain; rm -rf /")
    with pytest.raises(ValueError):
        reverse_proxy_export.generate(cfg, "apache", "media.example.org")


def test_admin_indexer_routing_and_proxy_endpoints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    cfg = _make_cfg(tmp_path)
    token = admin.generate_token()
    httpd = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    base_url = f"http://127.0.0.1:{httpd.server_address[1]}"

    session = httpd.RequestHandlerClass.indexer_session
    stored: dict[str, object] = {}

    class _FakeClient:
        def get(self, path: str):
            if path == "/downloadclient":
                return [
                    {"id": 1, "name": "qBittorrent", "protocol": "torrent"},
                    {"id": 2, "name": "Transmission", "protocol": "torrent"},
                ]
            if path == "/indexer/7":
                return {"id": 7, "name": "DemoIdx", "protocol": "torrent", "enable": True, "downloadClientId": 0}
            return []

        def put(self, path: str, body: dict):
            stored["path"] = path
            stored["body"] = body
            return body

    fake_client = _FakeClient()
    fake_idx = SimpleNamespace(configured=lambda: [{"id": 7, "name": "DemoIdx", "protocol": "torrent", "enable": True, "downloadClientId": 2}])
    monkeypatch.setattr(session, "_open", lambda _c: (setattr(session, "_client", fake_client) or fake_idx))

    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        req = urllib.request.Request(
            f"{base_url}/api/reverse-proxy?format=caddy&domain=media.example.org",
            headers={"Cookie": f"plugarr_token={token}"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            rp = json.loads(resp.read().decode("utf-8"))
        assert rp["filename"] == "Caddyfile"
        assert "sonarr.media.example.org" in rp["content"]

        post = urllib.request.Request(
            f"{base_url}/api/indexers/download-client",
            data=json.dumps({"indexer_id": 7, "download_client_id": 2}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Cookie": f"plugarr_token={token}"},
            method="POST",
        )
        with urllib.request.urlopen(post, timeout=5) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        assert body["ok"] is True
        assert stored["path"] == "/indexer/7"
        assert stored["body"]["downloadClientId"] == 2
        assert admin_indexers.POST_ROUTES >= {"/api/indexers/download-client"}
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_proxmox_script_and_doc_exist() -> None:
    root = Path(__file__).resolve().parent.parent
    script = root / "scripts" / "proxmox" / "plugarr-lxc.sh"
    doc = root / "docs" / "PROXMOX.md"
    assert script.is_file() and "pct create" in script.read_text(encoding="utf-8")
    assert doc.is_file() and "GPU_DRI" in doc.read_text(encoding="utf-8")
