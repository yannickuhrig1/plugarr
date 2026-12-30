"""Tests for localized changelog popup after PlugArr updates."""

from __future__ import annotations

import httpx
import pytest

from plugarr import __version__, changelog, compose, gestionnaire, i18n, orchestrator


def test_changelog_json_covers_current_version_in_both_languages():
    entries = changelog.charger()
    assert entries, "changelog.json should not be empty"
    versions = [e["version"] for e in entries]
    assert __version__ in versions
    for entry in entries:
        for lang in ("fr", "en"):
            loc = entry.get(lang)
            assert isinstance(loc, dict), f"missing {lang} for {entry['version']}"
            assert loc.get("title"), f"missing {lang}.title for {entry['version']}"
            assert loc.get("items"), f"missing {lang}.items for {entry['version']}"


def test_nouveautes_en_attente_lifecycle(tmp_path):
    # Brand-new install with no existing stacks: records version silently, no popup.
    assert (
        changelog.nouveautes_en_attente(
            __version__, langue="fr", a_installations=False, racine=tmp_path
        )
        is None
    )
    assert changelog.lire_version_vue(tmp_path) == __version__

    # Same version: no popup.
    assert (
        changelog.nouveautes_en_attente(
            __version__, langue="fr", a_installations=True, racine=tmp_path
        )
        is None
    )

    # Upgrade from 0.22.3 -> current version: returns 0.22.6, 0.22.5, 0.22.4.
    changelog.enregistrer_version_vue("0.22.3", tmp_path)
    fr = changelog.nouveautes_en_attente(
        __version__, langue="fr", a_installations=True, racine=tmp_path
    )
    en = changelog.nouveautes_en_attente(
        __version__, langue="en", a_installations=True, racine=tmp_path
    )
    assert fr is not None and en is not None
    assert fr["depuis"] == "0.22.3"
    assert [e["version"] for e in fr["entries"]] == ["0.22.6", "0.22.5", "0.22.4"]
    assert fr["entries"][0]["title"] != en["entries"][0]["title"]

    # After marking seen, no longer pending.
    changelog.enregistrer_version_vue(__version__, tmp_path)
    assert (
        changelog.nouveautes_en_attente(
            __version__, langue="fr", a_installations=True, racine=tmp_path
        )
        is None
    )


def test_existing_user_without_version_vue_sees_recent_notes(tmp_path):
    pending = changelog.nouveautes_en_attente(
        __version__, langue="en", a_installations=True, racine=tmp_path
    )
    assert pending is not None
    assert pending["depuis"] is None
    assert len(pending["entries"]) == 3
    assert pending["entries"][0]["version"] == __version__


def test_langue_initiale_priority(tmp_path, monkeypatch):
    monkeypatch.setattr(i18n, "langue_du_systeme", lambda: "fr")
    cfg = orchestrator.build_config(
        services=["sonarr"],
        config_root=str(tmp_path / "config"),
        data_root=str(tmp_path / "data"),
    )
    cfg.ui_language = "en"
    compose.write_artifacts(cfg, tmp_path / "projet")

    # No preference file -> falls back to stack.yml ui_language.
    assert changelog.langue_initiale() == "en"

    # Saved preference overrides stack.yml.
    changelog.enregistrer_langue_preferee("fr")
    assert changelog.langue_initiale() == "fr"

    with pytest.raises(ValueError):
        changelog.enregistrer_langue_preferee("de")


def test_manager_changelog_and_language_endpoints(monkeypatch):
    monkeypatch.setattr(gestionnaire, "running_project_dir", lambda _nom: None)
    changelog.enregistrer_version_vue("0.22.4")

    g = gestionnaire.Gestionnaire(ouvrir=lambda _url: True, verifier_maj=False)
    g.demarrer()
    try:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{g.serveur.server_port}",
            headers={"Authorization": f"Bearer {g.jeton}"},
            timeout=10,
        ) as client:
            etat_fr = client.get("/api/etat").json()
            assert etat_fr["langue"] == "fr"
            assert etat_fr["nouveautes"] is not None
            assert etat_fr["nouveautes"]["depuis"] == "0.22.4"
            fr_title = etat_fr["nouveautes"]["entries"][0]["title"]

            # Switch to English and confirm changelog switches too.
            r_lang = client.post("/api/langue", json={"langue": "en"})
            assert r_lang.status_code == 200
            assert r_lang.json()["langue"] == "en"
            assert changelog.lire_langue_preferee() == "en"

            etat_en = client.get("/api/etat").json()
            assert etat_en["langue"] == "en"
            en_title = etat_en["nouveautes"]["entries"][0]["title"]
            assert en_title != fr_title

            hist = client.get("/api/changelog").json()
            assert hist["langue"] == "en"
            assert hist["entries"][0]["title"] == en_title

            # Unsupported language rejected.
            assert client.post("/api/langue", json={"langue": "es"}).status_code == 409

            # Mark as seen -> no longer pending on next poll.
            assert client.post("/api/nouveautes/vu", json={}).status_code == 200
            assert client.get("/api/etat").json()["nouveautes"] is None
    finally:
        g.arreter()
