"""Tests de decodage UTF-8 / cp1252 des journaux de sous-processus Windows."""

from __future__ import annotations

import io
from pathlib import Path
from unittest.mock import MagicMock

from plugarr.gestionnaire import Gestionnaire, Tache, _decoder_sortie


def test_decoder_sortie_utf8_and_cp1252():
    text = "Pré-rapport de compatibilité — Services concernés : récréés\n"
    assert _decoder_sortie(text.encode("utf-8")) == text
    decoded_cp1252 = _decoder_sortie(text.encode("cp1252"))
    assert "\ufffd" not in decoded_cp1252
    assert "Pré-rapport de compatibilité" in decoded_cp1252
    assert "concernés" in decoded_cp1252


def test_sous_processus_decodes_cp1252_and_utf8_without_mojibake(tmp_path: Path):
    utf8_line = "Pré-rapport UTF-8 : réussi\n".encode()
    cp1252_line = "Sauvegarde à froid : contrôle d'intégrité\n".encode("cp1252")

    proc = MagicMock()
    proc.stdout = io.BytesIO(utf8_line + cp1252_line)
    proc.wait.return_value = 0

    g = Gestionnaire(popen=lambda *_a, **_kw: proc)
    tache = Tache(ident="t1", instance="i1", action="pack")
    g._sous_processus(tache, ["upgrade"])

    joined = "".join(tache.lignes)
    assert "\ufffd" not in joined
    assert "Pré-rapport UTF-8 : réussi" in joined
    assert "Sauvegarde à froid : contrôle d'intégrité" in joined
