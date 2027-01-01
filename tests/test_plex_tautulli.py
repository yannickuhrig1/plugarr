"""Tests d'integration et de cablage de Plex et Tautulli."""

from __future__ import annotations

import tomllib
from pathlib import Path
from unittest.mock import MagicMock

from plugarr import catalog, compose, orchestrator, seed, telephone, wiring
from plugarr.clients import plex as plex_mod


def test_tautulli_requires_plex():
    resolved = catalog.resolve_dependencies(["tautulli"])
    assert resolved == ["plex", "tautulli"]


def test_seerr_accepts_plex_without_jellyfin():
    assert catalog.resolve_dependencies(["seerr"]) == ["jellyfin", "seerr"]
    resolved = catalog.resolve_dependencies(["plex", "seerr"])
    assert "plex" in resolved and "seerr" in resolved
    assert "jellyfin" not in resolved


def test_compose_for_plex_and_tautulli_and_claim_env(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["plex", "tautulli"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
        plex_claim="claim-test-1234",
    )
    doc = compose.build_compose(cfg)
    env = compose.render_env(cfg)

    plex_blk = doc["services"]["plex"]
    assert plex_blk["environment"]["VERSION"] == "docker"
    assert plex_blk["environment"]["PLEX_CLAIM"] == "${PLEX_CLAIM:-}"
    assert plex_blk["ports"] == ["32400:32400"]
    assert "${DATA_ROOT}/media:/data/media:ro" in plex_blk["volumes"]
    assert "PLEX_CLAIM='claim-test-1234'" in env

    tau_blk = doc["services"]["tautulli"]
    assert tau_blk["ports"] == ["8181:8181"]
    assert "${CONFIG_ROOT}/tautulli:/config" in tau_blk["volumes"]
    assert cfg.services["tautulli"].api_key


def test_read_token_and_machine_id_from_preferences(tmp_path: Path):
    plex_dir = tmp_path / "plex"
    prefs = plex_mod.preferences_path(plex_dir)
    prefs.parent.mkdir(parents=True)
    prefs.write_text(
        '<?xml version="1.0" encoding="utf-8"?>'
        '<Preferences PlexOnlineToken="tok-abc-123" ProcessedMachineIdentifier="mach-xyz" />',
        encoding="utf-8",
    )
    assert plex_mod.read_token(plex_dir) == "tok-abc-123"
    assert plex_mod.read_machine_id(plex_dir) == "mach-xyz"

    # Missing file returns empty string safely
    assert plex_mod.read_token(tmp_path / "absent") == ""
    assert plex_mod.read_machine_id(tmp_path / "absent") == ""


def test_plex_client_ensure_library_idempotent(monkeypatch):
    client = plex_mod.PlexClient("http://127.0.0.1:32400", token="tok")
    calls = []

    def fake_request(method, path, **kw):
        calls.append((method, path, kw))
        resp = MagicMock()
        resp.status_code = 200
        if method == "GET":
            resp.json.return_value = {
                "MediaContainer": {
                    "Directory": [
                        {"title": "Films", "Location": [{"path": "/data/media/movies"}]}
                    ]
                }
            }
        return resp

    monkeypatch.setattr(client, "_request", fake_request)
    assert client.ensure_library(name="Films", lib_type="movie", location="/data/media/movies") is False
    assert client.ensure_library(name="Series", lib_type="show", location="/data/media/tv", language="fr") is True
    post = [c for c in calls if c[0] == "POST"]
    assert len(post) == 1
    assert post[0][1] == "/library/sections"
    assert post[0][2]["params"]["type"] == "show"
    assert post[0][2]["params"]["agent"] == "tv.plex.agents.series"
    assert post[0][2]["params"]["location"] == "/data/media/tv"


def test_step_plex_setup_unclaimed_and_claimed(tmp_path: Path, monkeypatch):
    cfg = orchestrator.build_config(
        services=["plex", "radarr", "tautulli"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
        language="fr",
    )
    wirer = wiring.Wirer(cfg)

    fake_client = MagicMock()
    fake_client.__enter__.return_value = fake_client
    fake_client.__exit__.return_value = False
    fake_client.wait_ready.return_value = None
    fake_client.ensure_library.return_value = True
    monkeypatch.setattr(plex_mod, "PlexClient", lambda *a, **kw: fake_client)

    # Unclaimed: graceful ok=True with instructions
    res_unclaimed = wirer.step_plex_setup()
    assert res_unclaimed.ok is True
    assert "/web" in res_unclaimed.detail
    assert cfg.services["plex"].api_key is None

    # Claimed: stores token and creates libraries
    prefs = plex_mod.preferences_path(Path(cfg.config_path("plex")))
    prefs.parent.mkdir(parents=True)
    prefs.write_text(
        '<Preferences PlexOnlineToken="tok-live-999" ProcessedMachineIdentifier="mid-1" />',
        encoding="utf-8",
    )
    res_claimed = wirer.step_plex_setup()
    assert res_claimed.ok is True
    assert res_claimed.created is True
    assert cfg.services["plex"].api_key == "tok-live-999"
    assert fake_client.ensure_library.call_count == 5
    created_names = [call.kwargs["name"] for call in fake_client.ensure_library.call_args_list]
    assert created_names == ["Films", "Series", "Anime", "Spectacles", "Musique"]


def test_media_server_libraries_synced_across_plex_jellyfin_and_silo(tmp_path: Path, monkeypatch):
    """Plex, Jellyfin, and Silo all receive the exact same media libraries (incl. Spectacles, Anime, Musique, Whisparr)."""
    from plugarr.clients import silo as silo_mod

    cfg = orchestrator.build_config(
        services=["plex", "jellyfin", "silo", "sonarr", "radarr", "whisparr", "whisparr-v3"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
        language="fr",
    )
    libs = wiring.media_server_libraries(cfg)
    assert [lib.id for lib in libs] == [
        "movies",
        "tv",
        "anime",
        "shows",
        "music",
        "whisparr-v2",
        "whisparr-v3",
    ]
    assert [lib.display_name("fr") for lib in libs] == [
        "Films",
        "Series",
        "Anime",
        "Spectacles",
        "Musique",
        "Whisparr",
        "Whisparr v3",
    ]

    # Plex
    prefs = plex_mod.preferences_path(Path(cfg.config_path("plex")))
    prefs.parent.mkdir(parents=True)
    prefs.write_text('<Preferences PlexOnlineToken="tok-sync" />', encoding="utf-8")
    fake_plex = MagicMock()
    fake_plex.__enter__.return_value = fake_plex
    fake_plex.__exit__.return_value = False
    fake_plex.ensure_library.return_value = True
    monkeypatch.setattr(plex_mod, "PlexClient", lambda *a, **kw: fake_plex)
    wirer = wiring.Wirer(cfg)
    assert wirer.step_plex_setup().ok is True
    plex_calls = [(c.kwargs["name"], c.kwargs["lib_type"], c.kwargs["location"]) for c in fake_plex.ensure_library.call_args_list]
    assert ("Spectacles", "movie", "/data/media/shows") in plex_calls
    assert ("Anime", "show", "/data/media/anime") in plex_calls
    assert ("Musique", "artist", "/data/media/music") in plex_calls
    assert ("Whisparr", "movie", "/data/media/whisparr-v2") in plex_calls
    assert ("Whisparr v3", "movie", "/data/media/whisparr-v3") in plex_calls

    # Jellyfin
    fake_jf = MagicMock()
    fake_jf.__enter__.return_value = fake_jf
    fake_jf.__exit__.return_value = False
    fake_jf.run_startup_wizard.return_value = False
    fake_jf.ensure_api_key.return_value = "jf-key"
    fake_jf.ensure_library.return_value = True
    fake_jf.libraries.return_value = [{"Name": lib.display_name("fr")} for lib in libs]
    fake_jf.refresh_libraries.return_value = True
    monkeypatch.setattr(wiring, "JellyfinClient", lambda *a, **kw: fake_jf)
    assert wirer.step_jellyfin_setup().ok is True
    jf_calls = [c.args for c in fake_jf.ensure_library.call_args_list]
    assert ("Spectacles", "movies", "/data/media/shows") in jf_calls
    assert ("Anime", "tvshows", "/data/media/anime") in jf_calls
    assert ("Musique", "music", "/data/media/music") in jf_calls
    assert ("Whisparr", "movies", "/data/media/whisparr-v2") in jf_calls

    # Silo
    fake_silo = MagicMock()
    fake_silo.__enter__.return_value = fake_silo
    fake_silo.__exit__.return_value = False
    fake_silo.setup.return_value = True
    fake_silo.ensure_profile.return_value = True
    fake_silo.ensure_library.return_value = True
    fake_silo.libraries.return_value = [{"id": i, "name": lib.display_name("fr")} for i, lib in enumerate(libs)]
    fake_silo.refresh_metadata.return_value = True
    monkeypatch.setattr(silo_mod, "SiloClient", lambda *a, **kw: fake_silo)
    assert wirer.step_silo_setup().ok is True
    silo_calls = [c.args for c in fake_silo.ensure_library.call_args_list]
    assert ("Spectacles", "movie", "/mnt/media/shows") in silo_calls
    assert ("Anime", "show", "/mnt/media/anime") in silo_calls
    assert ("Musique", "music", "/mnt/media/music") in silo_calls
    assert ("Whisparr", "movie", "/mnt/media/whisparr-v2") in silo_calls


def test_step_plex_notification_claimed_and_unclaimed(tmp_path: Path, monkeypatch):
    cfg = orchestrator.build_config(
        services=["plex", "sonarr", "radarr", "lidarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    wirer = wiring.Wirer(cfg)

    # Unclaimed
    res_wait = wirer.step_plex_notification("sonarr")
    assert res_wait.ok is True
    assert "Plex" in res_wait.detail

    # Claimed
    cfg.services["plex"].api_key = "tok-xyz"
    arr = MagicMock()
    arr.ensure_resource.return_value = ({"id": 7}, True, [])
    arr.find_by_name.return_value = {"id": 7}
    arr.test_resource.return_value = (True, "ok")
    monkeypatch.setattr(wirer, "arr", lambda _sid: arr)
    monkeypatch.setattr(wirer, "_verify", lambda _c, _k, _n, r: r)

    for sid in ("sonarr", "radarr", "lidarr"):
        res = wirer.step_plex_notification(sid)
        assert res.ok is True
        _, kw = arr.ensure_resource.call_args
        assert kw["implementation"] == "PlexServer"
        assert kw["values"]["authToken"] == "tok-xyz"


def test_seed_tautulli_fresh_and_update_existing(tmp_path: Path):
    tau_dir = tmp_path / "tautulli"
    written, _ = seed.seed_tautulli(tau_dir, api_key="api-123", pms_ip="plex", pms_port=32400)
    assert written is True
    ini = tau_dir / "config.ini"
    content = ini.read_text(encoding="utf-8")
    assert "api_enabled = 1" in content
    assert "api_key = api-123" in content
    assert "first_run_complete = 0" in content

    # Now Plex is claimed: completes token without overwriting api_key
    updated, _ = seed.seed_tautulli(
        tau_dir,
        api_key="other-key",
        pms_ip="plex",
        pms_port=32400,
        pms_token="tok-plex-777",
        pms_identifier="mid-777",
    )
    assert updated is True
    content2 = ini.read_text(encoding="utf-8")
    assert "api_key = api-123" in content2
    assert "pms_token = tok-plex-777" in content2
    assert "pms_identifier = mid-777" in content2
    assert "first_run_complete = 1" in content2


def test_seed_notifiarr_includes_plex_section(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["sonarr", "plex", "notifiarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.services["plex"].api_key = "tok-notif"
    orchestrator.seed_all(cfg)
    conf = tomllib.loads((Path(cfg.config_path("notifiarr")) / "notifiarr.conf").read_text("utf-8"))
    assert conf["plex"] == {"url": "http://plex:32400", "token": "tok-notif"}


def test_step_seerr_setup_with_plex_only(tmp_path: Path, monkeypatch):
    cfg = orchestrator.build_config(
        services=["plex", "seerr", "radarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.services["plex"].api_key = "tok-seerr"
    wirer = wiring.Wirer(cfg)

    fake_seerr = MagicMock()
    fake_seerr.__enter__.return_value = fake_seerr
    fake_seerr.__exit__.return_value = False
    fake_seerr.initialized = False
    fake_seerr.api_key.return_value = "seerr-key"
    fake_seerr.ensure_servarr.return_value = True

    def init_side_effect():
        fake_seerr.initialized = True

    fake_seerr.initialize.side_effect = init_side_effect
    monkeypatch.setattr("plugarr.clients.seerr.SeerrClient", lambda *a, **kw: fake_seerr)

    fake_radarr = MagicMock()
    fake_radarr.get.return_value = [{"id": 1, "name": "HD-1080p"}]
    monkeypatch.setattr(wirer, "arr", lambda _sid: fake_radarr)

    res = wirer.step_seerr_setup()
    assert res.ok is True
    fake_seerr.login_plex.assert_called_once_with(auth_token="tok-seerr")
    fake_seerr.configure_plex.assert_called_once_with(hostname="plex", port=32400)
    assert cfg.services["seerr"].api_key == "seerr-key"


def test_dashboarr_exports_plex_and_tautulli(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["plex", "tautulli"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.services["plex"].api_key = "tok-dash"
    data = telephone.donnees_rapport(cfg)
    payload, omitted, _ = telephone.dashboarr(data, network="local")
    services = payload["services"]
    assert "plex" in services
    assert "tautulli" in services
    assert omitted == []


def test_wiring_plan_includes_plex_setup_notifications_and_tautulli(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["sonarr", "radarr", "plex", "tautulli", "seerr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    plan = [step.name for step in wiring.Wirer(cfg).build_plan()]
    assert "plex/setup" in plan
    assert "sonarr/notification/plex" in plan
    assert "radarr/notification/plex" in plan
    assert "tautulli/setup" in plan
    assert plan.index("plex/setup") < plan.index("sonarr/notification/plex")
    assert plan.index("plex/setup") < plan.index("tautulli/setup")
    assert plan.index("plex/setup") < plan.index("seerr/setup")


def test_dashboard_plex_card_links_to_web_ui(tmp_path: Path):
    from plugarr import dashboard

    cfg = orchestrator.build_config(
        services=["plex"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    page = dashboard.render(cfg, live=True)
    assert ":32400/web\"" in page


def test_maintenance_auto_wires_plex_once_claimed(tmp_path: Path, monkeypatch):
    from plugarr import compose, dashboard
    from plugarr.maintenance import Maintenance

    cfg = orchestrator.build_config(
        services=["plex", "sonarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.services["plex"].api_key = ""
    worker = Maintenance(cfg, tmp_path, persistent=False)

    # No Preferences.xml yet -> no-op
    assert worker.check_plex_claim() is False

    # User signs in on /web -> Plex writes PlexOnlineToken
    pref = plex_mod.preferences_path(Path(cfg.config_path("plex")))
    pref.parent.mkdir(parents=True, exist_ok=True)
    pref.write_text('<Preferences PlexOnlineToken="auto-tok" />', encoding="utf-8")

    captured = {}

    def fake_execute(self, *, selected_steps=None, **_kw):
        captured["steps"] = set(selected_steps or ())
        return [wiring.StepResult(name="plex/setup", ok=True, detail="ok")]

    monkeypatch.setattr(wiring.Wirer, "execute", fake_execute)
    monkeypatch.setattr(compose, "write_artifacts", lambda *_a, **_kw: [])
    monkeypatch.setattr(dashboard, "write", lambda *_a, **_kw: None)

    assert worker.check_plex_claim() is True
    assert cfg.services["plex"].api_key == "auto-tok"
    assert "plex/setup" in captured["steps"]
    assert "sonarr/notification/plex" in captured["steps"]
    assert any(e["action"] == "cablage automatique Plex" for e in worker.state["events"])

    # Already claimed -> idempotent no-op
    assert worker.check_plex_claim() is False
