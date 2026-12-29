"""Tests d'integration de Plex et Tautulli."""

from __future__ import annotations

from pathlib import Path

from plugarr import catalog, compose, orchestrator, wiring


def test_tautulli_requires_plex():
    resolved = catalog.resolve_dependencies(["tautulli"])
    assert resolved == ["plex", "tautulli"]


def test_compose_for_plex_and_tautulli(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["plex", "tautulli"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    doc = compose.build_compose(cfg)

    plex_blk = doc["services"]["plex"]
    assert plex_blk["environment"]["VERSION"] == "docker"
    assert plex_blk["environment"]["PLEX_CLAIM"] == "${PLEX_CLAIM:-}"
    assert plex_blk["ports"] == ["32400:32400"]
    assert "${DATA_ROOT}/media:/data/media:ro" in plex_blk["volumes"]

    tau_blk = doc["services"]["tautulli"]
    assert tau_blk["ports"] == ["8181:8181"]
    assert "${CONFIG_ROOT}/tautulli:/config" in tau_blk["volumes"]


def test_wiring_plan_includes_plex_and_tautulli_ready(tmp_path: Path):
    cfg = orchestrator.build_config(
        services=["plex", "tautulli"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    plan = [step.name for step in wiring.Wirer(cfg).build_plan()]
    assert "plex/ready" in plan
    assert "tautulli/ready" in plan
