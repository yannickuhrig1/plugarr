"""Tests for Cockpit VPN KPIs, live filterable logs, Ctrl+K palette, Preflight Audit, and Node Inspector."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from plugarr import (
    admin,
    compose,
    connections,
    dashboard,
    demo_admin,
    diagnostics,
    orchestrator,
    veille,
)


def _stack(tmp_path: Path, *, vpn: bool = True):
    cfg = orchestrator.build_config(
        services=["sonarr", "radarr", "qbittorrent", "prowlarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    if vpn:
        cfg.vpn.enabled = True
        cfg.vpn.provider = "protonvpn"
        cfg.vpn.vpn_type = "wireguard"
        cfg.vpn.wireguard_private_key = "WGSECRETKEY_1234567890_ABCDEFGH"
    return cfg


def test_preflight_audit_reports_mounts_score_and_windows_adaptation(tmp_path: Path, monkeypatch):
    cfg = _stack(tmp_path, vpn=True)
    for sub in ("data/torrents", "data/media", "config"):
        (tmp_path / sub).mkdir(parents=True)

    monkeypatch.setattr(diagnostics.sys, "platform", "win32")
    win_audit = diagnostics.preflight_audit(cfg, tmp_path)
    assert win_audit["platform"] == "windows"
    assert win_audit["fix_command"] is None
    assert 0 <= win_audit["score"] <= 100
    assert {m["id"] for m in win_audit["mounts"]} == {"torrents", "media", "config"}
    torrents = next(m for m in win_audit["mounts"] if m["id"] == "torrents")
    assert torrents["writable"] == "ok"
    assert torrents["hardlinks"] == "ok"


def test_preflight_audit_posix_emits_escaped_chown_on_owner_mismatch(tmp_path: Path, monkeypatch):
    cfg = _stack(tmp_path, vpn=False)
    cfg.puid = 1000
    cfg.pgid = 1000
    for sub in ("data/torrents", "data/media", "config"):
        (tmp_path / sub).mkdir(parents=True)

    real_stat = Path.stat

    def fake_stat(self, *args, **kwargs):
        st = real_stat(self, *args, **kwargs)
        uid = 0 if self.name == "media" else 1000
        return SimpleNamespace(
            st_mode=st.st_mode,
            st_dev=101 if self.name != "torrents" else 202,
            st_uid=uid,
            st_gid=uid,
        )

    monkeypatch.setattr(diagnostics.sys, "platform", "linux")
    monkeypatch.setattr(Path, "stat", fake_stat)
    monkeypatch.setattr(Path, "is_dir", lambda self: True)
    monkeypatch.setattr(diagnostics.os, "access", lambda *_a, **_k: True)

    audit = diagnostics.preflight_audit(cfg, tmp_path)
    assert audit["platform"] == "posix"
    assert audit["fix_command"] is not None
    assert audit["fix_command"].startswith("sudo chown -R 1000:1000 ")
    assert "media" in audit["fix_command"]
    # Separate st_dev + owner mismatch + torrent without VPN reduces score meaningfully
    assert audit["score"] <= 60
    media_row = next(m for m in audit["mounts"] if m["id"] == "media")
    assert media_row["owner"] == "0:0"
    assert media_row["owner_ok"] is False
    assert media_row["hardlinks"] == "warn"


def test_connections_topology_includes_node_inspector_metadata_without_secrets(tmp_path: Path):
    cfg = _stack(tmp_path, vpn=True)
    cfg.services["sonarr"].api_key = "SUPER_SECRET_SONARR_KEY"
    cfg.services["qbittorrent"].password = "SUPER_SECRET_QBT_PASS"
    data = connections.topology(cfg)
    nodes = {n["id"]: n for n in data["nodes"]}

    assert nodes["gluetun"]["vpn_protected"] is True
    assert "passerelle VPN" in nodes["gluetun"]["network"]
    assert "pare-feu" in nodes["gluetun"]["kill_switch"]
    assert nodes["qbittorrent"]["network"] == "service:gluetun"
    assert nodes["qbittorrent"]["vpn_protected"] is True
    assert nodes["sonarr"]["vpn_protected"] is False
    assert nodes["sonarr"]["ports"]
    serialized = json.dumps(data)
    assert "SUPER_SECRET_SONARR_KEY" not in serialized
    assert "SUPER_SECRET_QBT_PASS" not in serialized
    assert "WGSECRETKEY_1234567890_ABCDEFGH" not in serialized


def test_veille_port_forward_and_payload_enrichment(tmp_path: Path, monkeypatch):
    cfg = _stack(tmp_path, vpn=True)
    cfg.project_name = f"pf-{tmp_path.name}"

    def fake_exec_in(conteneur, cmd, timeout=0):
        joined = " ".join(cmd)
        if "portforward" in joined:
            return True, json.dumps({"port": 49281})
        return True, json.dumps(
            {"public_ip": "198.51.100.7", "country": "NL", "city": "Amsterdam", "organization": "VPN"}
        )

    monkeypatch.setattr(veille, "exec_in", fake_exec_in)
    monkeypatch.setattr(veille, "debits", lambda *_a, **_k: [])
    monkeypatch.setattr(veille, "disques", lambda *_a, **_k: [])
    monkeypatch.setattr(veille, "conteneurs", lambda *_a, **_k: [])

    pf = veille.port_forward(cfg)
    assert pf == {"supported": True, "port": 49281}

    p = veille.payload(cfg)
    assert p["port_forward"] == {"supported": True, "port": 49281}
    assert p["vpn_config"]["enabled"] is True
    assert p["vpn_config"]["protected_count"] >= 1


def test_admin_api_logs_all_filter_and_preflight_audit(tmp_path: Path):
    cfg = _stack(tmp_path, vpn=True)
    for sub in ("data/torrents", "data/media", "config"):
        (tmp_path / sub).mkdir(parents=True)
    project_dir = tmp_path / "proj"
    compose.write_artifacts(cfg, project_dir)
    token = "test-cockpit-token"
    server = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    port = server.server_address[1]
    qbt_pass = cfg.services["qbittorrent"].password or ""
    fake_compose = MagicMock()
    fake_compose.logs.side_effect = lambda svc, tail=100: (
        f"INFO started {svc} pass={qbt_pass}\n"
        f"WARN slow disk on {svc}\n"
        f"ERROR failed check on {svc}\n"
    )
    server.RequestHandlerClass.compose = fake_compose
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def _get(path: str):
        sep = "&" if "?" in path else "?"
        req = urllib.request.Request(f"http://127.0.0.1:{port}{path}{sep}t={token}")
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    try:
        st, body = _get("/api/logs?service=all&level=WARN&tail=50")
        assert st == 200
        assert body["ok"] is True
        assert body["service"] == "all"
        assert qbt_pass not in body["content"]
        assert body["lines"]
        assert all(row["level"] == "WARN" for row in body["lines"])
        assert "gluetun" in body["services"]

        st_a, audit = _get("/api/preflight-audit")
        assert st_a == 200
        assert "score" in audit
        assert "mounts" in audit
        assert len(audit["mounts"]) >= 3
    finally:
        server.shutdown()
        server.server_close()


def test_demo_server_supports_logs_and_preflight_audit(tmp_path: Path):
    cfg = _stack(tmp_path, vpn=True)
    srv = demo_admin.DemoServer(cfg, token="demo-tok")
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()

    def _get(path: str):
        req = urllib.request.Request(
            f"{srv.origin}{path}",
            headers={"Cookie": f"{demo_admin.COOKIE}=demo-tok"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    try:
        st_a, audit = _get("/api/preflight-audit")
        assert st_a == 200
        assert audit["score"] == 96

        st_l, logs_res = _get("/api/logs?service=all&level=WARN")
        assert st_l == 200
        assert logs_res["ok"] is True
        assert all(row["level"] == "WARN" for row in logs_res["lines"])

        st_v, v_res = _get("/api/veille")
        assert st_v == 200
        assert v_res["port_forward"]["port"] == 49281
        assert v_res["vpn_config"]["enabled"] is True

        st_gs, gs_res = _get("/api/settings/general")
        assert st_gs == 200
        assert gs_res["languages"]

        st_st, st_res = _get("/api/storage")
        assert st_st == 200
        assert st_res["data_root"] == "/demo/media"

        st_rp, rp_res = _get("/api/reverse-proxy?format=caddy&domain=media.exemple.fr")
        assert st_rp == 200
        assert "media.exemple.fr" in rp_res["content"]
    finally:
        srv.shutdown()
        srv.server_close()


def test_live_console_contains_top4_widgets_zero_cdn_and_valid_js(tmp_path: Path):
    cfg = _stack(tmp_path, vpn=True)
    page = dashboard.render(cfg, live=True)

    # Top 4 DOM hooks present
    for marker in (
        'id="cockpit-vpn-strip"',
        'id="kpi-vpn-ip"',
        'id="kpi-vpn-pf"',
        'id="kpi-vpn-ks"',
        'id="cockpit-logs-card"',
        'id="cockpit-log-service"',
        'id="cockpit-log-output"',
        'id="btn-cmd-palette"',
        'id="pa-cmd-backdrop"',
        'id="pa-cmd-input"',
        'id="preflight-audit-card"',
        'id="audit-table-body"',
        'id="audit-gauge-ring"',
        'id="pref-tabs"',
        'data-pref-tab="general"',
        'data-pref-tab="notifications"',
        'data-pref-tab="storage"',
        'data-pref-tab="proxy"',
        "tabsBar.id='svc-tabs'",
        "catalogSearch.id='pa-catalog-search'",
        "Inspecteur de nœud",
        "window.PlugArrConsole=",
    ):
        assert marker in page, f"Missing marker: {marker}"

    # Zero external CDN links
    for cdn in ("cdn.tailwindcss.com", "unpkg.com", "fonts.googleapis.com"):
        assert cdn not in page

    # Embedded JS syntax valid
    if shutil.which("node"):
        for idx, code in enumerate(re.findall(r"<script>(.*?)</script>", page, re.DOTALL)):
            js_file = tmp_path / f"script-{idx}.js"
            js_file.write_text(code, encoding="utf-8")
            subprocess.run(["node", "--check", str(js_file)], check=True, capture_output=True)
