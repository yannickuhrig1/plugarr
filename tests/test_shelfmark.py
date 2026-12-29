"""Tests d'integration de Shelfmark (catalogue, Compose, INGEST_DIR dynamique, topologie)."""

from __future__ import annotations

from plugarr import catalog, compose, connections, orchestrator
from plugarr.models import LibraryCustom


def test_shelfmark_dans_catalogue_et_epingle():
    assert "shelfmark" in {s.id for s in catalog.selectable()}
    spec = catalog.get("shelfmark")
    assert "@sha256:" in spec.image
    assert spec.internal_port == 8084


def test_shelfmark_compose_et_ingest_dir_personnalise(tmp_path):
    cfg = orchestrator.build_config(
        services=["shelfmark", "audiobookshelf"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    svc = compose.build_compose(cfg)["services"]["shelfmark"]
    assert svc["environment"]["INGEST_DIR"] == "/data/media/books"
    assert svc["environment"]["PUID"] == str(cfg.puid)
    assert "${CONFIG_ROOT}/shelfmark:/config" in svc["volumes"]
    assert "${DATA_ROOT}:/data" in svc["volumes"]

    # Verifie que le renommage de la bibliotheque `books` se propage a INGEST_DIR.
    cfg.storage.libraries["books"] = LibraryCustom(subdir="livres", category="livres")
    svc2 = compose.build_compose(cfg)["services"]["shelfmark"]
    assert svc2["environment"]["INGEST_DIR"] == "/data/media/livres"

    edges = {(e["source"], e["target"], e["kind"]) for e in connections.topology(cfg)["connections"]}
    assert ("shelfmark", "audiobookshelf", "library") in edges
