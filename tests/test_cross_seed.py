"""Tests for cross-seed v6 integration (catalog, compose, config, wiring, graph)."""

from __future__ import annotations

import json

import yaml

from plugarr import (
    catalog,
    compose,
    connections,
    layout,
    orchestrator,
    wizard_graph,
)
from plugarr.clients import cross_seed
from plugarr.wiring import Wirer


def _cfg(*services, vpn: bool = False):
    cfg = orchestrator.build_config(
        services=list(services),
        config_root="/c",
        data_root="/d",
    )
    if vpn:
        cfg.vpn.enabled = True
        cfg.vpn.provider = "protonvpn"
        cfg.vpn.wireguard_private_key = "fake-wg-key"
    return cfg


def test_cross_seed_catalog_and_layout():
    spec = catalog.get("cross-seed")
    assert spec.image.startswith("ghcr.io/cross-seed/cross-seed:6.13.10@sha256:")
    assert spec.requires_one_of == ("qbittorrent", "transmission")
    assert spec.internal_port == 2468
    assert "cross-seed" in catalog.STARTUP_ORDER
    assert "cross-seed" in layout.SANS_PUID
    assert "torrents/cross-seed" in layout.DATA_SUBDIRS
    assert layout.CONTAINER_PATHS["torrents_cross_seed"] == "/data/torrents/cross-seed"

    cfg = _cfg("cross-seed", "qbittorrent")
    inst = cfg.services["cross-seed"]
    assert inst.api_key and len(inst.api_key) >= 24


def test_cross_seed_compose_generation():
    cfg = _cfg("cross-seed", "qbittorrent")
    rendered = yaml.safe_load(compose.render_compose(cfg))
    svc = rendered["services"]["cross-seed"]
    assert svc["command"] == ["daemon"]
    assert svc["user"] == f"{cfg.puid}:{cfg.pgid}"
    assert "${DATA_ROOT}:/data" in svc["volumes"]
    assert "${CONFIG_ROOT}/cross-seed:/config" in svc["volumes"]
    assert "qbittorrent" in svc["depends_on"]


def test_cross_seed_render_and_seed_config(tmp_path):
    cfg = _cfg("cross-seed", "qbittorrent", "sonarr", "radarr", "prowlarr", vpn=True)
    cfg.services["qbittorrent"].username = "user@test"
    cfg.services["qbittorrent"].password = "p:ss/word"

    torznab = cross_seed.build_prowlarr_torznab_urls(
        cfg,
        [
            {"id": 1, "enable": True, "protocol": "torrent"},
            {"id": 2, "enable": False, "protocol": "torrent"},
            {"id": 3, "enable": True, "protocol": "usenet"},
        ],
    )
    assert len(torznab) == 1
    assert "/1/api?apikey=" in torznab[0]

    js = cross_seed.render_config(cfg, torznab_urls=torznab)
    assert js.startswith('"use strict";')
    prefix = "module.exports = "
    raw_json = js.split(prefix, 1)[1].rstrip(";\n ")
    parsed = json.loads(raw_json)
    assert parsed["apiKey"] == cfg.services["cross-seed"].api_key
    assert parsed["linkCategory"] == "cross-seed-link"
    assert parsed["linkDirs"] == ["/data/torrents/cross-seed"]
    assert parsed["linkType"] == "hardlink"
    assert parsed["action"] == "inject"
    assert parsed["torznab"] == torznab
    # VPN-protected qbittorrent must resolve via gluetun with URL-encoded credentials
    assert any(
        u.startswith("qbittorrent:http://user%40test:p%3Ass%2Fword@gluetun:")
        for u in parsed["torrentClients"]
    )
    assert len(parsed["sonarr"]) == 1
    assert len(parsed["radarr"]) == 1

    cfg_dir = tmp_path / "cross-seed"
    written, _ = cross_seed.seed_config(cfg_dir, cfg, overwrite=False, torznab_urls=torznab)
    assert written is True
    assert (cfg_dir / "config.js").is_file()

    # overwrite=False preserves existing file
    written_again, _ = cross_seed.seed_config(cfg_dir, cfg, overwrite=False, torznab_urls=[])
    assert written_again is False
    assert torznab[0] in (cfg_dir / "config.js").read_text(encoding="utf-8")

    # overwrite=True updates file
    updated, _ = cross_seed.seed_config(cfg_dir, cfg, overwrite=True, torznab_urls=[])
    assert updated is True
    assert torznab[0] not in (cfg_dir / "config.js").read_text(encoding="utf-8")


def test_cross_seed_wiring_graph_and_topology():
    cfg = _cfg("cross-seed", "qbittorrent", "prowlarr", "sonarr", "radarr")
    wirer = Wirer(cfg)
    try:
        names = [s.name for s in wirer.build_plan()]
    finally:
        wirer.close()
    assert "cross-seed/setup" in names

    topo = connections.topology(cfg)
    node_ids = {n["id"] for n in topo["nodes"]}
    assert "cross-seed" in node_ids
    cs_edges = [e for e in topo["connections"] if e["source"] == "cross-seed"]
    assert {e["target"] for e in cs_edges} >= {"qbittorrent", "prowlarr", "sonarr", "radarr"}

    graph = wizard_graph.build(cfg)
    assert any(n["id"] == "cross-seed" for n in graph["noeuds"])
    assert any(e["source"] == "cross-seed" and e["etape"] == "cross-seed/setup" for e in graph["liens"])


def test_seed_all_only_cross_seed_sees_existing_torrent_clients(tmp_path):
    cfg = orchestrator.build_config(
        services=["cross-seed", "qbittorrent", "sonarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    qb_dir = tmp_path / "config" / "qbittorrent" / "qBittorrent"
    qb_dir.mkdir(parents=True, exist_ok=True)
    qb_conf = qb_dir / "qBittorrent.conf"
    qb_conf.write_text("[Preferences]\nkept=1\n", encoding="utf-8")

    actions = orchestrator.seed_all(cfg, only={"cross-seed"})
    assert any(a.startswith("cross-seed :") for a in actions)
    assert not any(a.startswith("qbittorrent :") for a in actions)
    assert qb_conf.read_text(encoding="utf-8") == "[Preferences]\nkept=1\n"

    cs_conf = (tmp_path / "config" / "cross-seed" / "config.js").read_text(encoding="utf-8")
    raw_json = cs_conf.split("module.exports = ", 1)[1].rstrip(";\n")
    parsed = json.loads(raw_json)
    assert any(u.startswith("qbittorrent:http://") for u in parsed["torrentClients"])
    assert len(parsed["sonarr"]) == 1


def test_step_cross_seed_uses_prowlarr_torznab_urls(tmp_path, monkeypatch):
    cfg = orchestrator.build_config(
        services=["cross-seed", "qbittorrent", "prowlarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )

    class FakeArr:
        def get(self, endpoint):
            if endpoint == "indexer":
                return [{"id": 7, "enable": True, "protocol": "torrent"}]
            return []

        def close(self):
            return None

    class FakeCS:
        def __init__(self, *_a, **_kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return None

        def status(self):
            return True

    monkeypatch.setattr("plugarr.wiring.ArrClient", lambda *_a, **_kw: FakeArr())
    monkeypatch.setattr(cross_seed, "CrossSeedClient", FakeCS)

    wirer = Wirer(cfg)
    try:
        res = wirer.step_cross_seed()
    finally:
        wirer.close()

    assert res.ok is True
    assert "1 flux Torznab" in res.detail


def test_cross_seed_dashboard_card_is_headless(tmp_path):
    from plugarr import dashboard

    cfg = orchestrator.build_config(
        services=["cross-seed", "qbittorrent"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    page = dashboard.render(cfg, live=True)
    assert ':2468"' not in page
    assert "tache de fond, sans interface" in page
