"""Tests d'integration de Bazarr (catalogue, Compose, pre-semis YAML, client API, cablage)."""

from __future__ import annotations

import httpx
import yaml

from plugarr import catalog, compose, connections, orchestrator, telephone
from plugarr.clients import bazarr as bazarr_mod
from plugarr.wiring import Wirer


def _cfg(tmp_path, *services: str):
    return orchestrator.build_config(
        services=list(services or ("bazarr", "sonarr", "radarr")),
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )


def test_bazarr_dans_catalogue_et_epingle():
    assert "bazarr" in {s.id for s in catalog.selectable()}
    spec = catalog.get("bazarr")
    assert "@sha256:" in spec.image
    assert spec.internal_port == 6767
    assert spec.requires_one_of == ("sonarr", "radarr")


def test_bazarr_compose_linuxserver_et_data(tmp_path):
    cfg = _cfg(tmp_path, "bazarr", "sonarr")
    svc = compose.build_compose(cfg)["services"]["bazarr"]
    assert svc["environment"]["PUID"] == str(cfg.puid)
    assert svc["environment"]["PGID"] == str(cfg.pgid)
    assert "${CONFIG_ROOT}/bazarr:/config" in svc["volumes"]
    assert "${DATA_ROOT}:/data" in svc["volumes"]


def test_bazarr_presemis_yaml_et_preservation_reglages(tmp_path):
    cfg = _cfg(tmp_path, "bazarr", "sonarr", "radarr")
    cfg_dir = tmp_path / "config" / "bazarr"
    written, _msg = bazarr_mod.seed_config(cfg_dir, cfg, overwrite=False)
    assert written is True

    yaml_path = cfg_dir / "config" / "config.yaml"
    data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    assert data["auth"]["apikey"] == cfg.services["bazarr"].api_key
    assert data["general"]["use_sonarr"] is True
    assert data["general"]["use_radarr"] is True
    assert data["sonarr"]["ip"] == "sonarr"
    assert data["sonarr"]["apikey"] == cfg.services["sonarr"].api_key
    assert data["radarr"]["ip"] == "radarr"
    assert data["radarr"]["apikey"] == cfg.services["radarr"].api_key

    # Un reglage utilisateur deja present dans config.yaml reste intact lors d'un recablage.
    data["opensubtitlescom"] = {"username": "moi"}
    yaml_path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    cfg.services["sonarr"].api_key = "NOUVELLE-CLE-SONARR"
    updated, _msg = bazarr_mod.seed_config(cfg_dir, cfg, overwrite=True)
    assert updated is True
    reloaded = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    assert reloaded["sonarr"]["apikey"] == "NOUVELLE-CLE-SONARR"
    assert reloaded["opensubtitlescom"] == {"username": "moi"}


def test_bazarr_client_status_et_sync_idempotent(tmp_path):
    cfg = _cfg(tmp_path, "bazarr", "sonarr")
    state = {
        "general": {"use_sonarr": False, "use_radarr": False},
        "sonarr": {"ip": "127.0.0.1", "port": 8989, "base_url": "/", "ssl": False, "apikey": ""},
    }
    posts: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("x-api-key") == cfg.services["bazarr"].api_key
        if request.url.path == "/api/system/status":
            return httpx.Response(200, json={"data": {"bazarr_version": "1.6.3"}})
        if request.url.path == "/api/system/settings" and request.method == "GET":
            return httpx.Response(200, json=state)
        if request.url.path == "/api/system/settings" and request.method == "POST":
            from urllib.parse import parse_qs

            parsed = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
            posts.append(parsed)
            state["general"]["use_sonarr"] = parsed["settings-general-use_sonarr"] == "true"
            state["general"]["use_radarr"] = parsed["settings-general-use_radarr"] == "true"
            state["sonarr"].update({
                "ip": parsed["settings-sonarr-ip"],
                "port": int(parsed["settings-sonarr-port"]),
                "base_url": parsed["settings-sonarr-base_url"],
                "ssl": parsed["settings-sonarr-ssl"] == "true",
                "apikey": parsed["settings-sonarr-apikey"],
            })
            return httpx.Response(204)
        return httpx.Response(404)

    client = bazarr_mod.BazarrClient("http://bazarr.test", cfg.services["bazarr"].api_key)
    client._http = httpx.Client(
        base_url="http://bazarr.test",
        headers={"X-API-KEY": cfg.services["bazarr"].api_key},
        transport=httpx.MockTransport(handler),
    )
    assert client.version == "1.6.3"
    assert client.sync_arr_settings(cfg) is True
    assert len(posts) == 1
    assert client.sync_arr_settings(cfg) is False


def test_bazarr_wiring_topologie_et_dashboarr(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path, "bazarr", "sonarr", "radarr")
    plan = [step.name for step in Wirer(cfg).build_plan()]
    assert "bazarr/setup" in plan

    edges = {(e["source"], e["target"], e["kind"]) for e in connections.topology(cfg)["connections"]}
    assert ("bazarr", "sonarr", "subtitles") in edges
    assert ("bazarr", "radarr", "subtitles") in edges

    class _FakeClient:
        def __init__(self, *_a, **_kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_e):
            return None

        def wait_ready(self, timeout=60.0):
            return None

        def sync_arr_settings(self, _cfg):
            return True

    monkeypatch.setattr(bazarr_mod, "BazarrClient", _FakeClient)
    res = Wirer(cfg).step_bazarr()
    assert res.ok is True
    assert res.warnings == []

    # Verifie aussi que l'export Dashboarr inclut automatiquement Bazarr.
    report = telephone.donnees_rapport(cfg)
    payload, omitted, _sw = telephone.dashboarr(report, "local", "", 1790000000000)
    assert "bazarr" in payload["services"]
    assert payload["secrets"]["plugarr-bazarr"] == {"apiKey": cfg.services["bazarr"].api_key}
    assert "Bazarr" not in omitted
