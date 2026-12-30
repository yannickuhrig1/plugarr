"""Tests du serveur d'administration.

Le serveur est reellement demarre, sur un port ephemere de la boucle locale, mais
Docker n'est jamais appele : `Compose` est remplace par un double. Une page
capable d'arreter des conteneurs merite d'etre testee sur ses refus autant que
sur ses succes.
"""

from __future__ import annotations

import json
import socket
import threading
import time
import urllib.error
import urllib.request

import pytest

from plugarr import admin, orchestrator
from plugarr.models import PlatformProfile

TOKEN = "jeton-de-test"


class FakeCompose:
    """Double de Compose : enregistre les appels, ne lance jamais Docker."""

    def __init__(self, running=("sonarr",)):
        self.running = set(running)
        self.calls: list[tuple[str, str]] = []

    def ps_json(self):
        return [
            {
                "Service": name,
                "State": "running" if name in self.running else "exited",
                "Status": "Up 3 minutes" if name in self.running else "Exited (0)",
                "Health": "",
            }
            for name in ("sonarr", "prowlarr")
        ]

    def control(self, action, service):
        self.calls.append((action, service))
        return True, f"{action} {service}"


@pytest.fixture
def cfg():
    return orchestrator.build_config(
        services=["prowlarr", "sonarr", "qbittorrent"],
        data_root="/srv/data",
        config_root="/opt/c",
        platform=PlatformProfile.GENERIC_LINUX,
    )


@pytest.fixture
def server(cfg, tmp_path):
    fake = FakeCompose()
    srv = admin.build_server(cfg, tmp_path, host="127.0.0.1", port=0, token=TOKEN)
    srv.RequestHandlerClass.compose = fake
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    port = srv.server_address[1]
    # Attendre que le port accepte reellement. Sans cela le test se connecte
    # parfois avant que la boucle d'acceptation ne tourne : constate une fois sur
    # une suite complete, et un echec au hasard vaut moins qu'une seconde d'attente.
    for _ in range(50):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(0.02)
    base = f"http://127.0.0.1:{port}"
    yield base, fake
    srv.shutdown()
    srv.server_close()


def call(url, *, token=TOKEN, method="GET", payload=None, cookie=False):
    if token and not cookie:
        url += ("&" if "?" in url else "?") + f"t={token}"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data:
        req.add_header("Content-Type", "application/json")
    if cookie and token:
        req.add_header("Cookie", f"{admin.COOKIE}={token}")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read().decode(), resp.headers
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode(), exc.headers


# ------------------------------------------------------------- authentification


def test_without_a_token_nothing_is_served(server):
    base, _ = server
    for url, method in (("/", "GET"), ("/api/status", "GET"), ("/api/action", "POST")):
        status, _body, _h = call(base + url, token=None, method=method, payload={} if method == "POST" else None)
        assert status == 401, url


def test_a_wrong_token_is_refused(server):
    base, _ = server
    status, _b, _h = call(base + "/api/status", token="pas-le-bon")
    assert status == 401


def test_a_wrong_token_cannot_act(server):
    """Le point le plus important : un inconnu ne doit pas pouvoir arreter un service."""
    base, fake = server
    status, _b, _h = call(
        base + "/api/action",
        token="pas-le-bon",
        method="POST",
        payload={"service": "sonarr", "action": "stop"},
    )
    assert status == 401
    assert fake.calls == []


def test_the_token_can_arrive_by_cookie(server):
    base, _ = server
    status, _b, _h = call(base + "/api/status", cookie=True)
    assert status == 200


def test_loading_the_page_sets_an_httponly_cookie(server):
    """Sans cela, le jeton resterait dans l'URL a chaque appel."""
    base, _ = server
    status, _body, headers = call(base + "/")
    assert status == 200
    cookie = headers.get("Set-Cookie", "")
    assert admin.COOKIE in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=Strict" in cookie


def test_tokens_are_not_predictable():
    tokens = {admin.generate_token() for _ in range(50)}
    assert len(tokens) == 50
    assert all(len(t) >= 24 for t in tokens)


# -------------------------------------------------------------------- etat


def test_status_lists_every_selected_service(server, cfg):
    base, _ = server
    _s, body, _h = call(base + "/api/status")
    ids = {s["id"] for s in json.loads(body)["services"]}
    assert ids == set(cfg.services)


def test_a_service_docker_does_not_know_is_shown_as_absent(server):
    """qBittorrent est selectionne mais absent du double : il doit apparaitre
    quand meme, sinon l'utilisateur ne comprend pas qu'il manque."""
    base, _ = server
    _s, body, _h = call(base + "/api/status")
    services = {s["id"]: s for s in json.loads(body)["services"]}
    assert services["qbittorrent"]["state"] == "absent"
    assert services["qbittorrent"]["up"] is False


def test_running_state_is_reported(server):
    base, _ = server
    _s, body, _h = call(base + "/api/status")
    services = {s["id"]: s for s in json.loads(body)["services"]}
    assert services["sonarr"]["up"] is True
    assert services["prowlarr"]["up"] is False


def test_running_but_unhealthy_is_not_reported_as_up():
    state = admin.ServiceState("silo", "running", "Up 2 minutes (unhealthy)", "unhealthy")

    assert state.up is False


def test_unhealthy_in_status_is_not_reported_as_up_when_health_is_missing():
    state = admin.ServiceState("silo", "running", "Up 2 minutes (unhealthy)")

    assert state.up is False


# ------------------------------------------------------------------- actions


@pytest.mark.parametrize("action", ["start", "stop", "restart"])
def test_the_three_actions_reach_compose(server, action):
    base, fake = server
    status, _b, _h = call(
        base + "/api/action", method="POST", payload={"service": "sonarr", "action": action}
    )
    assert status == 200
    assert fake.calls == [(action, "sonarr")]


def test_an_unknown_action_is_refused_before_reaching_the_shell(server):
    base, fake = server
    status, body, _h = call(
        base + "/api/action", method="POST", payload={"service": "sonarr", "action": "rm -rf /"}
    )
    assert status == 400
    assert "refusee" in body
    assert fake.calls == []


def test_a_service_outside_the_config_is_refused(server):
    """Le nom de service finit dans une ligne de commande : il doit venir de la
    configuration, jamais du client."""
    base, fake = server
    for name in ("jellyfin", "; rm -rf /", "../../etc", ""):
        status, _b, _h = call(
            base + "/api/action", method="POST", payload={"service": name, "action": "stop"}
        )
        assert status == 400, name
    assert fake.calls == []


def test_malformed_json_does_not_crash_the_server(server):
    base, fake = server
    req = urllib.request.Request(
        base + f"/api/action?t={TOKEN}", data=b"{pas du json", method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            status = resp.status
    except urllib.error.HTTPError as exc:
        status = exc.code
    assert status == 400
    assert fake.calls == []
    # Le serveur repond toujours apres coup.
    assert call(base + "/api/status")[0] == 200


def test_an_unknown_route_is_a_404_not_a_crash(server):
    base, _ = server
    assert call(base + "/api/inconnu")[0] == 404


# ---------------------------------------------------------- page servie


def test_the_served_page_carries_the_controls(server):
    base, _ = server
    _s, body, _h = call(base + "/")
    assert 'data-action="stop"' in body
    assert "rafraichir" in body


def test_a_dashboard_render_failure_returns_a_real_http_response(server, monkeypatch):
    """Une exception de rendu ne doit jamais devenir ERR_EMPTY_RESPONSE."""
    base, _ = server

    def fail(*_args, **_kwargs):
        raise RuntimeError("panne de rendu simulee")

    monkeypatch.setattr(admin.dashboard, "render", fail)

    status, body, headers = call(base + "/")

    assert status == 500
    assert "n'a pas pu etre generee" in body
    assert "docker logs --tail 200 plugarr-console" in body
    assert "panne de rendu simulee" not in body
    assert "HttpOnly" in headers.get("Set-Cookie", "")
    # Le serveur reste vivant et ses routes JSON restent utilisables.
    assert call(base + "/api/status")[0] == 200


def test_compose_control_refuses_an_action_outside_the_list(tmp_path):
    """Deuxieme barriere, cote runner : meme appele directement, `control` ne
    laisse pas passer autre chose que start/stop/restart."""
    from plugarr.runner import Compose

    with pytest.raises(ValueError, match="non autorisee"):
        Compose(tmp_path, "test").control("down", "sonarr")


# ------------------------------------------------------------- mises a jour


def test_an_update_target_that_is_not_a_version_is_refused(server, monkeypatch):
    """Le tag finit dans une reference d'image Docker : il doit ressembler a une
    version, jamais a ce que le client veut bien envoyer."""
    base, _ = server
    for bad in ("; rm -rf /", "latest", "../../etc", "4.0.19 && curl evil", ""):
        status, body, _h = call(
            base + "/api/update", method="POST", payload={"service": "sonarr", "target": bad}
        )
        assert status == 400, bad
        assert "refuse" in body or "inconnu" in body


def test_updating_a_service_outside_the_config_is_refused(server):
    base, _ = server
    status, _b, _h = call(
        base + "/api/update", method="POST", payload={"service": "jellyfin", "target": "1.0.0"}
    )
    assert status == 400


def test_a_valid_version_is_accepted_by_the_validator():
    from plugarr import updates

    assert updates.parse_version("4.0.19") == (4, 0, 19)
    assert updates.parse_version("v1.85.0") == (1, 85, 0)
    assert updates.parse_version("latest") is None


def test_silo_is_backed_up_before_its_update(server, cfg, monkeypatch):
    """Une migration Silo ne doit jamais commencer si la sauvegarde echoue."""
    base, _ = server
    silo = orchestrator.build_config(
        services=["silo"], config_root=cfg.config_root, data_root=cfg.data_root
    )
    cfg.services.update(silo.services)
    calls = []

    def backup(_maintenance, *, strict=False):
        assert strict
        calls.append("backup")

    def update(*_args):
        calls.append("update")
        return True, "Silo mis a jour"

    monkeypatch.setattr(admin.Maintenance, "backup", backup)
    monkeypatch.setattr(admin, "apply_update", update)
    monkeypatch.setattr(admin.update_operation, "verify",
                        lambda *_args: {"ok": True, "checks": [{"name": "Etat Silo", "ok": True}]})

    status, body, _headers = call(
        base + "/api/update",
        method="POST",
        payload={"service": "silo", "target": "build-99999", "backup_first": False},
    )

    assert status == 200
    assert json.loads(body)["backup_first"] is True
    assert calls == ["backup", "update"]


def test_regular_update_requires_backup_even_when_not_requested(server, monkeypatch):
    base, _ = server
    calls = []
    monkeypatch.setattr(
        admin.Maintenance,
        "backup",
        lambda _maintenance, *, strict: calls.append(("backup", strict)),
    )
    monkeypatch.setattr(
        admin,
        "apply_update",
        lambda *_args: (calls.append("update") or True, "updated"),
    )
    monkeypatch.setattr(admin.update_operation, "verify",
                        lambda *_args: {"ok": True, "checks": [{"name": "Etat Sonarr", "ok": True}]})

    status, body, _headers = call(
        base + "/api/update",
        method="POST",
        payload={"service": "sonarr", "target": "4.0.21", "backup_first": False},
    )

    assert status == 200
    assert json.loads(body)["ok"] is True
    assert calls == [("backup", True), "update"]


def test_update_reports_the_backup_cause_and_never_pulls_after_failure(
    server, monkeypatch
):
    base, _ = server
    monkeypatch.setattr(
        admin.Maintenance,
        "backup",
        lambda _maintenance, *, strict: (_ for _ in ()).throw(
            ValueError("ZIP does not support timestamps before 1980")
        ),
    )
    monkeypatch.setattr(
        admin,
        "apply_update",
        lambda *_args: pytest.fail("update must not start after a failed backup"),
    )

    status, body, _headers = call(
        base + "/api/update",
        method="POST",
        payload={"service": "sonarr", "target": "4.0.21", "backup_first": True},
    )

    assert status == 500
    error = json.loads(body)["error"]
    assert "Mise a jour annulee" in error
    assert "timestamps before 1980" in error


def test_update_preview_does_not_start_backup_or_update(server, monkeypatch):
    base, _ = server
    monkeypatch.setattr(admin.Maintenance, "backup",
                        lambda *_args, **_kwargs: pytest.fail("preview wrote a backup"))
    monkeypatch.setattr(admin, "apply_update",
                        lambda *_args: pytest.fail("preview updated a service"))
    status, body, _ = call(base + "/api/update-plan?service=sonarr&target=4.0.21")
    plan = json.loads(body)
    assert status == 200
    assert set(plan["services"]) == {"sonarr", "prowlarr", "qbittorrent"}
    assert plan["recreation"] == ["sonarr"]
    assert plan["rollback"]


def test_update_refuses_downgrade_before_backup(server, monkeypatch):
    base, _ = server
    monkeypatch.setattr(admin.Maintenance, "backup",
                        lambda *_args, **_kwargs: pytest.fail("downgrade started backup"))
    for route, method, payload in [
        ("/api/update-plan?service=sonarr&target=4.0.19", "GET", None),
        ("/api/update", "POST", {"service": "sonarr", "target": "4.0.19"}),
    ]:
        status, _body, _ = call(base + route, method=method, payload=payload)
        assert status == 400


def test_update_returns_failure_when_post_checks_fail(server, monkeypatch):
    base, _ = server
    monkeypatch.setattr(admin.Maintenance, "backup", lambda _m, *, strict: None)
    monkeypatch.setattr(admin, "apply_update", lambda *_args: (True, "updated"))
    monkeypatch.setattr(admin.update_operation, "verify",
                        lambda *_args: {"ok": False, "checks": [{"name": "Etat Sonarr", "ok": False}]})
    status, body, _ = call(base + "/api/update", method="POST",
                           payload={"service": "sonarr", "target": "4.0.21"})
    assert status == 500
    assert json.loads(body)["validation"]["checks"][0]["ok"] is False


def test_update_failure_does_not_expose_known_secret(server, cfg, monkeypatch):
    base, _ = server
    secret = cfg.services["sonarr"].api_key
    monkeypatch.setattr(admin.Maintenance, "backup", lambda _m, *, strict: None)
    monkeypatch.setattr(
        admin, "apply_update",
        lambda *_args: (False, f"pull failed token={secret}"),
    )
    status, body, _ = call(base + "/api/update", method="POST",
                           payload={"service": "sonarr", "target": "4.0.21"})
    assert status == 500
    assert secret not in body
    assert "<masque>" in body


def test_update_progress_reports_live_state_and_final_completion(server, monkeypatch):
    import threading

    base, _ = server
    status, body, _ = call(base + "/api/update/progress")
    assert status == 200
    initial = json.loads(body)
    assert initial["active"] is False
    assert initial["percent"] == 0

    entered = threading.Event()
    release = threading.Event()

    def slow_backup(_maintenance, *, strict):
        entered.set()
        release.wait(timeout=5)

    monkeypatch.setattr(admin.Maintenance, "backup", slow_backup)
    monkeypatch.setattr(admin, "apply_update", lambda *_args: (True, "4.0.20 -> 4.0.21"))
    monkeypatch.setattr(
        admin.update_operation,
        "verify",
        lambda *_args: {"ok": True, "checks": [{"name": "Etat Sonarr", "ok": True}]},
    )

    result_holder = {}

    def run_post():
        result_holder["resp"] = call(
            base + "/api/update",
            method="POST",
            payload={"service": "sonarr", "target": "4.0.21"},
        )

    worker = threading.Thread(target=run_post)
    worker.start()
    try:
        assert entered.wait(timeout=5)
        mid_status, mid_body, _ = call(base + "/api/update/progress")
        assert mid_status == 200
        mid = json.loads(mid_body)
        assert mid["active"] is True
        assert mid["service"] == "sonarr"
        assert mid["target"] == "4.0.21"
        assert {s["id"]: s["status"] for s in mid["steps"]}["backup"] == "running"
    finally:
        release.set()
        worker.join(timeout=5)

    post_status, post_body, _ = result_holder["resp"]
    assert post_status == 200
    assert json.loads(post_body)["ok"] is True

    end_status, end_body, _ = call(base + "/api/update/progress")
    assert end_status == 200
    final = json.loads(end_body)
    assert final["active"] is False
    assert final["ok"] is True
    assert final["percent"] == 100
    assert [s["id"] for s in final["steps"]] == ["backup", "pull", "recreate", "verify"]
    assert all(s["status"] == "done" for s in final["steps"])


def test_update_all_performs_single_backup_and_single_verify(server, monkeypatch):
    base, _ = server
    calls = []

    monkeypatch.setattr(
        admin.Maintenance,
        "backup",
        lambda _m, *, strict: calls.append(("backup", strict)),
    )
    monkeypatch.setattr(
        admin,
        "apply_update",
        lambda _cfg, _runner, _dir, svc, tgt: (
            calls.append(("apply", svc, tgt)) or (True, f"{svc} updated")
        ),
    )
    monkeypatch.setattr(
        admin.update_operation,
        "verify",
        lambda *_args: (
            calls.append(("verify",)) or {"ok": True, "checks": [{"name": "Etat Sonarr", "ok": True}]}
        ),
    )

    status, body, _ = call(
        base + "/api/update-all",
        method="POST",
        payload={
            "items": [
                {"service": "sonarr", "target": "4.0.21"},
                {"service": "prowlarr", "target": None},
            ]
        },
    )
    assert status == 200
    data = json.loads(body)
    assert data["ok"] is True
    assert len(data["results"]) == 2
    assert calls == [
        ("backup", True),
        ("apply", "sonarr", "4.0.21"),
        ("apply", "prowlarr", None),
        ("verify",),
    ]

    prog_status, prog_body, _ = call(base + "/api/update/progress")
    assert prog_status == 200
    prog = json.loads(prog_body)
    assert prog["active"] is False
    assert prog["ok"] is True
    assert prog["percent"] == 100


def test_update_all_rejects_invalid_or_adopted_service_before_backup(server, cfg, monkeypatch):
    base, _ = server
    monkeypatch.setattr(
        admin.Maintenance,
        "backup",
        lambda *_a, **_kw: pytest.fail("backup must not run for invalid batch"),
    )
    status, _body, _ = call(
        base + "/api/update-all",
        method="POST",
        payload={
            "items": [
                {"service": "sonarr", "target": "4.0.21"},
                {"service": "sonarr", "target": "4.0.19"},
            ]
        },
    )
    assert status == 400

    status, _body, _ = call(
        base + "/api/update-all",
        method="POST",
        payload={
            "items": [
                {"service": "sonarr", "target": "4.0.21"},
                {"service": "jellyfin", "target": "1.0.0"},
            ]
        },
    )
    assert status == 400

    cfg.services["prowlarr"].adopted = True
    try:
        status, _body, _ = call(
            base + "/api/update-all",
            method="POST",
            payload={"items": [{"service": "prowlarr", "target": None}]},
        )
        assert status == 400
    finally:
        cfg.services["prowlarr"].adopted = False


def test_update_plan_accepts_multiple_services(server):
    base, _ = server
    status, body, _ = call(base + "/api/update-plan?services=sonarr,prowlarr")
    assert status == 200
    plan = json.loads(body)
    assert plan["recreation"] == ["sonarr", "prowlarr"]
    status_bad, _body_bad, _ = call(base + "/api/update-plan?services=sonarr,jellyfin")
    assert status_bad == 400


def test_add_multiple_services_reports_live_progress_and_completion(server, monkeypatch):
    import threading
    from types import SimpleNamespace

    base, _ = server
    entered = threading.Event()
    release = threading.Event()

    def fake_add_services(_cfg, _dir, service_ids, *, on_progress=None):
        assert service_ids == ["radarr", "lidarr"]
        if on_progress is not None:
            on_progress(SimpleNamespace(phase="ajout", message="Radarr, Lidarr"))
            on_progress(SimpleNamespace(phase="demarrage", message="docker compose up"))
        entered.set()
        release.wait(timeout=5)
        if on_progress is not None:
            on_progress(SimpleNamespace(phase="cablage", message="prowlarr -> radarr : ok"))
        return True, "Radarr, Lidarr installe et 1 liaisons cablees", ["radarr", "lidarr"]

    monkeypatch.setattr(admin, "_DEFAULT_ADD_SERVICES", admin.orchestrator.add_services)
    monkeypatch.setattr(admin.orchestrator, "add_services", fake_add_services)
    monkeypatch.setattr(admin, "_DEFAULT_ADD_SERVICES", fake_add_services)

    result_holder = {}

    def run_post():
        result_holder["resp"] = call(
            base + "/api/add",
            method="POST",
            payload={"services": ["radarr", "lidarr"]},
        )

    worker = threading.Thread(target=run_post)
    worker.start()
    try:
        assert entered.wait(timeout=5)
        mid_status, mid_body, _ = call(base + "/api/update/progress")
        assert mid_status == 200
        mid = json.loads(mid_body)
        assert mid["active"] is True
        assert mid["kind"] == "install"
        steps_mid = {s["id"]: s["status"] for s in mid["steps"]}
        assert steps_mid["prepare"] == "done"
        assert steps_mid["start"] == "running"
    finally:
        release.set()
        worker.join(timeout=5)

    post_status, post_body, _ = result_holder["resp"]
    assert post_status == 200
    data = json.loads(post_body)
    assert data["ok"] is True
    assert data["added"] == ["radarr", "lidarr"]

    end_status, end_body, _ = call(base + "/api/update/progress")
    assert end_status == 200
    final = json.loads(end_body)
    assert final["active"] is False
    assert final["kind"] == "install"
    assert final["ok"] is True
    assert final["percent"] == 100
    assert all(s["status"] == "done" for s in final["steps"])


def test_add_rejects_already_installed_or_unknown_in_batch(server, monkeypatch):
    base, _ = server
    monkeypatch.setattr(
        admin.orchestrator,
        "add_services",
        lambda *_a, **_kw: pytest.fail("add_services must not run for invalid batch"),
    )
    status, _body, _ = call(
        base + "/api/add",
        method="POST",
        payload={"services": ["radarr", "sonarr"]},
    )
    assert status == 400
    status_unk, _body_unk, _ = call(
        base + "/api/add",
        method="POST",
        payload={"services": ["radarr", "not-a-service"]},
    )
    assert status_unk == 400


def test_apply_update_formats_pinned_digest_tag_cleanly(tmp_path):
    cfg = orchestrator.build_config(
        services=["cross-seed"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.services["cross-seed"].image = (
        "ghcr.io/cross-seed/cross-seed:6.13.10@sha256:" + "a" * 64
    )

    class OkRunner:
        def pull(self, _svc):
            return True, "ok"

        def recreate(self, _svc):
            return True, "ok"

    ok, message = admin.apply_update(cfg, OkRunner(), tmp_path, "cross-seed", "6.13.11")
    assert ok is True
    assert message == "6.13.10 -> 6.13.11"


def test_connections_entries_skips_unclaimed_plex_notifications(tmp_path):
    from plugarr import connections

    cfg = orchestrator.build_config(
        services=["sonarr", "plex"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.services["plex"].api_key = ""
    ids_unclaimed = {e["id"] for e in connections.entries(cfg)}
    assert "sonarr/notification/plex" not in ids_unclaimed

    cfg.services["plex"].api_key = "fake-plex-token"
    ids_claimed = {e["id"] for e in connections.entries(cfg)}
    assert "sonarr/notification/plex" in ids_claimed


def test_add_plex_accepts_valid_claim_and_rejects_invalid_claim(server, cfg, monkeypatch):
    base, _ = server
    captured = {}

    def fake_add_services(cfg_arg, _dir, service_ids, **_kw):
        captured["services"] = list(service_ids)
        captured["claim"] = cfg_arg.plex_claim
        return True, "Plex installe", list(service_ids)

    monkeypatch.setattr(admin.orchestrator, "add_services", fake_add_services)

    status_bad, _body_bad, _ = call(
        base + "/api/add",
        method="POST",
        payload={"service": "plex", "plex_claim": "bad-token"},
    )
    assert status_bad == 400
    assert captured == {}

    status_ok, body_ok, _ = call(
        base + "/api/add",
        method="POST",
        payload={"service": "plex", "plex_claim": "claim-ValidToken123"},
    )
    assert status_ok == 200
    assert json.loads(body_ok)["ok"] is True
    assert captured == {"services": ["plex"], "claim": "claim-ValidToken123"}
    cfg.plex_claim = ""


def test_backup_progress_and_archive_download(server, monkeypatch):
    import threading
    import urllib.request
    import zipfile
    from types import SimpleNamespace

    base, _ = server
    entered = threading.Event()
    release = threading.Event()

    def fake_sauvegarder(_cfg, _project_dir, destination, *, on_progress=None, **_kw):
        if on_progress is not None:
            on_progress("arret des conteneurs")
            on_progress("volume plugarr_test")
        entered.set()
        release.wait(timeout=5)
        with zipfile.ZipFile(destination, "w") as zf:
            zf.writestr("projet/stack.yml", "version: 7\n")
        if on_progress is not None:
            on_progress("redemarrage des conteneurs")
        return SimpleNamespace(archive=destination, fichiers=1, volumes=["plugarr_test"])

    from plugarr import sauvegarde

    monkeypatch.setattr(sauvegarde, "sauvegarder", fake_sauvegarder)

    result_holder = {}

    def run_backup():
        result_holder["resp"] = call(base + "/api/backup", method="POST")

    worker = threading.Thread(target=run_backup)
    worker.start()
    try:
        assert entered.wait(timeout=5)
        mid_status, mid_body, _ = call(base + "/api/update/progress")
        assert mid_status == 200
        mid = json.loads(mid_body)
        assert mid["active"] is True
        assert mid["kind"] == "backup"
        steps_mid = {s["id"]: s["status"] for s in mid["steps"]}
        assert steps_mid["stop"] == "done"
        assert steps_mid["volumes"] == "running"
    finally:
        release.set()
        worker.join(timeout=5)

    post_status, post_body, _ = result_holder["resp"]
    assert post_status == 200
    data = json.loads(post_body)
    assert data["ok"] is True
    filename = data["filename"]
    assert filename.startswith("plugarr-") and filename.endswith(".zip")
    assert data["download_url"] == f"/api/backup/download?name={filename}"

    end_status, end_body, _ = call(base + "/api/update/progress")
    assert end_status == 200
    final = json.loads(end_body)
    assert final["active"] is False
    assert final["kind"] == "backup"
    assert final["ok"] is True
    assert final["percent"] == 100
    assert final["download_url"] == data["download_url"]
    assert final["download_name"] == filename

    list_status, list_body, _ = call(base + "/api/backups")
    assert list_status == 200
    archives = json.loads(list_body)["archives"]
    assert any(a["name"] == filename for a in archives)

    req = urllib.request.Request(
        base + data["download_url"],
        headers={"Cookie": f"{admin.COOKIE}={TOKEN}"},
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        assert resp.status == 200
        assert resp.headers.get("Content-Type") == "application/zip"
        assert f'filename="{filename}"' in (resp.headers.get("Content-Disposition") or "")
        raw = resp.read()
    assert raw.startswith(b"PK")

    # Reject path traversal and arbitrary filenames
    for bad in ("../stack.yml", "foo.zip", "plugarr-../../x.zip"):
        st_bad, _b, _h = call(base + f"/api/backup/download?name={bad}")
        assert st_bad == 400
