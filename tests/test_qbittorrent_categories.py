"""Verification des categories automatisees et manuelles de qBittorrent."""

from __future__ import annotations

from typing import Self
from unittest.mock import patch

from plugarr import i18n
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

    def ensure_category(
        self, name: str, save_path: str, *, update_path: bool = False
    ) -> bool:
        if name in self.cats:
            if update_path and self.cats[name]["savePath"] != save_path:
                self.cats[name] = {"name": name, "savePath": save_path}
                return True
            return False
        self.cats[name] = {"name": name, "savePath": save_path}
        return True

    def ensure_auto_tmm(self) -> list[str]:
        return []


def _config_avec(*services: str) -> StackConfig:
    return StackConfig(
        config_root="/tmp/config",
        data_root="/tmp/data",
        services={
            sid: ServiceInstance(spec_id=sid, host_port=8000 + i)
            for i, sid in enumerate(services)
        },
    )


def test_categories_manuelles_en_francais():
    i18n.utiliser("fr")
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
    # Categories manuelles en francais directement dans /data/media
    assert fake.cats["films-manuel"]["savePath"] == "/data/media/movies"
    assert fake.cats["series-manuel"]["savePath"] == "/data/media/tv"
    assert fake.cats["anime-manuel"]["savePath"] == "/data/media/anime"
    assert fake.cats["spectacles-manuel"]["savePath"] == "/data/media/shows"
    assert fake.cats["livres-manuel"]["savePath"] == "/data/media/books"
    assert fake.cats["livres-audio-manuel"]["savePath"] == "/data/media/audiobooks"
    # Pas de categorie mediatheque pour les logiciels ni les jeux (`media=False`)
    assert fake.cats["apps"]["savePath"] == "/data/torrents/apps"
    assert fake.cats["games"]["savePath"] == "/data/torrents/games"
    assert "logiciels-manuel" not in fake.cats
    assert "jeux-manuel" not in fake.cats
    # Lidarr absent : ni `music` ni `musique-manuel`
    assert "music" not in fake.cats
    assert "musique-manuel" not in fake.cats


def test_categories_manuelles_en_anglais():
    i18n.utiliser("en")
    try:
        cfg = _config_avec("qbittorrent", "radarr", "sonarr")
        fake = _FakeQbt()
        with patch("plugarr.wiring.QBittorrentClient", return_value=fake):
            res = Wirer(cfg).step_qbittorrent_categories()

        assert res.ok
        assert fake.cats["movies-manual"]["savePath"] == "/data/media/movies"
        assert fake.cats["tv-manual"]["savePath"] == "/data/media/tv"
        assert fake.cats["shows-manual"]["savePath"] == "/data/media/shows"
        assert fake.cats["books-manual"]["savePath"] == "/data/media/books"
        assert fake.cats["audiobooks-manual"]["savePath"] == "/data/media/audiobooks"
        assert "games-manual" not in fake.cats
    finally:
        i18n.utiliser("fr")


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
