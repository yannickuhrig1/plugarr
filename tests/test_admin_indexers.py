"""Tests for Prowlarr indexer management inside the administration console."""

from __future__ import annotations

import json
import sqlite3
import threading
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from plugarr import admin, compose, console_ui, dashboard, orchestrator
from plugarr.clients.base import WiringError
from plugarr.clients.prowlarr import IndexerDefinition


def _make_stack(tmp_path: Path, *, with_prowlarr: bool = True):
    services = ["prowlarr", "sonarr"] if with_prowlarr else ["sonarr"]
    cfg = orchestrator.build_config(
        services=services,
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    if with_prowlarr:
        cfg.services["prowlarr"].api_key = "PROWLARR_KEY_SECRET_9999"
    cfg.services["sonarr"].api_key = "SONARR_KEY_SECRET_8888"
    project_dir = tmp_path / "stack"
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "stack.yml").write_text(compose.render_stack(cfg), encoding="utf-8")
    return project_dir, cfg


def _http(
    url: str,
    *,
    method: str = "GET",
    headers: dict | None = None,
    data: dict | bytes | None = None,
):
    hdrs = dict(headers or {})
    if isinstance(data, dict):
        body = json.dumps(data).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    else:
        body = data
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")


def _make_backup_zip(tmp_path: Path, *, indexer_name: str = "MonTracker", api_key: str = "TRACKER_SECRET_7777") -> bytes:
    db_path = tmp_path / "prowlarr.db"
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE Indexers ("
            "Id INTEGER PRIMARY KEY, Name TEXT, Implementation TEXT, Settings TEXT, "
            "ConfigContract TEXT, Enable INTEGER, Priority INTEGER, Redirect INTEGER, "
            "AppProfileId INTEGER, Tags TEXT, DownloadClientId INTEGER)"
        )
        conn.execute("CREATE TABLE AppProfiles (Id INTEGER PRIMARY KEY, Name TEXT)")
        conn.execute("INSERT INTO AppProfiles VALUES (1, 'Standard')")
        conn.execute("CREATE TABLE Tags (Id INTEGER PRIMARY KEY, Label TEXT)")
        conn.execute("CREATE TABLE DownloadClients (Id INTEGER PRIMARY KEY, Name TEXT, Implementation TEXT)")
        settings = json.dumps(
            {
                "definitionFile": "montracker",
                "baseUrl": "https://tracker.example.invalid/",
                "extraFieldData": {"apikey": api_key},
            }
        )
        conn.execute(
            "INSERT INTO Indexers VALUES (1, ?, 'Cardigann', ?, 'CardigannSettings', 1, 25, 0, 1, '[]', 0)",
            (indexer_name, settings),
        )
        conn.commit()
    zip_path = tmp_path / "prowlarr_backup.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.write(db_path, arcname="prowlarr.db")
    return zip_path.read_bytes()


class _FakeIndexers:
    def __init__(self, *, fail: bool = False):
        self.fail = fail
        self.configured_list = [
            {"id": 1, "name": "Existing", "protocol": "torrent", "enable": True}
        ]
        self.defs = [
            IndexerDefinition(
                name="MonTracker",
                implementation="Cardigann",
                privacy="private",
                protocol="torrent",
                language="fr-FR",
                description="Tracker de test",
                raw={
                    "name": "MonTracker",
                    "implementation": "Cardigann",
                    "privacy": "private",
                    "protocol": "torrent",
                    "definitionName": "montracker",
                    "indexerUrls": ["https://tracker.example.invalid/"],
                    "fields": [
                        {"name": "definitionFile", "value": "montracker"},
                        {"name": "baseUrl", "label": "URL", "type": "select", "value": ""},
                        {"name": "apikey", "label": "API Key", "type": "textbox", "value": ""},
                    ],
                },
            )
        ]

    def configured(self):
        if self.fail:
            raise WiringError("prowlarr down key=PROWLARR_KEY_SECRET_9999", "timeout", "retry")
        return list(self.configured_list)

    def definitions(self):
        if self.fail:
            raise WiringError("prowlarr down", "timeout", "retry")
        return list(self.defs)

    def search(self, term: str, limit: int = 25):
        needle = term.strip().lower()
        return [d for d in self.defs if needle in d.name.lower()][:limit]

    def app_profiles(self):
        return [{"id": 1, "name": "Standard"}]

    def tags(self):
        return []

    def download_clients(self):
        return []

    def app_profile_id(self):
        return 1

    def add(self, definition: IndexerDefinition, values: dict[str, str]):
        if values.get("apikey") == "BAD":
            return False, "Invalid API Key apikey=BAD_SECRET_1234"
        self.configured_list.append(
            {"id": 2, "name": definition.name, "protocol": definition.protocol, "enable": True}
        )
        return True, "ajoute et valide par Prowlarr"

    def create(self, payload: dict):
        self.configured_list.append(
            {
                "id": 3,
                "name": payload.get("name", "Imported"),
                "protocol": payload.get("protocol", "torrent"),
                "enable": bool(payload.get("enable", True)),
            }
        )
        return True, "ajoute et valide par Prowlarr"


def _serve(cfg, project_dir, token="tok-idx-admin"):
    srv = admin.build_server(cfg, project_dir, host="127.0.0.1", port=0, token=token)
    port = srv.server_address[1]
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    return srv, f"http://127.0.0.1:{port}", {"Cookie": f"{admin.COOKIE}={token}"}


def test_indexer_routes_require_auth(tmp_path):
    project_dir, cfg = _make_stack(tmp_path)
    srv, base, _headers = _serve(cfg, project_dir)
    try:
        assert _http(f"{base}/api/indexers")[0] == 401
        for route in (
            "/api/indexers/search",
            "/api/indexers/add",
            "/api/indexers/backup",
            "/api/indexers/backup/import",
        ):
            assert _http(f"{base}{route}", method="POST", data={})[0] == 401
    finally:
        srv.shutdown()
        srv.server_close()


def test_indexer_overview_without_prowlarr_and_unreachable_redacted(tmp_path):
    # Disabled
    project_dir, cfg = _make_stack(tmp_path, with_prowlarr=False)
    srv, base, headers = _serve(cfg, project_dir)
    try:
        status, raw = _http(f"{base}/api/indexers", headers=headers)
        assert status == 200
        data = json.loads(raw)
        assert data["available"] is False
        assert data["reachable"] is False
    finally:
        srv.shutdown()
        srv.server_close()

    # Enabled but unreachable -> secret redacted
    project_dir2, cfg2 = _make_stack(tmp_path / "p2", with_prowlarr=True)
    srv2, base2, headers2 = _serve(cfg2, project_dir2)
    srv2.RequestHandlerClass.indexer_session._open = lambda _cfg: _FakeIndexers(fail=True)
    try:
        status, raw = _http(f"{base2}/api/indexers", headers=headers2)
        assert status == 200
        data = json.loads(raw)
        assert data["available"] is True
        assert data["reachable"] is False
        assert "PROWLARR_KEY_SECRET_9999" not in data["error"]
    finally:
        srv2.shutdown()
        srv2.server_close()


def test_indexer_search_add_and_backup_import_flow(tmp_path):
    project_dir, cfg = _make_stack(tmp_path)
    fake = _FakeIndexers()
    srv, base, headers = _serve(cfg, project_dir)
    srv.RequestHandlerClass.indexer_session._open = lambda _cfg: fake
    try:
        # Overview
        status, raw = _http(f"{base}/api/indexers", headers=headers)
        assert status == 200
        ov = json.loads(raw)
        assert ov["available"] is True
        assert ov["reachable"] is True
        assert ov["count"] == 1
        assert ov["configured"][0]["name"] == "Existing"

        # Search validation (< 2 chars)
        status, _ = _http(
            f"{base}/api/indexers/search", method="POST", headers=headers, data={"query": "a"}
        )
        assert status == 400

        # Search success
        status, raw = _http(
            f"{base}/api/indexers/search", method="POST", headers=headers, data={"query": "mon"}
        )
        assert status == 200
        results = json.loads(raw)["results"]
        assert len(results) == 1
        item = results[0]
        apikey_field = next(f for f in item["fields"] if f["name"] == "apikey")
        assert apikey_field["secret"] is True

        # Add with bad field name rejected
        status, _ = _http(
            f"{base}/api/indexers/add",
            method="POST",
            headers=headers,
            data={"key": item["key"], "values": {"evil": "x"}},
        )
        assert status == 400

        # Add failure redacts secret
        status, raw = _http(
            f"{base}/api/indexers/add",
            method="POST",
            headers=headers,
            data={"key": item["key"], "values": {"apikey": "BAD"}},
        )
        assert status == 200
        bad_res = json.loads(raw)
        assert bad_res["ok"] is False
        assert "BAD_SECRET_1234" not in bad_res["message"]

        # Add success
        status, raw = _http(
            f"{base}/api/indexers/add",
            method="POST",
            headers=headers,
            data={"key": item["key"], "values": {"apikey": "GOOD_KEY"}},
        )
        assert status == 200
        good_res = json.loads(raw)
        assert good_res["ok"] is True
        assert any(r["name"] == "MonTracker" for r in good_res["configured"])

        # Backup wrong Content-Type rejected
        status, _ = _http(
            f"{base}/api/indexers/backup",
            method="POST",
            headers={**headers, "Content-Type": "application/json"},
            data=b"{}",
        )
        assert status == 400

        # Backup upload & inspect never leaks tracker secret
        payload = _make_backup_zip(tmp_path, indexer_name="BackupTracker", api_key="TRACKER_SECRET_7777")
        status, raw = _http(
            f"{base}/api/indexers/backup",
            method="POST",
            headers={
                **headers,
                "Content-Type": "application/octet-stream",
                "Content-Length": str(len(payload)),
            },
            data=payload,
        )
        assert status == 200
        assert "TRACKER_SECRET_7777" not in raw
        inspected = json.loads(raw)
        assert inspected["source"] == "prowlarr"
        entry = inspected["indexers"][0]
        assert entry["name"] == "BackupTracker"
        assert entry["key"]

        # Import succeeds and consumes opaque key
        status, raw = _http(
            f"{base}/api/indexers/backup/import",
            method="POST",
            headers=headers,
            data={"key": entry["key"]},
        )
        assert status == 200
        imp = json.loads(raw)
        assert imp["ok"] is True
        assert any(r["name"] == "BackupTracker" for r in imp["configured"])

        # Re-importing consumed key fails cleanly
        status, _ = _http(
            f"{base}/api/indexers/backup/import",
            method="POST",
            headers=headers,
            data={"key": entry["key"]},
        )
        assert status == 400
    finally:
        srv.shutdown()
        srv.server_close()


def test_console_ui_includes_indexers_tab(tmp_path):
    _project_dir, cfg = _make_stack(tmp_path)
    static_html = dashboard.render(cfg, live=False)
    live_html = console_ui.enhance(dashboard.render(cfg, live=True))

    assert 'id="indexers"' not in static_html
    assert 'data-view="indexers"' in live_html
    assert 'id="indexers"' in live_html
    assert "idx-search-form" in live_html
    assert "idx-backup-btn" in live_html
