"""Tests for customizable DATA_ROOT, download subfolders, and categories."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError
from typer.testing import CliRunner

from plugarr import (
    admin,
    cli,
    compose,
    console_ui,
    dashboard,
    downloadclients,
    layout,
    orchestrator,
    storage_manager,
)
from plugarr.clients import cross_seed
from plugarr.clients.qbittorrent import QBittorrentClient
from plugarr.models import LibraryCustom, StackConfig, StorageConfig
from plugarr.wiring import root_folders_for


def _make_stack(tmp_path: Path, services=("sonarr", "radarr", "qbittorrent", "transmission", "sabnzbd", "cross-seed")):
    data_root = tmp_path / "data"
    config_root = tmp_path / "config"
    cfg = orchestrator.build_config(
        services=list(services),
        config_root=str(config_root),
        data_root=str(data_root),
    )
    project_dir = tmp_path / "stack"
    project_dir.mkdir(parents=True, exist_ok=True)
    compose.write_artifacts(cfg, project_dir)
    return project_dir, cfg


def _http(url: str, *, method: str = "GET", headers=None, data: dict | None = None):
    body = json.dumps(data).encode("utf-8") if data is not None else None
    hdrs = dict(headers or {})
    if body is not None:
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")


def test_storage_config_validation_and_defaults():
    # Defaults remain backwards compatible
    sc = StorageConfig()
    assert sc.torrents_dir == "torrents"
    assert sc.usenet_dir == "usenet"
    assert sc.media_dir == "media"

    # Rejects traversal and slashes
    with pytest.raises(ValidationError):
        StorageConfig(torrents_dir="../escape")
    with pytest.raises(ValidationError):
        StorageConfig(media_dir="media/sub")
    with pytest.raises(ValidationError):
        LibraryCustom(subdir="a/b")
    with pytest.raises(ValidationError):
        LibraryCustom(category="cat/../bad")

    # Rejects colliding roots and libraries
    with pytest.raises(ValidationError):
        StorageConfig(torrents_dir="same", usenet_dir="same")
    with pytest.raises(ValidationError):
        StorageConfig(libraries={"unknown": LibraryCustom(subdir="x")})
    with pytest.raises(ValidationError):
        StorageConfig(
            libraries={
                "movies": LibraryCustom(subdir="dup"),
                "tv": LibraryCustom(subdir="dup"),
            }
        )
    with pytest.raises(ValidationError):
        StorageConfig(
            libraries={
                "movies": LibraryCustom(category="same-cat"),
                "tv": LibraryCustom(category="same-cat"),
            }
        )

    # Valid custom configuration
    valid = StorageConfig(
        torrents_dir="dl-torrents",
        usenet_dir="dl-usenet",
        media_dir="bibliotheque",
        libraries={
            "movies": LibraryCustom(subdir="films", category="films-arr", manual_category="films-perso"),
            "tv": LibraryCustom(subdir="series", category="series-arr"),
        },
    )
    assert valid.libraries["movies"].subdir == "films"


def test_layout_downloadclients_compose_and_cross_seed_propagation(tmp_path):
    _project_dir, cfg = _make_stack(
        tmp_path,
        services=("sonarr", "radarr", "qbittorrent", "transmission", "audiobookshelf", "shelfarr", "silo", "cross-seed"),
    )
    cfg.storage = StorageConfig(
        torrents_dir="dl",
        usenet_dir="nzb",
        media_dir="med",
        libraries={
            "movies": LibraryCustom(subdir="films", category="films-cat", manual_category="films-man"),
            "tv": LibraryCustom(subdir="series", category="series-cat"),
            "books": LibraryCustom(subdir="livres"),
            "audiobooks": LibraryCustom(subdir="audio"),
        },
    )

    paths = layout.container_paths_for(cfg)
    assert all(p.startswith("/data/") for p in paths.values())
    assert paths["torrents_movies"] == "/data/dl/films"
    assert paths["media_movies"] == "/data/med/films"
    assert paths["torrents_cross_seed"] == "/data/dl/cross-seed"
    assert "dl/films" in layout.data_subdirs_for(cfg)
    assert "med/films" in layout.data_subdirs_for(cfg)

    routing = downloadclients.arr_routing(cfg)
    assert routing["radarr"] == ("films-cat", "/data/dl/films")
    assert routing["sonarr"] == ("series-cat", "/data/dl/series")

    qbt_vals = downloadclients.profile_for("qbittorrent").arr_values(
        host="qbittorrent", port=8080, username="u", password="p", arr_id="radarr", cfg=cfg
    )
    assert qbt_vals["movieCategory"] == "films-cat"
    tr_vals = downloadclients.profile_for("transmission").arr_values(
        host="transmission", port=9091, username="u", password="p", arr_id="sonarr", cfg=cfg
    )
    assert tr_vals["tvDirectory"] == "/data/dl/series"

    roots = root_folders_for(cfg)
    assert roots["radarr"] == ["/data/med/films"]
    assert roots["sonarr"] == ["/data/med/series", "/data/med/anime"]

    rendered = yaml.safe_load(compose.render_compose(cfg))
    assert "${DATA_ROOT}:/data" in rendered["services"]["sonarr"]["volumes"]
    assert "${DATA_ROOT}/med/livres:/books:ro" in rendered["services"]["audiobookshelf"]["volumes"]
    assert "${DATA_ROOT}/med/audio:/audiobooks:ro" in rendered["services"]["audiobookshelf"]["volumes"]
    assert "${DATA_ROOT}/med/livres:/ebooks" in rendered["services"]["shelfarr"]["volumes"]
    assert "${DATA_ROOT}/med:/mnt/media:ro" in rendered["services"]["silo"]["volumes"]

    cs_raw = cross_seed.render_config(cfg).split("module.exports = ", 1)[1].rstrip(";\n ")
    cs_parsed = json.loads(cs_raw)
    assert cs_parsed["linkDirs"] == ["/data/dl/cross-seed"]


def test_qbittorrent_ensure_category_update_path(monkeypatch):
    calls = []
    client = QBittorrentClient("http://localhost:8080", "u", "p")
    monkeypatch.setattr(client, "categories", lambda: {"movies": {"savePath": "/data/torrents/movies"}})

    def _fake_call(method, path, **kw):
        calls.append((method, path, kw.get("data")))

        class _Resp:
            status_code = 200
            text = ""

        return _Resp()

    monkeypatch.setattr(client, "_call", _fake_call)
    try:
        assert client.ensure_category("movies", "/data/dl/films", update_path=False) is False
        assert calls == []
        assert client.ensure_category("movies", "/data/dl/films", update_path=True) is True
        assert calls == [
            ("POST", "/api/v2/torrents/editCategory", {"category": "movies", "savePath": "/data/dl/films"})
        ]
    finally:
        client.close()


def test_storage_manager_apply_changes_and_cli(tmp_path):
    project_dir, cfg = _make_stack(tmp_path, services=("sonarr", "radarr", "cross-seed"))
    new_data_root = tmp_path / "new-data"
    res = storage_manager.apply_changes(
        cfg,
        project_dir,
        None,
        data_root=str(new_data_root),
        storage={
            "torrents_dir": "torrents-v2",
            "usenet_dir": "usenet-v2",
            "media_dir": "media-v2",
            "libraries": {"movies": {"subdir": "films", "category": "films-cat"}},
        },
        rewire=False,
        recreate_containers=False,
    )
    assert res["ok"] is True
    assert res["data_root_changed"] is True
    assert res["storage_changed"] is True
    assert (new_data_root / "torrents-v2" / "films").is_dir()
    assert (new_data_root / "media-v2" / "films").is_dir()
    reloaded = StackConfig.model_validate(yaml.safe_load((project_dir / "stack.yml").read_text(encoding="utf-8")))
    assert reloaded.data_root == str(new_data_root)
    assert reloaded.storage.torrents_dir == "torrents-v2"
    assert reloaded.storage.libraries["movies"].category == "films-cat"

    runner = CliRunner()
    show_res = runner.invoke(cli.app, ["storage", "show", "--project-dir", str(project_dir)])
    assert show_res.exit_code == 0
    assert "films-cat" in show_res.stdout

    set_res = runner.invoke(
        cli.app,
        [
            "storage",
            "set",
            "--project-dir",
            str(project_dir),
            "--library",
            "tv:series:series-cat",
            "--no-rewire",
            "--no-recreate",
        ],
    )
    assert set_res.exit_code == 0
    assert (new_data_root / "torrents-v2" / "series").is_dir()


def test_admin_storage_routes_and_console_ui(tmp_path):
    project_dir, cfg = _make_stack(tmp_path, services=("sonarr", "radarr"))
    token = "tok-storage-admin"
    srv = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"
    headers = {"Cookie": f"{admin.COOKIE}={token}"}
    try:
        assert _http(f"{base}/api/storage")[0] == 401
        assert _http(f"{base}/api/storage", method="POST", data={})[0] == 401

        status, raw = _http(f"{base}/api/storage", headers=headers)
        assert status == 200
        snap = json.loads(raw)
        assert snap["data_root"] == cfg.data_root

        # Invalid segment returns 400
        status, _ = _http(
            f"{base}/api/storage",
            method="POST",
            headers=headers,
            data={"storage": {"torrents_dir": "../bad"}, "rewire": False, "recreate_containers": False},
        )
        assert status == 400

        # Valid update persists and returns snapshot
        status, raw = _http(
            f"{base}/api/storage",
            method="POST",
            headers=headers,
            data={
                "storage": {
                    "torrents_dir": "t-custom",
                    "usenet_dir": "u-custom",
                    "media_dir": "m-custom",
                    "libraries": {"movies": {"subdir": "films", "category": "films-arr"}},
                },
                "rewire": False,
                "recreate_containers": False,
            },
        )
        assert status == 200
        out = json.loads(raw)
        assert out["ok"] is True
        assert out["storage"]["torrents_dir"] == "t-custom"
    finally:
        srv.shutdown()
        srv.server_close()

    live_html = console_ui.enhance(dashboard.render(cfg, live=True))
    assert 'id="storage-form"' in live_html
    assert "storage-libraries-body" in live_html
