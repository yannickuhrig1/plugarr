"""Verification des categories automatisees et manuelles de qBittorrent."""

from __future__ import annotations

from typing import Self
from unittest.mock import patch

from plugarr.models import ServiceInstance, StackConfig
from plugarr.wiring import Wirer


class _FakeQbt:
    def __init__(self, *_args, **_kwargs) -> None:
        self.cats: dict[str, dict[str, str]] = {}

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_exc: object) -> None:
        pass

    def wait_ready(self) -> None:
        pass

    def categories(self) -> dict[str, dict[str, str]]:
        return dict(self.cats)

    def ensure_category(self, name: str, save_path: str) -> bool:
        if name in self.cats:
            return False
        self.cats[name] = {"name": name, "savePath": save_path}
        return True


def _config_avec(*services: str) -> StackConfig:
    return StackConfig(
        config_root="/tmp/config",
        data_root="/tmp/data",
        services={
            sid: ServiceInstance(spec_id=sid, host_port=8000 + i)
            for i, sid in enumerate(services)
        },
    )


def test_categories_manuelles_pointent_vers_la_mediatheque():
    cfg = _config_avec("qbittorrent", "radarr", "sonarr", "prowlarr")
    fake = _FakeQbt()
    with patch("plugarr.wiring.QBittorrentClient", return_value=fake):
        res = Wirer(cfg).step_qbittorrent_categories()

    assert res.ok
    assert res.created
    # Categories *arr inchangees (hardlinks preserves sous /data/torrents)
    assert fake.cats["movies"]["savePath"] == "/data/torrents/movies"
    assert fake.cats["tv"]["savePath"] == "/data/torrents/tv"
    assert fake.cats["anime"]["savePath"] == "/data/torrents/anime"
    assert fake.cats["prowlarr"]["savePath"] == "/data/torrents"
    # Categories manuelles directement dans /data/media (visibles par Plex/Jellyfin)
    assert fake.cats["movies-manuel"]["savePath"] == "/data/media/movies"
    assert fake.cats["tv-manuel"]["savePath"] == "/data/media/tv"
    assert fake.cats["anime-manuel"]["savePath"] == "/data/media/anime"
    assert fake.cats["shows-manuel"]["savePath"] == "/data/media/shows"
    assert fake.cats["books-manuel"]["savePath"] == "/data/media/books"
    assert fake.cats["audiobooks-manuel"]["savePath"] == "/data/media/audiobooks"
    # Pas de categorie mediatheque pour les logiciels (`media=False`)
    assert fake.cats["apps"]["savePath"] == "/data/torrents/apps"
    assert "apps-manuel" not in fake.cats
    # Lidarr absent : ni `music` ni `music-manuel`
    assert "music" not in fake.cats
    assert "music-manuel" not in fake.cats


def test_categories_manuelles_respectent_un_client_adopte():
    cfg = StackConfig(
        config_root="/tmp/config",
        data_root="/tmp/data",
        services={
            "qbittorrent": ServiceInstance(spec_id="qbittorrent", host_port=8080, adopted=True),
        },
    )
    res = Wirer(cfg).step_qbittorrent_categories()
    assert res.ok
    assert not res.created
