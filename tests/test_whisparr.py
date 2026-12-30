"""Tests d'integration de Whisparr v2 et Whisparr v3 (Eros) en cohabitation."""

from __future__ import annotations

from plugarr import catalog, compose, connections, downloadclients, orchestrator
from plugarr.clients import autobrr as autobrr_mod
from plugarr.wiring import Wirer, root_folders_for


def test_whisparr_v2_et_v3_dans_catalogue_opt_in_sans_conflit_de_port():
    selectable = {s.id for s in catalog.selectable()}
    assert {"whisparr", "whisparr-v3"} <= selectable
    assert "whisparr" not in catalog.DEFAULT_SELECTION
    assert "whisparr-v3" not in catalog.DEFAULT_SELECTION

    v2 = catalog.get("whisparr")
    v3 = catalog.get("whisparr-v3")
    assert "@sha256:" in v2.image and "@sha256:" in v3.image
    assert v2.internal_port == 6969
    assert v3.internal_port == 6969
    assert v2.default_host_port == 6969
    assert v3.default_host_port == 6970


def test_whisparr_v2_et_v3_schemas_download_client_distincts():
    qb = downloadclients.profile_for("qbittorrent")
    v2_vals = qb.arr_values(
        host="qbittorrent", port=8080, username="u", password="p", arr_id="whisparr"
    )
    v3_vals = qb.arr_values(
        host="qbittorrent", port=8080, username="u", password="p", arr_id="whisparr-v3"
    )
    assert v2_vals["tvCategory"] == "whisparr-v2"
    assert v2_vals["tvDirectory"] == ""
    assert "movieCategory" not in v2_vals

    assert v3_vals["movieCategory"] == "whisparr-v3"
    assert v3_vals["movieDirectory"] == ""
    assert "tvCategory" not in v3_vals


def test_whisparr_cohabitation_compose_plan_prowlarr_et_autobrr(tmp_path):
    cfg = orchestrator.build_config(
        services=["whisparr", "whisparr-v3", "prowlarr", "qbittorrent", "autobrr", "jellyfin"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    doc = compose.build_compose(cfg)
    assert doc["services"]["whisparr"]["ports"] == ["6969:6969"]
    assert doc["services"]["whisparr-v3"]["ports"] == ["6970:6969"]

    roots = root_folders_for(cfg)
    assert roots["whisparr"] == ["/data/media/whisparr-v2"]
    assert roots["whisparr-v3"] == ["/data/media/whisparr-v3"]

    plan = [step.name for step in Wirer(cfg).build_plan()]
    assert "prowlarr/application/whisparr" in plan
    assert "prowlarr/application/whisparr-v3" in plan
    assert "whisparr/downloadclient/qbittorrent" in plan
    assert "whisparr-v3/downloadclient/qbittorrent" in plan
    assert "whisparr/notification/jellyfin" not in plan
    assert "whisparr-v3/notification/jellyfin" not in plan

    assert autobrr_mod.CLIENT_TYPES["whisparr"] == "WHISPARR"
    assert autobrr_mod.CLIENT_TYPES["whisparr-v3"] == "WHISPARR"

    edges = {(e["source"], e["target"]) for e in connections.topology(cfg)["connections"]}
    assert ("prowlarr", "whisparr") in edges
    assert ("prowlarr", "whisparr-v3") in edges


def test_whisparr_data_subdirs_and_sabnzbd_categories(tmp_path):
    from plugarr import layout
    from plugarr.clients import sabnzbd as sabnzbd_mod

    cfg = orchestrator.build_config(
        services=["whisparr", "whisparr-v3", "sabnzbd"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    subdirs = set(layout.data_subdirs_for(cfg))
    for name in ("whisparr-v2", "whisparr-v3"):
        assert f"torrents/{name}" in subdirs
        assert f"usenet/{name}" in subdirs
        assert f"media/{name}" in subdirs

    recorded = {}

    class FakeSab:
        def __init__(self, *_a, **_kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return None

        def wait_ready(self):
            return None

        def ensure_category(self, name, path):
            recorded[name] = path
            return True

        def categories(self):
            return dict(recorded)

    orig = sabnzbd_mod.SabnzbdClient
    sabnzbd_mod.SabnzbdClient = FakeSab
    wirer = Wirer(cfg)
    try:
        res = wirer.step_sabnzbd_categories()
    finally:
        wirer.close()
        sabnzbd_mod.SabnzbdClient = orig

    assert res.ok is True
    assert recorded["whisparr-v2"] == "/data/usenet/whisparr-v2"
    assert recorded["whisparr-v3"] == "/data/usenet/whisparr-v3"
