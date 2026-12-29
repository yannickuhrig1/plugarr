"""Catalogue des services de la Phase 1.

Regle du projet : les tags d'image sont EPINGLES. Un tag flottant `latest` rend le
cablage non reproductible et fait exploser l'outil a chaque release amont.
La version testee est consignee dans docs/COMPATIBILITY.md.
"""

from __future__ import annotations

from .models import Category, ServiceSpec

# Tags epingles. A remonter via une PR dediee + un passage de la CI d'integration.
_TAGS = {
    "sonarr": "4.0.20",
    "radarr": "7.1.2",
    "prowlarr": "3.2.1",
    "transmission": "4.1.5",
    "qbittorrent": "5.3.1",
    "lidarr": "3.1.6",
    "jellyfin": "12.1ubu2604-ls50",
    "flood": "4.16.2",
    "autobrr": "v1.94.0",
    "qui": "v1.40.0",
    "recyclarr": "9.2.0",
}

#: VueTorrent, interface de remplacement de qBittorrent, pose par le chargeur de
#: mods des images LinuxServer (`DOCKER_MODS`). Epingle comme Silo : tag lisible
#: ET digest. Mesure le 2026-09-19 sur qBittorrent 5.2.3 : le chargeur accepte
#: `depot:tag@sha256:...` et telecharge exactement cette version.
VUETORRENT_MOD = (
    "ghcr.io/vuetorrent/vuetorrent-lsio-mod:2.40.0"
    "@sha256:0779bd733a3a239b0db941f3c4ce025b3da2730e00b6c600526bb2d76b955e05"
)

#: PlugArr lui-meme, pour la veille en conteneur. Epingle tag ET digest, comme
#: tout le reste du catalogue : une page qui surveille ne doit pas changer sous
#: les pieds de celui qui la regarde. Le digest est celui de l'INDEX multi
#: architecture, donc valable pour amd64 comme pour arm64.
VEILLE_IMAGE = (
    "ghcr.io/yannickuhrig1/plugarr:0.10.0-stack7-preview.5"
    "@sha256:efd047e3feff9fe742a0b652c1ad16b2c8053cff34aa3a77084124cb9c50690d"
)

#: La meme PlugArr, variante `admin` : elle porte le client Docker et le
#: greffon compose, que la console appelle. Tag DISTINCT, pour qu'elle ne soit
#: jamais prise pour celle de la veille, qui n'a aucun client Docker.
CONSOLE_IMAGE = (
    "ghcr.io/yannickuhrig1/plugarr:0.13.0-admin"
    "@sha256:9de0e16a7065c53475a22baae06f93d6350b2928e3346c251c237a2f308d7b5b"
)

#: L'image ci-dessus connait-elle le tunnel Cloudflare et les sous-domaines
#: personnalises ? Sur un serveur SSH, c'est ELLE qui lit stack.yml et active
#: l'acces distant : une image qui ne les connait pas refuserait toute la pile.
#: La meme image sert a la console en conteneur. Vrai depuis que l'image
#: epinglee est `plugarr:0.12.0-admin` ou plus recente (publiee par le tag v0.12.0).
CONSOLE_IMAGE_TUNNEL_CLOUDFLARE = True

#: L'image ci-dessus connait-elle les adresses HTTPS par Tailscale (DNS-01) ?
#: Meme raison : `dns_token` et `https_port` sont des champs inconnus pour
#: Vrai depuis que l'image epinglee est `plugarr:0.13.0-admin` (publiee par v0.13.0).
CONSOLE_IMAGE_DNS01 = True

#: Proxy du socket Docker, pour la veille en conteneur : il filtre l'API et
#: REFUSE tout POST, donc creer, demarrer ou arreter quoi que ce soit. Epingle
#: tag ET condensat, comme le reste. v0.5.0 du 2026-07-27, multi architecture.
SOCKET_PROXY_IMAGE = (
    "tecnativa/docker-socket-proxy:v0.5.0"
    "@sha256:1f5038b54f06c3e18422902cf00ba21803d1c97805aae032e5e6673d532d3459"
)

#: Silo s'epingle autrement : il ne publie pas de version au sens habituel, mais
#: un numero de construction monotone. `build-522` porte l'etiquette
#: `org.opencontainers.image.version` de l'image, relevee dans l'image elle-meme.
#:
#: Le DIGEST accompagne le tag. Docker retient le digest, donc le contenu est
#: fige ; le tag reste lisible et comparable pour la detection de mises a jour.
#: C'est la seule forme qui donne les deux a la fois.
#:
#: Ses deux appoints sont epingles de la meme facon : `redis:alpine` et
#: `pgvector:pg18` sont des tags FLOTTANTS, qui designent un nom et non un
#: contenu. Sans digest, deux installations du meme jour peuvent differer.
#: DroppedNeedle, anciennement MusicSeerr. API /api/v3 depuis v3.5.0.
_DROPPEDNEEDLE = (
    "ghcr.io/droppedneedle/droppedneedle:v3.5.0"
    "@sha256:c72e1043697c1653382a71cd54fd55ca8f2b6d6e496bcd2baa3913eb2b184eae"
)

#: SABnzbd. Image LinuxServer : nos conventions exactes.
_SABNZBD = (
    "lscr.io/linuxserver/sabnzbd:5.2.0"
    "@sha256:21977cca8cc4a4ff31b0c0ae1469bc31d2c3b4265f9a9ad74186e40c8efde850"
)

#: Seerr, successeur commun de Jellyseerr et d'Overseerr.
_SEERR = (
    "ghcr.io/seerr-team/seerr:v3.5.2"
    "@sha256:aadee014b40e28cf9aa4928bc9d1183a6eb08f8c44d543cddc9efdcb16549be2"
)

#: Audiobookshelf. 128 versions publiees : il s'epingle sans exception.
_AUDIOBOOKSHELF = (
    "ghcr.io/advplyr/audiobookshelf:3.0.0"
    "@sha256:fa87af8f53744247b52ccefbfa7a99e825eb561acad2012e41fe562387db97ef"
)

#: cross-seed v6 (API daemon headless, port 2468). Verifie contre l'image
#: reelle le 2026-12-25 (`GET /api/ping`, `GET /api/status` avec `X-Api-Key`).
_CROSS_SEED = (
    "ghcr.io/cross-seed/cross-seed:6.13.10"
    "@sha256:9485158e070d710118140c5b043b2e9f1217b6e97d5b6455febcef912d54a967"
)

#: Bazarr (sous-titres automatiques pour Sonarr et Radarr, port 6767).
_BAZARR = (
    "lscr.io/linuxserver/bazarr:1.6.3"
    "@sha256:80949d78aac6b9b1fb7a242b480e74b0370a80be966fc14bdd2133ecd93098fa"
)

#: Wizarr (invitations et gestion des comptes pour Jellyfin, port 5690).
_WIZARR = (
    "ghcr.io/wizarrrr/wizarr:v2026.12.2"
    "@sha256:078d754c15b2f0ea64c0930884e7c183da81df7a104d84e2d9029902805dacef"
)

#: Deluge (client BitTorrent LinuxServer, libtorrent v2, port WebUI 8112).
_DELUGE = (
    "lscr.io/linuxserver/deluge:2.2.0"
    "@sha256:be7e2533d8dab5dca054352016393033a333c7162e7a3e5fb2c84104af21dae3"
)

#: Shelfmark (recherche et demande de livres / livres audio, port 8084).
_SHELFMARK = (
    "ghcr.io/calibrain/shelfmark:v1.9.1"
    "@sha256:6dfa08d02fa72876f3420d39ab482dbe9613a09998d00048dd9ae26b5a297267"
)

#: Whisparr v2 (derive de Sonarr, port 6969) et v3 « Eros » (derive de Radarr,
#: port hote decale a 6970 pour cohabiter avec la v2). Opt-in explicite.
_WHISPARR_V2 = (
    "ghcr.io/hotio/whisparr:v2"
    "@sha256:cdd8473f1d101eac95a7b93d307be32026b8c899b7dcd8c71cd57b0b16ce7b61"
)
_WHISPARR_V3 = (
    "ghcr.io/hotio/whisparr:v3"
    "@sha256:73ac17e4e9e996260818e41121c82402e85a68789b74f318559c75e4e8d37c10"
)

#: Notifiarr (notifications centralisees Discord/Telegram/etc. pour les *arr, port 5454).
_NOTIFIARR = (
    "golift/notifiarr:0.11.0"
    "@sha256:bcf321334dd59581d8343b5423ae7b5006fe2f2dee41f7d272652313767c8fca"
)

#: Jellystat (statistiques Jellyfin, port 3000) et sa base PostgreSQL 15 dediee.
_JELLYSTAT = {
    "jellystat": (
        "cyfershepard/jellystat:1.1.12"
        "@sha256:e61c759ec706da378bc8374e797da1dfd298ab30f804cefd82d192c301a888c7"
    ),
    "postgres": (
        "postgres:15.20-alpine"
        "@sha256:9b8a3e9df409af98166c2faa940273f65a7a09fe4d5639c12027106aaaf3f8c1"
    ),
}

#: Tracearr (suivi des lectures et detection de partage de comptes, image
#: supervised tout-en-un avec TimescaleDB + Redis, port 3002 sur l'hote).
_TRACEARR = (
    "ghcr.io/connorgallopo/tracearr:supervised-3.5.0"
    "@sha256:6c240a6e57de1acc1aa8907f9774ea899fbe6a6bb2c3a5424558482346b478a4"
)

#: Plex Media Server (image LinuxServer, port 32400). VERSION=docker fige la
#: version sur l'image epinglee ; la revendication se fait via plex.tv/claim.
_PLEX = (
    "lscr.io/linuxserver/plex:1.43.6"
    "@sha256:61b02a5581f539c418fd3aea890852ca35609ca8f47dba84283586cc168a1292"
)

#: Tautulli (suivi et statistiques pour Plex, port 8181).
_TAUTULLI = (
    "lscr.io/linuxserver/tautulli:2.19.2"
    "@sha256:c8a800191a2d221642d436673f3bf3d08d39797dc71414e728499f8482cb3ef7"
)

#: Shelfarr et son compagnon Libation doivent toujours avancer ensemble. Les
#: deux condensats sont ceux des INDEX multi-architecture 2026.09.18.1 publies
#: par le projet, donc valables sur amd64 comme sur arm64.
_SHELFARR = {
    "shelfarr": (
        "ghcr.io/pedro-revez-silva/shelfarr:2026.09.18.1"
        "@sha256:a7afa12a4c0dd8befb96c83a11a6b7f9f90b95f55f066f6067e7a9d054279864"
    ),
    "libation": (
        "ghcr.io/pedro-revez-silva/shelfarr-libation:2026.09.18.1"
        "@sha256:f3e7b166f99d89c7c5a3d325652a864816ace7836ac401a2af5c7254400434af"
    ),
}

_SHELFARR_AVERTISSEMENT = (
    "Integration de test fondee sur le Compose officiel 2026.09.18.1. "
    "La sauvegarde Audible est encore beta chez Shelfarr et reste desactivee "
    "tant qu'un administrateur ne la configure pas."
)

_SILO = {
    "silo": (
        "ghcr.io/silo-server/silo-server:build-4006"
        "@sha256:bb493e4bc0cbead257898e0a53b5ef0eb4b27b6143895e58c7fe62fc4ce090ff"
    ),
    "postgres": (
        "pgvector/pgvector:pg18"
        "@sha256:2ba9ca5f2e7daa0f0e7723cba1ee9167bab54efd3640516a44ac1a928dd67e7a"
    ),
    "redis": (
        "redis:alpine"
        "@sha256:becdda6c7f4b3fb42e42fd7f120bbf5c54c4caaaf16f26da24e4563d2c1f0576"
    ),
}

#: Repris tel quel du README de Silo. Ce n'est pas notre jugement sur le projet,
#: c'est ce que le projet dit de lui-meme.
_SILO_AVERTISSEMENT = (
    "Silo est en pre-version : son API, sa configuration et ses migrations de "
    "base peuvent changer avant sa premiere version stable. Sauvegardez avant "
    "toute mise a jour."
)

CATALOG: dict[str, ServiceSpec] = {
    "prowlarr": ServiceSpec(
        id="prowlarr",
        display_name="Prowlarr",
        category=Category.ARR,
        image=f"lscr.io/linuxserver/prowlarr:{_TAGS['prowlarr']}",
        internal_port=9696,
        default_host_port=9696,
        config_dir="prowlarr",
        api_family="arr",
        api_version="v1",
        notes="Pivot du cablage : alimente les autres en indexeurs.",
    ),
    "sonarr": ServiceSpec(
        id="sonarr",
        display_name="Sonarr",
        category=Category.ARR,
        image=f"lscr.io/linuxserver/sonarr:{_TAGS['sonarr']}",
        internal_port=8989,
        default_host_port=8989,
        config_dir="sonarr",
        api_family="arr",
        api_version="v3",
        notes="Series TV.",
    ),
    "radarr": ServiceSpec(
        id="radarr",
        display_name="Radarr",
        category=Category.ARR,
        image=f"lscr.io/linuxserver/radarr:{_TAGS['radarr']}",
        internal_port=7878,
        default_host_port=7878,
        config_dir="radarr",
        api_family="arr",
        api_version="v3",
        notes="Films.",
    ),
    "transmission": ServiceSpec(
        id="transmission",
        display_name="Transmission",
        category=Category.DOWNLOAD,
        image=f"lscr.io/linuxserver/transmission:{_TAGS['transmission']}",
        internal_port=9091,
        default_host_port=9091,
        config_dir="transmission",
        api_family="transmission",
        notes="Client torrent par defaut.",
    ),
    "lidarr": ServiceSpec(
        id="lidarr",
        display_name="Lidarr",
        category=Category.ARR,
        image=f"lscr.io/linuxserver/lidarr:{_TAGS['lidarr']}",
        internal_port=8686,
        default_host_port=8686,
        config_dir="lidarr",
        api_family="arr",
        api_version="v1",
        notes="Musique. Son API est en v1, pas en v3.",
    ),
    "whisparr": ServiceSpec(
        id="whisparr",
        display_name="Whisparr v2",
        category=Category.ARR,
        image=_WHISPARR_V2,
        internal_port=6969,
        default_host_port=6969,
        config_dir="whisparr",
        api_family="arr",
        api_version="v3",
        notes="Gestion de scenes adultes (branche v2 derivee de Sonarr, opt-in).",
    ),
    "whisparr-v3": ServiceSpec(
        id="whisparr-v3",
        display_name="Whisparr v3",
        category=Category.ARR,
        image=_WHISPARR_V3,
        internal_port=6969,
        default_host_port=6970,
        config_dir="whisparr-v3",
        api_family="arr",
        api_version="v3",
        notes="Gestion de scenes adultes (branche v3 Eros derivee de Radarr, port 6970, opt-in).",
    ),
    "qbittorrent": ServiceSpec(
        id="qbittorrent",
        display_name="qBittorrent",
        category=Category.DOWNLOAD,
        image=f"lscr.io/linuxserver/qbittorrent:{_TAGS['qbittorrent']}",
        internal_port=8080,
        default_host_port=8080,
        config_dir="qbittorrent",
        api_family="qbittorrent",
        notes="Categories natives avec chemin dedie.",
    ),
    "deluge": ServiceSpec(
        id="deluge",
        display_name="Deluge",
        category=Category.DOWNLOAD,
        image=_DELUGE,
        internal_port=8112,
        default_host_port=8112,
        config_dir="deluge",
        api_family="deluge",
        notes="Client BitTorrent avec greffon Label pre-seme.",
    ),
    "jellyfin": ServiceSpec(
        id="jellyfin",
        display_name="Jellyfin",
        category=Category.MEDIA,
        image=f"lscr.io/linuxserver/jellyfin:{_TAGS['jellyfin']}",
        internal_port=8096,
        default_host_port=8096,
        config_dir="jellyfin",
        api_family="jellyfin",
        notes="Serveur media. Bibliotheques creees pour vous.",
    ),
    "seerr": ServiceSpec(
        id="seerr",
        display_name="Seerr",
        category=Category.MEDIA,
        image=_SEERR,
        internal_port=5055,
        default_host_port=5055,
        config_dir="seerr",
        api_family="seerr",
        # Il ne sert a rien seul : il demande des medias A des applications.
        # Jellyfin en premier pour conserver la resolution historique.
        requires=(),
        requires_one_of=("jellyfin", "plex"),
        notes="Demandes de medias. Successeur de Jellyseerr et d'Overseerr.",
    ),
    "wizarr": ServiceSpec(
        id="wizarr",
        display_name="Wizarr",
        category=Category.MEDIA,
        image=_WIZARR,
        internal_port=5690,
        default_host_port=5690,
        config_dir="wizarr",
        api_family="wizarr",
        requires=("jellyfin",),
        notes="Invitations et accueil des utilisateurs pour Jellyfin.",
    ),
    "sabnzbd": ServiceSpec(
        id="sabnzbd",
        display_name="SABnzbd",
        category=Category.DOWNLOAD,
        image=_SABNZBD,
        # Sous VPN, tous les clients de telechargement partagent la pile reseau
        # de Gluetun. Decaler seulement le port HOTE ne suffit alors pas :
        # `8085:8080` et `8080:8080` aboutissent au meme socket de Gluetun, et
        # qBittorrent repond a la place de SABnzbd. Le port d'ecoute de SABnzbd
        # est donc distinct jusque dans le conteneur.
        internal_port=8085,
        default_host_port=8085,
        config_dir="sabnzbd",
        api_family="sabnzbd",
        notes="Client Usenet. Complete les torrents, il ne les remplace pas.",
    ),
    "droppedneedle": ServiceSpec(
        id="droppedneedle",
        display_name="DroppedNeedle",
        category=Category.MEDIA,
        image=_DROPPEDNEEDLE,
        internal_port=8688,
        default_host_port=8688,
        config_dir="droppedneedle",
        # `/app/cache` porte sa base SQLite, `auth_users` comprise. Sur un
        # montage Windows, sa verification apres mise a jour echoue et le
        # conteneur refuse de demarrer : « The upgraded library database could
        # not be verified after installation ». Meme remede que pour la base de
        # Silo, et meme cause probable — SQLite et la couche de partage de
        # fichiers de Docker Desktop ne s'entendent pas.
        named_volumes=(("droppedneedle-cache", "/app/cache"),),
        api_family="droppedneedle",
        # Il ne telecharge rien sans client. SABnzbd est celui que PlugArr sait
        # lui cabler ; sans lui, l'installer donnerait une interface qui
        # cherche et ne peut rien obtenir.
        requires=("sabnzbd",),
        notes="Musique, de la demande au rangement. REMPLACE Lidarr, ne le complete pas.",
    ),
    "audiobookshelf": ServiceSpec(
        id="audiobookshelf",
        display_name="Audiobookshelf",
        category=Category.MEDIA,
        image=_AUDIOBOOKSHELF,
        internal_port=80,
        # 13378 est le port que son projet documente. Il ne sert a rien dans le
        # conteneur, qui ecoute sur 80 : c'est une convention cote hote.
        default_host_port=13378,
        config_dir="audiobookshelf",
        api_family="audiobookshelf",
        notes="Livres et livres audio. Remplit les bibliotheques books et audiobooks.",
    ),
    "shelfmark": ServiceSpec(
        id="shelfmark",
        display_name="Shelfmark",
        category=Category.MEDIA,
        image=_SHELFMARK,
        internal_port=8084,
        default_host_port=8084,
        config_dir="shelfmark",
        notes="Recherche et demande de livres. Sources et clients a configurer dans son interface.",
    ),
    "shelfarr-libation": ServiceSpec(
        id="shelfarr-libation",
        display_name="Libation (Shelfarr)",
        category=Category.MEDIA,
        image=_SHELFARR["libation"],
        # Le port 8080 reste prive au reseau Compose. Publier le pont de
        # controle exposerait inutilement son jeton et son interface interne.
        internal_port=0,
        default_host_port=0,
        config_dir=None,
        named_volumes=(
            ("shelfarr-libation-config", "/config"),
            ("shelfarr-libation-books", "/data"),
            ("shelfarr-libation-control", "/control"),
        ),
        internal=True,
        experimental=_SHELFARR_AVERTISSEMENT,
        notes="Compagnon interne de sauvegarde Audible. Inactif par defaut.",
    ),
    "shelfarr": ServiceSpec(
        id="shelfarr",
        display_name="Shelfarr",
        category=Category.MEDIA,
        image=_SHELFARR["shelfarr"],
        internal_port=80,
        default_host_port=5056,
        config_dir="shelfarr",
        # Une selection Shelfarr produit une chaine exploitable, pas une page
        # vide : indexeurs, bibliotheque, compagnon officiel et au moins un
        # client. L'utilisateur termine ensuite le premier compte admin dans
        # Shelfarr, dont aucune API d'accueil publique n'est documentee.
        requires=("shelfarr-libation", "prowlarr", "audiobookshelf"),
        requires_one_of=("qbittorrent", "transmission", "sabnzbd"),
        experimental=_SHELFARR_AVERTISSEMENT,
        notes=(
            "Livres et livres audio : recherche, telechargement, rangement et "
            "bibliotheque Audiobookshelf. Le premier compte cree devient admin."
        ),
    ),
    "silo-postgres": ServiceSpec(
        id="silo-postgres",
        display_name="PostgreSQL (Silo)",
        category=Category.MEDIA,
        image=_SILO["postgres"],
        # Aucun port publie : la base ne sert qu'a Silo, sur le reseau interne.
        # L'exposer sur l'hote serait une surface d'attaque pour rien.
        internal_port=0,
        default_host_port=0,
        # Aucun dossier sur l'hote : ses donnees vivent dans un VOLUME Docker.
        # Un montage vers le disque Windows rendait ses migrations 590 fois plus
        # lentes — 2935 s contre 5 s, mesure. Voir compose.PG_VOLUME.
        config_dir=None,
        named_volumes=(("silo-pgdata", "/var/lib/postgresql"),),
        internal=True,
        notes="Base de donnees de Silo. Installee avec lui, jamais seule.",
    ),
    "silo-redis": ServiceSpec(
        id="silo-redis",
        display_name="Redis (Silo)",
        category=Category.MEDIA,
        image=_SILO["redis"],
        internal_port=0,
        default_host_port=0,
        config_dir="silo/redis",
        internal=True,
        notes="Cache de Silo. Installe avec lui, jamais seul.",
    ),
    "silo": ServiceSpec(
        id="silo",
        display_name="Silo",
        category=Category.MEDIA,
        image=_SILO["silo"],
        internal_port=8080,
        default_host_port=8090,
        config_dir="silo",
        # Trois portes sur le meme conteneur. Le libelle compte : « API
        # Jellyfin » dit a quoi ca sert, « port 8096 » non.
        extra_ports=(("API Jellyfin", 8096), ("API Audiobookshelf", 13378)),
        requires=("silo-postgres", "silo-redis"),
        # SAINS, pas seulement demarres : Silo refuse de demarrer si sa base n'a
        # pas fini son initialisation.
        depends_on_healthy=("silo-postgres", "silo-redis"),
        api_family="silo",
        needs_secret_key=True,
        experimental=_SILO_AVERTISSEMENT,
        notes="Serveur media, API compatible Jellyfin. Meilisearch est optionnel "
        "et n'est pas installe.",
    ),
    "autobrr": ServiceSpec(
        id="autobrr",
        display_name="autobrr",
        category=Category.ARR,
        image=f"ghcr.io/autobrr/autobrr:{_TAGS['autobrr']}",
        internal_port=7474,
        default_host_port=7474,
        config_dir="autobrr",
        requires_one_of=("sonarr", "radarr", "lidarr"),
        api_family="autobrr",
        notes="Ecoute les annonces IRC. Plus rapide que le sondage RSS.",
    ),
    "cross-seed": ServiceSpec(
        id="cross-seed",
        display_name="cross-seed",
        category=Category.ARR,
        image=_CROSS_SEED,
        internal_port=2468,
        default_host_port=2468,
        config_dir="cross-seed",
        requires_one_of=("qbittorrent", "transmission"),
        api_family="cross-seed",
        notes="Cross-seeding automatique via hardlinks sous /data. API locale sans interface web.",
    ),
    "bazarr": ServiceSpec(
        id="bazarr",
        display_name="Bazarr",
        category=Category.ARR,
        image=_BAZARR,
        internal_port=6767,
        default_host_port=6767,
        config_dir="bazarr",
        requires_one_of=("sonarr", "radarr"),
        api_family="bazarr",
        notes="Sous-titres automatiques pour Sonarr et Radarr.",
    ),
    "notifiarr": ServiceSpec(
        id="notifiarr",
        display_name="Notifiarr",
        category=Category.ARR,
        image=_NOTIFIARR,
        internal_port=5454,
        default_host_port=5454,
        config_dir="notifiarr",
        requires_one_of=("sonarr", "radarr", "lidarr", "prowlarr"),
        api_family="notifiarr",
        notes="Notifications centralisees pour vos applications *arr (cle API notifiarr.com a saisir dans l'interface).",
    ),
    "jellystat-postgres": ServiceSpec(
        id="jellystat-postgres",
        display_name="PostgreSQL (Jellystat)",
        category=Category.MEDIA,
        image=_JELLYSTAT["postgres"],
        internal_port=0,
        default_host_port=0,
        config_dir=None,
        internal=True,
        named_volumes=(("jellystat-postgres-data", "/var/lib/postgresql/data"),),
        api_family=None,
        notes="Base de donnees interne de Jellystat.",
    ),
    "jellystat": ServiceSpec(
        id="jellystat",
        display_name="Jellystat",
        category=Category.MEDIA,
        image=_JELLYSTAT["jellystat"],
        internal_port=3000,
        default_host_port=3000,
        config_dir="jellystat",
        needs_secret_key=True,
        requires=("jellystat-postgres", "jellyfin"),
        depends_on_healthy=("jellystat-postgres",),
        api_family="jellystat",
        notes="Statistiques de lecture et historique pour Jellyfin.",
    ),
    "tracearr": ServiceSpec(
        id="tracearr",
        display_name="Tracearr",
        category=Category.MEDIA,
        image=_TRACEARR,
        internal_port=3000,
        default_host_port=3002,
        config_dir=None,
        needs_secret_key=True,
        named_volumes=(
            ("tracearr-postgres", "/data/postgres"),
            ("tracearr-redis", "/data/redis"),
            ("tracearr-data", "/data/tracearr"),
            ("tracearr-backups", "/data/backup"),
        ),
        api_family="tracearr",
        notes="Suivi des lectures et detection de partage de comptes (image supervised tout-en-un).",
    ),
    "plex": ServiceSpec(
        id="plex",
        display_name="Plex",
        category=Category.MEDIA,
        image=_PLEX,
        internal_port=32400,
        default_host_port=32400,
        config_dir="plex",
        api_family="plex",
        notes="Serveur media Plex. Revendiquez votre serveur sur /web avec votre compte plex.tv.",
    ),
    "tautulli": ServiceSpec(
        id="tautulli",
        display_name="Tautulli",
        category=Category.MEDIA,
        image=_TAUTULLI,
        internal_port=8181,
        default_host_port=8181,
        config_dir="tautulli",
        requires=("plex",),
        api_family="tautulli",
        notes="Suivi des lectures et statistiques detaillees pour Plex.",
    ),
    "qui": ServiceSpec(
        id="qui",
        display_name="qui",
        category=Category.UI,
        image=f"ghcr.io/autobrr/qui:{_TAGS['qui']}",
        internal_port=7476,
        default_host_port=7476,
        config_dir="qui",
        requires=("qbittorrent",),
        api_family="qui",
        notes="UI web pour qBittorrent. N'est pas un client.",
    ),
    "recyclarr": ServiceSpec(
        id="recyclarr",
        display_name="Recyclarr",
        category=Category.ARR,
        image=f"ghcr.io/recyclarr/recyclarr:{_TAGS['recyclarr']}",
        #: Aucune interface web : Recyclarr tourne sur une planification et sort.
        #: Le port 0 signale qu'il n'y a rien a publier.
        internal_port=0,
        default_host_port=0,
        config_dir="recyclarr",
        requires_one_of=("sonarr", "radarr"),
        api_family="recyclarr",
        # recyclarr:9.2.0 defaults to `recyclarr-server`, which exits with code 1
        # unless RECYCLARR_API_KEY (or RECYCLARR_API_KEY_FILE) is set. Using
        # `secret_key` keeps `password`/`api_key` empty on the headless card.
        needs_secret_key=True,
        notes="Profils de qualite TRaSH. Aucune interface web.",
    ),
    "flood": ServiceSpec(
        id="flood",
        display_name="Flood",
        category=Category.UI,
        image=f"jesec/flood:{_TAGS['flood']}",
        internal_port=3000,
        default_host_port=3001,
        config_dir="flood",
        #: Flood pilote qBittorrent OU Transmission. `requires` ne sait exprimer
        #: qu'un ET : l'alternative est verifiee par `missing_requirements`.
        requires=(),
        requires_one_of=("qbittorrent", "transmission"),
        api_family=None,
        notes="UI web pour qBittorrent ou Transmission. N'est pas un client.",
    ),
}

#: Ordre de demarrage et de cablage. Prowlarr en dernier : il a besoin que
#: Sonarr/Radarr repondent deja pour enregistrer ses Applications.
STARTUP_ORDER = (
    "transmission",
    "qbittorrent",
    "deluge",
    # SABnzbd avec les autres clients : les *arr le declarent au meme moment.
    "sabnzbd",
    "sonarr",
    "radarr",
    "lidarr",
    "whisparr",
    "whisparr-v3",
    "prowlarr",
    # Recyclarr apres les *arr : il ecrit dans leurs profils de qualite.
    "recyclarr",
    # autobrr apres les *arr ET apres les clients : il les declare tous les deux
    # au meme endpoint, et son test de connexion les contacte reellement.
    "autobrr",
    "cross-seed",
    "bazarr",
    "notifiarr",
    "jellyfin",
    "wizarr",
    "jellystat-postgres",
    "jellystat",
    "plex",
    "tautulli",
    "tracearr",
    # Les appoints de Silo AVANT lui : `depends_on` exige qu'ils soient sains,
    # et l'ordre de cette liste decide aussi de l'ordre d'affichage.
    "silo-postgres",
    "silo-redis",
    "silo",
    # Audiobookshelf ne depend de personne : il lit des dossiers. Sa place ici
    # est celle de l'affichage, a cote des autres serveurs media.
    "audiobookshelf",
    "shelfmark",
    # Le compagnon officiel reste invisible dans l'assistant mais doit etre
    # genere avant Shelfarr. Il reste inactif tant que l'admin n'active pas
    # explicitement la sauvegarde Audible.
    "shelfarr-libation",
    "shelfarr",
    # DroppedNeedle apres SABnzbd, qu'il declare.
    "droppedneedle",
    # Seerr APRES Jellyfin et les *arr : son accueil s'authentifie contre le
    # serveur media, et il declare les *arr dans la foulee.
    "seerr",
    "flood",
    "qui",
)

#: Applications *arr pilotables par Prowlarr et rattachables a un client de download.
MANAGED_ARRS = ("sonarr", "radarr", "lidarr", "whisparr", "whisparr-v3")

#: Services jouant le role de client de telechargement.
#: Les clients de telechargement. SABnzbd y figure alors qu'il parle Usenet et
#: non BitTorrent : il est declare aux *arr de la meme facon, il est attendu au
#: demarrage de la meme facon, et il passe par le VPN de la meme facon. Ce qui
#: change — protocole, cle API au lieu d'un mot de passe — est isole dans
#: downloadclients.py.
# Les clients BitTorrent et Usenet partagent une categorie d'interface, mais
# pas le meme besoin reseau. Garder les deux listes evite de refaire l'erreur
# « tout telechargement est du torrent » dans les avertissements et le VPN.
TORRENT_CLIENTS = ("transmission", "qbittorrent", "deluge")
DOWNLOAD_CLIENTS = (*TORRENT_CLIENTS, "sabnzbd")

#: Selection par defaut du profil "Debutant tout-en-un" en Phase 1.
#: Coches par defaut dans l'assistant. Recyclarr en fait partie : il ne coute
#: presque rien (pas de port, pas d'interface, un reveil par jour) et c'est lui
#: qui evite qu'un *arr accepte n'importe quel encodage. Une stack sans profil de
#: qualite telecharge, mais telecharge mal.
DEFAULT_SELECTION = ("prowlarr", "sonarr", "radarr", "transmission", "jellyfin", "recyclarr")

# Parcours de depart uniquement. Les choix restent des services cochables du
# catalogue ; resolve_dependencies ajoute ensuite les prerequis necessaires.
INSTALL_JOURNEYS = {
    "films_series": DEFAULT_SELECTION,
    "music": ("prowlarr", "lidarr", "transmission", "jellyfin"),
    "family": ("prowlarr", "sonarr", "radarr", "transmission", "seerr", "audiobookshelf", "recyclarr"),
    "custom": (),
}
JOURNEY_LABELS = {
    "films_series": "Films et séries",
    "music": "Musique",
    "family": "Serveur familial",
    "custom": "Personnalisé",
}


def get(service_id: str) -> ServiceSpec:
    try:
        return CATALOG[service_id]
    except KeyError:
        known = ", ".join(sorted(CATALOG))
        raise KeyError(f"service inconnu: {service_id!r}. Connus: {known}") from None


def resolve_dependencies(selection: list[str]) -> list[str]:
    """Ajoute les prerequis manquants et renvoie la selection dans l'ordre de demarrage.

    Pour un service qui accepte plusieurs backends (`requires_one_of`), on n'ajoute
    le premier de la liste que si AUCUN n'est deja selectionne : cocher Flood a cote
    de qBittorrent ne doit pas tirer Transmission en plus.
    """
    wanted = set(selection)
    changed = True
    while changed:
        changed = False
        for sid in list(wanted):
            spec = get(sid)
            for dep in spec.requires:
                if dep not in wanted:
                    wanted.add(dep)
                    changed = True
            if spec.requires_one_of and not (set(spec.requires_one_of) & wanted):
                wanted.add(spec.requires_one_of[0])
                changed = True
    return [sid for sid in STARTUP_ORDER if sid in wanted]


def selectable() -> list[ServiceSpec]:
    """Services qu'un utilisateur peut cocher.

    Les conteneurs d'appoint en sont exclus : une base de donnees n'est pas un
    service qu'on choisit, c'est une piece de celui qui en depend. La proposer a
    cote de Sonarr n'aurait aucun sens, et l'installer seule non plus.
    """
    return [spec for spec in CATALOG.values() if not spec.internal]


#: Familles dont le mot de passe peut etre change sans reinstaller. Liste fermee :
#: chaque entree correspond a un chemin VERIFIE contre le service, pas a une
#: supposition. Elle vit ici parce que deux modules en ont besoin — la page
#: d'administration pour afficher le bouton, l'orchestrateur pour agir — et que
#: la page ne peut pas importer l'orchestrateur, qui l'importe deja.
ROTATABLE_FAMILIES = ("arr", "qbittorrent", "transmission")
