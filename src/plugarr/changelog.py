"""Notes de version localisees et suivi de la derniere version affichee."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import yaml

from . import chemins, i18n, registre

DATA = Path(__file__).resolve().parent / "data" / "changelog.json"
FICHIER_VERSION_VUE = "version_vue.json"
FICHIER_PREFERENCES = "preferences.json"
RELEASE_BASE = "https://github.com/yannickuhrig1/plugarr/releases/tag/v"
_LANGUES = ("fr", "en")


def _ver(value: str | None) -> tuple[int, ...] | None:
    if not value or not isinstance(value, str):
        return None
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", value.strip())
    if not m:
        return None
    return tuple(int(part) for part in m.groups())


def charger() -> list[dict]:
    """Charge les entrees de changelog embarquees."""
    try:
        raw = json.loads(DATA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return raw if isinstance(raw, list) else []


def _formater(entry: dict, lang: str) -> dict:
    version = str(entry.get("version") or "").removeprefix("v")
    contenu = entry.get(lang) or entry.get("fr") or {}
    return {
        "version": version,
        "date": str(entry.get("date") or ""),
        "title": str(contenu.get("title") or ""),
        "items": [str(item) for item in (contenu.get("items") or [])],
        "release_url": RELEASE_BASE + version,
    }


def extraire(
    version_actuelle: str,
    *,
    depuis: str | None = None,
    langue: str = "fr",
    limite: int = 8,
) -> list[dict]:
    """Retourne les entrees de changelog dans la langue demandee."""
    lang = langue if langue in _LANGUES else "fr"
    actuelle = version_actuelle.removeprefix("v")
    v_actuelle = _ver(actuelle)
    v_depuis = _ver(depuis)

    toutes = charger()
    if v_actuelle is not None:
        toutes = [
            e
            for e in toutes
            if (ev := _ver(str(e.get("version") or ""))) is not None and ev <= v_actuelle
        ]

    if v_depuis is not None and v_actuelle is not None and v_depuis < v_actuelle:
        recentes = [
            e
            for e in toutes
            if (ev := _ver(str(e.get("version") or ""))) is not None
            and v_depuis < ev <= v_actuelle
        ]
        if not recentes:
            return [
                {
                    "version": actuelle,
                    "date": "",
                    "title": "",
                    "items": [],
                    "release_url": RELEASE_BASE + actuelle,
                }
            ]
        return [_formater(e, lang) for e in recentes]

    return [_formater(e, lang) for e in toutes[: max(1, limite)]]


def _ecrire_json(chemin: Path, donnees: dict) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_suffix(".tmp")
    tmp.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, chemin)


def lire_version_vue(racine: Path | None = None) -> str | None:
    base = Path(racine) if racine is not None else chemins.racine()
    try:
        donnees = json.loads((base / FICHIER_VERSION_VUE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    version = donnees.get("version") if isinstance(donnees, dict) else None
    return str(version).removeprefix("v") if isinstance(version, str) and version.strip() else None


def enregistrer_version_vue(version: str, racine: Path | None = None) -> None:
    base = Path(racine) if racine is not None else chemins.racine()
    _ecrire_json(base / FICHIER_VERSION_VUE, {"version": str(version).removeprefix("v")})


def nouveautes_en_attente(
    version_actuelle: str,
    *,
    langue: str = "fr",
    a_installations: bool = False,
    racine: Path | None = None,
) -> dict | None:
    """Retourne les nouveautes a afficher au premier lancement apres une MAJ."""
    actuelle = str(version_actuelle).removeprefix("v")
    vue = lire_version_vue(racine)
    if vue == actuelle:
        return None
    if vue is None:
        if not a_installations:
            enregistrer_version_vue(actuelle, racine)
            return None
        return {
            "version": actuelle,
            "depuis": None,
            "entries": extraire(actuelle, langue=langue, limite=3),
            "release_url": RELEASE_BASE + actuelle,
        }
    v_vue = _ver(vue)
    v_actuelle = _ver(actuelle)
    if v_vue is not None and v_actuelle is not None and v_vue < v_actuelle:
        return {
            "version": actuelle,
            "depuis": vue,
            "entries": extraire(actuelle, depuis=vue, langue=langue),
            "release_url": RELEASE_BASE + actuelle,
        }
    return None


def lire_langue_preferee(racine: Path | None = None) -> str | None:
    base = Path(racine) if racine is not None else chemins.racine()
    try:
        donnees = json.loads((base / FICHIER_PREFERENCES).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    code = donnees.get("langue") if isinstance(donnees, dict) else None
    if isinstance(code, str) and code.strip().lower() in _LANGUES:
        return code.strip().lower()
    return None


def enregistrer_langue_preferee(code: str, racine: Path | None = None) -> str:
    normalise = str(code or "").strip().lower()
    if normalise not in _LANGUES:
        raise ValueError(f"Langue non prise en charge : {code}")
    base = Path(racine) if racine is not None else chemins.racine()
    chemin = base / FICHIER_PREFERENCES
    existant: dict = {}
    try:
        lu = json.loads(chemin.read_text(encoding="utf-8"))
        if isinstance(lu, dict):
            existant = lu
    except (OSError, ValueError):
        pass
    existant["langue"] = normalise
    _ecrire_json(chemin, existant)
    return normalise


def langue_initiale(racine: Path | None = None) -> str:
    """Langue au demarrage : preference enregistree, stack.yml, puis systeme."""
    pref = lire_langue_preferee(racine)
    if pref in _LANGUES:
        return pref
    try:
        installations = registre.lire()
    except OSError:
        installations = []
    for inst in reversed(installations):
        try:
            brut = yaml.safe_load(inst.stack.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError):
            continue
        if isinstance(brut, dict):
            code = str(brut.get("ui_language") or "").strip().lower()[:2]
            if code in _LANGUES:
                return code
    return i18n.langue_du_systeme()
