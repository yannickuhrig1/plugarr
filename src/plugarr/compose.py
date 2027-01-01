"""Generation de docker-compose.yml et .env.

Artefacts derives de StackConfig, jamais edites a la main.

Le rendu du client torrent existe en DEUX formes (PROMPT.md sec. 11.1) : avec et
sans VPN. Avec Gluetun le service perd son propre reseau et ses ports publies
migrent vers le conteneur VPN. La bascule est prevue ici des le depart pour ne pas
etre une rustine plus tard, meme si la Phase 1 n'expose que la forme sans VPN.
"""

from __future__ import annotations

import os
import secrets
import shutil
from pathlib import Path
from typing import Any

import yaml

from . import catalog, layout, registre, veille_config
from .i18n import t
from .models import StackConfig

NETWORK_NAME = "plugarr"

#: Volume Docker de la base de Silo. Voir `_service_block` : un montage vers le
#: disque de l'hote rend ses migrations 590 fois plus lentes sous Windows.
PG_VOLUME = "silo-pgdata"

#: Tag epingle de Gluetun. Le depot a ete transfere de qdm12/gluetun vers
#: passteque/gluetun ; l'image, elle, reste qmcgaw/gluetun.
GLUETUN_TAG = "v3.41.3"
GLUETUN_IMAGE = f"qmcgaw/gluetun:{GLUETUN_TAG}"
def _entete() -> str:
    """En-tete des artefacts generes, dans la langue de l'installation."""
    return t(
        "# Genere par plugarr - NE PAS EDITER A LA MAIN.\n"
        "# Modifiez stack.yml puis relancez `plugarr generate`.\n"
    )


def flood_client(cfg: StackConfig) -> str | None:
    """Le client de telechargement que Flood pilote, ou None.

    Flood n'en pilote qu'un a la fois. Quand les deux sont installes,
    qBittorrent gagne : son API est plus riche.
    """
    if not cfg.enabled("flood"):
        return None
    for client_id in ("qbittorrent", "transmission"):
        if cfg.enabled(client_id):
            return client_id
    return None


def _flood_block(cfg: StackConfig) -> dict:
    """Options de Flood, selon le client de telechargement present.

    Flood n'est pas une image LinuxServer : ni PUID/PGID, ni UMASK. Il se
    configure entierement par ligne de commande. Son image ne repare pas les
    droits des volumes au demarrage : `user` doit donc correspondre au
    proprietaire de `/config` et `/data`.

    Les options ont ete relevees sur `flood --help` de l'image 4.16.1, pas
    supposees : `--qburl/--qbuser/--qbpass` pour qBittorrent,
    `--trurl/--truser/--trpass` pour Transmission.

    Quand les deux clients sont installes, qBittorrent gagne : son API est plus
    riche et Flood n'en pilote qu'un a la fois.
    """
    block: dict = {
        "environment": {"HOME": "/config", "TZ": cfg.timezone},
        # Sans cette ligne, l'image utilise son compte interne `download`. Sur
        # un NAS installe avec sudo, il ne peut pas creer
        # `/config/.local/share/flood` et redemarre sans fin avec
        # « Failed to access runtime directory ».
        "user": f"{cfg.puid}:{cfg.pgid}",
        "command": ["--port=3000", "--host=0.0.0.0", "--auth=none"],
    }
    for client_id, options in (
        ("qbittorrent", ("--qburl", "--qbuser", "--qbpass")),
        ("transmission", ("--trurl", "--truser", "--trpass")),
    ):
        if not cfg.enabled(client_id):
            continue
        spec, inst = catalog.get(client_id), cfg.services[client_id]
        # Flood n'est PAS dans le tunnel : sous VPN, le client de telechargement
        # y est, et perd son alias DNS. `http://qbittorrent:8080` ne resout donc
        # plus depuis Flood. Signale a l'usage : « Flood me dit impossible de se
        # connecter au client ». Meme cause que la panne de Prowlarr le meme
        # jour, et meme correction : on demande l'adresse a `internal_url`.
        base = inst.internal_url(spec, cfg.host, behind_vpn=cfg.vpn.protects(client_id))
        url_option, user_option, pass_option = options
        # Le mot de passe passe par le .env : le compose n'a pas a le porter en
        # clair. C'etait le dernier secret a y rester apres la cle WireGuard.
        variable = "FLOOD_CLIENT_PASS"
        block["command"] += [
            url_option,
            base if client_id == "qbittorrent" else f"{base}/transmission/rpc",
            user_option,
            inst.username or "",
            pass_option,
            "${" + variable + "}",
        ]
        block["depends_on"] = [client_id]
        break
    return block


def _gluetun_block(cfg: StackConfig) -> dict:
    """Le conteneur VPN, et les ports qu'il porte a la place du client.

    Un service en `network_mode: service:gluetun` n'a plus de pile reseau propre :
    il ne PEUT plus publier de port. Les siens doivent donc etre declares ici,
    sinon son interface web devient injoignable — panne silencieuse et tres
    deroutante.

    `cap_add: NET_ADMIN` et `/dev/net/tun` sont indispensables pour monter le
    tunnel. Le healthcheck est fourni par l'image elle-meme (verifie sur la
    v3.41.3), ce qui permet aux services qui en dependent d'attendre une
    connexion VPN reellement etablie, et pas seulement un conteneur demarre.
    """
    ports = []
    for sid in catalog.STARTUP_ORDER:
        if not cfg.enabled(sid):
            continue
        spec = catalog.get(sid)
        if cfg.vpn.protects(sid):
            ports.append(f"{cfg.services[sid].host_port}:{spec.internal_port}")
    environnement = cfg.vpn.environment(cfg.timezone)

    # Le port entrant change tout seul, et le client ne le suit pas : il faut
    # aller le lui poser. Les identifiants passent par le .env, comme ceux de
    # Flood, plutot qu'en clair dans le compose.
    clients = port_sync_clients(cfg)
    if clients:
        environnement["VPN_PORT_FORWARDING_UP_COMMAND"] = (
            f"/bin/sh /gluetun/{PORT_SYNC} {{{{PORT}}}}"
        )
        if "qbittorrent" in clients:
            environnement["QBT_USER"] = cfg.services["qbittorrent"].username or ""
            environnement["QBT_PASS"] = "${QBITTORRENT_PASS}"
        if "transmission" in clients:
            environnement["TR_USER"] = cfg.services["transmission"].username or ""
            environnement["TR_PASS"] = "${TRANSMISSION_PASS}"

    return {
        "image": cfg.vpn.image or GLUETUN_IMAGE,
        "container_name": f"{cfg.project_name}-gluetun",
        "restart": "unless-stopped",
        "labels": {"plugarr.managed": "true", "plugarr.service": "gluetun"},
        "cap_add": ["NET_ADMIN"],
        "devices": ["/dev/net/tun:/dev/net/tun"],
        "environment": environnement,
        "volumes": ["${CONFIG_ROOT}/gluetun:/gluetun"],
        "ports": ports,
        "networks": [NETWORK_NAME],
    }


def _veille_block(cfg: StackConfig) -> dict:
    """La veille de PlugArr, dans la pile qu'elle surveille.

    Ce que ce conteneur apporte, et que `plugarr autostart` ne peut pas : sur
    un NAS ou personne n'ouvre de session — Unraid, Synology, un BSD — il n'y
    a aujourd'hui aucune surveillance du tout. En `restart: unless-stopped`,
    celle-ci survit au redemarrage et se consulte depuis un telephone.

    Il ne peut RIEN changer, et sa declaration le dit :

    - il lit une configuration REDUITE (`veille_config`), sans la cle du VPN
      ni les cles API dont il ne se sert pas ;
    - il tourne sous PUID:PGID, jamais en root ;
    - ses montages sont en lecture seule, y compris son propre systeme de
      fichiers ;
    - aucun socket Docker. En option (`veille_socket`), elle recoit une vue
      LECTURE SEULE par un proxy qui refuse tout POST, sur un reseau interne
      qu'elle est seule a joindre. Sans cette option, la section des
      conteneurs disparait d'elle-meme.

    Les racines sont montees a LEUR chemin de l'hote, et non sous `/config` :
    la veille mesure la place libre des dossiers que la configuration nomme.
    """
    interne = 7374
    cfg_is_win = len(cfg.config_root) >= 2 and cfg.config_root[1] == ":"
    data_is_win = len(cfg.data_root) >= 2 and cfg.data_root[1] == ":"
    cfg_rel = cfg.config_root[2:].replace("\\", "/").lstrip("/")
    data_rel = cfg.data_root[2:].replace("\\", "/").lstrip("/")
    cfg_target = f"/{cfg.config_root[0].lower()}/{cfg_rel}" if cfg_is_win else "${CONFIG_ROOT}"
    data_target = f"/{cfg.data_root[0].lower()}/{data_rel}" if data_is_win else "${DATA_ROOT}"
    return {
        "image": catalog.VEILLE_IMAGE,
        "container_name": f"{cfg.project_name}-veille",
        "restart": "unless-stopped",
        "labels": {"plugarr.managed": "true", "plugarr.service": "veille"},
        "user": "${PUID}:${PGID}",
        "command": [
            "veille",
            "--project-dir",
            f"{cfg_target}/{veille_config.DOSSIER}",
            "--host",
            "0.0.0.0",
            f"--port={interne}",
            "--interne",
        ],
        "environment": {
            "TZ": "${TZ}",
            # Avec la vue Docker : l'adresse du proxy, et rien d'autre. Sans
            # elle, la veille ne cherche meme pas.
            **({"PLUGARR_DOCKER_API": f"http://{cfg.project_name}-docker-proxy:2375"}
               if cfg.veille_socket else {}),
        },
        "volumes": [
            f"${{CONFIG_ROOT}}:{cfg_target}:ro",
            f"${{DATA_ROOT}}:{data_target}:ro",
        ],
        "ports": [f"{cfg.veille_port}:{interne}"],
        "networks": [NETWORK_NAME] + ([DOCKER_NETWORK] if cfg.veille_socket else []),
        "read_only": True,
        # Une page joignable depuis le reseau local, voire le telephone : rien
        # de ce qu'elle lance ne doit pouvoir gagner de droits.
        "security_opt": ["no-new-privileges:true"],
    }


#: Reseau du proxy de socket : INTERNE, donc sans route vers l'exterieur, et
#: joint par la seule veille. Sur le reseau de la pile, n'importe quel service
#: pourrait interroger le proxy ; ici, non.
DOCKER_NETWORK = "plugarr-docker"


def _socket_proxy_block(cfg: StackConfig) -> dict:
    """Vue LECTURE SEULE de Docker pour la veille en conteneur.

    Le socket ne se monte pas « en lecture seule » : le drapeau `ro` empeche
    d'ecrire DANS le fichier de socket, pas d'envoyer `POST /containers/create`
    au demon derriere. Seul un proxy qui filtre les routes enferme quelque
    chose, d'ou celui-ci : `CONTAINERS=1` ouvre la liste et les statistiques,
    `POST=0` refuse tout ce qui change.

    Mesure sur le banc le 2026-09-20, depuis le reseau interne : la liste et
    les statistiques repondent 200 ; `POST /containers/{id}/stop` et
    `POST /containers/create` repondent 403 ; `GET /images/json`, hors filtre,
    repond 403 ; et le reseau n'a aucune sortie.

    Un point a ne pas se raconter : `CONTAINERS=1` ouvre AUSSI
    `GET /containers/{id}/json` — mesure, 200 — qui rend les variables
    d'environnement RESOLUES, donc la cle privee WireGuard et les cles API. Ce
    n'est donc pas le proxy qui protege la, c'est PlugArr : `veille.py` ne
    demande que la liste et les statistiques. Les redemarrages et les kills OOM
    ne vivent que dans cette inspection : ils restent lisibles sur l'hote, par
    la console, et absents en conteneur. Mieux vaut une colonne absente qu'un
    secret de plus dans un processus joignable depuis le reseau.
    """
    return {
        "image": catalog.SOCKET_PROXY_IMAGE,
        "container_name": f"{cfg.project_name}-docker-proxy",
        "restart": "unless-stopped",
        "labels": {"plugarr.managed": "true", "plugarr.service": "docker-proxy"},
        "environment": {
            # Liste des conteneurs et leurs statistiques : tout ce que la veille
            # lit. Le reste du filtre reste a son defaut, c'est-a-dire refuse.
            "CONTAINERS": "1",
            # Explicite, meme si c'est deja le defaut : c'est LA ligne qui fait
            # qu'un proxy de socket protege quelque chose.
            "POST": "0",
        },
        "volumes": ["/var/run/docker.sock:/var/run/docker.sock:ro"],
        "networks": [DOCKER_NETWORK],
        "security_opt": ["no-new-privileges:true"],
    }


def _console_block(cfg: StackConfig) -> dict:
    """La console d'administration, dans un conteneur. Option explicite.

    Ce n'est PAS le chemin recommande, et ce qui suit doit rester lisible par
    celui qui l'active. La console cree, demarre et recree des conteneurs :
    elle exige donc le socket Docker. Or un conteneur qui peut en creer
    d'autres peut en creer un privilegie, qui monte la racine de l'hote. Ce
    conteneur a donc, en pratique, les pleins pouvoirs sur la machine, et lui
    donner un compte sans privilege ne changerait rien : ce serait du theatre.
    Il tourne en root, et c'est dit.

    Sur un Linux avec systemd, `plugarr autostart --systeme` fait la meme
    chose SANS socket, en lancant la console sur l'hote. Ce bloc existe pour
    les machines qui n'ont pas systemd : Unraid, Synology, un BSD.

    Le repertoire du projet et CONFIG_ROOT sont montes en ECRITURE : faire
    tourner une cle reecrit `stack.yml`, et un pre-semis ecrit dans les
    configurations. Les donnees, elles, restent en lecture seule : la console
    n'a aucune raison d'y toucher.
    """
    interne = 7373
    return {
        "image": catalog.CONSOLE_IMAGE,
        "container_name": f"{cfg.project_name}-console",
        "restart": "unless-stopped",
        "labels": {"plugarr.managed": "true", "plugarr.service": "console"},
        # Le socket appartient a root sur la plupart des hotes, et le pouvoir
        # qu'il donne est deja celui de root. Voir la docstring.
        "user": "0:0",
        "command": [
            "serve",
            "--project-dir",
            "${PROJECT_DIR}",
            "--host",
            "0.0.0.0",
            f"--port={interne}",
            "--no-open",
        ],
        "environment": {"TZ": "${TZ}"},
        "volumes": [
            "/var/run/docker.sock:/var/run/docker.sock",
            # A LEUR chemin de l'hote : le compose que la console lance porte
            # des chemins de l'hote, et c'est le demon de l'hote qui l'execute.
            "${PROJECT_DIR}:${PROJECT_DIR}",
            "${CONFIG_ROOT}:${CONFIG_ROOT}",
            "${DATA_ROOT}:${DATA_ROOT}:ro",
        ],
        "ports": [f"{cfg.console_port}:{interne}"],
        "networks": [NETWORK_NAME],
    }


#: Nom du script de synchronisation, depose dans `${CONFIG_ROOT}/gluetun` — le
#: seul dossier que Gluetun monte deja. Un script plutot qu'une commande en
#: ligne : le YAML devrait sinon imbriquer trois niveaux de guillemets (shell,
#: JSON et interpolation Compose, ou `$` doit s'ecrire `$$`), et le resultat
#: serait illisible et impossible a deboguer.
PORT_SYNC = "port-sync.sh"

#: Encode une valeur de formulaire, en shell : l'image de Gluetun n'embarque ni
#: python ni jq. qBittorrent lit `+` comme une espace et `%` comme le debut d'un
#: code (son `requestparser.cpp`), et `seed.PASSWORD_SPECIALS` contient les deux.
#: Mesure le 2026-11-03 : 45 % des mots de passe generes en contiennent un, la
#: connexion echouait alors et le port n'etait jamais pose, sans un mot. `&` en
#: plus, pour un mot de passe choisi a la main.
ENCODER_SH = """encoder() { printf '%s' "$1" | sed -e 's/%/%25/g' -e 's/&/%26/g' -e 's/+/%2B/g'; }"""


def port_sync_clients(cfg: StackConfig) -> list[str]:
    """Client dont le port d'ecoute doit suivre celui que le VPN attribue.

    Vide si le fournisseur n'offre pas de port entrant : il n'y a alors aucun
    port a suivre. Les services adoptes sont exclus, leurs identifiants ne nous
    appartiennent pas.

    Un tunnel n'attribue ici qu'UN port, et les clients partagent la meme pile
    reseau : le poser a la fois dans qBittorrent et Transmission leur demande de
    prendre le meme socket TCP/UDP. qBittorrent a la priorite, comme dans Flood ;
    Transmission est choisi quand il est seul ou que qBittorrent est adopte.
    L'autre client continue a telecharger par le tunnel, simplement sans entree
    directe dediee.
    """
    from .vpnservers import port_forward

    if not cfg.vpn.enabled or not port_forward(cfg.vpn.provider):
        return []
    for sid in ("qbittorrent", "transmission"):
        if cfg.enabled(sid) and not cfg.services[sid].adopted:
            return [sid]
    return []


def render_port_sync(cfg: StackConfig) -> str:
    """Le script que Gluetun lance a chaque obtention de port.

    Le probleme, mesure sur une stack reelle : Proton a change de port tout seul
    entre deux journees, Gluetun annoncait 48406, qBittorrent ecoutait toujours
    45270. Plus aucune connexion entrante, et rien nulle part ne le disait.

    Il tourne DANS Gluetun, qui partage sa pile reseau avec les clients : leurs
    interfaces sont donc joignables en `127.0.0.1`, sans conteneur tiers ni
    volume partage. C'est ce qui permet de se passer d'un mod externe telecharge
    a chaque demarrage.

    La boucle d'attente n'est pas une precaution de principe : au demarrage, le
    port peut arriver AVANT que l'interface du client n'ecoute. Sans elle, la
    pose echouerait et le port resterait faux jusqu'au renouvellement du bail.
    """
    lignes = [
        "#!/bin/sh",
        _entete().replace("docker-compose.yml", "stack.yml").rstrip("\n"),
        "",
        'PORT="$1"',
        '[ -n "$PORT" ] || exit 0',
        "# Un port n'est fait que de chiffres, et il finit dans du JSON plus bas.",
        'case "$PORT" in',
        "  *[!0-9]*) exit 0 ;;",
        "esac",
        "",
        "# Le client peut ne pas encore ecouter quand le port arrive.",
        "essayer() {",
        "  i=0",
        "  while [ $i -lt 30 ]; do",
        '    if "$@" 2>/dev/null; then return 0; fi',
        "    i=$((i + 1))",
        "    sleep 2",
        "  done",
        "  return 1",
        "}",
        "",
    ]

    clients = port_sync_clients(cfg)
    temporaires = {}
    if "qbittorrent" in clients:
        temporaires["CK"] = "/tmp/plugarr-qbittorrent.cookies"
        temporaires["AUTH"] = "/tmp/plugarr-qbittorrent.auth"
    if "transmission" in clients:
        temporaires["CONF"] = "/tmp/plugarr-transmission.wgetrc"
    if temporaires:
        a_effacer = " ".join(f'"${nom}"' for nom in temporaires)
        lignes += [
            "umask 077",
            *(f"{nom}={chemin}" for nom, chemin in temporaires.items()),
            # `trap` et non un `rm` en fin de bloc : le code de retour reste celui
            # de la pose, et c'est lui que Gluetun journalise. Un seul pour tous
            # les clients : un second remplacerait le premier.
            f"trap 'rm -f {a_effacer}' EXIT",
            "# dash et busybox ne passent pas par EXIT quand un signal les tue.",
            "trap 'exit 143' HUP INT TERM",
            "",
        ]

    if "qbittorrent" in clients:
        port = catalog.get("qbittorrent").internal_port
        lignes += [
            ENCODER_SH,
            "poser_qbittorrent() {",
            "  # Par fichier, jamais en argument : depuis l'hote, n'importe quel compte",
            "  # lit la ligne de commande d'un conteneur avec un simple `ps`.",
            '  printf "username=%s&password=%s" \\',
            '    "$(encoder "$QBT_USER")" "$(encoder "$QBT_PASS")" > "$AUTH"',
            '  wget -q --save-cookies "$CK" --keep-session-cookies \\',
            '    --post-file "$AUTH" \\',
            f'    -O /dev/null "http://127.0.0.1:{port}/api/v2/auth/login" || return 1',
            '  wget -q --load-cookies "$CK" \\',
            '    --post-data "json={\\"listen_port\\":$PORT}" \\',
            f'    -O /dev/null "http://127.0.0.1:{port}/api/v2/app/setPreferences"',
            "}",
            'essayer poser_qbittorrent && echo "qbittorrent ecoute sur $PORT"',
            "",
        ]

    if "transmission" in clients:
        port = catalog.get("transmission").internal_port
        lignes += [
            f'RPC="http://127.0.0.1:{port}/transmission/rpc"',
            "poser_transmission() {",
            "  # Par fichier, jamais en argument : depuis l'hote, n'importe quel compte",
            "  # lit la ligne de commande d'un conteneur avec un simple `ps`.",
            "  # L'en-tete plutot que `password=` : wgetrc retire les espaces autour de",
            "  # la valeur, et un saut de ligne y ajouterait une commande. Base64 n'a",
            "  # ni l'un ni l'autre, mais il coupe les lignes longues, d'ou `tr`.",
            '  printf "header=Authorization: Basic %s\\n" \\',
            '    "$(printf "%s:%s" "$TR_USER" "$TR_PASS" | base64 | tr -d "\\n")" > "$CONF"',
            "  # Transmission repond 409 au premier appel en donnant la session",
            "  # a reutiliser. Sans cet aller-retour, tout POST est refuse.",
            '  SID=$(wget --config="$CONF" -S -q -O /dev/null \\',
            '        "$RPC" 2>&1 | sed -n "s/.*X-Transmission-Session-Id: *//p" | tr -d "\\r")',
            '  [ -n "$SID" ] || return 1',
            '  wget --config="$CONF" -q -O /dev/null \\',
            '    --header="X-Transmission-Session-Id: $SID" \\',
            '    --post-data "{\\"method\\":\\"session-set\\",\\"arguments\\":{\\"peer-port\\":$PORT}}" \\',
            '    "$RPC"',
            "}",
            'essayer poser_transmission && echo "transmission ecoute sur $PORT"',
            "",
        ]
    return "\n".join(lignes)


def _lib_subdir(cfg: StackConfig, lib_id: str) -> str:
    override = cfg.storage.libraries.get(lib_id)
    return (override.subdir if override else "") or lib_id


def _service_block(cfg: StackConfig, service_id: str) -> dict:
    spec = catalog.get(service_id)
    inst = cfg.services[service_id]

    block: dict = {
        # L'image vient de l'INSTANCE, pas du catalogue : c'est ce qui permet de
        # mettre a jour un service sans attendre une nouvelle version de plugarr.
        "image": inst.image or spec.image,
        # Prefixe par le nom de projet, pour ne PAS entrer en collision avec une
        # stack existante. Beaucoup de NAS font deja tourner un conteneur nomme
        # `sonarr` : sans ce prefixe, `docker compose up` echoue ou, pire, prend
        # la place du conteneur de production.
        # Le cablage n'est pas affecte : les conteneurs se joignent par leur nom de
        # SERVICE compose (`http://sonarr:8989`), pas par container_name.
        "container_name": f"{cfg.project_name}-{spec.id}",
        "restart": "unless-stopped",
        # Marqueur explicite, pour que `scan` reconnaisse nos propres conteneurs
        # sans deviner d'apres leur nom. Deviner produisait des faux positifs sur
        # des noms legitimes comme "mon-sonarr" ou "media-sonarr", et sautait donc
        # en silence des conteneurs qui ne nous appartiennent pas.
        "labels": {"plugarr.managed": "true", "plugarr.service": spec.id},
        "environment": {
            "PUID": str(cfg.puid),
            "PGID": str(cfg.pgid),
            "TZ": cfg.timezone,
            "UMASK": cfg.umask,
        },
        "volumes": [
            f"${{CONFIG_ROOT}}/{spec.config_dir}:/config",
            "${DATA_ROOT}:/data",
        ],
        "networks": [NETWORK_NAME],
    }

    if service_id == "flood":
        block.update(_flood_block(cfg))
    elif service_id == "qui":
        # qui n'est pas une image LinuxServer : ni PUID/PGID ni UMASK. Il decouvre
        # ses instances qBittorrent par sa propre interface, on ne fait que lui
        # donner un port et un dossier de donnees.
        block["environment"] = {"TZ": cfg.timezone, "QUI__HOST": "0.0.0.0"}
        block["volumes"] = [f"${{CONFIG_ROOT}}/{spec.config_dir}:/config"]
        block["depends_on"] = ["qbittorrent"]
    elif service_id == "recyclarr":
        # Recyclarr n'expose rien et ne touche pas aux medias : il parle aux API
        # des *arr. Depuis 9.2.0, `recyclarr-server` exige RECYCLARR_API_KEY au
        # demarrage et a retire la variable CRON_SCHEDULE.
        recyclarr_env = {"TZ": cfg.timezone}
        if inst.secret_key:
            recyclarr_env["RECYCLARR_API_KEY"] = "${RECYCLARR_SECRET_KEY}"
        elif inst.api_key:
            recyclarr_env["RECYCLARR_API_KEY"] = "${RECYCLARR_API_KEY}"
        block["environment"] = recyclarr_env
        block["volumes"] = [f"${{CONFIG_ROOT}}/{spec.config_dir}:/config"]
        # Son image tourne en 1000:1000 EN DUR et ne lit pas PUID : sans `user`,
        # elle ne peut pas ecrire dans un dossier qui n'est pas a elle (voir
        # layout.SANS_PUID). Sans interface web, elle n'a aucun moyen de le
        # dire : la panne se lisait seulement dans une synchronisation en echec.
        block["user"] = f"{cfg.puid}:{cfg.pgid}"
    elif service_id == "cross-seed":
        block["command"] = ["daemon"]
        block["environment"] = {"TZ": cfg.timezone}
        block["volumes"] = [
            f"${{CONFIG_ROOT}}/{spec.config_dir}:/config",
            "${DATA_ROOT}:/data",
        ]
        block["user"] = f"{cfg.puid}:{cfg.pgid}"
        deps = [
            sid
            for sid in catalog.TORRENT_CLIENTS
            if cfg.enabled(sid) and not cfg.services[sid].adopted
        ]
        if deps:
            block["depends_on"] = deps
    elif service_id == "seerr":
        # Ni PUID ni PGID, ni acces aux medias : Seerr ne touche AUCUN fichier.
        # Il transmet des demandes aux *arr, qui telechargent.
        block["environment"] = {"TZ": cfg.timezone, "LOG_LEVEL": "info"}
        block["volumes"] = [f"${{CONFIG_ROOT}}/{spec.config_dir}:/app/config"]
        # Son image ignore PUID/PGID et tourne en `node` (UID 1000) : sans
        # `user`, elle ne peut pas ecrire dans un dossier qui n'est pas a elle
        # (voir layout.SANS_PUID).
        block["user"] = f"{cfg.puid}:{cfg.pgid}"
    elif service_id == "wizarr":
        # Image Python Alpine : ni PUID/PGID ni acces aux medias. Sa base SQLite
        # vit dans /data/database.
        block["environment"] = {"TZ": cfg.timezone}
        block["volumes"] = [f"${{CONFIG_ROOT}}/{spec.config_dir}:/data/database"]
    elif service_id == "sabnzbd":
        block["environment"] = {
            "PUID": str(cfg.puid),
            "PGID": str(cfg.pgid),
            "TZ": cfg.timezone,
            "UMASK": cfg.umask,
        }
        block["volumes"] = [
            f"${{CONFIG_ROOT}}/{spec.config_dir}:/config",
            # `/data` ENTIER, comme les clients torrent : c'est ce qui rend les
            # liens physiques possibles entre le telechargement et la
            # mediatheque. Monter seulement `/data/usenet` obligerait chaque
            # import a recopier le fichier.
            "${DATA_ROOT}:/data",
        ]
    elif service_id == "droppedneedle":
        block["environment"] = {
            "PUID": str(cfg.puid),
            "PGID": str(cfg.pgid),
            "TZ": cfg.timezone,
        }
        block["volumes"] = [
            f"${{CONFIG_ROOT}}/{spec.config_dir}/config:/app/config",
            # `/app/cache` PORTE LA BASE, et rien ne le dit. La table
            # `auth_users` vit dans `/app/cache/library.db` : sans ce montage,
            # toute recreation du conteneur efface le compte administrateur, les
            # reglages du client de telechargement et la bibliotheque entiere.
            # Constate en vrai — l'accueil reussissait, puis la connexion avec
            # les identifiants annonces repondait 401 apres un simple
            # redemarrage. Le compose amont ne monte que /app/config.
            # `/data` ENTIER, comme SABnzbd. C'est ce qui fait que DroppedNeedle
            # voit les telechargements termines exactement la ou SABnzbd les
            # depose : son champ `downloads_mount` n'a alors rien a remapper, et
            # l'import lie le fichier au lieu de le recopier.
            "${DATA_ROOT}:/data",
        ]
    elif service_id == "audiobookshelf":
        # Ni PUID ni PGID : ce n'est pas une image LinuxServer.
        block["environment"] = {"TZ": cfg.timezone}
        block["volumes"] = [
            f"${{CONFIG_ROOT}}/{spec.config_dir}/config:/config",
            # `/metadata` est un SECOND volume, distinct de la configuration :
            # il porte les couvertures et les donnees extraites. Le confondre
            # avec /config gonfle les sauvegardes de plusieurs centaines de Mo
            # pour rien.
            f"${{CONFIG_ROOT}}/{spec.config_dir}/metadata:/metadata",
            # Les deux bibliotheques qu'il pilote, montees a l'endroit ou le
            # cablage ira les declarer. En LECTURE SEULE : Audiobookshelf lit,
            # il n'organise pas.
            f"${{DATA_ROOT}}/{cfg.storage.media_dir}/{_lib_subdir(cfg, 'books')}:/books:ro",
            f"${{DATA_ROOT}}/{cfg.storage.media_dir}/{_lib_subdir(cfg, 'audiobooks')}:/audiobooks:ro",
        ]
    elif service_id == "shelfmark":
        # Montage unique /data + INGEST_DIR vers la bibliotheque livres :
        # Shelfmark voit les telechargements au meme chemin que les clients
        # et depose directement dans /data/media/books (hardlinks preserves).
        block["environment"] = {
            "PUID": str(cfg.puid),
            "PGID": str(cfg.pgid),
            "TZ": cfg.timezone,
            "INGEST_DIR": f"/data/{cfg.storage.media_dir}/{_lib_subdir(cfg, 'books')}",
        }
        block["volumes"] = [
            f"${{CONFIG_ROOT}}/{spec.config_dir}:/config",
            "${DATA_ROOT}:/data",
        ]
    elif service_id == "shelfarr-libation":
        # Compagnon officiel Shelfarr pour la sauvegarde Audible. Il ne publie
        # aucun port hote : Shelfarr est son seul client, sur le reseau Compose.
        # Les trois volumes nommes sont ajoutes plus bas depuis le catalogue.
        block["environment"] = {
            "PUID": str(cfg.puid),
            "PGID": str(cfg.pgid),
            "CHOWN_ON_START": "auto",
            "TZ": cfg.timezone,
            "LIBATION_FILES_DIR": "/config",
            "LIBATION_BOOKS_DIR": "/data",
            "LIBATION_IN_PROGRESS_DIR": "/config/in-progress",
            "COMPANION_STATE_DIR": "/config/shelfarr-companion",
            "COMPANION_TOKEN_FILE": "/control/token",
            "COMPANION_MAX_ACTIVE_JOBS": "500",
            "COMPANION_MAX_TERMINAL_JOBS": "5000",
            "COMPANION_TERMINAL_JOB_RETENTION_DAYS": "30",
            "ASPNETCORE_URLS": "http://0.0.0.0:8080",
        }
        block["volumes"] = []
        block["expose"] = ["8080"]
        block["healthcheck"] = {
            "test": ["CMD", "/companion/Shelfarr.Libation.Companion", "--healthcheck"],
            "interval": "30s",
            "timeout": "10s",
            "retries": 3,
            "start_period": "40s",
        }
    elif service_id == "shelfarr":
        # Le compose officiel utilise le meme UID/GID pour Shelfarr et son
        # compagnon : le jeton partage est volontairement en mode 0600.
        block["environment"] = {
            "SOLID_QUEUE_IN_PUMA": "1",
            "SHELFARR_LIBATION_URL": "http://shelfarr-libation:8080",
            "SHELFARR_LIBATION_TOKEN_FILE": "/run/shelfarr-libation/token",
            "SHELFARR_LIBATION_IMPORT_ROOT": "/imports/libation",
            "PUID": str(cfg.puid),
            "PGID": str(cfg.pgid),
            "CHOWN_ON_START": "auto",
            "TZ": cfg.timezone,
        }
        block["volumes"] = [
            f"${{CONFIG_ROOT}}/{spec.config_dir}:/rails/storage",
            # Tous les clients PlugArr voient les fichiers sous /data. Shelfarr
            # recoit le meme chemin, ce qui evite un remappage et conserve les
            # liens physiques lors du rangement.
            "${DATA_ROOT}:/data",
            # Alias du compose amont : les installations ou reglages importes
            # qui attendent /downloads continuent de fonctionner.
            "${DATA_ROOT}:/downloads",
            f"${{DATA_ROOT}}/{cfg.storage.media_dir}/{_lib_subdir(cfg, 'books')}:/ebooks",
            f"${{DATA_ROOT}}/{cfg.storage.media_dir}/{_lib_subdir(cfg, 'audiobooks')}:/audiobooks",
            "shelfarr-libation-books:/imports/libation:ro",
            "shelfarr-libation-control:/run/shelfarr-libation:ro",
        ]
        block["healthcheck"] = {
            "test": ["CMD", "curl", "-f", "http://localhost:80/up"],
            "interval": "30s",
            "timeout": "10s",
            "retries": 3,
            "start_period": "40s",
        }
    elif service_id == "notifiarr":
        block["hostname"] = "notifiarr"
        block["environment"] = {
            "TZ": cfg.timezone,
            "DN_BIND_ADDR": f"0.0.0.0:{spec.internal_port}",
            "DN_UI_PASSWORD": "${NOTIFIARR_USER}:${NOTIFIARR_PASS}",
        }
        block["volumes"] = [f"${{CONFIG_ROOT}}/{spec.config_dir}:/config"]
    elif service_id == "jellystat-postgres":
        block["environment"] = {
            "POSTGRES_USER": "jellystat",
            "POSTGRES_PASSWORD": "${JELLYSTAT_POSTGRES_PASS}",
            "POSTGRES_DB": "jellystat",
            "TZ": cfg.timezone,
        }
        block["volumes"] = []
        block["shm_size"] = "512mb"
        block["healthcheck"] = {
            "test": ["CMD-SHELL", "pg_isready -U jellystat -d jellystat"],
            "interval": "5s",
            "timeout": "3s",
            "retries": 5,
            "start_period": "60s",
        }
    elif service_id == "jellystat":
        block["environment"] = {
            "POSTGRES_USER": "jellystat",
            "POSTGRES_PASSWORD": "${JELLYSTAT_POSTGRES_PASS}",
            "POSTGRES_IP": "jellystat-postgres",
            "POSTGRES_PORT": "5432",
            "POSTGRES_DB": "jellystat",
            "JWT_SECRET": "${JELLYSTAT_SECRET_KEY}",
            "JS_USER": "${JELLYSTAT_USER}",
            "JS_PASSWORD": "${JELLYSTAT_PASS}",
            "TZ": cfg.timezone,
        }
        block["volumes"] = [f"${{CONFIG_ROOT}}/{spec.config_dir}:/app/backend/backup-data"]
    elif service_id == "plex":
        block["environment"] = {
            "PUID": str(cfg.puid),
            "PGID": str(cfg.pgid),
            "TZ": cfg.timezone,
            # VERSION=docker fige Plex sur la version embarquee dans l'image
            # epinglee au lieu de telecharger une mise a jour au demarrage.
            "VERSION": "docker",
            "PLEX_CLAIM": "${PLEX_CLAIM:-}",
        }
        block["volumes"] = [
            f"${{CONFIG_ROOT}}/{spec.config_dir}:/config",
            f"${{DATA_ROOT}}/{cfg.storage.media_dir}:/data/media:ro",
        ]
    elif service_id == "tautulli":
        block["environment"] = {
            "PUID": str(cfg.puid),
            "PGID": str(cfg.pgid),
            "TZ": cfg.timezone,
        }
        block["volumes"] = [f"${{CONFIG_ROOT}}/{spec.config_dir}:/config"]
    elif service_id == "tracearr":
        block["shm_size"] = "512mb"
        block["ulimits"] = {"nofile": {"soft": 65536, "hard": 65536}}
        block["environment"] = {
            "TZ": cfg.timezone,
            "LOG_LEVEL": "info",
            "JWT_SECRET": "${TRACEARR_SECRET_KEY}",
        }
        block["volumes"] = []
    elif service_id == "silo-postgres":
        # `POSTGRES_PASSWORD` vient du .env comme tout secret genere. Le
        # healthcheck n'est pas decoratif : Silo refuse de demarrer si sa base
        # n'a pas fini son initialisation, et `depends_on` s'appuie dessus.
        block["environment"] = {
            "POSTGRES_USER": "silo",
            "POSTGRES_PASSWORD": "${SILO_POSTGRES_PASS}",
            "POSTGRES_DB": "silo",
            "TZ": cfg.timezone,
        }
        # VOLUME DOCKER NOMME, pas un montage vers le disque de l'hote. C'est
        # le seul point du catalogue ou nous nous ecartons de la convention
        # « tout sous CONFIG_ROOT », et la mesure ne laisse pas le choix :
        #
        #   base vide, meme image, meme machine, Docker Desktop / Windows
        #   montage vers un dossier de l'hote -> migrations appliquees en 2935 s
        #   volume Docker nomme              -> les memes migrations en 5 s
        #
        # Silo enchaine des milliers de petites ecritures synchrones pendant ses
        # migrations ; chacune traverse la couche de partage de fichiers de
        # Docker Desktop. Le premier essai reel a expire au bout de 300 s alors
        # que PostgreSQL fonctionnait parfaitement : il etait simplement 590
        # fois plus lent. Une base de donnees n'a de toute facon rien a faire
        # dans un dossier que l'utilisateur ouvre et sauvegarde a la main.
        block["volumes"] = []
        block["healthcheck"] = {
            "test": ["CMD-SHELL", "pg_isready -U silo"],
            "interval": "5s",
            "timeout": "3s",
            "retries": 5,
            # `start_period` est ABSENT du compose amont, et c'est un piege.
            # Au tout premier demarrage `initdb` cree la base, ce qui depassait
            # les 25 s que 5 essais de 5 s accordent. Compose declarait alors le
            # conteneur malade et REFUSAIT de demarrer Silo, pendant que le
            # journal disait « database system is ready to accept connections ».
            # Le volume nomme a rendu ce cas rare, il ne l'a pas rendu
            # impossible : une machine chargee reste plus lente qu'une machine
            # au repos. On garde la marge, elle ne coute rien quand tout va
            # bien — la sonde repond des que la base repond.
            "start_period": "90s",
        }
        # pgvector construit ses index en memoire partagee. 8 Go est le defaut
        # du projet ; nous restons modestes, une stack media n'est pas un
        # entrepot de donnees et la valeur se releve dans le compose.
        block["shm_size"] = "1gb"
        block["command"] = ["postgres", "-c", "listen_addresses=*"]
    elif service_id == "silo-redis":
        block["environment"] = {"TZ": cfg.timezone}
        block["volumes"] = [f"${{CONFIG_ROOT}}/{spec.config_dir}:/data"]
        block["healthcheck"] = {
            "test": ["CMD", "redis-cli", "ping"],
            "interval": "5s",
            "timeout": "3s",
            "retries": 5,
            "start_period": "30s",
        }
    elif service_id == "silo":
        block["stop_grace_period"] = "2m"
        block["environment"] = {
            "MODE": "integrated",
            # Les ports INTERNES ne bougent jamais. Le decalage se fait cote
            # hote, ce que le projet prevoit explicitement.
            "PORT": "8080",
            "JF_PORT": "8096",
            # L'image omnibus execute Silo sous PUID:PGID et laisse PostgreSQL
            # et Redis internes desactives des que DATABASE_URL et REDIS_URL
            # sont definis (docker-compose.advanced.yml amont).
            "PUID": str(cfg.puid),
            "PGID": str(cfg.pgid),
            # Sans elle, le serveur refuse de demarrer. Sa PERTE rend les
            # secrets chiffres irrecuperables : elle est donc generee une fois,
            # conservee dans le .env, et signalee a l'utilisateur.
            "SECRET_KEY": "${SILO_SECRET_KEY}",
            "DATABASE_URL": (
                "postgres://silo:${SILO_POSTGRES_PASS}@silo-postgres:5432/silo?sslmode=disable"
            ),
            "REDIS_URL": "redis://silo-redis:6379",
            "SILO_PLUGIN_CACHE_DIR": "/var/lib/silo/plugins",
            "TZ": cfg.timezone,
        }
        block["volumes"] = [
            f"${{CONFIG_ROOT}}/{spec.config_dir}/plugins:/var/lib/silo/plugins",
            f"${{CONFIG_ROOT}}/{spec.config_dir}/artwork:/var/lib/silo/artwork",
            f"${{CONFIG_ROOT}}/{spec.config_dir}/compat:/var/lib/silo/compat",
            f"${{CONFIG_ROOT}}/{spec.config_dir}/transcode:/tmp/silo-transcode",
            f"${{CONFIG_ROOT}}/{spec.config_dir}/download-artifacts:/tmp/silo-download-artifacts",
            # LECTURE SEULE. Silo lit les medias, il ne les organise pas : ce
            # sont les *arr qui ecrivent. Le montage en lecture seule rend la
            # cohabitation sure plutot que simplement probable.
            f"${{DATA_ROOT}}/{cfg.storage.media_dir}:/mnt/media:ro",
        ]
    elif service_id == "qbittorrent" and cfg.qbittorrent_ui == "vuetorrent":
        # Le mod est telecharge par le conteneur a chaque creation. `/modcache`
        # en volume n'est pas un confort : mesure le 2026-09-19, un conteneur
        # recree sans Internet et sans ce cache saute le mod, et qBittorrent,
        # ne trouvant plus /vuetorrent, reecrit `AlternativeUIEnabled=false`.
        # VueTorrent etait alors perdu pour de bon, meme le reseau revenu. Avec
        # le cache, le mod est repris hors ligne et le reglage reste intact.
        block["environment"]["DOCKER_MODS"] = catalog.VUETORRENT_MOD
        block["volumes"].append(f"${{CONFIG_ROOT}}/{spec.config_dir}/modcache:/modcache")
    elif service_id == "autobrr":
        # autobrr n'a pas besoin de /data : il ne touche pas aux fichiers, il
        # pousse des sorties vers les applications.
        block["volumes"] = [f"${{CONFIG_ROOT}}/{spec.config_dir}:/config"]

    for nom, chemin in spec.named_volumes:
        block.setdefault("volumes", []).insert(0, f"{nom}:{chemin}")

    if cfg.vpn.protects(service_id):
        # Forme VPN : le client perd son reseau et ses ports. Gluetun les porte.
        block.pop("networks", None)
        block["network_mode"] = "service:gluetun"
        block["depends_on"] = {"gluetun": {"condition": "service_healthy"}}
    elif spec.internal_port:
        block["ports"] = [f"{inst.host_port}:{spec.internal_port}"]

    # Un service peut en publier plusieurs. Silo expose son interface, une API
    # compatible Jellyfin et une API compatible Audiobookshelf : trois portes
    # differentes sur le meme conteneur.
    for interne, hote in sorted(inst.extra_ports.items()):
        block.setdefault("ports", []).append(f"{hote}:{interne}")

    if spec.depends_on_healthy:
        # SAIN, pas seulement demarre. Silo refuse de demarrer si sa base n'a
        # pas fini son initialisation, et un `depends_on` nu ne l'attend pas.
        block["depends_on"] = {
            dep: {"condition": "service_healthy"}
            for dep in spec.depends_on_healthy
            if cfg.enabled(dep)
        }

    if service_id in ("jellyfin", "plex") and cfg.gpu_accel:
        if cfg.gpu_accel in ("intel", "amd"):
            devices = block.setdefault("devices", [])
            if "/dev/dri:/dev/dri" not in devices:
                devices.append("/dev/dri:/dev/dri")
        elif cfg.gpu_accel == "nvidia":
            env = block.setdefault("environment", {})
            env["NVIDIA_VISIBLE_DEVICES"] = "all"
            env["NVIDIA_DRIVER_CAPABILITIES"] = "compute,video,utility"
            block["deploy"] = {
                "resources": {
                    "reservations": {
                        "devices": [
                            {
                                "driver": "nvidia",
                                "count": 1,
                                "capabilities": ["gpu"],
                            }
                        ]
                    }
                }
            }

    return block


def detect_gpu_hints() -> dict[str, bool]:
    """Indice leger de disponibilite GPU sur l'hote courant."""
    has_dri = Path("/dev/dri").is_dir() if os.name == "posix" else False
    has_nvidia = shutil.which("nvidia-smi") is not None
    return {"dri": has_dri, "nvidia": has_nvidia}


def build_compose(cfg: StackConfig) -> dict:
    services = {sid: _service_block(cfg, sid) for sid in catalog.STARTUP_ORDER if cfg.enabled(sid)}
    if not services:
        raise ValueError(t("aucun service selectionne"))
    if cfg.vpn.enabled:
        gaps = cfg.vpn.missing()
        if gaps:
            raise ValueError("VPN active mais incomplet : il manque " + ", ".join(gaps))
        if not any(cfg.enabled(sid) and cfg.vpn.protects(sid) for sid in catalog.DOWNLOAD_CLIENTS):
            raise ValueError("VPN active mais aucun client selectionne ne doit l'utiliser")
        services = {"gluetun": _gluetun_block(cfg), **services}
    if cfg.veille_enabled:
        # En dernier : elle regarde les autres, rien ne depend d'elle.
        if cfg.veille_socket:
            services["docker-proxy"] = _socket_proxy_block(cfg)
        services["veille"] = _veille_block(cfg)
    if cfg.console_enabled:
        services["console"] = _console_block(cfg)
    reseaux: dict[str, Any] = {NETWORK_NAME: {"driver": "bridge"}}
    if cfg.veille_enabled and cfg.veille_socket:
        # `internal` : aucune route vers l'exterieur. Le proxy n'a rien a
        # joindre, et personne hors de ce reseau ne le joint.
        reseaux[DOCKER_NETWORK] = {"driver": "bridge", "internal": True}
    doc: dict[str, Any] = {
        "name": cfg.project_name,
        "services": services,
        "networks": reseaux,
    }
    # Les volumes nommes, deduits du catalogue. Compose prefixe leur nom par
    # celui du projet : deux installations ne se marchent pas dessus.
    # `plugarr uninstall --remove-config` les emporte ; sans l'option ils
    # survivent a un `down`, ce qui est le comportement voulu pour une base.
    # `gluetun` est bati a part et n'entre pas au catalogue : l'interroger ici
    # levait « service inconnu: 'gluetun' » des qu'un VPN etait actif.
    nommes = {
        nom: {}
        for sid in services
        if sid in catalog.CATALOG
        for nom, _chemin in catalog.get(sid).named_volumes
    }
    if nommes:
        doc["volumes"] = nommes
    return doc


def render_compose(cfg: StackConfig) -> str:
    return _entete() + yaml.safe_dump(
        build_compose(cfg), sort_keys=False, default_flow_style=False, width=100
    )


def render_stack(cfg: StackConfig) -> str:
    """Rend la source de verite sans l'ecrire sur la machine courante."""
    return _entete().replace("docker-compose.yml", "stack.yml") + yaml.safe_dump(
        cfg.model_dump(mode="json"), sort_keys=False, allow_unicode=True
    )


def _env_value(value: object) -> str:
    """Valeur de .env, protegee par des apostrophes.

    Les mots de passe generes contiennent des caracteres speciaux. Sans
    apostrophes, Compose interpreterait certains d'entre eux, et un `.env` parfois
    source par un script y verrait des metacaracteres. Les apostrophes empechent
    aussi l'interpolation, ce qui est exactement ce qu'on veut pour un secret.

    L'apostrophe elle-meme est exclue de l'alphabet des mots de passe ; on la
    neutralise malgre tout, au cas ou une valeur viendrait d'ailleurs.
    """
    text = str(value)
    return "'" + text.replace("'", "'\\''") + "'"


def render_env(cfg: StackConfig, project_dir: str | Path = "") -> str:
    lines = [
        t("# Genere par plugarr. Contient des secrets : ne JAMAIS commiter."),
        f"COMPOSE_PROJECT_NAME={_env_value(cfg.project_name)}",
        # Les chemins aussi : un dossier contenant une espace est parfaitement
        # ordinaire sous Windows comme sur un NAS.
        f"CONFIG_ROOT={_env_value(cfg.config_root)}",
        f"DATA_ROOT={_env_value(cfg.data_root)}",
        f"PUID={_env_value(cfg.puid)}",
        f"PGID={_env_value(cfg.pgid)}",
        f"TZ={_env_value(cfg.timezone)}",
        f"UMASK={_env_value(cfg.umask)}",
        # Le repertoire du projet, pour la console en conteneur : elle le monte
        # a SON chemin de l'hote, parce que le compose qu'elle lance porte des
        # chemins de l'hote et qu'il est execute par le demon de l'hote.
        *([f"PROJECT_DIR={_env_value(Path(project_dir).resolve())}"] if project_dir else []),
        "",
        t("# Cles API pre-semees - utilisees par le cablage automatique."),
    ]
    pilote = flood_client(cfg)
    if pilote is not None:
        # Flood recoit le mot de passe du client qu'il pilote. Il etait ecrit en
        # clair dans le compose, dernier secret a y rester.
        lines.append(f"FLOOD_CLIENT_PASS={_env_value(cfg.services[pilote].password or '')}")
    if cfg.vpn.enabled:
        # Le compose ne porte plus que le NOM de ces variables.
        if cfg.vpn.vpn_type == "wireguard":
            lines.append(f"VPN_WIREGUARD_KEY={_env_value(cfg.vpn.wireguard_private_key)}")
        else:
            lines.append(f"VPN_OPENVPN_USER={_env_value(cfg.vpn.openvpn_user)}")
            lines.append(f"VPN_OPENVPN_PASS={_env_value(cfg.vpn.openvpn_password)}")
    if cfg.plex_claim:
        lines.append(f"PLEX_CLAIM={_env_value(cfg.plex_claim)}")
    for sid in catalog.STARTUP_ORDER:
        inst = cfg.services.get(sid)
        if inst is None:
            continue
        # Un identifiant de service peut contenir un tiret (`silo-postgres`) ;
        # un nom de variable d'environnement, non.
        up = sid.upper().replace("-", "_")
        if inst.secret_key:
            lines.append(f"{up}_SECRET_KEY={_env_value(inst.secret_key)}")
        if inst.api_key:
            lines.append(f"{up}_API_KEY={_env_value(inst.api_key)}")
        if inst.username:
            lines.append(f"{up}_USER={_env_value(inst.username)}")
        if inst.password:
            lines.append(f"{up}_PASS={_env_value(inst.password)}")
    return "\n".join(lines) + "\n"


#: Ce que plugarr depose a cote de ses artefacts. Il n'ecrase jamais un
#: .gitignore existant : le repertoire peut etre celui de quelqu'un d'autre.
#: L'en-tete est traduit a l'ecriture ; la liste, elle, ne se traduit pas.
_GITIGNORE_ENTETE = (
    "# Ecrit par plugarr. Ces fichiers contiennent vos mots de passe, vos "
    "cles API\n"
    "# et, si le VPN est active, votre cle privee WireGuard. Ne les "
    "commitez pas.\n"
)

_GITIGNORE = """.env
stack.yml
stack.yml.*
.*.tmp
docker-compose.yml
acces-plugarr.html
plugarr.log
.plugarr-maintenance.json
.plugarr-maintenance.tmp
.plugarr-remote/
backups/
"""

#: Combien de `stack.yml` precedents sont gardes a cote du courant.
#:
#: Douze, et le chiffre vient d'une mesure, pas d'une intuition. Une SEULE
#: installation reelle sur une pile de cinq services a consomme QUATRE entrees :
#: `write_artifacts` est appele trois fois par `install` — avant le pre-semis,
#: apres l'adoption des cles API, apres le cablage — puis une fois de plus par
#: `wire`, et chaque passage ecrit un contenu different.
#:
#: A cinq, deux installations ratees de suite chassaient donc le mot de passe
#: qui, lui, fonctionnait : exactement ce que cet historique existe pour
#: empecher. Douze couvre trois installations completes.
HISTORIQUE = 12


def historique(project_dir: Path) -> list[Path]:
    """Les `stack.yml` precedents, du plus recent au plus ancien."""
    return [
        chemin
        for chemin in (Path(project_dir) / f"stack.yml.{n}" for n in range(1, HISTORIQUE + 1))
        if chemin.is_file()
    ]


def _historiser(stack_path: Path) -> None:
    """Decale stack.yml vers stack.yml.1, .1 vers .2, et ainsi de suite.

    **Pourquoi cela existe.** `write_artifacts` est appele AVANT que le cablage
    n'ait prouve quoi que ce soit — trois fois par installation, dont une avant
    meme le `docker compose up`. Le `stack.yml` ecrase portait le seul
    exemplaire en clair des mots de passe de Jellyfin, autobrr et qui, qui n'en
    gardent qu'un hachage. Une installation qui echouait detruisait donc le mot
    de passe qui, lui, fonctionnait — sans retour possible.

    Constate sur une installation reelle : un compte Jellyfin cree le 4
    septembre, un `stack.yml` reecrit les jours suivants, et plus aucun moyen
    d'entrer dans Jellyfin autrement qu'en effacant sa configuration.

    Un fichier identique au dernier garde n'est pas historise : sans cela,
    `plugarr generate` lance trois fois de suite chasserait les cinq versions
    utiles avec cinq copies de la meme.
    """
    if not stack_path.is_file():
        return
    try:
        actuel = stack_path.read_bytes()
    except OSError:
        return

    premier = stack_path.with_suffix(stack_path.suffix + ".1")
    if premier.is_file():
        try:
            if premier.read_bytes() == actuel:
                return
        except OSError:
            pass

    for rang in range(HISTORIQUE - 1, 0, -1):
        source = stack_path.parent / f"{stack_path.name}.{rang}"
        cible = stack_path.parent / f"{stack_path.name}.{rang + 1}"
        if not source.is_file():
            continue
        try:
            cible.unlink(missing_ok=True)
            source.rename(cible)
        except OSError:
            # Un fichier verrouille ne doit pas empecher l'installation : on
            # perd une entree d'historique, pas la configuration courante.
            continue
    try:
        premier.write_bytes(actuel)
        _restrict(premier)
    except OSError:
        return


def write_artifacts(cfg: StackConfig, target_dir: Path) -> list[Path]:
    """Ecrit docker-compose.yml, .env et stack.yml. Renvoie les chemins ecrits."""
    target_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    compose_path = target_dir / "docker-compose.yml"
    _ecrire_atomique(compose_path, render_compose(cfg))
    written.append(compose_path)

    env_path = target_dir / ".env"
    _ecrire_atomique(env_path, render_env(cfg, target_dir), secret=True)
    written.append(env_path)

    stack_path = target_dir / "stack.yml"
    # L'historique AVANT l'ecriture : c'est le fichier sur le point d'etre
    # ecrase qu'il faut garder, pas celui qu'on s'apprete a poser.
    _historiser(stack_path)
    _ecrire_atomique(stack_path, render_stack(cfg), secret=True)
    written.append(stack_path)

    # Le registre note OU vit cette installation. Sans lui, `stack.yml` n'est
    # cherche que dans le repertoire courant : lancer l'executable depuis un
    # autre dossier repartait de zero en silence, avec des mots de passe neufs
    # que les services refusaient ensuite.
    registre.enregistrer(target_dir, cfg.config_root, cfg.project_name)

    # plugarr annonce a l'utilisateur, en fin d'installation et sur la page
    # d'acces, que ses identifiants sont « deja dans .gitignore ». C'etait faux :
    # aucun .gitignore n'etait ecrit. Trois des fichiers ci-dessus contiennent
    # des secrets en clair — .env les porte tous, stack.yml les repete, et
    # docker-compose.yml porte la cle WireGuard. Une promesse tenue vaut mieux
    # qu'une promesse repetee.
    gitignore = target_dir / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text(t(_GITIGNORE_ENTETE) + _GITIGNORE, encoding="utf-8")
        written.append(gitignore)

    # Le script de synchronisation du port entrant. Il va dans CONFIG_ROOT et non
    # a cote du compose : c'est le seul dossier que Gluetun monte deja, et lui en
    # monter un second pour un fichier serait un mecanisme de plus a expliquer.
    if port_sync_clients(cfg):
        gluetun_dir = Path(cfg.config_root) / "gluetun"
        gluetun_dir.mkdir(parents=True, exist_ok=True)
        script = gluetun_dir / PORT_SYNC
        script.write_text(render_port_sync(cfg), encoding="utf-8", newline="\n")
        # Le conteneur le lance par `sh script`, donc le bit d'execution n'est pas
        # requis. On le pose quand meme, pour qui l'essaierait a la main.
        try:
            script.chmod(0o755)
        except (OSError, NotImplementedError):
            pass
        written.append(script)

    # En dernier, une fois tout ecrit : sous root, ces fichiers reviennent a
    # l'utilisateur de la pile, sinon `plugarr` sans `sudo` ne peut plus les
    # lire.
    _rendre_les_artefacts(written, target_dir, cfg)
    return written


def _ecrire_atomique(path: Path, contenu: str, *, secret: bool = False) -> None:
    """Remplace `path` d'un seul coup, sans jamais le laisser tronque.

    `write_text` vide d'abord le fichier : un arret en pleine ecriture laissait un
    `stack.yml` incomplet, et un `.env` neuf restait lisible par tous jusqu'au
    `chmod` qui suivait. Un secret nait donc en 600. Le reste garde les droits de
    `write_text` : ceux du fichier existant, sinon l'umask.
    """
    # Resolu pour qu'un lien symbolique reste un lien : on remplace ce qu'il vise.
    cible = path.resolve()
    temporaire = cible.with_name(f".{cible.name}.{secrets.token_hex(4)}.tmp")
    # O_EXCL : un nom deja pris, lien symbolique compris, echoue au lieu d'etre suivi.
    descripteur = os.open(
        temporaire, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600 if secret else 0o666
    )
    try:
        with os.fdopen(descripteur, "w", encoding="utf-8") as flux:
            flux.write(contenu)
            flux.flush()
            os.fsync(flux.fileno())
        if secret:
            _restrict(temporaire)
        elif cible.exists():
            shutil.copymode(cible, temporaire)
        os.replace(temporaire, cible)
    finally:
        temporaire.unlink(missing_ok=True)


def _restrict(path: Path) -> None:
    """chmod 600. Sans effet utile sur Windows, silencieux plutot que bruyant."""
    try:
        path.chmod(0o600)
    except (OSError, NotImplementedError):
        pass


def _rendre_les_artefacts(chemins: list[Path], dossier: Path, cfg: StackConfig) -> None:
    """Sous root, les artefacts reviennent a l'utilisateur de la pile.

    `stack.yml` et `.env` sont en 600 : ecrits par root, ils deviennent
    illisibles a leur proprietaire legitime, et `plugarr` lance sans `sudo`
    s'arrete sur un PermissionError. L'utilisateur est alors condamne a `sudo`
    pour toujours, y compris pour regarder l'etat de ses services.

    Le cas n'est pas theorique : c'est le chemin normal sur un NAS, ou
    `/volume1` appartient a root et ou la creation des dossiers EXIGE `sudo`.
    Remonte le 2026-09-20 par un membre, a qui il avait fallu dicter un `chown`
    a la main.

    Seuls les fichiers ecrits changent de main, et le dossier lui-meme : le
    repertoire de projet peut contenir autre chose, qui ne nous regarde pas.
    """
    if not layout._est_root():
        return
    for chemin in [dossier, *chemins]:
        try:
            os.chown(chemin, cfg.puid, cfg.pgid, follow_symlinks=False)
        except (OSError, AttributeError):
            pass
