"""Diagnostic et recherche de mises a jour, depuis la console.

Deux demandes a l'usage : « un bouton pour lancer plugarr doctor », et « un
bouton de recherche de mise a jour ».

Le second existait a moitie. La console interrogeait deja les registres au
chargement puis toutes les quinze minutes, mais en silence : impossible de la
declencher, impossible de savoir quand elle avait eu lieu. Le bouton n'ajoute
pas la verification, il la rend demandable et datee.

Le premier n'existait pas du tout : `plugarr doctor` etait reserve a la ligne
de commande, ce qui allait contre la regle du projet — tout ce que plugarr sait
faire doit etre atteignable sans ouvrir un terminal.
"""

from __future__ import annotations

from pathlib import Path

from plugarr import admin, dashboard, orchestrator
from plugarr.models import VpnConfig


def _cfg():
    return orchestrator.build_config(services=["sonarr"], config_root="/c", data_root="/d")


def test_la_console_porte_les_deux_boutons():
    page = dashboard.render(_cfg(), live=True)

    assert 'id="btn-doctor"' in page
    assert 'id="btn-maj"' in page
    assert 'class="console-nav"' in page
    assert 'Console locale' in page
    assert 'id="theme"' not in page
    assert page.index('<header>') < page.index('id="overview"') < page.index('id="services"')
    assert "installee : " in page and "cible : " in page
    assert "c.next_step" in page
    assert "/api/update-plan" in page
    assert "/api/update/progress" in page
    assert "/api/update-all" in page
    assert 'id="btn-maj-all"' in page
    assert 'id="pa-btn-maj-all"' in page
    assert 'id="add-toolbar"' in page
    assert 'id="btn-install-selected"' in page
    assert 'class="add-check"' in page
    assert 'id="upd-plex-claim-box"' in page
    assert 'id="upd-plex-claim-input"' in page
    assert 'id="upd-download"' in page
    assert 'id="backup-archives"' in page
    assert "api('backups')" in page
    assert 'id="btn-test-all-connections"' in page
    assert 'connections/test-all' in page
    assert 'id="sidebar-vpn"' in page
    assert 'id="map-vpn-banner"' in page
    assert '<dialog id="update-modal"' in page
    assert "backup_first: true" in page
    assert "last_backup_error" in page


def test_la_page_d_acces_statique_n_en_porte_aucun():
    """Elle est un fichier HTML pose sur le disque : aucun serveur derriere,
    donc aucun bouton branche a quoi que ce soit. En afficher serait mentir."""
    page = dashboard.render(_cfg())

    assert "btn-doctor" not in page
    assert "btn-maj" not in page
    assert "/api/doctor" not in page


def test_le_diagnostic_rend_les_memes_controles_que_preflight(monkeypatch):
    """Deux diagnostics du meme systeme finiraient par diverger : la console
    rejoue `preflight`, elle n'en ecrit pas un second."""
    temoin = [admin.orchestrator.Check("bidon", True, "detail", blocking=False)]
    monkeypatch.setattr(admin.orchestrator, "preflight", lambda cfg, d, **_k: temoin)
    monkeypatch.setattr(admin.orchestrator, "iter_selected", lambda cfg: [])

    charge = admin.doctor_payload(_cfg(), Path("."))

    assert charge["checks"] == [
        {"name": "bidon", "ok": True, "detail": "detail", "blocking": False, "partage": False}
    ]
    assert charge["failed"] == 0


def test_le_diagnostic_compte_les_echecs(monkeypatch):
    controles = [
        admin.orchestrator.Check("un", True, "", blocking=False),
        admin.orchestrator.Check("deux", False, "casse", blocking=False),
    ]
    monkeypatch.setattr(admin.orchestrator, "preflight", lambda cfg, d, **_k: controles)
    monkeypatch.setattr(admin.orchestrator, "iter_selected", lambda cfg: [])

    assert admin.doctor_payload(_cfg(), Path("."))["failed"] == 1


def test_le_diagnostic_compte_sabnzbd_et_silo_hors_service(monkeypatch):
    """Le faux vert signale : preflight reussissait alors que ces deux
    conteneurs etaient respectivement arretes et en boucle de redemarrage."""
    cfg = orchestrator.build_config(
        services=["sabnzbd", "silo"], config_root="/c", data_root="/d"
    )
    monkeypatch.setattr(admin.orchestrator, "preflight", lambda cfg, d, **_k: [])

    class ComposeEnPanne:
        def ps_json(self):
            return [
                {"Service": "sabnzbd", "State": "exited", "Status": "Exited (1)"},
                {"Service": "silo-postgres", "State": "running", "Status": "Up", "Health": "healthy"},
                {"Service": "silo-redis", "State": "running", "Status": "Up", "Health": "healthy"},
                {"Service": "silo", "State": "restarting", "Status": "Restarting (1)"},
            ]

        def logs(self, service, tail=100):
            return "password authentication failed for user silo" if service == "silo" else ""

    charge = admin.doctor_payload(cfg, Path("."), ComposeEnPanne())
    checks = {c["name"]: c for c in charge["checks"]}

    assert checks["Etat SABnzbd"]["ok"] is False
    assert checks["Etat Silo"]["ok"] is False
    assert "mot de passe" in checks["Etat Silo"]["next_step"]
    assert charge["failed"] == 2


def test_docker_injoignable_ne_peut_pas_donner_tout_est_en_ordre(monkeypatch):
    monkeypatch.setattr(admin.orchestrator, "preflight", lambda cfg, d, **_k: [])

    class ComposeMuet:
        def ps_json(self):
            raise OSError("daemon absent")

    charge = admin.doctor_payload(_cfg(), Path("."), ComposeMuet())

    assert charge["failed"] == 1
    assert charge["checks"][0]["name"] == "Etat Docker"


def test_une_api_muette_est_un_echec_lisible(monkeypatch):
    """Un conteneur qui tourne n'est pas un service qui repond. C'est toute la
    valeur ajoutee du diagnostic par rapport a la liste des conteneurs."""
    monkeypatch.setattr(admin.orchestrator, "preflight", lambda cfg, d, **_k: [])

    cfg = _cfg()
    monkeypatch.setattr(
        admin.orchestrator, "iter_selected", lambda c: [("sonarr", cfg.services["sonarr"])]
    )

    def _explose(*a, **k):
        raise RuntimeError("connexion refusee")

    monkeypatch.setattr(admin, "ArrClient", _explose)

    charge = admin.doctor_payload(cfg, Path("."))

    assert charge["failed"] == 1
    assert "connexion refusee" in charge["checks"][0]["detail"]


def test_aucune_chaine_javascript_ne_court_sur_deux_lignes(tmp_path):
    """Parse actual scripts, including block comments and URLs in the shared SVG.

    The former quote counter mistook apostrophes in comments and // in URLs
    for invalid JavaScript. Node also catches the original raw-newline bug.
    """
    import re
    import shutil
    import subprocess

    import pytest

    if not shutil.which('node'):
        pytest.skip('Node required for JavaScript parsing')
    page = dashboard.render(_cfg(), live=True)
    blocs = re.findall(r"<script>(.*?)</script>", page, re.DOTALL)
    assert len(blocs) >= 2
    for index, bloc in enumerate(blocs):
        path = tmp_path / f'console-{index}.js'
        path.write_text(bloc, encoding='utf-8')
        subprocess.run(['node', '--check', str(path)], check=True, capture_output=True)


def test_le_diagnostic_tait_les_controles_d_avant_installation(monkeypatch):
    """« Une configuration existe deja » est un avertissement pour qui va en
    generer une neuve. Sur une pile en marche c'est la situation normale, et
    l'afficher en ECHEC envoie chercher une panne inexistante. Vu en vrai sur
    la console d'une pile Silo parfaitement saine."""
    controles = [
        admin.orchestrator.Check("docker", True, "trouve", blocking=False),
        admin.orchestrator.Check("configuration existante", False, "deja la", blocking=False),
        admin.orchestrator.Check("nom de projet", False, "ailleurs", blocking=False),
    ]
    monkeypatch.setattr(admin.orchestrator, "preflight", lambda cfg, d, **_k: controles)
    monkeypatch.setattr(admin.orchestrator, "iter_selected", lambda cfg: [])

    charge = admin.doctor_payload(_cfg(), Path("."))

    assert [c["name"] for c in charge["checks"]] == ["docker"]
    assert charge["failed"] == 0


# ------------------------- protection et partage sont deux verdicts distincts


def _cfg_vpn():
    cfg = orchestrator.build_config(
        services=["qbittorrent"], config_root="/c", data_root="/d"
    )
    cfg.vpn = VpnConfig(
        enabled=True, provider="protonvpn", vpn_type="wireguard", wireguard_private_key="k" * 44
    )
    return cfg


def _sans_preflight(monkeypatch):
    monkeypatch.setattr(admin.orchestrator, "preflight", lambda cfg, d, **_k: [])
    monkeypatch.setattr(admin.orchestrator, "iter_selected", lambda cfg: [])


def test_un_port_desynchronise_n_est_pas_compte_comme_un_echec(monkeypatch):
    """L'installation separait deja ses deux verdicts ; la console melangeait
    tout dans un seul total. Un port desynchronise coute du PARTAGE, pas de
    l'exposition, et le lire a cote d'un tunnel tombe ferait craindre une fuite
    la ou il n'y en a aucune."""
    _sans_preflight(monkeypatch)
    monkeypatch.setattr(
        admin.vpncheck,
        "verifier",
        lambda cfg: [
            admin.orchestrator.Check("VPN qbittorrent", True, "sortie par Austria"),
            admin.orchestrator.Check(
                f"{admin.vpncheck.PREFIXE_PORT} qbittorrent",
                False,
                "desynchronise",
                blocking=False,
            ),
        ],
    )

    charge = admin.doctor_payload(_cfg_vpn(), Path("."))

    assert charge["failed"] == 0, "la protection n'est pas en cause"
    assert charge["partage"] == 1


def test_une_protection_perdue_reste_un_echec(monkeypatch):
    """La distinction ne doit pas adoucir le seul controle qui compte vraiment."""
    _sans_preflight(monkeypatch)
    monkeypatch.setattr(
        admin.vpncheck,
        "verifier",
        lambda cfg: [
            admin.orchestrator.Check("VPN qbittorrent", False, "NON PROTEGE", blocking=True)
        ],
    )

    charge = admin.doctor_payload(_cfg_vpn(), Path("."))

    assert charge["failed"] == 1
    assert charge["partage"] == 0


def test_les_deux_se_comptent_separement(monkeypatch):
    _sans_preflight(monkeypatch)
    monkeypatch.setattr(
        admin.vpncheck,
        "verifier",
        lambda cfg: [
            admin.orchestrator.Check("VPN qbittorrent", False, "NON PROTEGE", blocking=True),
            admin.orchestrator.Check(
                f"{admin.vpncheck.PREFIXE_PORT} qbittorrent", False, "desynchronise", blocking=False
            ),
        ],
    )

    charge = admin.doctor_payload(_cfg_vpn(), Path("."))

    assert (charge["failed"], charge["partage"]) == (1, 1)


def test_chaque_controle_dit_de_quelle_famille_il_est(monkeypatch):
    """Sans ce drapeau, la console ne pourrait pas distinguer les deux a
    l'affichage et retomberait sur un ECHEC uniforme."""
    _sans_preflight(monkeypatch)
    monkeypatch.setattr(
        admin.vpncheck,
        "verifier",
        lambda cfg: [
            admin.orchestrator.Check("VPN qbittorrent", True, "sortie par Austria"),
            admin.orchestrator.Check(
                f"{admin.vpncheck.PREFIXE_PORT} qbittorrent", True, "ecoute sur 47878"
            ),
        ],
    )

    familles = {c["name"]: c["partage"] for c in admin.doctor_payload(_cfg_vpn(), Path("."))["checks"]}

    assert familles["VPN qbittorrent"] is False
    assert familles[f"{admin.vpncheck.PREFIXE_PORT} qbittorrent"] is True


def test_la_console_affiche_les_trois_marques():
    """Le rapport doit pouvoir ecrire PORT et non ECHEC. Le test porte sur le
    script rendu : aucun test Python ne voit ce que fait le navigateur."""
    page = dashboard.render(_cfg(), live=True)

    assert "c.partage ? L.mark_port : L.mark_fail" in page
    assert '"mark_port": "  PORT  "' in page
    assert '"mark_fail": "  ECHEC "' in page
    assert "port(s) entrant(s) a revoir" in page
    assert "protection en ordre" in page


def test_la_console_gluetun_porte_l_indicateur_vpn_live():
    cfg = _cfg_vpn()
    live_page = dashboard.render(cfg, live=True)
    static_page = dashboard.render(cfg, live=False)

    assert 'id="gluetun-live-vpn"' in live_page
    assert 'id="sidebar-vpn"' in live_page
    assert 'id="map-vpn-banner"' in live_page
    assert 'id="gluetun-live-vpn"' not in static_page
