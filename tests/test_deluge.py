"""Tests d'integration de Deluge (catalogue, pre-semis, profil *arr mot de passe seul, RPC)."""

from __future__ import annotations

import json

import httpx

from plugarr import catalog, compose, downloadclients, orchestrator
from plugarr.clients import deluge as deluge_mod
from plugarr.wiring import Wirer


def _cfg(tmp_path, *services: str):
    return orchestrator.build_config(
        services=list(services or ("deluge", "sonarr", "radarr", "prowlarr")),
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )


def test_deluge_dans_catalogue_et_torrent_clients():
    assert "deluge" in {s.id for s in catalog.selectable()}
    assert "deluge" in catalog.TORRENT_CLIENTS
    assert "deluge" in catalog.DOWNLOAD_CLIENTS
    spec = catalog.get("deluge")
    assert "@sha256:" in spec.image
    assert spec.internal_port == 8112


def test_deluge_profil_arr_mot_de_passe_seul():
    profile = downloadclients.profile_for("deluge")
    assert profile.implementation == "Deluge"
    assert profile.routes_by_category is True

    vals = profile.arr_values(
        host="deluge", port=8112, username="plugarr", password="SECRET", arr_id="sonarr"
    )
    assert vals["username"] == ""
    assert vals["password"] == "SECRET"
    assert vals["tvCategory"] == "tv"
    assert vals["tvDirectory"] == ""

    pvals = profile.prowlarr_values(
        host="deluge", port=8112, username="plugarr", password="SECRET"
    )
    assert pvals["username"] == ""
    assert pvals["password"] == "SECRET"


def test_deluge_presemis_core_web_label(tmp_path):
    cfg = _cfg(tmp_path, "deluge")
    cfg_dir = tmp_path / "config" / "deluge"
    written, _msg = deluge_mod.seed_config(cfg_dir, cfg, password="MyPassword123")
    assert written is True

    core = deluge_mod._load_deluge_conf(cfg_dir / "core.conf")
    assert "Label" in core["enabled_plugins"]
    assert core["download_location"] == "/data/torrents"

    web = deluge_mod._load_deluge_conf(cfg_dir / "web.conf")
    assert web["port"] == 8112
    _, expected_sha1 = deluge_mod.hash_web_password("MyPassword123", web["pwd_salt"])
    assert web["pwd_sha1"] == expected_sha1

    labels = deluge_mod._load_deluge_conf(cfg_dir / "label.conf")["labels"]
    assert labels["tv"]["move_completed_path"] == "/data/torrents/tv"
    assert labels["movies"]["move_completed_path"] == "/data/torrents/movies"


def test_deluge_client_rpc_et_labels():
    stored_labels: dict[str, dict] = {}
    authed = {"ok": False}

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode())
        method, params, req_id = body["method"], body["params"], body["id"]
        if method == "auth.login":
            authed["ok"] = params == ["SECRET"]
            return httpx.Response(200, json={"result": authed["ok"], "error": None, "id": req_id})
        if method == "label.get_labels":
            return httpx.Response(200, json={"result": list(stored_labels), "error": None, "id": req_id})
        if method == "label.add":
            stored_labels[params[0]] = {}
            return httpx.Response(200, json={"result": None, "error": None, "id": req_id})
        if method == "label.set_options":
            stored_labels[params[0]] = params[1]
            return httpx.Response(200, json={"result": None, "error": None, "id": req_id})
        return httpx.Response(404)

    client = deluge_mod.DelugeClient("http://deluge.test")
    client._http = httpx.Client(base_url="http://deluge.test", transport=httpx.MockTransport(handler))
    client.login("SECRET")
    assert client.ensure_label("tv", "/data/torrents/tv") is True
    assert client.ensure_label("tv", "/data/torrents/tv") is False
    assert stored_labels["tv"]["move_completed_path"] == "/data/torrents/tv"


def test_deluge_plan_avant_arr_et_compose(tmp_path):
    cfg = _cfg(tmp_path, "deluge", "sonarr")
    svc = compose.build_compose(cfg)["services"]["deluge"]
    assert "${CONFIG_ROOT}/deluge:/config" in svc["volumes"]
    assert "${DATA_ROOT}:/data" in svc["volumes"]

    plan = [step.name for step in Wirer(cfg).build_plan()]
    assert plan.index("deluge/labels") < plan.index("sonarr/downloadclient/deluge")
