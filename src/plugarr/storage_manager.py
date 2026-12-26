"""Modification et renommage de DATA_ROOT, des sous-dossiers et categories.

Preserve toujours le montage unique `/data` indispensable aux hardlinks.
Ne supprime jamais de donnees ou de medias existants sur disque.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from . import compose, layout
from .clients import cross_seed as cross_seed_mod
from .models import StackConfig, StorageConfig
from .runner import Compose
from .wiring import Wirer


def _is_target_step(name: str) -> bool:
    return (
        name in ("qbittorrent/categories", "sabnzbd/categories", "cross-seed/setup")
        or "/downloadclient/" in name
        or "/rootfolder/" in name
    )


def snapshot(cfg: StackConfig) -> dict[str, Any]:
    """Return a JSON-safe snapshot of `DATA_ROOT`, `storage`, and resolved libraries."""
    libs = layout.resolve_libraries(cfg)
    root = cfg.data_root.rstrip("/\\")
    return {
        "data_root": cfg.data_root,
        "storage": cfg.storage.model_dump(),
        "libraries": [
            {
                "id": lib.id,
                "nom": lib.nom,
                "arr": lib.arr,
                "media": lib.media,
                "subdir": lib.subdir,
                "category": lib.category,
                "manual_category": lib.manual_category,
                "torrents": lib.torrents,
                "usenet": lib.usenet,
                "mediatheque": lib.mediatheque,
                "host_torrents": f"{root}/{cfg.storage.torrents_dir}/{lib.subdir}",
                "host_media": f"{root}/{cfg.storage.media_dir}/{lib.subdir}" if lib.media else "",
            }
            for lib in libs
        ],
    }


def apply_changes(
    cfg: StackConfig,
    project_dir: Path,
    compose_runner: Compose | None,
    *,
    data_root: str | None = None,
    storage: dict[str, Any] | StorageConfig | None = None,
    rewire: bool = True,
    recreate_containers: bool = True,
) -> dict[str, Any]:
    """Validate, persist, create new directories, and propagate storage changes."""
    new_data_root = cfg.data_root if data_root is None else str(data_root).strip()
    if not new_data_root:
        raise ValueError("data_root ne peut pas etre vide.")
    if (
        sys.platform == "win32"
        and new_data_root.startswith("/")
        and not new_data_root.startswith("//")
    ):
        raise ValueError(
            "Sous Windows, data_root doit etre un chemin Windows (ex. C:\\plugarr\\data)."
        )

    if storage is None:
        new_storage = cfg.storage
    elif isinstance(storage, StorageConfig):
        new_storage = storage
    elif isinstance(storage, dict):
        new_storage = StorageConfig.model_validate(storage)
    else:
        raise ValueError("Configuration storage invalide.")

    # Full StackConfig validation (also strips trailing separators on data_root).
    candidate = StackConfig.model_validate(
        {
            **cfg.model_dump(),
            "data_root": new_data_root,
            "storage": new_storage.model_dump(),
        }
    )

    data_root_changed = candidate.data_root != cfg.data_root
    storage_changed = candidate.storage != cfg.storage

    # Create new folders on disk without ever deleting existing user media.
    created_paths = layout.create_tree(
        candidate.data_root,
        candidate.config_root,
        list(candidate.services),
        subdirs=layout.data_subdirs_for(candidate),
    )

    # Persist stack.yml, .env, docker-compose.yml safely.
    compose.write_artifacts(candidate, project_dir)

    # Update live StackConfig in place.
    cfg.data_root = candidate.data_root
    cfg.storage = candidate.storage

    warnings: list[str] = []
    if storage_changed and cfg.enabled("cross-seed") and not cfg.services["cross-seed"].adopted:
        try:
            cross_seed_mod.seed_config(
                Path(cfg.config_path("cross-seed")),
                cfg,
                overwrite=True,
            )
        except OSError as exc:
            warnings.append(f"cross-seed config.js non mis a jour : {exc}")

    recreated = False
    if data_root_changed and recreate_containers and compose_runner is not None:
        try:
            compose_runner.up()
            recreated = True
        except Exception as exc:  # noqa: BLE001 - keep saved config intact
            warnings.append(f"Conteneurs non recrees : {exc}")

    steps: list[dict[str, Any]] = []
    if rewire:
        wirer = Wirer(cfg, run_tests=False)
        try:
            plan_names = {s.name for s in wirer.build_plan() if _is_target_step(s.name)}
            if plan_names:
                for res in wirer.execute(selected_steps=plan_names):
                    steps.append(
                        {
                            "name": res.name,
                            "ok": res.ok,
                            "detail": res.detail,
                            "warnings": list(res.warnings),
                        }
                    )
                    if not res.ok:
                        warnings.append(f"{res.name} : {res.detail}")
        except Exception as exc:  # noqa: BLE001 - keep saved config intact
            warnings.append(f"Recablage partiel : {exc}")
        finally:
            wirer.close()

    return {
        "ok": not warnings or all(s["ok"] for s in steps),
        "data_root": cfg.data_root,
        "storage": cfg.storage.model_dump(),
        "data_root_changed": data_root_changed,
        "storage_changed": storage_changed,
        "created_dirs": [str(p) for p in created_paths],
        "recreated": recreated,
        "steps": steps,
        "warnings": warnings,
        "snapshot": snapshot(cfg),
    }
