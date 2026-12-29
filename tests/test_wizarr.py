"""Tests d'integration de Wizarr (catalogue, Compose, client Flask/CSRF, cablage Jellyfin)."""

from __future__ import annotations

from urllib.parse import parse_qs

import httpx

from plugarr import catalog, compose, connections, orchestrator
from plugarr.clients import wizarr as wizarr_mod
from plugarr.wiring import Wirer


def _cfg(tmp_path, *services: str):
    return orchestrator.build_config(
        services=list(services or ("wizarr",)),
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )


def test_wizarr_dans_catalogue_et_tire_jellyfin(tmp_path):
    assert "wizarr" in {s.id for s in catalog.selectable()}
    spec = catalog.get("wizarr")
    assert "@sha256:" in spec.image
    assert spec.internal_port == 5690
    cfg = _cfg(tmp_path, "wizarr")
    assert "jellyfin" in cfg.services
    assert cfg.services["wizarr"].username and cfg.services["wizarr"].password


def test_wizarr_compose_sans_acces_medias(tmp_path):
    cfg = _cfg(tmp_path, "wizarr")
    svc = compose.build_compose(cfg)["services"]["wizarr"]
    assert svc["volumes"] == ["${CONFIG_ROOT}/wizarr:/data/database"]
    assert svc["environment"] == {"TZ": cfg.timezone}


def test_wizarr_client_setup_et_jellyfin_idempotent():
    state = {"admin": False, "server": False}
    posts: list[tuple[str, dict[str, str]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/setup/" and request.method == "GET":
            if state["admin"]:
                return httpx.Response(302, headers={"Location": "/login"})
            return httpx.Response(
                200,
                text='<form><input name="csrf_token" value="tok1"><input name="confirm"></form>',
            )
        if request.url.path == "/setup/" and request.method == "POST":
            form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
            posts.append(("/setup/", form))
            assert form["csrf_token"] == "tok1"
            assert form["password"] == form["confirm"]
            state["admin"] = True
            return httpx.Response(302, headers={"Location": "/setup/passkey"})
        if request.url.path == "/setup/server" and request.method == "GET":
            if state["server"]:
                return httpx.Response(200, text="<p>Jellyfin connected</p>")
            return httpx.Response(
                200,
                text='<form><input value="tok2" name="csrf_token"><input name="server_url"></form>',
            )
        if request.url.path == "/setup/server" and request.method == "POST":
            form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
            posts.append(("/setup/server", form))
            assert form["csrf_token"] == "tok2"
            assert form["server_type"] == "jellyfin"
            state["server"] = True
            return httpx.Response(302, headers={"Location": "/setup/libraries"})
        return httpx.Response(404)

    client = wizarr_mod.WizarrClient("http://wizarr.test")
    client._http = httpx.Client(
        base_url="http://wizarr.test",
        follow_redirects=False,
        transport=httpx.MockTransport(handler),
    )
    assert client.setup_admin(username="plugarr", password="Password123") is True
    assert client.setup_admin(username="plugarr", password="Password123") is False
    assert client.ensure_jellyfin(url="http://jellyfin:8096", api_key="JF-KEY") is True
    assert client.ensure_jellyfin(url="http://jellyfin:8096", api_key="JF-KEY") is False
    assert [p for p, _ in posts] == ["/setup/", "/setup/server"]


def test_wizarr_plan_apres_jellyfin_et_topologie(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path, "wizarr")
    cfg.services["jellyfin"].api_key = "JF-KEY"
    plan = [step.name for step in Wirer(cfg).build_plan()]
    assert plan.index("jellyfin/setup") < plan.index("wizarr/setup")

    edges = {(e["source"], e["target"], e["kind"]) for e in connections.topology(cfg)["connections"]}
    assert ("wizarr", "jellyfin", "invitations") in edges

    class _FakeClient:
        def __init__(self, *_a, **_kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_e):
            return None

        def wait_ready(self):
            return None

        def setup_admin(self, **_kw):
            return True

        def ensure_jellyfin(self, **_kw):
            return True

    monkeypatch.setattr(wizarr_mod, "WizarrClient", _FakeClient)
    res = Wirer(cfg).step_wizarr_setup()
    assert res.ok is True
    assert res.created is True
