"""Orchestration : preflight, pre-semis, generation, demarrage, cablage.

Ce module ne connait NI Typer NI Textual. La CLI et le TUI l'appellent tous les
deux, et ne font que rendre les evenements qu'il emet. C'est ce qui garantit que
le wizard et la ligne de commande ne divergeront jamais.
"""

from __future__ import annotations

import os
import shutil
import socket
import sys
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from . import catalog, compose, dashboard, gluetun_auth, seed, veille_config, vpncheck
from .clients import bazarr as bazarr_mod
from .clients import cross_seed as cross_seed_mod
from .clients import deluge as deluge_mod
from .clients import plex as plex_mod
from .clients.arr import ArrClient
from .i18n import t
from .layout import (
    container_paths_for,
    create_tree,
    data_subdirs_for,
    ouvrir_donnees,
    profile_defaults,
    resolve_ids,
)
from .models import PlatformProfile, ServiceInstance, StackConfig
from .runner import (
    Check,
    Compose,
    check_disk_space,
    check_docker,
    check_hardlinks,
    check_port_free,
    check_present,
    check_same_filesystem,
    check_writable,
    remove_volume,
    running_project_dir,
    volume_exists,
    volume_name,
)
from .wiring import StepResult, Wirer


class InstallAborted(RuntimeError):
    """Echec bloquant : le message est destine a l'utilisateur tel quel."""


@dataclass
class Progress:
    """Evenement d'avancement, rendu differemment par la CLI et par le TUI."""

    phase: str
    message: str
    ok: bool = True
    done: bool = False
    #: Evenement qui decrit le travail EN COURS. Les interfaces l'affichent
    #: immediatement, mais ne le comptent pas encore comme une etape terminee.
    started: bool = False


ProgressFn = Callable[[Progress], None]


def _noop(_: Progress) -> None:
    return None


def _compose_service_name(service_id: str) -> str:
    """Nom lisible d'un service genere dans le compose.

    Les applications selectionnables vivent dans le catalogue. Gluetun et les
    conteneurs techniques ajoutes par `build_compose` n'y vivent pas : leur
    demander un `ServiceSpec` faisait planter l'installation avant meme le
    telechargement des images. Un futur conteneur d'appoint doit rester
    annoncable sans qu'il faille maintenir une seconde liste en parallele.
    """
    spec = catalog.CATALOG.get(service_id)
    if spec is not None:
        return spec.display_name
    return "Gluetun" if service_id == "gluetun" else service_id


# ----------------------------------------------------------------- construction


def build_config(
    *,
    services: list[str],
    config_root: str | None = None,
    data_root: str | None = None,
    platform: PlatformProfile = PlatformProfile.GENERIC_LINUX,
    host: str = "localhost",
    timezone: str = "Etc/UTC",
    username: str = "plugarr",
    language: str = "en",
    project_name: str = "plugarr",
    plex_claim: str = "",
) -> StackConfig:
    """Construit une StackConfig complete, secrets generes.

    Les prerequis manquants sont ajoutes automatiquement : cocher Flood tire
    Transmission.
    """
    defaults = profile_defaults(platform)
    uid, gid, source, certain = resolve_ids(platform)

    cfg = StackConfig(
        project_name=project_name,
        platform=platform,
        config_root=config_root or defaults.config_root,
        data_root=data_root or defaults.data_root,
        puid=uid,
        pgid=gid,
        timezone=timezone,
        host=host,
        ids_source=source,
        ids_certain=certain,
        username=username,
        language=language,
        plex_claim=plex_claim.strip(),
    )
    for sid in catalog.resolve_dependencies(services):
        cfg.services[sid] = new_instance(cfg, sid)
    resolve_port_conflicts(cfg)
    return cfg


#: Familles qui recoivent un identifiant et un mot de passe.
_AVEC_COMPTE = (
    "arr", "transmission", "qbittorrent", "deluge", "jellyfin", "autobrr", "qui", "silo",
    "audiobookshelf", "droppedneedle", "wizarr", "notifiarr", "jellystat", "tracearr",
)


def new_instance(cfg: StackConfig, service_id: str) -> ServiceInstance:
    """Instance neuve d'un service, secrets generes.

    Extrait de `build_config` pour que l'ajout d'un service APRES l'installation
    produise exactement la meme chose qu'une installation initiale. Deux
    fabriques auraient fini par diverger, et la difference ne se serait vue que
    chez quelqu'un dont la stack a grandi.
    """
    spec = catalog.get(service_id)
    inst = ServiceInstance(
        spec_id=service_id,
        host_port=spec.default_host_port,
        image=spec.image,
        # Par defaut, le port hote vaut le port interne. Le decalage se decide
        # au moment ou un conflit apparait, pas ici.
        extra_ports={interne: interne for _libelle, interne in spec.extra_ports},
    )
    if spec.api_family in ("arr", "cross-seed", "bazarr", "tautulli"):
        inst.api_key = seed.generate_api_key()
    if spec.api_family == "sabnzbd":
        # SABnzbd n'a ni identifiant ni mot de passe : sa CLE API tient lieu des
        # deux. On la range dans `api_key`, comme pour les *arr, et le rapport
        # l'affiche donc au bon endroit plutot que dans une colonne « mot de
        # passe » qui n'aurait aucun sens.
        #
        # Elle est aussi copiee dans `password` : c'est ce champ que le .env
        # publie sous SABNZBD_PASS et que le profil de client repose dans
        # `apiKey`. Sans cette copie, le pre-semis ecrivait une cle VIDE,
        # SABnzbd en generait une a lui, et tout le cablage repondait « API Key
        # Required ». Constate au premier essai reel.
        inst.api_key = seed.generate_api_key()
        inst.password = inst.api_key
    if spec.api_family in _AVEC_COMPTE:
        inst.username = cfg.username
        inst.password = seed.generate_password()
    if spec.needs_secret_key:
        # 48 octets en base64, comme le demande Silo : « openssl rand -base64 48 ».
        inst.secret_key = seed.generate_secret_key()
    if service_id in ("silo-postgres", "jellystat-postgres"):
        # Pas de compte a proposer a l'utilisateur — c'est une base interne —
        # mais un mot de passe reste necessaire entre les deux conteneurs. Il
        # vit DANS une URL de connexion : sans ponctuation, donc.
        inst.password = seed.generate_url_password()
    return inst


def resolve_port_conflicts(cfg: StackConfig) -> list[tuple[str, int, int]]:
    """Decale les ports SUPPLEMENTAIRES qui en heurtent un autre.

    Renvoie les decalages effectues, sous la forme (service, voulu, retenu).

    Le cas concret : Silo expose une API compatible Jellyfin sur 8096, le port
    de Jellyfin. Les deux ensemble, `docker compose up` echoue pour la pile
    ENTIERE — pas seulement pour le dernier arrive.

    Seuls les ports supplementaires bougent. Le port principal d'un service est
    celui que l'utilisateur connait et tape ; le decaler en silence serait une
    surprise. Un port supplementaire, lui, est deja une porte secondaire, et le
    projet amont prevoit explicitement de le deplacer : « PORT and JF_PORT in
    .env are host-side published-port overrides ». Le conteneur garde son port
    interne, seul le cote hote change.
    """
    decalages: list[tuple[str, int, int]] = []
    pris = {inst.host_port for inst in cfg.services.values() if inst.host_port}

    for sid in catalog.STARTUP_ORDER:
        inst = cfg.services.get(sid)
        if inst is None:
            continue
        for interne in sorted(inst.extra_ports):
            voulu = inst.extra_ports[interne]
            retenu = voulu
            while retenu in pris:
                retenu += 1
            if retenu != voulu:
                inst.extra_ports[interne] = retenu
                decalages.append((sid, voulu, retenu))
            pris.add(retenu)
    return decalages


def our_published_ports(cfg: StackConfig, project_dir: Path | None) -> set[int]:
    """Ports deja publies par NOTRE propre pile.

    Reinstaller la meme stack n'est pas un conflit : ces ports nous appartiennent
    et seront liberes par l'arret prealable. Sans cette distinction, le preflight
    refusait de rejouer une installation sur une stack en marche — c'est-a-dire
    le cas le plus courant apres un premier essai.
    """
    if project_dir is None:
        return set()
    ports: set[int] = set()
    for row in Compose(project_dir, cfg.project_name).ps_json():
        for publie in row.get("Publishers") or []:
            port = publie.get("PublishedPort")
            if isinstance(port, int) and port:
                ports.add(port)
    return ports


def check_project_collision(cfg: StackConfig, project_dir: Path | None) -> Check | None:
    """Une AUTRE installation porte-t-elle deja ce nom de projet ?

    Docker range les conteneurs par label de projet, pas par repertoire. Deux
    installations qui partagent le nom `plugarr` partagent donc leurs
    conteneurs : la seconde RECREE ceux de la premiere, en les pointant vers ses
    propres chemins. Les fichiers de la premiere restent intacts, mais ses
    services tournent desormais sur une autre configuration, et rien ne le dit.

    Rencontre en vrai, en installant une pile d'essai a cote d'une pile en
    service : les six conteneurs de celle-ci ont ete remplacees sans un mot. Le
    preflight annoncait meme « occupe par votre propre pile plugarr », ce qui
    etait vrai du nom et faux de l'installation.

    Non bloquant : reinstaller par-dessus soi-meme est le cas normal. C'est le
    changement de REPERTOIRE qui merite d'etre signale.
    """
    if project_dir is None:
        return None
    ailleurs = running_project_dir(cfg.project_name)
    if ailleurs is None:
        return None
    if Path(ailleurs).resolve() == Path(project_dir).resolve():
        return None
    return Check(
        t("nom de projet"),
        False,
        t(
            "des conteneurs nommes {nom} tournent deja depuis {ailleurs}. "
            "Installer ici les REMPLACERA : Docker identifie une pile par son "
            "nom, pas par son repertoire. Les fichiers de {ailleurs} ne seront "
            "pas touches, mais ses services repartiront sur la configuration "
            "de {ici}.",
            nom=repr(cfg.project_name),
            ailleurs=ailleurs,
            ici=project_dir,
        ),
        blocking=False,
    )


def check_port_doublons(cfg: StackConfig) -> list[Check]:
    """Deux services de NOTRE pile qui publient le meme port. BLOQUANT.

    Le controle qui manquait a cote de `check_port_free`, et qui ne pouvait pas
    etre le meme : celui-la sonde l'HOTE, et ne voit donc que ce qui ecoute
    deja. Un conflit entre deux services que nous allons demarrer nous-memes ne
    fait ecouter personne : les deux lignes annoncent « libre », et
    `docker compose up` echoue ensuite pour la pile ENTIERE avec
    « port is already allocated ».

    Reproduit : une pile Silo seul, puis Jellyfin ajoute. Silo publie une API
    compatible Jellyfin sur 8096 en port supplementaire ; `resolve_port_conflicts`
    la decale bien quand Jellyfin arrive, mais l'assistant web restaurait ensuite
    les ports de l'ancienne installation PAR-DESSUS ce decalage. Le compose
    publiait 8096 deux fois, et le preflight le declarait libre.

    La cause est corrigee dans l'assistant ; ce controle reste le filet. Il ne
    suppose rien du chemin qui a produit la configuration, et c'est precisement
    ce qu'on veut d'un preflight.
    """
    proprietaires: dict[int, list[str]] = {}
    for sid in catalog.STARTUP_ORDER:
        if not cfg.enabled(sid):
            continue
        inst = cfg.services[sid]
        for port in [inst.host_port, *sorted(inst.extra_ports.values())]:
            if port:
                proprietaires.setdefault(port, []).append(sid)
    return [
        Check(
            f"port {port}",
            False,
            t(
                "publie deux fois par cette pile : {services}. `docker compose up` "
                "echouerait pour la pile entiere. Changez le port de l'un des deux "
                "dans stack.yml.",
                services=", ".join(catalog.get(s).display_name for s in services),
            ),
        )
        for port, services in sorted(proprietaires.items())
        if len(services) > 1
    ]


def _donnees_en_lecture_seule_voulue(data_root: str) -> bool:
    """Diagnostic lance DEPUIS la console en conteneur ?

    Elle monte DATA_ROOT en lecture seule, par conception : elle surveille, elle
    n'ecrit pas les medias. Essai reel du 26/09/2026 : le diagnostic y annoncait
    alors « racine des donnees » en ECHEC BLOQUANT sur une pile saine. Sur une
    machine hote, des donnees en lecture seule restent une vraie panne.
    """
    if not Path("/.dockerenv").exists() or not hasattr(os, "statvfs"):
        return False
    try:
        return bool(os.statvfs(data_root).f_flag & os.ST_RDONLY)
    except OSError:
        return False


def diagnostic(cfg: StackConfig, project_dir: Path | None = None) -> list[Check]:
    """Les controles de `preflight`, lus pour une installation EXISTANTE.

    En lecture seule : `doctor` sans `--repair` ne cree ni fichier ni dossier
    d'essai, meme aussitot retire. Voir `preflight(lecture_seule=True)`.
    """
    controles = preflight(cfg, project_dir, lecture_seule=True)
    if not _donnees_en_lecture_seule_voulue(cfg.data_root):
        return controles
    non_applicables = {t("racine des donnees"), "hardlinks /data"}
    return [
        Check(
            c.name,
            True,
            t("montee en lecture seule dans la console : controlee a l'installation"),
            blocking=False,
        )
        if c.name in non_applicables
        else c
        for c in controles
    ]


def controles_hote(cfg: StackConfig) -> list[Check]:
    r"""Ce qu'une installation LOCALE ne peut pas faire sur cette machine. BLOQUANT.

    Essai reel du 26/09/2026 sous Windows, pile en `generic-linux` :

    - `/opt/plugarr/config` : PlugArr l'ecrivait dans `C:\opt\plugarr\config`,
      Docker Desktop montait un AUTRE dossier, dans sa machine virtuelle. Sonarr
      ne voyait pas le config.xml pre-seme, se donnait une cle a lui, et
      l'installation mourait cinq minutes plus tard sur un 401 ;
    - la console en conteneur se monte a son chemin de l'hote, et Docker
      Desktop refuse un chemin `C:\...` comme cible (« too many colons »).
      `docker compose up` echouait pour toute la pile.

    Vide hors de Windows : une installation distante tourne sous Linux, dans
    le conteneur d'installation, et ces controles n'y ont pas de sens.
    """
    if sys.platform != "win32":
        return []
    controles = []
    for libelle, chemin in (
        (t("racine des configurations"), cfg.config_root),
        (t("racine des donnees"), cfg.data_root),
    ):
        texte = str(chemin).strip()
        # `//serveur/partage` n'est pas un chemin Linux : on ne juge que `/x`.
        if texte.startswith("/") and not texte.startswith("//"):
            controles.append(
                Check(
                    libelle,
                    False,
                    t(
                        "« {chemin} » est un chemin Linux. Sous Windows, PlugArr "
                        "l'ecrirait dans {resolu}, mais Docker Desktop monterait un "
                        "autre dossier, dans sa machine virtuelle : les services ne "
                        "verraient pas leur configuration. Choisissez le profil "
                        "windows ou un chemin C:\\...",
                        chemin=texte,
                        resolu=Path(texte).resolve(),
                    ),
                )
            )
    if cfg.console_enabled:
        controles.append(
            Check(
                t("console en conteneur"),
                False,
                t(
                    "impossible sous Windows : Docker Desktop ne monte pas un dossier "
                    "C:\\... au meme chemin dans un conteneur Linux. Decochez-la ; "
                    "la console s'ouvre sur ce PC avec {lanceur}.",
                    lanceur=dashboard.LAUNCHER_NAME,
                ),
            )
        )
    if cfg.veille_enabled:
        controles.append(
            Check(
                t("page de veille en conteneur"),
                False,
                t(
                    "impossible sous Windows : Docker Desktop ne monte pas un dossier "
                    "C:\\... au meme chemin dans un conteneur Linux. Decochez-la."
                ),
            )
        )
    return controles


def preflight(
    cfg: StackConfig, project_dir: Path | None = None, *, lecture_seule: bool = False
) -> list[Check]:
    """Controles d'avant installation, ou d'une pile installee (`lecture_seule`).

    Avant d'installer, on ESSAIE : un fichier et un hardlink d'essai, retires
    aussitot, sont la seule preuve que PlugArr pourra ecrire. Sur une pile
    installee, `doctor` ne doit rien ecrire du tout ; ces deux essais cedent la
    place a des constats (racines presentes et montees en ecriture, torrents/
    et media/ sur un meme systeme de fichiers, config.xml des *arr presents).
    """
    checks = check_docker()
    nos_ports = our_published_ports(cfg, project_dir)
    for sid in catalog.STARTUP_ORDER:
        # Un service sans interface web ne publie rien : Recyclarr tourne sur une
        # planification. Le controler afficherait « port 0 : libre », une ligne
        # qui n'apprend rien et fait douter du reste du tableau.
        if not cfg.enabled(sid):
            continue
        inst = cfg.services[sid]
        # TOUS les ports publies, pas seulement le principal : un service peut
        # en ouvrir plusieurs, et un seul conflit fait echouer `compose up`
        # pour la pile entiere.
        for port in [inst.host_port, *sorted(inst.extra_ports.values())]:
            if not port:
                continue
            if port in nos_ports:
                checks.append(
                    Check(
                        f"port {port} ({sid})",
                        True,
                        t("occupe par votre propre pile plugarr"),
                    )
                )
            else:
                checks.append(check_port_free(port, sid))
    # Un conflit INTERNE ne fait ecouter personne : les lignes ci-dessus le
    # declarent libre. Il se voit en comparant le plan a lui-meme.
    checks.extend(check_port_doublons(cfg))
    checks.extend(controles_hote(cfg))
    if lecture_seule:
        checks.append(check_present(cfg.data_root, t("racine des donnees")))
        checks.append(check_present(cfg.config_root, t("racine des configurations")))
        checks.append(check_disk_space(cfg.data_root))
        checks.extend(check_same_filesystem(cfg.data_root))
        configurations = check_arr_configs(cfg)
        if configurations is not None:
            checks.append(configurations)
        # Ni « configuration existante » ni « nom de projet » : ce sont des
        # avertissements pour qui s'apprete a installer. Sur une pile en
        # marche, les deux decrivent la situation normale.
        return checks
    # AVANT l'espace disque et les hardlinks, et surtout avant toute ecriture :
    # les deux racines doivent etre inscriptibles. C'est le controle qui
    # manquait. Sans lui, un chemin impossible ne se signalait qu'en
    # avertissement — sur la ligne des hardlinks, qui parle d'autre chose — et
    # l'installation mourait plus loin sur « [Errno 30] Read-only file system ».
    checks.append(check_writable(cfg.data_root, t("racine des donnees")))
    checks.append(check_writable(cfg.config_root, t("racine des configurations")))
    checks.append(check_disk_space(cfg.data_root))
    checks.append(check_hardlinks(cfg.data_root))
    checks.append(check_existing_config(cfg))
    collision = check_project_collision(cfg, project_dir)
    if collision is not None:
        checks.append(collision)
    return checks


def volumes_nommes(cfg: StackConfig, service_id: str) -> list[str]:
    """Volumes Docker d'un service, tels que Compose les nomme reellement.

    Deduit du catalogue plutot qu'ecrit en dur : le jour ou un troisieme
    service passe au volume, il entre ici sans qu'on ait a y penser. Les deux
    premiers ont chacun demande une correction dispersee en cinq endroits.
    """
    return [
        volume_name(cfg.project_name, nom)
        for nom, _chemin in catalog.get(service_id).named_volumes
    ]


def existing_configs(cfg: StackConfig) -> list[str]:
    """Services dont l'etat existe DEJA, sous config_root ou dans un volume."""
    present = []
    for sid in catalog.STARTUP_ORDER:
        if not cfg.enabled(sid):
            continue
        if catalog.get(sid).named_volumes:
            # Son etat ne vit pas sur le disque de l'hote mais dans un VOLUME
            # Docker. Un volume survit a un `docker compose down` : le chercher
            # au mauvais endroit revenait a declarer neuve une installation qui
            # ne l'est pas.
            if any(volume_exists(n) for n in volumes_nommes(cfg, sid)):
                present.append(sid)
            continue
        directory = Path(cfg.config_path(sid))
        if directory.is_dir() and any(directory.iterdir()):
            present.append(sid)
    return present


def check_arr_configs(cfg: StackConfig) -> Check | None:
    """Les *arr installes par PlugArr ont-ils encore leur config.xml ? LECTURE SEULE.

    `seed_all` l'ecrit sous CONFIG_ROOT avant le premier demarrage, avec la cle
    API que le cablage utilise. Sur une pile installee, son absence veut dire
    que CONFIG_ROOT n'est pas le dossier que voient les conteneurs : partage
    non monte, disque remplace, chemin change. Au prochain demarrage, le
    service repartirait d'une configuration vierge, avec une autre cle.

    Les services adoptes gardent leur configuration ailleurs : exclus. None
    quand aucun *arr n'est concerne.
    """
    concernes = [
        sid
        for sid in seeded_services(cfg)
        if catalog.get(sid).api_family == "arr" and not cfg.services[sid].adopted
    ]
    if not concernes:
        return None
    absents = [
        sid for sid in concernes if not (Path(cfg.config_path(sid)) / "config.xml").is_file()
    ]
    if absents:
        return Check(
            t("configurations *arr"),
            False,
            t(
                "config.xml absent pour {services} sous {racine} : ce dossier n'est "
                "peut-etre pas celui que voient les conteneurs.",
                services=", ".join(absents),
                racine=cfg.config_root,
            ),
            blocking=False,
        )
    return Check(
        t("configurations *arr"),
        True,
        t("config.xml present pour {services}", services=", ".join(concernes)),
        blocking=False,
    )


def check_existing_config(cfg: StackConfig) -> Check:
    """Une configuration precedente est-elle reutilisee ?

    Le cas est piegeux et a ete rencontre a l'usage. plugarr reprend la cle API
    des *arr dans leur `config.xml` existant, mais il ne PEUT pas retrouver les
    mots de passe de qBittorrent, Jellyfin, autobrr ou qui : ils n'y sont
    stockes que haches. Il en genere donc de nouveaux, les annonce dans le
    rapport... et les services refusent les identifiants.

    Le symptome est incomprehensible : « reponse illisible », « HTTP 401 »,
    « l'API a peut-etre change de forme ». La cause tient en une phrase, autant
    la dire avant de commencer.
    """
    present = existing_configs(cfg)
    hachants = [
        s
        for s in present
        if catalog.get(s).api_family in _HASHED_PASSWORDS or s in _SECRET_ILLISIBLE
    ]
    if not hachants:
        return Check(
            t("configuration existante"),
            True,
            t("aucune, installation neuve")
            if not present
            else t("reprise : {services}", services=", ".join(present)),
            blocking=False,
        )
    # La base de Silo n'est pas dans un dossier : le dire evite d'envoyer
    # chercher sous config_root quelque chose qui n'y est pas.
    ou = t("dans {chemin}", chemin=cfg.config_root)
    if _SECRET_ILLISIBLE[0] in hachants:
        volumes = [n for s in _SECRET_ILLISIBLE if s in hachants for n in volumes_nommes(cfg, s)]
        liste = ", ".join(volumes)
        ou = (
            t(
                "dans {chemin}, et dans les volumes Docker {volumes}",
                chemin=cfg.config_root,
                volumes=liste,
            )
            if len(hachants) > 1
            else t("dans le volume Docker {volumes}", volumes=liste)
        )
    return Check(
        t("configuration existante"),
        False,
        t(
            "{services} ont deja un etat {ou}. Leurs mots de passe ne se "
            "relisent pas chez eux : PlugArr essaiera ceux de ses installations "
            "precedentes, et ne generera un mot de passe neuf que si aucun ne "
            "convient.",
            services=", ".join(hachants),
            ou=ou,
        ),
        blocking=False,
    )


#: Services dont le mot de passe n'est stocke que sous forme hachee : impossible
#: a relire, donc impossible a reprendre.
#:
#: `silo-postgres` est le meme probleme sous une autre forme. PostgreSQL ne pose
#: `POSTGRES_PASSWORD` qu'au tout premier demarrage, quand il cree sa base ; sur
#: un volume deja rempli il l'IGNORE en silence. Reinstaller genere un nouveau
#: mot de passe, le volume garde l'ancien, et Silo redemarre en boucle sur
#: « password authentication failed for user "silo" » sans que rien n'explique
#: pourquoi. Constate en vrai, sur une seconde installation.
_HASHED_PASSWORDS = ("qbittorrent", "transmission", "deluge", "jellyfin", "autobrr", "qui", "audiobookshelf", "wizarr")

#: Services illisibles pour une autre raison que le hachage : leur etat vit
#: dans un volume Docker, dont le contenu ne se relit pas.
#:
#: PostgreSQL n'applique `POSTGRES_PASSWORD` qu'a la creation de sa base et
#: l'IGNORE ensuite ; DroppedNeedle garde son compte administrateur dans la
#: sienne. Dans les deux cas, reinstaller par-dessus un volume survivant
#: produit des identifiants annonces que l'application refuse.
_SECRET_ILLISIBLE = ("silo-postgres", "jellystat-postgres", "tracearr", "droppedneedle")


def unusable_configs(cfg: StackConfig) -> list[str]:
    """Services dont la configuration existante empeche une reprise propre.

    Ceux-la seulement : les *arr se reprennent tres bien, leur cle API se relit
    dans leur `config.xml`.
    """
    return [
        sid
        for sid in existing_configs(cfg)
        if catalog.get(sid).api_family in _HASHED_PASSWORDS or sid in _SECRET_ILLISIBLE
    ]


def emplacement_etat(cfg: StackConfig, service_id: str) -> str:
    """Ou vit REELLEMENT l'etat d'un service, dit a l'utilisateur.

    Presque toujours un dossier sous config_root. La base de Silo, elle, vit
    dans un volume Docker : lui annoncer `config/silo-postgres` l'envoyait
    chercher un dossier inexistant, et faisait douter de tout l'avertissement.
    """
    noms = volumes_nommes(cfg, service_id)
    if noms:
        return "volume Docker " + ", ".join(noms)
    return cfg.config_path(service_id)


def reset_configs(
    cfg: StackConfig,
    services: list[str],
    *,
    permission_fallback: Callable[[Path], None] | None = None,
) -> list[Path]:
    """Supprime la configuration des services indiques. Renvoie ce qui a ete efface.

    Fonction destructrice, donc bornee de trois facons, et il faut que ces trois
    verrous se lisent d'un coup d'oeil :

    1. seuls des services du CATALOGUE sont acceptes, jamais un chemin libre ;
    2. le dossier doit se trouver sous `config_root`, verifie APRES resolution
       des liens symboliques et des `..` ;
    3. `data_root` n'est jamais parcouru : les medias ne sont pas en jeu, meme
       si l'appelant se trompe.
    """
    racine = Path(cfg.config_root).resolve()
    efface: list[Path] = []
    for sid in services:
        catalog.get(sid)  # leve une erreur lisible si le service est inconnu
        if catalog.get(sid).named_volumes:
            # Rien a effacer sur le disque : ce sont les VOLUMES qu'il faut
            # retirer, sans quoi la remise a zero laisse l'etat intact avec ses
            # anciens identifiants, et le service les refuse apres coup.
            for nom in volumes_nommes(cfg, sid):
                if volume_exists(nom):
                    ok, detail = remove_volume(nom)
                    if not ok:
                        raise OSError(
                            t(
                                "impossible de supprimer le volume Docker {volume} : {detail}",
                                volume=nom,
                                detail=detail or t("cause inconnue"),
                            )
                        )
                    efface.append(Path(f"volume docker {nom}"))
            continue
        raw_dossier = Path(cfg.config_path(sid))
        dossier = raw_dossier.resolve()
        if not dossier.is_dir():
            continue
        if racine not in dossier.parents:
            raise ValueError(
                t(
                    "{chemin} n'est pas sous {racine} : suppression refusee",
                    chemin=dossier,
                    racine=racine,
                )
            )
        # Un lien dans la portion propre au service pourrait faire supprimer
        # l'etat d'un autre service, meme si sa cible reste sous config_root.
        parent = raw_dossier
        while parent != Path(cfg.config_root) and parent != parent.parent:
            if parent.is_symlink():
                raise ValueError(
                    t("{chemin} est un lien symbolique : suppression refusee", chemin=parent)
                )
            parent = parent.parent
        try:
            shutil.rmtree(dossier)
        except PermissionError:
            if permission_fallback is None:
                raise
            permission_fallback(dossier)
            if dossier.exists():
                raise OSError(
                    t("{chemin} existe encore apres le nettoyage", chemin=dossier)
                )
        efface.append(dossier)
    return efface


def reset_installation_configs(
    cfg: StackConfig,
    project_dir: Path,
    services: list[str],
    *,
    permission_fallback: Callable[[Path], None] | None = None,
) -> list[Path]:
    """Retire une ancienne pile avant d'en effacer l'etat demande.

    Arreter les conteneurs ne suffit pas pour les volumes nommes : Docker
    refuse de supprimer un volume encore reference par un conteneur arrete.
    `down` retire les conteneurs et le reseau, puis `reset_configs` reste la
    seule fonction qui touche aux dossiers/volumes explicitement listes.
    """
    ok, detail = Compose(project_dir, cfg.project_name).down()
    if not ok:
        raise OSError(
            t(
                "impossible de retirer l'ancienne pile Docker avant nettoyage : {detail}",
                detail=detail or t("cause inconnue"),
            )
        )
    if permission_fallback is None:
        return reset_configs(cfg, services)
    return reset_configs(cfg, services, permission_fallback=permission_fallback)


def _traducteur(langue: str | None) -> Callable[..., str]:
    """`t`, ou sa version figee dans une langue sans toucher a celle du processus."""
    if langue is None:
        return t
    from .i18n import traduire

    return lambda texte, /, **valeurs: traduire(texte, langue, **valeurs)


def prochaine_etape(cfg: StackConfig, langue: str | None = None) -> list[str]:
    """Ce qu'il reste a faire A LA MAIN, selon ce qui est reellement installe.

    plugarr disait « ajoutez vos indexeurs dans Prowlarr. Ils descendront
    automatiquement vers Sonarr et Radarr » a la fin de CHAQUE installation.
    Constate en installant Silo seul : le conseil citait trois applications
    dont aucune n'existait. Un conseil faux est pire qu'aucun conseil — il
    envoie chercher un ecran qui n'est nulle part.

    Renvoie des lignes de texte brut : chaque interface les met en forme.
    `langue` fixe celle du texte rendu : l'assistant web la choisit dans la
    page, et peut demander les deux.
    """
    t = _traducteur(langue)
    arrs = [sid for sid in ("sonarr", "radarr", "lidarr") if cfg.enabled(sid)]
    if cfg.enabled("prowlarr"):
        lignes = [t("Prochaine etape : ajoutez vos indexeurs dans Prowlarr.")]
        if arrs:
            noms = ", ".join(catalog.get(a).display_name for a in arrs)
            lignes.append(t("Ils descendront automatiquement vers {noms}.", noms=noms))
        lignes.append(
            t("plugarr ne fournit aucun indexeur : ce choix vous appartient.")
        )
        return lignes
    if arrs:
        # Sans Prowlarr, chaque application reste a alimenter une par une.
        noms = ", ".join(catalog.get(a).display_name for a in arrs)
        return [
            t("Prochaine etape : ajoutez vos indexeurs dans {noms}.", noms=noms),
            t("Prowlarr les aurait distribues a votre place : il n'est pas installe."),
            t("plugarr ne fournit aucun indexeur : ce choix vous appartient."),
        ]
    media = [sid for sid in ("jellyfin", "silo") if cfg.enabled(sid)]
    if media:
        noms = ", ".join(catalog.get(m).display_name for m in media)
        return [
            t("Prochaine etape : deposez vos medias sous {racine}.", racine=cfg.data_root),
            t("{noms} les trouvera a la prochaine analyse.", noms=noms),
        ]
    return [t("Prochaine etape : ouvrez chaque service depuis la page d'acces.")]


def blocking_failures(checks: list[Check]) -> list[Check]:
    return [c for c in checks if not c.ok and c.blocking]


def seed_all(cfg: StackConfig, *, only: set[str] | None = None) -> list[str]:
    """Pre-seme les configurations. Renvoie les actions effectuees.

    Un fichier existant fait autorite pour ses secrets et ses choix applicatifs :
    on adopte sa cle plutot que de lui imposer la notre. Les rares valeurs qui
    decrivent la topologie generee, comme le port interne de SABnzbd, sont
    alignees sur le compose pour que le service reste joignable.

    Avec `only`, seuls ces services sont pre-semes, mais ils voient tout de
    meme les autres services deja presents dans `cfg` (indispensable pour
    cross-seed, notifiarr, tautulli ou bazarr).
    """
    actions: list[str] = []
    paths = container_paths_for(cfg)
    for sid in seeded_services(cfg):
        if only is not None and sid not in only:
            continue
        spec, inst = catalog.get(sid), cfg.services[sid]
        cfg_dir = Path(cfg.config_path(sid))

        if spec.api_family == "arr":
            effective, written = seed.seed_arr(
                cfg_dir,
                api_key=inst.api_key or "",
                port=spec.internal_port,
                instance_name=spec.display_name,
                username=inst.username or "plugarr",
                password=inst.password or "",
            )
            if not written:
                inst.api_key = effective
            actions.append(
                f"{sid} : config.xml {'pre-seme' if written else 'existant, cle reprise'}"
            )
        elif spec.api_family == "qbittorrent":
            _written, message = seed.seed_qbittorrent(
                cfg_dir,
                username=inst.username or "plugarr",
                password=inst.password or "",
                port=spec.internal_port,
                interface=cfg.qbittorrent_ui,
                save_path=paths["torrents_root"],
                temp_path=paths["torrents_incomplete"],
            )
            actions.append(f"{sid} : {message}")
        elif spec.api_family == "sabnzbd":
            # SABnzbd n'a ni identifiant ni mot de passe : sa cle API tient
            # lieu des deux. On la range dans le champ `password` de
            # l'instance, faute de champ dedie, et le profil de client la
            # repose ensuite dans `apiKey`.
            hotes = [sid, f"{cfg.project_name}-{sid}", "localhost"]
            if cfg.vpn.protects("sabnzbd"):
                # Sous `network_mode: service:gluetun`, les autres conteneurs
                # n'appellent plus SABnzbd par son propre nom mais par celui de
                # Gluetun. Sans ces deux noms, son controle Host refuse l'API.
                hotes += ["gluetun", f"{cfg.project_name}-gluetun"]
            _written, message = seed.seed_sabnzbd(
                cfg_dir,
                api_key=inst.password or "",
                port=spec.internal_port,
                hotes_autorises=hotes,
                incomplet=paths["usenet_incomplete"],
                complet=paths["usenet_root"],
            )
            actions.append(f"{sid} : {message}")
        elif spec.api_family == "transmission":
            _written, message = seed.seed_transmission(
                cfg_dir,
                rpc_username=inst.username or "plugarr",
                rpc_password=inst.password or "",
                download_dir=paths["torrents_root"],
                incomplete_dir=paths["torrents_incomplete"],
            )
            actions.append(f"{sid} : {message}")
        elif spec.api_family == "cross-seed":
            _written, message = cross_seed_mod.seed_config(cfg_dir, cfg, overwrite=False)
            actions.append(f"{sid} : {message}")
        elif spec.api_family == "bazarr":
            _written, message = bazarr_mod.seed_config(cfg_dir, cfg, overwrite=False)
            actions.append(f"{sid} : {message}")
        elif spec.api_family == "deluge":
            _written, message = deluge_mod.seed_config(
                cfg_dir, cfg, password=inst.password or "", overwrite=False
            )
            actions.append(f"{sid} : {message}")
        elif spec.api_family == "notifiarr":
            arr_apps = []
            for arr_id in ("sonarr", "radarr", "lidarr", "prowlarr"):
                if cfg.enabled(arr_id) and cfg.services[arr_id].api_key:
                    arr_spec = catalog.get(arr_id)
                    arr_apps.append(
                        (
                            arr_id,
                            arr_spec.display_name,
                            f"http://{arr_id}:{arr_spec.internal_port}",
                            cfg.services[arr_id].api_key or "",
                        )
                    )
            plex_pair: tuple[str, str] | None = None
            if cfg.enabled("plex"):
                plex_token = cfg.services["plex"].api_key or plex_mod.read_token(
                    Path(cfg.config_path("plex"))
                )
                if plex_token:
                    plex_pair = (
                        f"http://plex:{catalog.get('plex').internal_port}",
                        plex_token,
                    )
            _written, message = seed.seed_notifiarr(
                cfg_dir, arr_apps=arr_apps, port=spec.internal_port, plex=plex_pair
            )
            actions.append(f"{sid} : {message}")
        elif spec.api_family == "tautulli":
            pms_token = ""
            pms_id = ""
            pms_port = 32400
            if cfg.enabled("plex"):
                pms_port = catalog.get("plex").internal_port
                plex_dir = Path(cfg.config_path("plex"))
                pms_token = cfg.services["plex"].api_key or plex_mod.read_token(plex_dir)
                pms_id = plex_mod.read_machine_id(plex_dir)
            _written, message = seed.seed_tautulli(
                cfg_dir,
                api_key=inst.api_key or "",
                pms_ip="plex",
                pms_port=pms_port,
                pms_token=pms_token,
                pms_identifier=pms_id,
            )
            actions.append(f"{sid} : {message}")
    if cfg.vpn_enabled:
        # Avant le demarrage de Gluetun : il ne lit ce fichier qu'au lancement.
        _ecrit, message = gluetun_auth.assurer(cfg)
        actions.append(f"gluetun : {message}")
    if cfg.veille_enabled:
        # La veille ne peut pas lire `stack.yml`, en 600 pour le compte qui
        # installe : elle recoit une version reduite, qui lui appartient.
        veille_config.ecrire(cfg)
        actions.append("veille : configuration reduite ecrite")
    return actions


def _download_client_responds(
    service_id: str, url: str, *, api_key: str = ""
) -> bool:
    """Le service attendu repond-il, et pas seulement quelque chose sur son port ?

    Un simple GET de la racine a produit un faux positif reel : sous Gluetun,
    `8085:8080` atteignait qBittorrent et faisait annoncer « SABnzbd pret ».
    Son API `/api?mode=version` identifie sans ambiguite le processus qui repond.
    Les deux clients torrent gardent pour l'instant leur sonde historique :
    n'importe quelle reponse suffit a prouver que leur interface ecoute, et leur
    authentification est verifiee juste apres par le cablage.
    """
    import httpx

    try:
        if service_id == "sabnzbd":
            reponse = httpx.get(
                f"{url.rstrip('/')}/api",
                params={"mode": "version", "apikey": api_key, "output": "json"},
                timeout=5.0,
                follow_redirects=False,
            )
            if not reponse.is_success:
                return False
            corps = reponse.json()
            return isinstance(corps, dict) and bool(corps.get("version"))
        httpx.get(url, timeout=5.0, follow_redirects=False)
    except (httpx.HTTPError, ValueError):
        return False
    return True


def _locked_progress(on_progress: ProgressFn) -> ProgressFn:
    """Serialise les appels a `on_progress` quand plusieurs sondes tournent en parallele."""
    lock = threading.Lock()

    def wrapped(event: Progress) -> None:
        with lock:
            on_progress(event)

    return wrapped


def wait_for_download_clients(cfg: StackConfig, on_progress: ProgressFn = _noop) -> None:
    """Attend en parallele que les clients de telechargement repondent.

    On attendait les *arr, pas eux. Or c'est le *arr qui VALIDE la connexion au
    moment d'enregistrer le client : si qBittorrent n'a pas fini de demarrer, il
    refuse avec « Authentication Failure », un message qui accuse les
    identifiants alors qu'ils sont bons. Constate apres une reinstallation, ou
    le conteneur redemarre juste avant le cablage.

    Pour les clients torrent, n'importe quelle reponse HTTP suffit : elle prouve
    que le service ecoute. SABnzbd est identifie par sa route `mode=version`,
    faute de quoi une autre interface sur le meme port peut passer pour lui.
    """
    from .clients.base import wait_until

    targets = [
        sid
        for sid in catalog.DOWNLOAD_CLIENTS
        if cfg.enabled(sid) and not cfg.services[sid].adopted
    ]
    if not targets:
        return
    emit = _locked_progress(on_progress)

    def _wait_one(sid: str) -> None:
        url = cfg.services[sid].url(cfg.host)
        api_key = cfg.services[sid].api_key or cfg.services[sid].password or ""
        emit(
            Progress(
                "attente",
                t(
                    "attente de {service} : verification de son API",
                    service=catalog.get(sid).display_name,
                ),
                started=True,
            )
        )
        resultat = wait_until(
            lambda: _download_client_responds(sid, url, api_key=api_key),
            label=sid,
            timeout=180.0,
        )
        message = (
            f"{catalog.get(sid).display_name} pret"
            if resultat.ready
            else t(
                "{service} ne repond pas : {cause}",
                service=catalog.get(sid).display_name,
                cause=resultat.detail,
            )
        )
        if resultat.ready and sid == "qbittorrent":
            leve = _lift_qbittorrent_ban(cfg)
            if leve:
                message += ", bannissement leve"
        emit(Progress("attente", message, ok=resultat.ready))

    if len(targets) == 1:
        _wait_one(targets[0])
        return
    with ThreadPoolExecutor(max_workers=min(8, len(targets))) as pool:
        for fut in [pool.submit(_wait_one, sid) for sid in targets]:
            fut.result()


def _lift_qbittorrent_ban(cfg: StackConfig) -> bool:
    """Leve un bannissement d'adresse dans qBittorrent, s'il y en a un.

    qBittorrent bannit une adresse apres cinq echecs d'authentification, pour une
    heure. Une installation qui s'est trompee de mot de passe — apres une
    reinstallation, par exemple — fait donc bannir l'adresse de Sonarr. Le
    symptome ensuite est cruel : le mot de passe est devenu correct, mais le
    *arr recoit un 403 et refuse d'enregistrer le client sur
    « Authentication Failure », en accusant les identifiants.

    Verifie : depuis l'hote la connexion repondait 204, depuis le conteneur
    Sonarr 403. Un redemarrage vide la liste des bannis, et la meme requete
    repond 204.
    """
    import httpx

    from .clients.base import wait_until

    inst = cfg.services["qbittorrent"]
    try:
        reponse = httpx.post(
            f"{inst.url(cfg.host)}/api/v2/auth/login",
            data={"username": inst.username or "", "password": inst.password or ""},
            headers={"Referer": inst.url(cfg.host)},
            timeout=15.0,
        )
    except httpx.HTTPError:
        return False
    if reponse.status_code != 403 or cfg.project_dir is None:
        return False

    ok, _message = Compose(Path(str(cfg.project_dir)), cfg.project_name).control(
        "restart", "qbittorrent"
    )
    if not ok:
        return False
    wait_until(
        lambda: httpx.get(f"{inst.url(cfg.host)}/api/v2/app/version", timeout=5.0).is_success,
        label="qbittorrent",
        timeout=120.0,
    )
    return True


def check_host_reachable(
    cfg: StackConfig,
    *,
    connect: Callable[..., socket.socket] = socket.create_connection,
    sleep: Callable[[float], None] = time.sleep,
    attempts: int = 3,
) -> None:
    """Verifie en quelques secondes que l'hote des URL joint un port publie.

    Un port publie accepte la connexion des que son conteneur tourne, meme si
    l'application demarre encore. Essai reel du 25/09/2026 sur un VPS Oracle :
    sans cette verification, l'attente de Sonarr expirait apres 300 s sur un
    message trompeur, alors que la cause etait l'adresse (IP publique traduite)
    ou le pare-feu de la machine (conteneurs rejetes).
    """
    target = next(
        (
            (catalog.get(sid).display_name, cfg.services[sid].host_port)
            for sid in catalog.STARTUP_ORDER
            if cfg.enabled(sid)
            and catalog.get(sid).api_family == "arr"
            and cfg.services[sid].host_port
        ),
        None,
    )
    if target is None:
        return
    name, port = target
    last: OSError | None = None
    for attempt in range(attempts):
        if attempt:
            sleep(2)
        try:
            connect((cfg.host, port), timeout=5).close()
            return
        except OSError as exc:
            last = exc
    if isinstance(last, ConnectionRefusedError):
        # Rien n'ecoute ENCORE : un conteneur recree demarre a peine. Validation
        # reelle du 26/09/2026 : apres une remise a zero, Sonarr refusait
        # pendant quelques secondes, et l'installation s'arretait a tort sur un
        # diagnostic de pare-feu. L'attente de son API, juste apres, s'en charge.
        # Le pare-feu d'Oracle, lui, repond « No route to host ».
        return
    if isinstance(last, TimeoutError):
        raise InstallAborted(
            t(
                "{host}:{port} ({service}) ne repond pas depuis la machine elle-meme. "
                "Sur un VPS, l'IP publique est souvent traduite par le fournisseur et "
                "n'appartient pas a la machine : indiquez son adresse privee comme "
                "adresse de la machine.",
                host=cfg.host,
                port=port,
                service=name,
            )
        )
    raise InstallAborted(
        t(
            "{host}:{port} ({service}) refuse les connexions venant des conteneurs. "
            "Le pare-feu de la machine les bloque probablement : autorisez les "
            "interfaces docker0 et br-* (cause : {cause}).",
            host=cfg.host,
            port=port,
            service=name,
            cause=last,
        )
    )


def wait_for_arrs(cfg: StackConfig, on_progress: ProgressFn = _noop) -> None:
    """Attend en parallele que chaque *arr reponde AVEC NOTRE CLE."""
    targets = [
        (sid, catalog.get(sid), cfg.services[sid])
        for sid in catalog.STARTUP_ORDER
        if cfg.enabled(sid) and catalog.get(sid).api_family == "arr"
    ]
    if not targets:
        return
    emit = _locked_progress(on_progress)

    def _wait_one(item: tuple[str, object, ServiceInstance]) -> None:
        sid, spec, inst = item
        emit(
            Progress(
                "attente",
                t(
                    "attente de {service} : verification de son API",
                    service=spec.display_name,
                ),
                started=True,
            )
        )
        with ArrClient(
            inst.url(cfg.host), inst.api_key or "", api_version=spec.api_version, name=sid
        ) as client:
            client.wait_ready()
            emit(Progress("attente", f"{spec.display_name} {client.version}"))

    if len(targets) == 1:
        _wait_one(targets[0])
        return
    with ThreadPoolExecutor(max_workers=min(8, len(targets))) as pool:
        for fut in [pool.submit(_wait_one, item) for item in targets]:
            fut.result()


# -------------------------------------------------------------------- pipeline


def _liste_courte(chemins: list[Path], maximum: int = 5) -> str:
    """Une enumeration de chemins qui tient sur une ligne de journal.

    Une arborescence entiere laissee a root, c'est vingt-huit dossiers : les
    citer tous noie la consigne qui suit dans un mur de texte, alors que les
    premiers suffisent a reconnaitre de quoi on parle.
    """
    noms = [str(c) for c in chemins[:maximum]]
    reste = len(chemins) - len(noms)
    if not reste:
        return ", ".join(noms)
    return ", ".join(noms) + t(" (+{reste} autres)", reste=reste)


def install(
    cfg: StackConfig,
    project_dir: Path,
    *,
    on_progress: ProgressFn = _noop,
    on_step: Callable[[StepResult], None] | None = None,
    on_step_start: Callable[[str], None] | None = None,
) -> list[StepResult]:
    """Deroule l'installation complete et renvoie le resultat du cablage.

    Leve InstallAborted avec un message actionnable en cas d'echec bloquant.
    """
    # Avant toute ecriture : le TUI ne passe pas par le preflight, et une
    # reprise peut apporter des reglages d'une autre machine.
    refus = [c for c in controles_hote(cfg) if not c.ok]
    if refus:
        raise InstallAborted("\n".join(f"{c.name} : {c.detail}" for c in refus))
    cfg.project_dir = project_dir
    created = create_tree(
        cfg.data_root,
        cfg.config_root,
        list(cfg.services),
        owner=(cfg.puid, cfg.pgid),
        subdirs=data_subdirs_for(cfg),
    )
    on_progress(Progress("arborescence", f"{len(created)} dossiers crees"))

    # Les dossiers DEJA presents ne passent pas par `create_tree`, qui ne
    # redistribue que ce qu'il cree. Une seconde installation heritait donc des
    # droits de la premiere : sur UGOS, le 2026-09-21, une arborescence creee en
    # root faisait refuser leurs dossiers racines a Sonarr et Radarr — « Folder
    # '/data/media/tv' is not writable by user 'abc' » — alors que tout le reste
    # du cablage passait. On le regle ici, avant le premier demarrage, plutot
    # que de le laisser eclater vingt etapes plus loin.
    repares, restants = ouvrir_donnees(cfg.data_root, (cfg.puid, cfg.pgid))
    if repares:
        on_progress(
            Progress(
                "droits",
                t(
                    "{nombre} dossier(s) de donnees rendu(s) a {puid}:{pgid} : {dossiers}",
                    nombre=len(repares),
                    puid=cfg.puid,
                    pgid=cfg.pgid,
                    dossiers=_liste_courte(repares),
                ),
            )
        )
    if restants:
        on_progress(
            Progress(
                "droits",
                t(
                    "{nombre} dossier(s) de donnees restent fermes a {puid}:{pgid} : "
                    "{dossiers}. Les applications refuseront d'y ranger quoi que ce "
                    "soit. Corrigez-les avec `sudo chown {puid}:{pgid} {premier}`, "
                    "puis relancez l'installation.",
                    nombre=len(restants),
                    puid=cfg.puid,
                    pgid=cfg.pgid,
                    dossiers=_liste_courte(restants),
                    premier=restants[0],
                ),
                ok=False,
            )
        )

    written = compose.write_artifacts(cfg, project_dir)
    on_progress(Progress("artefacts", ", ".join(p.name for p in written)))
    runner = Compose(project_dir, cfg.project_name)

    # Arreter AVANT de pre-semer, si une stack du meme nom tourne deja. Deux
    # raisons, toutes deux constatees a l'usage :
    #
    # - qBittorrent garde sa configuration en memoire. Reecrire son mot de passe
    #   pendant qu'il tourne ne change rien pour lui, et le *arr refuse ensuite
    #   d'enregistrer le client sur « Authentication Failure » ;
    # - Transmission REECRIT son settings.json a l'arret. Notre modification
    #   serait purement et simplement effacee quelques minutes plus tard.
    arretes, _ = runner.stop()
    on_progress(
        Progress(
            "arret",
            t("conteneurs existants arretes avant pre-semis")
            if arretes
            else t("aucun conteneur a arreter"),
        )
    )

    for action in seed_all(cfg):
        on_progress(Progress("pre-semis", action))

    # Le pre-semis peut adopter la cle API d'un config.xml existant : les
    # artefacts doivent refleter ce qui sera reellement utilise.
    compose.write_artifacts(cfg, project_dir)

    valid, message = runner.config_valid()
    if not valid:
        raise InstallAborted(
            t("Le fichier compose genere est invalide : {cause}", cause=message)
        )

    images = list(compose.build_compose(cfg)["services"])
    noms_images = ", ".join(_compose_service_name(sid) for sid in images)
    on_progress(
        Progress(
            "images Docker",
            t(
                "telechargement ou verification de {nombre} images : {services}",
                nombre=len(images),
                services=noms_images,
            ),
            started=True,
        )
    )
    ok, message = runner.pull_many(images)
    if not ok:
        raise InstallAborted(f"docker compose pull a echoue : {message}")
    on_progress(
        Progress(
            "images Docker",
            t("{nombre} images pretes", nombre=len(images)),
        )
    )

    on_progress(
        Progress(
            "demarrage",
            t("creation et demarrage des conteneurs Docker"),
            started=True,
        )
    )
    ok, message = runner.up()
    if not ok:
        raise InstallAborted(f"docker compose up a echoue : {message}")

    on_progress(Progress("demarrage-termine", "docker compose up : termine"))

    # AVANT d'attendre les clients : un client accroche a une pile reseau morte
    # ne repondra jamais, et l'attente expirerait sur un diagnostic trompeur.
    _reparer_piles_orphelines(cfg, runner, on_progress)

    check_host_reachable(cfg)
    emit_wait = _locked_progress(on_progress)
    with ThreadPoolExecutor(max_workers=2) as pool:
        fut_arrs = pool.submit(wait_for_arrs, cfg, emit_wait)
        fut_dls = pool.submit(wait_for_download_clients, cfg, emit_wait)
        fut_arrs.result()
        fut_dls.result()

    wirer = Wirer(cfg)
    try:
        if on_step_start is None:
            results = wirer.execute(on_step=on_step)
        else:
            results = wirer.execute(on_step=on_step, on_start=on_step_start)
    finally:
        wirer.close()

    # Le cablage enrichit la config : la cle API Jellyfin n'existe qu'apres son
    # assistant de demarrage. On repersiste pour que .env et stack.yml soient
    # complets et que `wire` reste rejouable seul.
    compose.write_artifacts(cfg, project_dir)

    page = dashboard.write(cfg, project_dir, failed=sum(1 for r in results if not r.ok))
    # La page d'acces est un fichier fige : ni etat des services, ni mises a
    # jour, ni boutons. Tout cela vient de `plugarr serve` — encore faut-il
    # pouvoir le lancer. Un utilisateur qui a double-clique un executable n'a pas
    # `plugarr` dans son PATH : on lui depose donc un lanceur cliquable.
    lanceur = dashboard.write_admin_launcher(project_dir, cfg)
    on_progress(Progress("page d'acces", f"{page} (+ {lanceur.name})"))

    _verdict_vpn(cfg, on_progress)

    # « ERROR cablage termine » ne disait pas ce qui avait echoue : il fallait
    # remonter le journal etape par etape pour retrouver les trois lignes en
    # cause. La derniere ligne est celle qu'on lit en premier quand on vient
    # chercher une panne ; elle doit porter le compte et les noms.
    echouees = [r.name for r in results if not r.ok]
    if echouees:
        verdict = t(
            "termine : {reussies}/{total} etapes, en echec : {liste}",
            reussies=len(results) - len(echouees),
            total=len(results),
            liste=", ".join(echouees),
        )
    else:
        verdict = t(
            "termine : {reussies}/{total} etapes",
            reussies=len(results),
            total=len(results),
        )
    on_progress(Progress("cablage", verdict, ok=not echouees, done=True))
    return results


def _reparer_piles_orphelines(
    cfg: StackConfig, runner: Compose, on_progress: ProgressFn
) -> None:
    """Racroche les clients torrent restes sur la pile reseau d'un Gluetun detruit.

    `vpncheck` savait deja DETECTER une pile orpheline, personne ne la REPARAIT.
    Une installation qui trouve un client dans cet etat le remet dans le tunnel
    au lieu de se contenter de le signaler.

    Le cas ne vient PAS d'`install` lui-meme : verifie le 2026-09-08, un
    `docker compose up -d` complet redemarre bien les dependants du service
    recree. Il vient d'a cote — une commande docker lancee a la main, une pile
    heritee d'une configuration precedente — et c'est justement pour ces
    situations-la qu'`install` doit rendre la main sur une stack saine.

    N'emet un evenement que s'il y avait quelque chose a reparer : annoncer « rien
    a faire » a chaque installation noierait le cas ou il y a vraiment eu quelque
    chose a faire.
    """
    orphelins = vpncheck.piles_orphelines(cfg)
    if not orphelins:
        return
    rates = []
    for sid in orphelins:
        ok, message = runner.recreate(sid)
        if not ok:
            rates.append(f"{sid} ({message[:60]})")
    if rates:
        on_progress(
            Progress(
                "pile reseau",
                t(
                    "impossible de rattacher {services} au tunnel : "
                    "lancez `plugarr doctor`",
                    services=", ".join(rates),
                ),
                ok=False,
            )
        )
        return
    on_progress(
        Progress(
            "pile reseau",
            t(
                "{services} etaient accroches a un Gluetun detruit, rattaches au tunnel",
                services=", ".join(orphelins),
            ),
        )
    )


def _verdict_vpn(cfg: StackConfig, on_progress: ProgressFn) -> None:
    """La protection du trafic torrent, verifiee AVANT que l'utilisateur reparte.

    `vpncheck.verifier()` existait depuis longtemps, mais seuls `doctor` et la
    console d'administration l'appelaient : on pouvait donc installer une stack
    avec VPN, lire un rapport final tout vert, et repartir sans que la protection
    n'ait jamais ete verifiee une seule fois. Il fallait y penser soi-meme.
    """
    controles = vpncheck.verifier(cfg)
    if not controles:
        return

    # Deux verdicts distincts, et les confondre serait trompeur : un port entrant
    # desynchronise coute du partage, pas de l'exposition. L'annoncer sous
    # « protection VPN » ferait craindre une fuite la ou il n'y en a aucune.
    for phase, retenus in (
        ("protection VPN", [c for c in controles if not c.name.startswith(vpncheck.PREFIXE_PORT)]),
        ("port entrant", [c for c in controles if c.name.startswith(vpncheck.PREFIXE_PORT)]),
    ):
        if not retenus:
            continue
        # Chaque controle porte son nom, y compris quand tout va bien : deux
        # clients dans le meme tunnel rendent le meme verdict au mot pres, et la
        # phrase repetee deux fois sans sujet se lit comme un begaiement.
        echecs = [c for c in retenus if not c.ok]
        on_progress(
            Progress(
                phase,
                " ; ".join(f"{c.name} : {c.detail}" for c in (echecs or retenus)),
                ok=not echecs,
            )
        )


# ------------------------------------------------------------------ inspection


def has_download_client(cfg: StackConfig) -> bool:
    """Un client de telechargement est-il installe ?

    Sans lui, l'avertissement VPN n'a aucun sens : il n'y a pas de trafic
    BitTorrent a proteger.
    """
    return any(cfg.enabled(sid) for sid in catalog.DOWNLOAD_CLIENTS)


def planned_links(cfg: StackConfig) -> int:
    """Nombre de liens que le cablage va poser. Sert au recapitulatif."""
    return len(Wirer(cfg).build_plan())


#: Evenements TERMINES emis par install() en dehors du pre-semis, de l'attente
#: et du cablage : arborescence, artefacts, arret prealable, images pretes,
#: fin du demarrage, page d'acces et fin. Les evenements `started` ne font pas
#: avancer la barre. Un test deroule un vrai install() pour confronter ce compte aux
#: evenements reellement emis : il a rattrape cette valeur des son changement.
_FIXED_EVENTS = 7


#: Familles d'API dont la configuration se pre-seme sur le disque avant le
#: premier demarrage. Une SEULE liste, lue par `seeded_services` et par les
#: tests : la recopier ailleurs revenait a la laisser deriver, ce qui s'est
#: produit des l'ajout de SABnzbd.
#:
#: Ce qui n'y figure pas n'a rien a pre-semer : Jellyfin s'accueille par son
#: API, Recyclarr lit un fichier que PlugArr ecrit plus tard.
FAMILLES_PRE_SEMEES = ("arr", "qbittorrent", "transmission", "deluge", "sabnzbd", "cross-seed", "bazarr", "notifiarr", "tautulli")


def seeded_services(cfg: StackConfig) -> list[str]:
    """Services pour lesquels seed_all emet une action.

    Cette liste et celle de `seed_all` doivent decrire les memes services : c'est
    `seed_all` qui l'utilise, precisement pour qu'elles ne puissent pas diverger.
    """
    return [
        sid
        for sid in catalog.STARTUP_ORDER
        if cfg.enabled(sid)
        and catalog.get(sid).api_family in FAMILLES_PRE_SEMEES
    ]


def expected_events(cfg: StackConfig) -> int:
    """Nombre total d'evenements que l'installation va emettre.

    Sert a la barre de progression. Un affichage qui n'atteint jamais 100 %, ou
    qui le depasse, fait douter de tout le reste : les consommateurs bornent donc
    l'avancement, et cette valeur reste une estimation honnete plutot qu'une
    promesse.
    """
    arrs = [sid for sid in catalog.STARTUP_ORDER if cfg.enabled(sid) and _is_arr(sid)]
    clients = [
        sid
        for sid in catalog.DOWNLOAD_CLIENTS
        if cfg.enabled(sid) and not cfg.services[sid].adopted
    ]
    return (
        _FIXED_EVENTS
        # Le verdict de protection, emis des qu'un client de telechargement
        # existe, et celui du port entrant quand il y en a un a suivre. La
        # reparation d'une pile orpheline, elle, n'est PAS comptee : elle
        # n'arrive presque jamais, et cette valeur reste une estimation.
        + (1 if vpncheck.clients_torrent(cfg) else 0)
        + (1 if compose.port_sync_clients(cfg) else 0)
        + len(seeded_services(cfg))
        + len(arrs)
        + len(clients)
        + planned_links(cfg)
    )


def _is_arr(service_id: str) -> bool:
    return catalog.get(service_id).api_family == "arr"


def iter_selected(cfg: StackConfig) -> Iterator[tuple[str, ServiceInstance]]:
    for sid in catalog.STARTUP_ORDER:
        if cfg.enabled(sid):
            yield sid, cfg.services[sid]


# --------------------------------------------------------------- rotation


#: Familles dont le mot de passe peut etre change sans reinstaller. La liste vit
#: dans catalog : la page d'administration en a besoin, et elle ne peut pas
#: importer orchestrator, qui l'importe deja.
ROTATABLE = catalog.ROTATABLE_FAMILIES


def rotate_password(
    cfg: StackConfig,
    project_dir: Path,
    service_id: str,
    *,
    on_progress: ProgressFn = _noop,
) -> tuple[bool, str, str]:
    """Change le mot de passe d'un service, puis RECABLE ce qui en depend.

    Renvoie (succes, message, nouveau mot de passe). Le mot de passe n'est
    renvoye que pour etre affiche a qui vient de le demander ; il n'est
    journalise nulle part.

    Le recablage est le coeur du sujet, et la raison pour laquelle cette
    fonction existe. Un mot de passe de client de telechargement change a la
    main casse SIX liaisons en silence : les quatre *arr et Prowlarr gardent
    l'ancien, leur bouton Test echoue, et rien ne l'explique. `Wirer.execute`
    est idempotent et `sync_fields` met a jour les entrees existantes : rejouer
    le cablage suffit donc a tout realigner.

    Chaque famille a son chemin, et un seul est verifie par famille :

    - **arr** : `PUT config/host`, l'application hache elle-meme ;
    - **qBittorrent** : `setPreferences`, a chaud. Reecrire son fichier serait
      inutile — il garde sa configuration en memoire et la reecrit a l'arret ;
    - **Transmission** : son settings.json, conteneur ARRETE. Son RPC ne sait
      pas changer `rpc-password` ; c'est la voie prevue, et il rehache au
      demarrage suivant.
    """
    from .clients.arr import ArrClient
    from .clients.qbittorrent import QBittorrentClient
    from .runner import Compose
    from .wiring import Wirer

    if not cfg.enabled(service_id):
        return False, f"service inconnu : {service_id}", ""
    spec, inst = catalog.get(service_id), cfg.services[service_id]
    if spec.api_family not in ROTATABLE:
        return (
            False,
            t("{service} ne sait pas changer son mot de passe ici", service=spec.display_name),
            "",
        )

    cfg.project_dir = project_dir
    nouveau = seed.generate_password()
    ancien = inst.password or ""
    runner = Compose(project_dir, cfg.project_name)
    url = inst.url(cfg.host)

    try:
        if spec.api_family == "arr":
            client = ArrClient(
                url, inst.api_key or "", api_version=spec.api_version, name=service_id
            )
            try:
                client.ensure_web_user(inst.username or cfg.username, nouveau)
            finally:
                client.close()
        elif spec.api_family == "qbittorrent":
            with QBittorrentClient(url, inst.username or cfg.username, ancien) as client:
                client.login()
                client.set_password(nouveau)
        else:
            # Transmission REECRIT son settings.json a l'arret : le modifier
            # pendant qu'il tourne reviendrait a l'effacer quelques minutes plus
            # tard. On l'arrete donc avant, comme le fait l'installation.
            arrete, message = runner.control("stop", service_id)
            if not arrete:
                return False, f"arret impossible : {message[:200]}", ""
            seed.seed_transmission(
                Path(cfg.config_path(service_id)),
                rpc_username=inst.username or cfg.username,
                rpc_password=nouveau,
            )
            demarre, message = runner.control("start", service_id)
            if not demarre:
                return False, f"redemarrage impossible : {message[:200]}", ""
    except Exception as exc:  # noqa: BLE001 - remonte a l'appelant, jamais au terminal
        return False, f"{type(exc).__name__} : {exc}", ""

    inst.password = nouveau
    on_progress(Progress("rotation", f"{spec.display_name} : mot de passe change"))

    # Persister AVANT de recabler : si le cablage echoue, le nouveau mot de passe
    # est deja celui du service, et .env doit le refleter — sinon plugarr
    # afficherait un mot de passe qui n'ouvre plus rien.
    compose.write_artifacts(cfg, project_dir)

    wait_for_download_clients(cfg, on_progress)
    wirer = Wirer(cfg)
    try:
        results = wirer.execute()
    finally:
        wirer.close()
    compose.write_artifacts(cfg, project_dir)
    echecs = [r.name for r in results if not r.ok]
    dashboard.write(cfg, project_dir, failed=len(echecs))

    if echecs:
        return True, f"mot de passe change, mais {len(echecs)} liaison(s) en echec", nouveau
    return True, f"mot de passe change et {len(results)} liaisons recablees", nouveau


def rotate_api_key(
    cfg: StackConfig,
    project_dir: Path,
    service_id: str,
    *,
    on_progress: ProgressFn = _noop,
) -> tuple[bool, str, str]:
    """Change la cle API d'un *arr, puis RECABLE ce qui la porte.

    Renvoie (succes, message, nouvelle cle).

    Une cle API n'est pas un mot de passe : elle ne sert pas a se connecter, elle
    sert a ce que les AUTRES services parlent a celui-ci. La changer sans
    recabler ne casse donc pas une connexion — elle casse le cablage entier, en
    silence, du cote de ceux qui l'utilisaient.

    Trois choses la portent, et les trois sont realignees par le cablage :
    l'entree Application de Prowlarr, la notification de rafraichissement
    Jellyfin, et la page d'acces.

    Le chemin passe par `config.xml` et un redemarrage, PAS par l'API. Verifie
    contre Sonarr 4.0.19 : `PUT config/host` avec une nouvelle cle repond
    **202 Accepted** et ne change rien — soixante secondes plus tard la cle
    relue est toujours l'ancienne, et la nouvelle repond 401. Seuls les *arr
    sont concernes ; les autres familles n'ont pas de cle que plugarr choisisse.
    """
    from .runner import Compose
    from .wiring import Wirer

    if not cfg.enabled(service_id):
        return False, f"service inconnu : {service_id}", ""
    spec, inst = catalog.get(service_id), cfg.services[service_id]
    if spec.api_family != "arr":
        return (
            False,
            t("{service} n'a pas de cle API geree par plugarr", service=spec.display_name),
            "",
        )

    cfg.project_dir = project_dir
    nouvelle = seed.generate_api_key()

    if not seed.replace_arr_api_key(Path(cfg.config_path(service_id)), nouvelle):
        return False, f"config.xml de {spec.display_name} introuvable ou inattendu", ""

    inst.api_key = nouvelle
    # Persister AVANT le redemarrage : la cle est deja celle de l'application,
    # et un .env resté sur l'ancienne rendrait la stack injoignable.
    compose.write_artifacts(cfg, project_dir)

    runner = Compose(project_dir, cfg.project_name)
    ok, message = runner.control("restart", service_id)
    if not ok:
        return False, f"cle changee mais redemarrage impossible : {message[:200]}", nouvelle
    on_progress(Progress("rotation", f"{spec.display_name} : cle API changee"))

    wait_for_arrs(cfg, on_progress)
    wirer = Wirer(cfg)
    try:
        results = wirer.execute()
    finally:
        wirer.close()
    compose.write_artifacts(cfg, project_dir)
    echecs = [r.name for r in results if not r.ok]
    dashboard.write(cfg, project_dir, failed=len(echecs))

    if echecs:
        return True, f"cle API changee, mais {len(echecs)} liaison(s) en echec", nouvelle
    return True, f"cle API changee et {len(results)} liaisons recablees", nouvelle


# ------------------------------------------------------- ajout apres coup


def installable(cfg: StackConfig) -> list[str]:
    """Services du catalogue absents de l'installation, dans l'ordre d'affichage."""
    return [
        sid
        for sid in catalog.STARTUP_ORDER
        if not cfg.enabled(sid) and not catalog.get(sid).internal
    ]


def add_services(
    cfg: StackConfig,
    project_dir: Path,
    service_ids: list[str],
    *,
    on_progress: ProgressFn = _noop,
    on_step=None,
) -> tuple[bool, str, list[str]]:
    """Installe et cable un ou plusieurs services absents de l'installation initiale.

    Mutualise la creation d'arborescence, le pre-semis, le demarrage Docker et
    le rejeu complet du cablage en une seule passe.
    """
    from .wiring import Wirer

    requested = list(dict.fromkeys(s.strip() for s in service_ids if s and s.strip()))
    if not requested:
        return False, "aucun service selectionne", []

    for service_id in requested:
        try:
            catalog.get(service_id)
        except Exception:  # noqa: BLE001 - le catalogue leve un message deja lisible
            return False, f"service inconnu : {service_id}", []
        if cfg.enabled(service_id):
            return (
                False,
                t("{service} est deja installe", service=catalog.get(service_id).display_name),
                [],
            )

    cfg.project_dir = project_dir
    nouveaux = [
        sid
        for sid in catalog.resolve_dependencies([*requested, *cfg.services])
        if not cfg.enabled(sid)
    ]

    # Les instances D'ABORD, le controle de port ENSUITE : c'est l'instance qui
    # decide du port publie, pas le catalogue.
    instances = {sid: new_instance(cfg, sid) for sid in nouveaux}

    nos_ports = our_published_ports(cfg, project_dir)
    nouveaux_ports: dict[int, str] = {}
    for sid, inst in instances.items():
        port = inst.host_port
        if not port or port in nos_ports:
            continue
        if port in nouveaux_ports:
            return (
                False,
                t(
                    "port {port} deja occupe ({service})",
                    port=port,
                    service=catalog.get(sid).display_name,
                ),
                [],
            )
        if not check_port_free(port, sid).ok:
            return (
                False,
                t(
                    "port {port} deja occupe ({service})",
                    port=port,
                    service=catalog.get(sid).display_name,
                ),
                [],
            )
        nouveaux_ports[port] = sid

    cfg.services.update(instances)
    on_progress(Progress("ajout", ", ".join(catalog.get(s).display_name for s in nouveaux)))

    create_tree(
        cfg.data_root,
        cfg.config_root,
        nouveaux,
        owner=(cfg.puid, cfg.pgid),
        subdirs=data_subdirs_for(cfg),
    )
    compose.write_artifacts(cfg, project_dir)

    # Pre-semis limite aux nouveaux, tout en gardant la vue complete de `cfg`
    # afin que cross-seed / notifiarr / tautulli / bazarr connaissent les
    # services deja installes.
    for action in seed_all(cfg, only=set(nouveaux)):
        on_progress(Progress("pre-semis", action))
    compose.write_artifacts(cfg, project_dir)

    runner = Compose(project_dir, cfg.project_name)
    valide, message = runner.config_valid()
    if not valide:
        for sid in nouveaux:
            cfg.services.pop(sid, None)
        compose.write_artifacts(cfg, project_dir)
        return False, f"compose genere invalide : {message[:300]}", []

    on_progress(Progress("demarrage", "docker compose up"))
    ok, message = runner.up()
    if not ok:
        for sid in nouveaux:
            cfg.services.pop(sid, None)
        compose.write_artifacts(cfg, project_dir)
        return False, f"docker compose up a echoue : {message[:300]}", []

    wait_for_arrs(cfg, on_progress)
    wait_for_download_clients(cfg, on_progress)

    def _forward_step(res) -> None:
        detail = f"{res.name} : {res.detail}" if getattr(res, "detail", "") else res.name
        on_progress(Progress("cablage", detail, ok=getattr(res, "ok", True)))
        if on_step is not None:
            on_step(res)

    wirer = Wirer(cfg)
    try:
        results = wirer.execute(on_step=_forward_step)
    finally:
        wirer.close()
    compose.write_artifacts(cfg, project_dir)
    echecs = [r.name for r in results if not r.ok]
    dashboard.write(cfg, project_dir, failed=len(echecs))

    noms = ", ".join(catalog.get(s).display_name for s in nouveaux)
    if echecs:
        return True, f"{noms} installe, mais {len(echecs)} liaison(s) en echec", nouveaux
    return True, f"{noms} installe et {len(results)} liaisons cablees", nouveaux


def add_service(
    cfg: StackConfig,
    project_dir: Path,
    service_id: str,
    *,
    on_progress: ProgressFn = _noop,
) -> tuple[bool, str, list[str]]:
    """Installe et cable un service absent de l'installation initiale."""
    return add_services(cfg, project_dir, [service_id], on_progress=on_progress)


# ------------------------------------------------------- desinstallation


def remove_plan(cfg: StackConfig, service_id: str) -> dict:
    """Calcule l'impact de la desinstallation d'un service."""
    sid = (service_id or "").strip()
    if not sid or sid == "gluetun" or not cfg.enabled(sid):
        raise ValueError(t("service inconnu ou non installe : {service}", service=sid))
    spec = catalog.get(sid)
    if spec.internal:
        raise ValueError(
            t("{service} est un composant interne gere avec son service parent.", service=spec.display_name)
        )

    remaining_non_internal = [
        other
        for other in cfg.services
        if other != sid and not catalog.get(other).internal
    ]
    blocked_by: list[str] = []
    for other in remaining_non_internal:
        ospec = catalog.get(other)
        if sid in ospec.requires:
            blocked_by.append(other)
        elif sid in ospec.requires_one_of:
            autres_choix = [c for c in ospec.requires_one_of if c != sid and c in cfg.services]
            if not autres_choix:
                blocked_by.append(other)

    needed_after = set(catalog.resolve_dependencies(remaining_non_internal)) if remaining_non_internal else set()
    also_removed = [
        other
        for other in cfg.services
        if other != sid and catalog.get(other).internal and other not in needed_after
    ]

    inst = cfg.services[sid]
    cfg_path = Path(cfg.config_path(sid)) if spec.config_dir else None
    has_config = bool(cfg_path and cfg_path.exists() and not inst.adopted)

    return {
        "service": sid,
        "name": spec.display_name,
        "also_removed": also_removed,
        "also_removed_names": [catalog.get(s).display_name for s in also_removed],
        "blocked_by": blocked_by,
        "blocked_by_names": [catalog.get(s).display_name for s in blocked_by],
        "adopted": bool(inst.adopted),
        "has_config": has_config,
        "config_path": str(cfg_path) if has_config else "",
    }


def _safe_remove_config_dir(cfg: StackConfig, service_id: str) -> bool:
    """Supprime uniquement un sous-dossier de CONFIG_ROOT, jamais DATA_ROOT."""
    spec = catalog.get(service_id)
    if not spec.config_dir:
        return False
    root = Path(cfg.config_root).resolve()
    target = Path(cfg.config_path(service_id)).resolve()
    if target == root or not target.is_relative_to(root):
        return False
    if target.exists():
        shutil.rmtree(target)
        return True
    return False


def remove_service(
    cfg: StackConfig,
    project_dir: Path,
    service_id: str,
    *,
    delete_config: bool = False,
    on_progress: ProgressFn = _noop,
) -> tuple[bool, str, list[str]]:
    """Retire proprement un service (et ses compagnons internes orphelins).

    Ne touche jamais a `DATA_ROOT`.
    """
    from .wiring import Wirer

    plan = remove_plan(cfg, service_id)
    if plan["blocked_by"]:
        deps = ", ".join(plan["blocked_by_names"])
        return (
            False,
            t(
                "Impossible de retirer {service} : requis par {deps}.",
                service=plan["name"],
                deps=deps,
            ),
            [],
        )

    to_remove = [service_id, *plan["also_removed"]]
    managed_remove = [sid for sid in to_remove if not cfg.services[sid].adopted]
    volumes_to_remove = (
        [vol for sid in managed_remove for vol in volumes_nommes(cfg, sid)]
        if delete_config
        else []
    )
    cfg.project_dir = project_dir

    on_progress(Progress("arret", ", ".join(catalog.get(s).display_name for s in to_remove)))
    if managed_remove:
        runner = Compose(project_dir, cfg.project_name)
        ok, detail = runner.remove(managed_remove, remove_volumes=delete_config)
        if not ok:
            return (
                False,
                t("Suppression Docker echouee : {detail}", detail=detail[:300]),
                [],
            )

    for sid in to_remove:
        cfg.services.pop(sid, None)
    if cfg.client_prefere == service_id:
        cfg.client_prefere = ""
    if service_id == "plex":
        cfg.plex_claim = ""

    on_progress(Progress("nettoyage", t("Mise a jour des fichiers de la pile")))
    compose.write_artifacts(cfg, project_dir)

    if delete_config:
        for sid in managed_remove:
            _safe_remove_config_dir(cfg, sid)
        for vol in volumes_to_remove:
            if volume_exists(vol):
                remove_volume(vol)

    echecs: list[str] = []
    if cfg.services:
        def _forward_step(res) -> None:
            detail = f"{res.name} : {res.detail}" if getattr(res, "detail", "") else res.name
            on_progress(Progress("cablage", detail, ok=getattr(res, "ok", True)))

        on_progress(Progress("cablage", t("Recablage des services restants")))
        wirer = Wirer(cfg)
        try:
            results = wirer.execute(on_step=_forward_step)
        finally:
            wirer.close()
        echecs = [r.name for r in results if not r.ok]
        compose.write_artifacts(cfg, project_dir)

    dashboard.write(cfg, project_dir, failed=len(echecs))
    noms = ", ".join(catalog.get(s).display_name for s in to_remove)
    if echecs:
        return (
            True,
            t("{services} retire, mais {n} liaison(s) en echec", services=noms, n=len(echecs)),
            to_remove,
        )
    return True, t("{services} retire proprement", services=noms), to_remove
