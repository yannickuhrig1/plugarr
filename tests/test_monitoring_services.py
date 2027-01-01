"""Tests d'integration de Notifiarr, Jellystat (+ PostgreSQL) et Tracearr."""

from __future__ import annotations

import tomllib
from pathlib import Path

from plugarr import catalog, compose, orchestrator, seed, updates, wiring


def test_catalog_specs_and_dependencies():
    # Notifiarr tire au moins un *arr si aucun n'est selectionne
    resolved_n = catalog.resolve_dependencies(["notifiarr"])
    assert "notifiarr" in resolved_n
    assert "sonarr" in resolved_n

    # Jellystat tire sa base interne ET Jellyfin
    resolved_j = catalog.resolve_dependencies(["jellystat"])
    assert "jellystat-postgres" in resolved_j
    assert "jellyfin" in resolved_j
    assert "jellystat" in resolved_j
    assert resolved_j.index("jellystat-postgres") < resolved_j.index("jellystat")
    assert catalog.get("jellystat-postgres").internal is True

    # Tracearr est autonome (image supervised tout-en-un)
    assert catalog.resolve_dependencies(["tracearr"]) == ["tracearr"]


def test_compose_and_env_for_notifiarr_jellystat_tracearr(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["sonarr", "radarr", "notifiarr", "jellystat", "tracearr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    doc = compose.build_compose(cfg)
    env = compose.render_env(cfg)

    # Notifiarr
    n_blk = doc["services"]["notifiarr"]
    assert n_blk["hostname"] == "notifiarr"
    assert n_blk["environment"]["DN_BIND_ADDR"] == "0.0.0.0:5454"
    assert n_blk["environment"]["DN_UI_PASSWORD"] == "${NOTIFIARR_USER}:${NOTIFIARR_PASS}"
    assert n_blk["ports"] == ["5454:5454"]
    assert "NOTIFIARR_USER=" in env and "NOTIFIARR_PASS=" in env

    # Jellystat + PostgreSQL
    pg_blk = doc["services"]["jellystat-postgres"]
    assert pg_blk["environment"]["POSTGRES_USER"] == "jellystat"
    assert pg_blk["environment"]["POSTGRES_PASSWORD"] == "${JELLYSTAT_POSTGRES_PASS}"
    assert "healthcheck" in pg_blk
    assert "jellystat-postgres-data:/var/lib/postgresql/data" in pg_blk["volumes"]
    assert "JELLYSTAT_POSTGRES_PASS=" in env

    js_blk = doc["services"]["jellystat"]
    assert js_blk["environment"]["POSTGRES_IP"] == "jellystat-postgres"
    assert js_blk["environment"]["JWT_SECRET"] == "${JELLYSTAT_SECRET_KEY}"
    assert js_blk["environment"]["JS_USER"] == "${JELLYSTAT_USER}"
    assert js_blk["environment"]["JS_PASSWORD"] == "${JELLYSTAT_PASS}"
    assert js_blk["depends_on"] == {"jellystat-postgres": {"condition": "service_healthy"}}
    assert js_blk["ports"] == ["3000:3000"]
    assert "JELLYSTAT_SECRET_KEY=" in env
    assert "JELLYSTAT_USER=" in env
    assert "JELLYSTAT_PASS=" in env

    # Tracearr (supervised)
    tr_blk = doc["services"]["tracearr"]
    assert tr_blk["shm_size"] == "512mb"
    assert tr_blk["ulimits"]["nofile"]["soft"] == 65536
    assert tr_blk["environment"]["JWT_SECRET"] == "${TRACEARR_SECRET_KEY}"
    assert tr_blk["ports"] == ["3002:3000"]
    assert "TRACEARR_SECRET_KEY=" in env
    for vol in ("tracearr-postgres", "tracearr-redis", "tracearr-data", "tracearr-backups"):
        assert vol in doc["volumes"]


def test_seed_notifiarr_writes_valid_toml_and_preserves_existing(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["sonarr", "radarr", "prowlarr", "notifiarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    orchestrator.seed_all(cfg)
    conf_path = Path(cfg.config_path("notifiarr")) / "notifiarr.conf"
    assert conf_path.exists()

    parsed = tomllib.loads(conf_path.read_text(encoding="utf-8"))
    assert parsed["bind_addr"] == "0.0.0.0:5454"
    assert parsed["sonarr"][0]["url"] == "http://sonarr:8989"
    assert parsed["sonarr"][0]["api_key"] == cfg.services["sonarr"].api_key
    assert parsed["radarr"][0]["url"] == "http://radarr:7878"
    assert parsed["prowlarr"][0]["url"] == "http://prowlarr:9696"

    # Re-seeding never overwrites an existing user file
    conf_path.write_text('api_key = "user-key"\n', encoding="utf-8")
    written, _ = seed.seed_notifiarr(conf_path.parent, arr_apps=[])
    assert written is False
    assert conf_path.read_text(encoding="utf-8") == 'api_key = "user-key"\n'


def test_updates_parse_supervised_tags():
    assert updates.parse_version("supervised-3.5.0") == (3, 5, 0)
    assert updates.parse_version("supervised-3.6.0") > updates.parse_version("supervised-3.5.0")
    assert updates._same_shape("supervised-3.6.0", "supervised-3.5.0") is True
    assert updates._same_shape("3.6.0", "supervised-3.5.0") is False


def test_wiring_plan_includes_ready_steps(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["sonarr", "notifiarr", "jellystat", "tracearr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    plan = [step.name for step in wiring.Wirer(cfg).build_plan()]
    assert "notifiarr/ready" in plan
    assert "jellystat/setup" in plan
    assert "tracearr/setup" in plan


def test_jellystat_keccak512_matches_cryptojs_sha3_and_setup(tmp_path: Path, monkeypatch):
    from unittest.mock import MagicMock

    from plugarr.clients import jellystat as js_mod

    # Official Keccak-512 empty string vector (CryptoJS.SHA3("").toString())
    assert js_mod.keccak512_hex("") == (
        "0eab42de4c3ceb9235fc91acffe746b29c29a8c366b7c60e4e67c466f36a4304"
        "c00fa9caf9d87976ba469bcbe06713b435f091ef2769fb160cdab33d3670680e"
    )

    cfg = orchestrator.build_config(
        services=["jellystat"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    assert cfg.services["jellystat"].username == cfg.username
    assert cfg.services["jellystat"].password
    cfg.services["jellyfin"].api_key = "jf-api-key-123"

    fake = MagicMock()
    fake.__enter__.return_value = fake
    fake.__exit__.return_value = False
    fake.ensure_user.return_value = True
    fake.ensure_jellyfin.return_value = True
    monkeypatch.setattr(js_mod, "JellystatClient", lambda *a, **kw: fake)

    res = wiring.Wirer(cfg).step_jellystat_setup()
    assert res.ok is True
    assert res.created is True
    fake.ensure_user.assert_called_once_with(
        cfg.services["jellystat"].username, cfg.services["jellystat"].password
    )
    fake.ensure_jellyfin.assert_called_once_with(url="http://jellyfin:8096", api_key="jf-api-key-123")


def test_tracearr_setup_creates_owner_and_links_jellyfin_and_plex(tmp_path: Path, monkeypatch):
    from unittest.mock import MagicMock

    from plugarr.clients import tracearr as tr_mod

    cfg = orchestrator.build_config(
        services=["tracearr", "jellyfin", "plex"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    assert cfg.services["tracearr"].username == cfg.username
    assert cfg.services["tracearr"].password
    cfg.services["jellyfin"].api_key = "jf-api-key-999"
    cfg.services["plex"].api_key = "plex-token-999"

    fake = MagicMock()
    fake.__enter__.return_value = fake
    fake.__exit__.return_value = False
    fake.ensure_owner.return_value = True
    fake.ensure_jellyfin.return_value = True
    fake.ensure_plex.return_value = True
    monkeypatch.setattr(tr_mod, "TracearrClient", lambda *a, **kw: fake)

    res = wiring.Wirer(cfg).step_tracearr_setup()
    assert res.ok is True
    assert res.created is True
    fake.ensure_owner.assert_called_once_with(
        cfg.services["tracearr"].username, cfg.services["tracearr"].password
    )
    fake.ensure_jellyfin.assert_called_once_with(
        name="Jellyfin", url="http://jellyfin:8096", api_key="jf-api-key-999"
    )
    fake.ensure_plex.assert_called_once_with(
        name="Plex", url="http://plex:32400", token="plex-token-999"
    )


def test_sync_notifiarr_appends_missing_arrs_and_plex_without_overwriting_api_key(tmp_path: Path):
    conf_path = tmp_path / "notifiarr.conf"
    conf_path.write_text('api_key = "user-notifiarr-key"\nbind_addr = "0.0.0.0:5454"\n', encoding="utf-8")

    arr_apps = [
        ("sonarr", "Sonarr", "http://sonarr:8989", "s-key"),
        ("radarr", "Radarr", "http://radarr:7878", "r-key"),
        ("prowlarr", "Prowlarr", "http://prowlarr:9696", "p-key"),
    ]
    written, _ = seed.sync_notifiarr(
        tmp_path, arr_apps=arr_apps, plex=("http://plex:32400", "plex-tok")
    )
    assert written is True

    parsed = tomllib.loads(conf_path.read_text(encoding="utf-8"))
    assert parsed["api_key"] == "user-notifiarr-key"
    assert parsed["sonarr"][0]["url"] == "http://sonarr:8989"
    assert parsed["radarr"][0]["url"] == "http://radarr:7878"
    assert parsed["prowlarr"][0]["url"] == "http://prowlarr:9696"
    assert parsed["plex"] == {"url": "http://plex:32400", "token": "plex-tok"}

    written_again, _ = seed.sync_notifiarr(
        tmp_path, arr_apps=arr_apps, plex=("http://plex:32400", "plex-tok")
    )
    assert written_again is False
