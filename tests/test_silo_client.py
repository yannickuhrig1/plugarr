"""Unit tests for SiloClient dual v1/v2 API compatibility."""

from __future__ import annotations

from plugarr.clients.silo import SiloClient


def test_silo_client_v1_happy_path(httpx_mock):
    """Legacy build-522 `/api/v1/*` contract must keep working unchanged."""
    base = "http://silo.local:8090"
    httpx_mock.add_response(
        method="GET",
        url=f"{base}/api/v1/auth/setup",
        json={"needs_setup": False},
    )
    httpx_mock.add_response(
        method="GET",
        url=f"{base}/api/v1/profiles",
        json={"profiles": [{"id": 1, "name": "Home"}]},
    )
    httpx_mock.add_response(
        method="GET",
        url=f"{base}/api/v1/libraries",
        json=[{"id": 10, "name": "Films", "paths": ["/data/media/movies"]}],
    )

    with SiloClient(base) as client:
        assert client.needs_setup is False
        assert client.profiles() == [{"id": 1, "name": "Home"}]
        assert client.libraries() == [{"id": 10, "name": "Films", "paths": ["/data/media/movies"]}]


def test_silo_client_auto_upgrades_to_v2_on_410(httpx_mock):
    """HTTP 410 on `/api/v1/*` must switch SiloClient permanently to `/api/v2/*`."""
    base = "http://silo.local:8090"
    httpx_mock.add_response(
        method="GET",
        url=f"{base}/api/v1/auth/setup",
        status_code=410,
        json={"error": "client_upgrade_required"},
    )
    httpx_mock.add_response(
        method="GET",
        url=f"{base}/api/v2/system/setup",
        json={"needs_setup": False, "wizard_completed": True},
    )
    httpx_mock.add_response(
        method="POST",
        url=f"{base}/api/v2/auth/login",
        json={"access_token": "tok-v2", "refresh_token": "ref-v2"},
    )
    httpx_mock.add_response(
        method="GET",
        url=f"{base}/api/v2/profiles",
        json={"items": [{"id": 1, "name": "Family"}]},
    )
    httpx_mock.add_response(
        method="GET",
        url=f"{base}/api/v2/libraries",
        json={"items": [{"id": 42, "name": "Movies", "paths": ["/data/media/movies"]}]},
    )
    httpx_mock.add_response(
        method="POST",
        url=f"{base}/api/v2/libraries/42/refresh-metadata",
        status_code=202,
        json={"id": "job-1", "state": "queued"},
    )

    with SiloClient(base) as client:
        assert client.needs_setup is False
        client.login("alice", "secret")
        assert client.profiles() == [{"id": 1, "name": "Family"}]
        assert client.ensure_library("Movies", "movie", "/data/media/movies") is False
        assert client.refresh_metadata(42) is True

    # Ensure only the very first probe hit /api/v1 and all subsequent calls went straight to /api/v2.
    paths = [req.url.path for req in httpx_mock.get_requests()]
    assert paths == [
        "/api/v1/auth/setup",
        "/api/v2/system/setup",
        "/api/v2/auth/login",
        "/api/v2/profiles",
        "/api/v2/libraries",
        "/api/v2/libraries/42/refresh-metadata",
    ]
