"""Catalogue anglais, indexe sur la phrase francaise.

Ecrit a la main, verifie mecaniquement : `scripts/audit_traductions.py` echoue
si une phrase affichable n'a pas d'entree ici, **et** si une entree ne
correspond a aucune phrase du code. Les deux sens comptent — une entree morte
signale une phrase supprimee du code et oubliee ici, c'est-a-dire un catalogue
qui commence a mentir.

Le fichier est volontairement plat et sans logique : c'est une table de
correspondance, elle doit se relire en diagonale.

Les balises de mise en forme (`[b]`, `[dim]`, `[/green]`) sont celles de Rich.
Elles doivent etre reportees telles quelles : une balise ouverte et jamais
fermee s'affiche en clair au milieu du texte.
"""

from __future__ import annotations

EN: dict[str, str] = {
    # -- navigation et socle --------------------------------------------------
    "Retour": "Back",
    "Quitter": "Quit",
    "Continuer": "Continue",
    "Commencer": "Start",
    "Passer": "Skip",
    "Terminer": "Finish",
    "Fermer": "Close",
    "Restaurer": "Restore",
    "ECHEC": "FAILED",
    # -- accueil --------------------------------------------------------------
    "Deploie ET cable une stack media complete": (
        "Deploys AND wires a complete media stack"
    ),
    "Cet assistant va deployer les services que vous choisissez, puis "
    "[b]les cabler entre eux[/b] : cles API echangees, indexeurs synchronises, "
    "dossiers racine crees, bibliotheques scannees.\n\n"
    "Rien n'est ecrit avant l'ecran de recapitulatif.": (
        "This wizard will deploy the services you choose, then "
        "[b]wire them together[/b]: API keys exchanged, indexers synced, root "
        "folders created, libraries scanned.\n\n"
        "Nothing is written before the summary screen."
    ),
    "Langue de PlugArr": "PlugArr language",
    "Restaurer une sauvegarde": "Restore a backup",
    "Diagnostic impossible": "Diagnostic failed",
    "Observé dans Docker et les fichiers locaux": "Observed in Docker and local files",
    "candidat à vérifier": "candidate to verify",
    "Vérifié via API": "Verified via API",
    "Incompatible avec l'adoption actuelle": "Incompatible with current adoption",
    "Indéterminé ou à vérifier": "Indeterminate or to verify",
    "{nombre} étape(s) sélectionnée(s) ; aucun conteneur ne sera recréé. Les autres étapes exigent --only.": "{nombre} selected step(s); no container will be recreated. Other steps require --only.",
    "Écrire {chemin} puis appliquer uniquement ces {nombre} étape(s) sur les réglages existants ?": "Write {chemin} and apply only these {nombre} step(s) to existing settings?",
    "aucun montage visible": "no visible mount",
    "aucun réseau nommé observé": "no named network observed",
    "{service} ({conteneur}) : image {image} (version applicative non déduite du tag), port hôte {port}{adresse}, état {etat}, montages {montages}, mode réseau {mode}, réseaux {reseaux}{partage}.": "{service} ({conteneur}): image {image} (application version cannot be inferred from tag), host port {port}{adresse}, state {etat}, mounts {montages}, network mode {mode}, networks {reseaux}{partage}.",
    " sur {ip}": " on {ip}",
    "actif": "running",
    "arrêté": "stopped",
    ", espace réseau de {conteneur}": ", shares network namespace with {conteneur}",
    "{conteneur} : déjà géré par PlugArr, exclu de l'adoption.": "{conteneur}: already managed by PlugArr; excluded from adoption.",
    "conteneur arrêté": "stopped container",
    "port ou clé API manquant": "missing port or API key",
    "{conteneur} : adoption bloquée : {raison}.": "{conteneur}: adoption blocked: {raison}.",
    "{conteneur} : port publié sur la boucle locale ; accès via l'adresse LAN à vérifier.": "{conteneur}: port bound to loopback; access through the LAN address needs checking.",
    "{conteneur} : topologie Docker observée ; tunnel VPN et sortie effective non vérifiés.": "{conteneur}: Docker topology observed; VPN tunnel and actual egress unverified.",
    "{conteneur} : version et accès applicatif non vérifiés via API.": "{conteneur}: application version and API access unverified.",
    "{service} ({conteneur}) : API accessible avec la clé lue, version {version}.": "{service} ({conteneur}): API reachable with the read key, version {version}.",
    "{service} ({conteneur}) : API ou version non vérifiable ; adoption bloquée.": "{service} ({conteneur}): API or version could not be verified; adoption blocked.",
    "{service} : plusieurs instances ({conteneurs}) ; --pick requis.": "{service}: multiple instances ({conteneurs}); --pick required.",
    "Liaison {etape} : proposée, état réel non vérifié avant le câblage.": "Link {etape}: proposed; actual state unverified before wiring.",
    "{etape} : entrée présente dans l'API source ; connexion non testée.": "{etape}: record present in source API; connection not tested.",
    "{etape} : aucune entrée de ce nom dans l'API source.": "{etape}: no record with this name in the source API.",
    "{etape} : liaison non identifiable (lecture impossible ou nom personnalisé) ; aucune application automatique.": "{etape}: link cannot be identified (read failed or custom name); nothing will be applied automatically.",
    "Montages seuls : chemins actifs, système de fichiers et hardlinks non prouvés.": "Mounts alone do not prove active paths, filesystem or hardlinks.",
    "Passez --dl-user et --dl-pass pour ce client adopte.": "Pass --dl-user and --dl-pass for this adopted client.",
    "{service} : mot de passe absent pour le câblage proposé ; passez --dl-user et --dl-pass.": "{service}: password missing for proposed wiring; pass --dl-user and --dl-pass.",
    "Client adopté : synchronisez son port dans votre propre configuration VPN.": "Adopted client: synchronize its port in your own VPN configuration.",
    "[red]Adoption interrompue : corrigez les API avant le cablage. Aucun fichier n'a ete ecrit.[/red]": "[red]Adoption stopped: fix API access before wiring. No file was written.[/red]",
    "Examiner en lecture seule un echantillon de hardlinks existants.": "Inspect a read-only sample of existing hardlinks.",
    "Hardlinks existants : dossiers torrents/ ou media/ absents ; controle impossible.": "Existing hardlinks: torrents/ or media/ missing; cannot check.",
    "Hardlinks existants : {nombre} correspondance(s) confirmees sur {examines} fichiers examines ; {portee}.": "Existing hardlinks: {nombre} matches confirmed among {examines} inspected files; {portee}.",
    "echantillon partiel": "partial sample",
    "dossiers parcourus entierement": "directories fully scanned",
    "Aucun lien commun trouve : resultat indetermine, pas une preuve que les imports sont casses.": "No shared link found: inconclusive, not proof that imports are broken.",
    # -- restauration ---------------------------------------------------------
    "Restaurer une installation sauvegardee": "Restore a saved installation",
    "Reposez une archive produite par [b]plugarr backup[/b] ou par le bouton "
    "[b]Sauvegarder la configuration[/b] de la page d'administration.\n\n"
    "Elle contient vos services, vos identifiants et tout ce que vous aviez "
    "saisi : indexeurs, profils, bibliotheques. [b]Vos medias ne sont pas "
    "dedans[/b] et ne seront pas touches.": (
        "Restore an archive produced by [b]plugarr backup[/b] or by the "
        "[b]Back up the configuration[/b] button on the admin page.\n\n"
        "It holds your services, your credentials and everything you entered: "
        "indexers, profiles, libraries. [b]Your media is not in it[/b] and will "
        "not be touched."
    ),
    "Fichier de sauvegarde (.zip)": "Backup file (.zip)",
    "Ou reposer la configuration [dim](vide = l'emplacement d'origine)[/dim]": (
        "Where to restore the configuration [dim](empty = its original "
        "location)[/dim]"
    ),
    "Examiner l'archive": "Inspect the archive",
    # -- selection des services ----------------------------------------------
    "Etape 1/3 - Quels services installer ?": "Step 1/3 - Which services to install?",
    "Parcours d’installation": "Installation journey",
    "Films et séries": "Movies and TV shows",
    "Serveur familial": "Family server",
    "Personnalisé": "Custom",
    "Mediatheque": "Media library",
    "Telechargement": "Downloads",
    "Serveur media": "Media server",
    "Interfaces": "Web UIs",
    "[yellow]Selectionnez au moins un service.[/yellow]": (
        "[yellow]Select at least one service.[/yellow]"
    ),
    # -- chemins et plateforme ------------------------------------------------
    "Etape 2/3 - Chemins et plateforme": "Step 2/3 - Paths and platform",
    "Profil de plateforme": "Platform profile",
    "Racine des configurations": "Configuration root",
    "Racine des donnees [dim](montee sur /data dans TOUS les conteneurs)[/dim]": (
        "Data root [dim](mounted on /data in EVERY container)[/dim]"
    ),
    "Identifiant [dim](le meme pour tous les services installes)[/dim]": (
        "Username [dim](the same one for every installed service)[/dim]"
    ),
    "Langue des services installes [dim](Sonarr, Jellyfin... ; celle de PlugArr "
    "se choisit sur l'ecran d'accueil)[/dim]": (
        "Language of the installed services [dim](Sonarr, Jellyfin...; PlugArr's "
        "own language is chosen on the welcome screen)[/dim]"
    ),
    "Nom de la pile Docker [dim](a changer pour en installer une SECONDE a "
    "cote)[/dim]": (
        "Docker stack name [dim](change it to install a SECOND one "
        "alongside)[/dim]"
    ),
    "Fuseau horaire": "Time zone",
    "Adresse de cette machine [dim](a changer si vous naviguerez depuis un "
    "autre poste)[/dim]": (
        "This machine's address [dim](change it if you will browse from another "
        "computer)[/dim]"
    ),
    "Verifier les chemins": "Check the paths",
    "[red]La racine des donnees ne peut pas etre vide.[/red]": (
        "[red]The data root cannot be empty.[/red]"
    ),
    # -- profils de qualite ---------------------------------------------------
    "Etape optionnelle - profils de qualite": "Optional step - quality profiles",
    "Sans profil de qualite, un *arr accepte [b]n'importe quel[/b] encodage : "
    "le premier resultat venu, pas le meilleur.\n"
    "[dim]Les profils viennent des TRaSH Guides. plugarr ne fait que poser "
    "l'adresse et la cle API dans le template que vous choisissez ici.[/dim]": (
        "Without a quality profile, an *arr accepts [b]any[/b] encoding: the "
        "first result that comes along, not the best one.\n"
        "[dim]The profiles come from the TRaSH Guides. plugarr only writes the "
        "URL and the API key into the template you pick here.[/dim]"
    ),
    "[dim]Chargement de la liste officielle…[/dim]": (
        "[dim]Loading the official list…[/dim]"
    ),
    # -- vpn -------------------------------------------------------------------
    "Etape optionnelle - VPN du client de telechargement": (
        "Optional step - download client VPN"
    ),
    "Sans VPN, le trafic BitTorrent sort sur [b]l'adresse IP publique de cette "
    "machine[/b], visible par tous les autres pairs. SABnzbd, lui, parle a un "
    "serveur Usenet : activez SSL/TLS chez le fournisseur.\n"
    "[dim]Avec Gluetun, le client de telechargement perd son propre reseau : il "
    "ne demarre pas tant que le tunnel n'est pas etabli, donc aucun paquet ne "
    "peut sortir en clair.[/dim]": (
        "Without a VPN, BitTorrent traffic leaves through [b]this machine's "
        "public IP address[/b], visible to every other peer. SABnzbd connects "
        "to a Usenet server: enable SSL/TLS at the provider.\n"
        "[dim]With Gluetun, the download client loses its own network: it does "
        "not start until the tunnel is up, so no packet can leave in the "
        "clear.[/dim]"
    ),
    "Trajet de SABnzbd": "SABnzbd route",
    "Client de telechargement prefere": "Preferred download client",
    "[dim]Sonarr et Radarr l'utilisent en premier. Les autres restent declares, en secours : "
    "sans ce choix, ils alterneraient entre eux a chaque telechargement.[/dim]": (
        "[dim]Sonarr and Radarr use it first. The others stay declared as a fallback: "
        "without this choice, they would alternate between them on every download.[/dim]"
    ),
    "[b]Client prefere[/b] {client}, les autres en secours": (
        "[b]Preferred client[/b] {client}, the others as fallback"
    ),
    "client de telechargement prefere": "preferred download client",
    "Client de telechargement prefere quand plusieurs du meme type sont installes. "
    "Les autres restent declares, en secours.": (
        "Preferred download client when several of the same type are installed. "
        "The others stay declared as a fallback."
    ),
    "[red]--client-prefere doit designer un client de telechargement en concurrence dans "
    "la selection. Choix possibles : {choix}[/red]": (
        "[red]--client-prefere must name a download client competing with another in the "
        "selection. Possible choices: {choix}[/red]"
    ),
    "aucun, un seul client par type": "none, only one client per type",
    "Interface web de qBittorrent : origine ou vuetorrent. VueTorrent "
    "est telecharge au premier demarrage, puis garde en cache.": (
        "qBittorrent web interface: origine (original) or vuetorrent. VueTorrent "
        "is downloaded on first start, then kept in a cache."
    ),
    "[red]--qbittorrent-ui attend origine ou vuetorrent.[/red]": (
        "[red]--qbittorrent-ui expects origine or vuetorrent.[/red]"
    ),
    "[red]--qbittorrent-ui vuetorrent demande qBittorrent dans la selection.[/red]": (
        "[red]--qbittorrent-ui vuetorrent requires qBittorrent in the selection.[/red]"
    ),
    "interface de qBittorrent inconnue : {valeur}": "unknown qBittorrent interface: {valeur}",
    "Veille en lecture seule : services, debits, sortie du VPN, disques.": (
        "Read-only watch: services, throughput, VPN exit, disks."
    ),
    "--interne dans un conteneur de la pile : services joints par leur "
    "nom sur le reseau Docker, sans socket Docker.": (
        "--interne inside a container of the stack: services reached by their "
        "name on the Docker network, without the Docker socket."
    ),
    "Veille : {url}": "Watch: {url}",
    "La veille ecoute sur le reseau mais aucun mot de passe n'est pose. "
    "Lancez d'abord `plugarr admin-password` sur l'hote.": (
        "The watch listens on the network but no password is set. "
        "Run `plugarr admin-password` on the host first."
    ),
    "Page de veille en lecture seule, dans un conteneur de la pile. "
    "Elle survit au redemarrage sans qu'une session soit ouverte.": (
        "Read-only watch page, in a container of the stack. It survives a "
        "reboot without anyone logging in."
    ),
    "Port de la page de veille sur l'hote. 7374 par defaut.": (
        "Host port of the watch page. 7374 by default."
    ),
    "veille en conteneur": "watch in a container",
    "port de la veille": "watch port",
    "Page de veille [dim](lecture seule : disques, debits, VPN, conteneurs)[/dim]": (
        "Watch page [dim](read-only: disks, throughput, VPN, containers)[/dim]"
    ),
    "Installer la page de veille dans la pile": "Install the watch page in the stack",
    "Console d'administration DANS un conteneur, pour les hotes sans systemd. Elle exige le socket Docker, donc les pleins pouvoirs sur la machine. Sur un Linux, preferez `plugarr autostart --systeme`.": (
        "Administration console INSIDE a container, for hosts without systemd. It needs the Docker socket, hence full power over the machine. On Linux, prefer `plugarr autostart --systeme`."
    ),
    "Port de la console en conteneur sur l'hote. 7373 par defaut.": (
        "Host port of the console in a container. 7373 by default."
    ),
    "console en conteneur": "console in a container",
    "port de la console": "console port",
    "Administrer cette machine a distance, par un conteneur [dim](machines sans systemd : Unraid, Synology)[/dim]": (
        "Administer this machine remotely, through a container [dim](machines without systemd: Unraid, Synology)[/dim]"
    ),
    "Installer la console dans un conteneur (il recoit le socket Docker, donc tous les droits)": (
        "Install the console in a container (it gets the Docker socket, hence every right)"
    ),
    "Port de la console": "Console port",
    "[b]Console[/b]        en conteneur, port {port} [dim](socket Docker : tous les droits sur la machine)[/dim]": (
        "[b]Console[/b]        in a container, port {port} [dim](Docker socket: every right on the machine)[/dim]"
    ),
    "Donner a la veille une vue LECTURE SEULE de Docker, par un proxy qui refuse tout POST : elle affiche alors processeur et memoire par conteneur.": (
        "Give the watch a READ-ONLY view of Docker, through a proxy that refuses every POST: it then shows CPU and memory per container."
    ),
    "vue Docker de la veille": "watch's Docker view",
    "Montrer aussi processeur et memoire par conteneur (vue Docker en lecture seule, par un proxy qui refuse tout POST)": (
        "Also show CPU and memory per container (read-only Docker view, through a proxy that refuses every POST)"
    ),
    "[b]              [/b] processeur et memoire par conteneur, par un proxy qui refuse tout POST": (
        "[b]              [/b] CPU and memory per container, through a proxy that refuses every POST"
    ),
    "Port de la veille": "Watch port",
    "[b]Veille[/b]         page en lecture seule sur le port "
    "{port} [dim](mot de passe de la console)[/dim]": (
        "[b]Watch[/b]          read-only page on port "
        "{port} [dim](console password)[/dim]"
    ),
    "interface de qBittorrent": "qBittorrent interface",
    "Interface web de qBittorrent": "qBittorrent web interface",
    "Interface d'origine": "Original interface",
    "VueTorrent": "VueTorrent",
    "[dim]VueTorrent remplace l'interface de qBittorrent par une "
    "interface plus moderne, pratique aussi sur telephone. Le premier "
    "demarrage demande Internet pour le telecharger (version figee par "
    "PlugArr) ; il est ensuite garde dans le dossier de qBittorrent et "
    "survit aux redemarrages sans Internet. Pour revenir en arriere, "
    "choisissez l'interface d'origine et relancez l'installation.[/dim]": (
        "[dim]VueTorrent replaces the qBittorrent interface with a more modern "
        "one, also handy on a phone. The first start needs Internet to download "
        "it (version pinned by PlugArr); it is then kept in the qBittorrent "
        "folder and survives restarts without Internet. To go back, choose the "
        "original interface and run the installation again.[/dim]"
    ),
    "[b]qBittorrent[/b]    interface VueTorrent [dim](telechargee au "
    "premier demarrage, puis gardee en cache)[/dim]": (
        "[b]qBittorrent[/b]    VueTorrent interface [dim](downloaded on "
        "first start, then kept in a cache)[/dim]"
    ),
    ", priorite {rang}": ", priority {rang}",
    "priorites realignees : {clients}": "priorities realigned: {clients}",
    "Connexion directe + SSL/TLS (recommande)": "Direct connection + SSL/TLS (recommended)",
    "Faire aussi passer SABnzbd par le VPN": "Also route SABnzbd through the VPN",
    "[dim]Le VPN masque le serveur Usenet a votre FAI, mais ajoute une dependance a "
    "Gluetun et peut reduire le debit. Il ne remplace pas SSL/TLS.[/dim]": (
        "[dim]The VPN hides the Usenet server from your ISP, but adds a dependency "
        "on Gluetun and may reduce throughput. It does not replace SSL/TLS.[/dim]"
    ),
    "Ne pas activer Gluetun": "Do not enable Gluetun",
    "Activer Gluetun pour les clients choisis": "Enable Gluetun for selected clients",
    "connexion directe + SSL/TLS recommandee": "direct connection + SSL/TLS recommended",
    "connexion directe ; SSL/TLS recommande vers le fournisseur Usenet": (
        "direct connection; SSL/TLS recommended to the Usenet provider"
    ),
    "via Gluetun ; SSL/TLS reste necessaire": (
        "through Gluetun; SSL/TLS is still required"
    ),
    "connexion directe choisie ; SSL/TLS vers le serveur Usenet reste recommande": (
        "direct connection selected; SSL/TLS to the Usenet server remains recommended"
    ),
    "connexion directe choisie ; activez SSL/TLS vers le serveur Usenet "
    "(port 563 recommande par SABnzbd)": (
        "direct connection selected; enable SSL/TLS to the Usenet server "
        "(port 563 recommended by SABnzbd)"
    ),
    "Fournisseur": "Provider",
    "Protocole": "Protocol",
    "Cle privee WireGuard": "WireGuard private key",
    "Adresses WireGuard (si demandees par le fournisseur)": (
        "WireGuard addresses (if required by the provider)"
    ),
    "Identifiant OpenVPN": "OpenVPN username",
    "Mot de passe OpenVPN": "OpenVPN password",
    "[dim]Ce fournisseur ne propose pas de filtre geographique : les serveurs "
    "viennent de votre propre configuration.[/dim]": (
        "[dim]This provider offers no geographic filter: the servers come from "
        "your own configuration.[/dim]"
    ),
    "[green]Configuration complete.[/green]": "[green]Configuration complete.[/green]",
    # -- recapitulatif ---------------------------------------------------------
    "Etape 3/3 - Recapitulatif (rien n'est encore ecrit)": (
        "Step 3/3 - Summary (nothing is written yet)"
    ),
    "Service": "Service",
    "Image": "Image",
    "URL": "URL",
    "Conserver ces configurations": "Keep these configurations",
    "Supprimer et repartir de zero": "Delete them and start over",
    "Installer et cabler": "Install and wire",
    # -- installation ----------------------------------------------------------
    "Installation et cablage": "Installing and wiring",
    "Preparation...": "Preparing...",
    ' (+{reste} autres)': ' (+{reste} more)',
    'termine : {reussies}/{total} etapes': 'finished: {reussies}/{total} steps',
    'termine : {reussies}/{total} etapes, en echec : {liste}': 'finished: {reussies}/{total} steps, failed: {liste}',
    # -- rapport ----------------------------------------------------------------
    "Acces": "Access",
    "Identifiant": "Username",
    "Mot de passe": "Password",
    "Cle API": "API key",
    "Ouvrir la page d'acces": "Open the access page",
    # -- indexeurs ---------------------------------------------------------------
    "Etape optionnelle - vos indexeurs": "Optional step - your indexers",
    "plugarr ne fournit et ne recommande [b]aucun[/b] indexeur. La liste "
    "ci-dessous est celle que votre propre Prowlarr embarque.\n"
    "[dim]Ajouter un indexeur le contacte pour valider vos identifiants : c'est "
    "Prowlarr qui l'impose, il n'existe pas d'enregistrement hors ligne.[/dim]": (
        "plugarr provides and recommends [b]no[/b] indexer. The list below is "
        "the one your own Prowlarr ships.\n"
        "[dim]Adding an indexer contacts it to validate your credentials: that "
        "is Prowlarr's rule, there is no offline registration.[/dim]"
    ),
    "Choisissez un indexeur a gauche.": "Pick an indexer on the left.",
    "[dim]Aucun identifiant requis.[/dim]": "[dim]No credentials required.[/dim]",
    "Ajouter cet indexeur": "Add this indexer",
    "Passer cette etape": "Skip this step",
    # -- notes du catalogue ------------------------------------------------------
    # Affichees sous chaque service a l'ecran de selection. Elles arrivent au
    # widget par une variable : c'est leur declaration dans `catalog.py` que
    # l'audit releve.
    "Pivot du cablage : alimente les autres en indexeurs.": (
        "The wiring hub: it feeds indexers to all the others."
    ),
    "Series TV.": "TV shows.",
    "Films.": "Movies.",
    "Client torrent par defaut.": "Default torrent client.",
    "Musique. Son API est en v1, pas en v3.": "Music. Its API is v1, not v3.",
    "Categories natives avec chemin dedie.": (
        "Native categories with a dedicated path."
    ),
    "Serveur media. Bibliotheques creees pour vous.": (
        "Media server. Libraries created for you."
    ),
    "Demandes de medias. Successeur de Jellyseerr et d'Overseerr.": (
        "Media requests. Successor to Jellyseerr and Overseerr."
    ),
    "Client Usenet. Complete les torrents, il ne les remplace pas.": (
        "Usenet client. It complements torrents, it does not replace them."
    ),
    "Musique, de la demande au rangement. REMPLACE Lidarr, ne le complete pas.": (
        "Music, from request to filing. REPLACES Lidarr, does not complement it."
    ),
    "Livres et livres audio. Remplit les bibliotheques books et audiobooks.": (
        "Books and audiobooks. Fills the books and audiobooks libraries."
    ),
    "Compagnon interne de sauvegarde Audible. Inactif par defaut.": (
        "Internal Audible backup companion. Disabled by default."
    ),
    "Livres et livres audio : recherche, telechargement, rangement et "
    "bibliotheque Audiobookshelf. Le premier compte cree devient admin.": (
        "Books and audiobooks: search, download, filing and Audiobookshelf "
        "library. The first account created becomes admin."
    ),
    "Base de donnees de Silo. Installee avec lui, jamais seule.": (
        "Silo's database. Installed with it, never on its own."
    ),
    "Cache de Silo. Installe avec lui, jamais seul.": (
        "Silo's cache. Installed with it, never on its own."
    ),
    "Serveur media, API compatible Jellyfin. Meilisearch est optionnel et n'est "
    "pas installe.": (
        "Media server with a Jellyfin-compatible API. Meilisearch is optional and "
        "is not installed."
    ),
    "Ecoute les annonces IRC. Plus rapide que le sondage RSS.": (
        "Listens to IRC announces. Faster than RSS polling."
    ),
    "UI web pour qBittorrent. N'est pas un client.": (
        "Web UI for qBittorrent. Not a client."
    ),
    "Profils de qualite TRaSH. Aucune interface web.": (
        "TRaSH quality profiles. No web UI."
    ),
    "UI web pour qBittorrent ou Transmission. N'est pas un client.": (
        "Web UI for qBittorrent or Transmission. Not a client."
    ),
    # -- origine des PUID/PGID ---------------------------------------------------
    "utilisateur courant": "current user",
    "utilisateur courant (les UID DSM varient selon l'utilisateur cree)": (
        "current user (DSM UIDs vary with the user that was created)"
    ),
    "constante Unraid : nobody:users = 99:100": (
        "Unraid constant: nobody:users = 99:100"
    ),
    "sans effet sous Docker Desktop : Windows ne porte pas ces droits": (
        "no effect under Docker Desktop: Windows does not carry these permissions"
    ),
    # -- phrases a champs nommes ------------------------------------------------
    # Assemblees a l'affichage : leur valeur change a chaque appel, seul le
    # gabarit peut servir de cle. Les champs doivent etre reportes tels quels.
    '[b]{services} services[/b] - [b]{liens} liens[/b] seront cables': '[b]{services} services[/b] - [b]{liens} links[/b] will be wired',
    '\n[cyan]Ajoute automatiquement (prerequis) : {noms}[/cyan]': '\n[cyan]Added automatically (prerequisites): {noms}[/cyan]',
    "[dim]PUID/PGID = l'utilisateur Linux, a l'interieur des conteneurs, qui possedera vos fichiers.[/dim]": '[dim]PUID/PGID = the Linux user, inside the containers, that will own your files.[/dim]',
    ' [yellow]- non detectables ici, valeur de repli.[/yellow]\n': ' [yellow]- not detectable here, falling back.[/yellow]\n',
    '\n[dim]Sur un NAS, lancez `id` et corrigez ces valeurs.[/dim]': '\n[dim]On a NAS, run `id` and correct these values.[/dim]',
    '[dim]Dossier vise : {chemin}[/dim]': '[dim]Target folder: {chemin}[/dim]',
    '[red]Impossible de le creer : {erreur}[/red]': '[red]Cannot create it: {erreur}[/red]',
    'liste indisponible : {erreur}': 'list unavailable: {erreur}',
    '[dim]Les noms ne seront pas verifies ici. Les defauts restent valables.[/dim]': '[dim]Names will not be checked here. The defaults still apply.[/dim]',
    '[dim]{nombre} profils proposes par les TRaSH Guides. Cliquez pour derouler la liste.[/dim]': '[dim]{nombre} profiles offered by the TRaSH Guides. Click to open the list.[/dim]',
    '[red]Template inconnu — {noms}[/red]\n[dim]Recyclarr refuserait de generer la configuration.[/dim]': '[red]Unknown template — {noms}[/red]\n[dim]Recyclarr would refuse to generate the configuration.[/dim]',
    '[dim](facultatif)[/dim]': '[dim](optional)[/dim]',
    '[dim]{nombre} choix proposes par Gluetun {version}. Sans selection, le VPN choisit pour vous.[/dim]': '[dim]{nombre} choices offered by Gluetun {version}. With none selected, the VPN picks for you.[/dim]',
    '[yellow]Il manque {champs}.[/yellow]\n[dim]Sans cela Gluetun refuse de demarrer, et le client de telechargement reste injoignable.[/dim]': '[yellow]Missing: {champs}.[/yellow]\n[dim]Without them Gluetun refuses to start, and the download client stays unreachable.[/dim]',
    'tache de fond': 'background task',
    '[b]Configurations[/b]  {chemin}': '[b]Configuration[/b]   {chemin}',
    '[b]Donnees[/b]        {chemin}  -> /data dans tous les conteneurs': '[b]Data[/b]            {chemin}  -> /data in every container',
    '[b]Liens a cabler[/b] {nombre}': '[b]Links to wire[/b]  {nombre}',
    '[b]VPN[/b]            gluetun - {fournisseur} [dim]({protocole}) ; le client de telechargement ne demarrera pas sans le tunnel[/dim]': '[b]VPN[/b]             gluetun - {fournisseur} [dim]({protocole}); the download client will not start without the tunnel[/dim]',
    '[yellow]PUID/PGID non detectables ici : repli sur {uid}:{gid}.[/yellow]\n[dim]Des identifiants faux font ecrire toute la stack avec de mauvaises permissions. Sur un NAS, lancez `id`.[/dim]': '[yellow]PUID/PGID not detectable here: falling back to {uid}:{gid}.[/yellow]\n[dim]Wrong ids make the whole stack write with the wrong permissions. On a NAS, run `id`.[/dim]',
    "[yellow]Une configuration existe deja pour {services}.[/yellow]\n[dim]Leurs mots de passe n'y sont stockes que haches. PlugArr essaiera ceux de ses installations precedentes avant d'en annoncer un neuf ; si aucun ne convient, il faudra repartir de zero.[/dim]\n": '[yellow]A configuration already exists for {services}.[/yellow]\n[dim]Their passwords are stored hashed only. PlugArr will try those of its previous installations before announcing a new one; if none fits, you will have to start over.[/dim]\n',
    '[dim]Vos medias ne sont jamais touches.[/dim]': '[dim]Your media is never touched.[/dim]',
    '[yellow]Prise A CHAUD, conteneurs en marche : ses bases peuvent etre corrompues.[/yellow]': '[yellow]Taken HOT, with containers running: its databases may be corrupt.[/yellow]',
    '[green]Restauration terminee.[/green]\n\n{nombre} services reposes. Demarrez la pile, puis [b]plugarr wire[/b] pour verifier que tout repond.': '[green]Restore complete.[/green]\n\n{nombre} services restored. Start the stack, then run [b]plugarr wire[/b] to check that everything answers.',
    '[dim]Journal detaille : {chemin}[/dim]': '[dim]Detailed log: {chemin}[/dim]',
    '[dim]Detail complet dans {chemin}[/dim]': '[dim]Full detail in {chemin}[/dim]',
    '[green]Termine : {faits}/{total} liens etablis[/green]': '[green]Done: {faits}/{total} links established[/green]',
    '[yellow]Termine : {faits}/{total} liens etablis[/yellow]': '[yellow]Done: {faits}/{total} links established[/yellow]',
    '[red]Liens en echec :[/red]\n': '[red]Failed links:[/red]\n',
    '\n\n[dim]Diagnostic : plugarr doctor[/dim]': '\n\n[dim]Diagnostic: plugarr doctor[/dim]',
    "Prochaine etape : ouvrez chaque service depuis la page d'acces.": 'Next step: open each service from the access page.',
    '\n\n[dim]Ces identifiants sont aussi dans {chemin} (chmod 600).[/dim]': '\n\n[dim]These credentials are also in {chemin} (chmod 600).[/dim]',
    "Rouvrir la page d'acces": 'Reopen the access page',
    '[yellow]Page introuvable : {chemin}[/yellow]': '[yellow]Page not found: {chemin}[/yellow]',
    '[green]Page ouverte dans votre navigateur.[/green]\n': '[green]Page opened in your browser.[/green]\n',
    '[yellow]Aucun navigateur disponible ici.[/yellow]\n[dim]Ouvrez ce fichier depuis un autre appareil : {chemin}[/dim]': '[yellow]No browser available here.[/yellow]\n[dim]Open this file from another device: {chemin}[/dim]',
    '[red]Prowlarr injoignable : {erreur}[/red]': '[red]Prowlarr unreachable: {erreur}[/red]',
    ' - deja configures : {noms}': ' - already configured: {noms}',
    '[dim]{nombre} definitions fournies par votre Prowlarr{deja}[/dim]': '[dim]{nombre} definitions shipped by your Prowlarr{deja}[/dim]',
    '[dim]Validation de {nom} par Prowlarr...[/dim]': '[dim]Prowlarr is validating {nom}...[/dim]',
    # -- rendu console -----------------------------------------------------------
    # Ce que voit quelqu'un qui lance `plugarr install --yes` : preflight,
    # recapitulatif, etapes de cablage et rapport final.
    'Preflight': 'Preflight',
    'Controle': 'Check',
    'Detail': 'Detail',
    'ATTENTION': 'WARNING',
    "Recapitulatif - rien n'a encore ete ecrit": 'Summary - nothing written yet',
    'Chemins': 'Paths',
    'inconnu': 'unknown',
    'CONFIG_ROOT : {config}\nDATA_ROOT   : {data}  (monte sur /data dans TOUS les conteneurs)\nPUID:PGID   : {uid}:{gid}  ({origine})\nUMASK / TZ  : {umask}   {tz}\nPlateforme  : {plateforme}': 'CONFIG_ROOT : {config}\nDATA_ROOT   : {data}  (mounted on /data in EVERY container)\nPUID:PGID   : {uid}:{gid}  ({origine})\nUMASK / TZ  : {umask}   {tz}\nPlatform    : {plateforme}',
    "CONFIG_ROOT : {config}\nDATA_ROOT   : {data}  (chemin declare ; montages reels dans l'inventaire)\nPUID:PGID   : {uid}:{gid}  ({origine})\nUMASK / TZ  : {umask}   {tz}\nPlateforme  : {plateforme}": "CONFIG_ROOT : {config}\nDATA_ROOT   : {data}  (declared path; actual mounts in the inventory)\nPUID:PGID   : {uid}:{gid}  ({origine})\nUMASK / TZ  : {umask}   {tz}\nPlatform    : {plateforme}",
    'Avertissement VPN': 'VPN warning',
    "Aucun VPN n'est configure pour le client torrent.\nLe trafic BitTorrent sortira sur l'adresse IP publique de cette machine, visible par les autres pairs.\nPour ajouter un VPN, relancez avec --vpn.": "No VPN is configured for the torrent client.\nBitTorrent traffic will leave through this machine's public IP address, visible to other peers.\nTo add one, re-run with --vpn.",
    "VPN de la pile existante": "Existing stack VPN",
    "{service} partage le reseau du conteneur {conteneur}.": "{service} shares the network namespace of container {conteneur}.",
    "Le VPN, la route de sortie et l'etancheite des clients torrent adoptes n'ont pas ete verifies. Aucun changement de reseau n'est propose.": "The VPN, egress route, and leak protection of adopted torrent clients have not been verified. No network change is proposed.",
    'attention': 'warning',
    'preparation': 'preparing',
    'termine': 'done',
    'Resultat': 'Result',
    '[dim]Ces identifiants sont aussi dans .env (chmod 600, deja dans .gitignore).[/dim]': '[dim]These credentials are also in .env (chmod 600, already in .gitignore).[/dim]',
    '{faits}/{total} liens etablis, {crees} crees a ce passage.': '{faits}/{total} links established, {crees} created on this pass.',
    '\nEchecs :': '\nFailures:',
    '\nDiagnostic : `plugarr doctor`': '\nDiagnostic: `plugarr doctor`',
    # -- conseil de fin d'installation -------------------------------------------
    # La derniere chose que lit quelqu'un qui vient d'installer, et la seule qui
    # lui dise quoi faire ensuite.
    'Prochaine etape : ajoutez vos indexeurs dans Prowlarr.': 'Next step: add your indexers in Prowlarr.',
    'Ils descendront automatiquement vers {noms}.': 'They will flow down to {noms} automatically.',
    'plugarr ne fournit aucun indexeur : ce choix vous appartient.': 'plugarr provides no indexer: that choice is yours.',
    'Prochaine etape : ajoutez vos indexeurs dans {noms}.': 'Next step: add your indexers in {noms}.',
    "Prowlarr les aurait distribues a votre place : il n'est pas installe.": 'Prowlarr would have distributed them for you: it is not installed.',
    'Prochaine etape : deposez vos medias sous {racine}.': 'Next step: drop your media under {racine}.',
    '{noms} les trouvera a la prochaine analyse.': '{noms} will find it on the next scan.',
    # -- page d'acces et console d'administration ---------------------------------
    # L'artefact que l'utilisateur GARDE : il la rouvre pour retrouver un port,
    # un mot de passe, ou pour arreter un service.
    'Administration': 'Administration',
    'Votre stack media': 'Your media stack',
    '{nombre} services installes et cables le {date}.': '{nombre} services installed and wired on {date}.',
    'Services': 'Services',
    'Dossiers': 'Folders',
    'Ajouter un service': 'Add a service',
    "{nombre} lien(s) n'ont pas pu etre etablis.": '{nombre} link(s) could not be established.',
    'Lancez <code>plugarr doctor</code> pour un diagnostic.': 'Run <code>plugarr doctor</code> for a diagnostic.',
    'Aucun VPN.': 'No VPN.',
    "Le trafic BitTorrent sort sur l'adresse IP publique de cette machine.": "BitTorrent traffic leaves through this machine's public IP address.",
    'Cette valeur decide de qui possede vos medias.': 'This value decides who owns your media.',
    "Cette page est un <b>fichier fige</b> : elle ne montre ni l'etat des services, ni les mises a jour disponibles, et ses boutons n'existent pas ici.<br>Pour tout cela, ouvrez <code>{lanceur}</code>, depose a cote de cette page.": 'This page is a <b>frozen file</b>: it shows neither service status nor available updates, and its buttons do not exist here.<br>For all that, open <code>{lanceur}</code>, written next to this page.',
    "Les liens utilisent {adresse}, l'adresse de cette machine sur le reseau local, et non localhost : la page reste donc valable depuis un autre appareil.": "The links use {adresse}, this machine's address on the local network, rather than localhost: the page therefore stays valid from another device.",
    "Les liens pointent vers localhost. Depuis un autre appareil, remplacez-le par l'adresse de cette machine sur le reseau.": "The links point at localhost. From another device, replace it with this machine's address on the network.",
    'tache de fond, sans interface': 'background task, no web UI',
    'Cliquer pour afficher {quoi}': 'Click to reveal {quoi}',
    'Copier': 'Copy',
    'copier': 'copy',
    'copie': 'copied',
    'pas encore installe': 'not installed yet',
    'installer et cabler': 'install and wire',
    '— tirera aussi {noms}': '— will also pull in {noms}',
    "Le service est installe puis <b>cable dans les deux sens</b> : il apprend a parler aux autres, et les autres apprennent a lui parler. Rien n'est arrete, et aucun mot de passe existant n'est touche.": 'The service is installed then <b>wired both ways</b>: it learns to talk to the others, and the others learn to talk to it. Nothing is stopped, and no existing password is touched.',
    'Contenu': 'Content',
    'Sur cette machine': 'On this machine',
    'Vu par les conteneurs': 'As seen by the containers',
    'Films': 'Movies',
    'Series': 'Shows',
    'Musique': 'Music',
    'Telechargements': 'Downloads',
    'Configurations': 'Configuration',
    'ouvrir': 'open',
    "Les liens « ouvrir » ne fonctionnent que si ce navigateur tourne sur la machine d'installation. Depuis un autre appareil, utilisez le chemin copiable, ou passez par un partage reseau.": 'The “open” links only work if this browser runs on the installation machine. From another device, use the copyable path, or go through a network share.',
    'Cette page contient vos mots de passe et vos cles API. Elle est en lecture seule pour vous (<code>chmod 600</code>) et exclue du depot git. Ne la partagez pas.': 'This page holds your passwords and API keys. It is readable by you only (<code>chmod 600</code>) and excluded from the git repository. Do not share it.',
    'Genere par plugarr {version} — donnees dans <code>{racine}</code>.': 'Generated by plugarr {version} — data in <code>{racine}</code>.',
    'diagnostic': 'diagnostic',
    'chercher les mises a jour': 'check for updates',
    'sauvegarder la configuration': 'back up the configuration',
    # -- chemins et permissions ----------------------------------------------------
    # Origine des PUID/PGID et verdict du controle de hardlink, affiches par
    # l'assistant, le preflight et la page d'acces.
    'detecte ({origine})': 'detected ({origine})',
    'valeur par defaut : detection impossible sur cette plateforme': 'default value: detection impossible on this platform',
    'lance en root : conteneurs et medias appartiendront a root': 'running as root: containers and media will belong to root',
    'detecte sous sudo : votre compte, pas root': 'detected under sudo: your account, not root',
    "/srv et /opt/plugarr ne sont pas inscriptibles par votre compte : les dossiers proposes sont sous votre dossier personnel. Lancez avec sudo pour retrouver /srv/data et /opt/plugarr/config.": 'your account cannot write to /srv or /opt/plugarr: the suggested folders are under your home folder. Run with sudo to get /srv/data and /opt/plugarr/config back.',
    "utilisateur courant (UGOS : premier compte vu a 1000:10, groupe admin)": 'current user (UGOS: the first account was seen at 1000:10, group admin)',
    "Profil EXPERIMENTAL : il vient d'une seule installation reelle, et les retours sont attendus sur le Discord de PlugArr. Deux choses qu'UGOS impose et qu'aucun profil ne peut contourner : les volumes appartiennent a root, donc l'installation demande `sudo` ; et les tunnels SSH sont interdits par defaut, donc l'assistant web ne s'ouvre pas a travers SSH — utilisez le mode terminal, ou servez-le sur le reseau local.": "EXPERIMENTAL profile: it comes from a single real installation, and feedback is welcome on the PlugArr Discord. Two things UGOS imposes that no profile can work around: the volumes belong to root, so installing requires `sudo`; and SSH tunnels are forbidden by default, so the web wizard will not open through SSH — use the terminal mode, or serve it on your local network.",
    '{nombre} dossier(s) de donnees rendu(s) a {puid}:{pgid} : {dossiers}': '{nombre} data folder(s) handed over to {puid}:{pgid}: {dossiers}',
    "{nombre} dossier(s) de donnees restent fermes a {puid}:{pgid} : {dossiers}. Les applications refuseront d'y ranger quoi que ce soit. Corrigez-les avec `sudo chown {puid}:{pgid} {premier}`, puis relancez l'installation.": '{nombre} data folder(s) remain closed to {puid}:{pgid}: {dossiers}. The applications will refuse to file anything in them. Fix them with `sudo chown {puid}:{pgid} {premier}`, then run the installation again.',
    'hardlink OK entre torrents/ et media/': 'hardlink OK between torrents/ and media/',
    "hardlink impossible ({erreur}). Les imports recopieront les fichiers au lieu de les lier. Verifiez que {source} et {cible} sont sur le MEME systeme de fichiers, et que DATA_ROOT est monte d'un seul bloc.": 'hardlink impossible ({erreur}). Imports will copy files instead of linking them. Check that {source} and {cible} are on the SAME filesystem, and that DATA_ROOT is mounted as a single block.',
    # -- format de date --------------------------------------------------------------
    # Ce n'est pas une phrase mais un gabarit `strftime` : « 05/09 » se lit
    # « 9 mai » pour un anglophone, et le mot de liaison change aussi.
    '%d/%m/%Y a %H:%M': '%Y-%m-%d at %H:%M',
    # -- aide de la ligne de commande --------------------------------------------
    # Lue par Typer a l'IMPORT : la langue est donc resolue avant, en regardant
    # `sys.argv` puis le systeme. Voir `_langue_a_l_import` dans cli.py.
    'Deploie ET cable automatiquement une stack media *arr.': 'Deploys AND automatically wires an *arr media stack.',
    "Lance l'assistant interactif plein ecran.": 'Launches the full-screen interactive wizard.',
    'Deploie et cable la stack de bout en bout, sans interaction.': 'Deploys and wires the stack end to end, without interaction.',
    "Liste les services deja installes sur cette machine. N'ecrit rien.": 'Lists the services already installed on this machine. Writes nothing.',
    'Cable une stack DEJA installee, sans la recreer.': 'Wires an ALREADY installed stack, without recreating it.',
    'Regenere docker-compose.yml et .env depuis stack.yml, sans rien demarrer.': 'Regenerates docker-compose.yml and .env from stack.yml, starting nothing.',
    'Rejoue uniquement le cablage sur une stack deja demarree. Idempotent.': 'Replays only the wiring on an already running stack. Idempotent.',
    "Page d'administration : etat des services, demarrer / arreter / redemarrer.": 'Admin page: service status, start / stop / restart.',
    "Administration PlugArr": "PlugArr administration",
    "Mot de passe de la console": "Console password",
    "Pose le mot de passe de la page d'administration.": 'Sets the admin page password.',
    "Lance la console d'administration a chaque ouverture de session.": 'Starts the admin console with every login session.',
    'Archive la configuration complete : projet, CONFIG_ROOT et volumes.': 'Archives the whole configuration: project, CONFIG_ROOT and volumes.',
    "Repose une sauvegarde. N'ecrit RIEN dans DATA_ROOT.": 'Restores a backup. Writes NOTHING into DATA_ROOT.',
    'Diagnostique une installation existante.': 'Diagnoses an existing installation.',
    'Arrete la stack. Ne touche JAMAIS a DATA_ROOT.': 'Stops the stack. NEVER touches DATA_ROOT.',
    "Langues d'interface acceptees.": 'Accepted interface languages.',
    'Liste les fournisseurs VPN acceptes par Gluetun.': 'Lists the VPN providers Gluetun accepts.',
    'Liste le catalogue.': 'Lists the catalogue.',
    'Liste les profils de qualite TRaSH proposables a Recyclarr.': 'Lists the TRaSH quality profiles that can be given to Recyclarr.',
    'Affiche la version et quitte.': 'Shows the version and exits.',
    'Langue de PlugArr : fr, en. Par defaut, celle du systeme.': 'PlugArr language: fr, en. Defaults to the system one.',
    'Ne pas demander confirmation.': 'Do not ask for confirmation.',
    'Montrer le plan, ne rien faire.': 'Show the plan, do nothing.',
    "N'ecrit rien, montre tout.": 'Writes nothing, shows everything.',
    'Liste separee par des virgules. Connus: ': 'Comma-separated list. Known: ',
    'Ou ecrire les artefacts.': 'Where to write the artefacts.',
    'Ou ecrire stack.yml.': 'Where to write stack.yml.',
    'Ou reposer le projet.': 'Where to restore the project.',
    'Repertoire du stack.yml.': 'Directory holding stack.yml.',
    'Racine des configurations.': 'Configuration root.',
    'Racine des configurations existantes.': 'Root of the existing configurations.',
    'Racine des configurations, pour lire le manifeste deja clone.': 'Configuration root, to read the already cloned manifest.',
    'Racine des donnees (monte sur /data).': 'Data root (mounted on /data).',
    'Racine des medias de la stack existante.': 'Media root of the existing stack.',
    'Profil de plateforme.': 'Platform profile.',
    'Identifiant commun a tous les services installes.': 'Username shared by every installed service.',
    'Hote pour les URL du rapport final.': "Host to use in the final report's URLs.",
    'Adresse de cette machine, joignable DEPUIS les conteneurs.': "This machine's address, reachable FROM the containers.",
    'Langue des interfaces (code ISO : fr, en, es...). Voir `plugarr langues`.': 'Language of the service interfaces (ISO code: fr, en, es...). See `plugarr langues`.',
    'Faire passer le client torrent par un VPN.': 'Route the torrent client through a VPN.',
    "Trajet de SABnzbd. Direct + SSL/TLS est recommande ; cette option l'ajoute a Gluetun.": 'SABnzbd route. Direct + SSL/TLS is recommended; this option adds it to Gluetun.',
    'Fournisseur VPN. Voir `plugarr vpn-providers`.': 'VPN provider. See `plugarr vpn-providers`.',
    'wireguard ou openvpn.': 'wireguard or openvpn.',
    'Cle privee WireGuard.': 'WireGuard private key.',
    'Identifiant OpenVPN.': 'OpenVPN username.',
    'Mot de passe OpenVPN.': 'OpenVPN password.',
    'Pays souhaites, separes par des virgules.': 'Wanted countries, comma-separated.',
    'Template TRaSH pour Sonarr. Voir `plugarr templates`. Vide = defaut.': 'TRaSH template for Sonarr. See `plugarr templates`. Empty = default.',
    'Template TRaSH pour Radarr. Voir `plugarr templates`. Vide = defaut.': 'TRaSH template for Radarr. See `plugarr templates`. Empty = default.',
    'Lever une ambiguite : service=conteneur. Repetable.': 'Resolve an ambiguity: service=container. Repeatable.',
    'Identifiant du client de telechargement existant.': 'Username of the existing download client.',
    'Mot de passe du client existant. Illisible depuis sa configuration.': 'Password of the existing client. Unreadable from its configuration.',
    "Adresse d'ecoute.": 'Listen address.',
    "Adresse d'ecoute de la console.": 'Console listen address.',
    "Port d'ecoute.": 'Listen port.',
    "Port d'ecoute de la console.": 'Console listen port.',
    'Ouvrir le navigateur.': 'Open the browser.',
    "Ouvrir la page d'acces a la fin.": 'Open the access page at the end.',
    "Ouvrir la page d'acces dans le navigateur.": 'Open the access page in the browser.',
    'Retirer le mot de passe.': 'Remove the password.',
    'Retirer le lancement automatique.': 'Remove the automatic startup.',
    "Fichier d'archive a ecrire.": 'Archive file to write.',
    'Archive produite par `plugarr backup`.': 'Archive produced by `plugarr backup`.',
    'Ne PAS arreter les conteneurs. Plus rapide, et la sauvegarde peut etre corrompue.': 'Do NOT stop the containers. Faster, and the backup may be corrupt.',
    "Restaurer AILLEURS que l'origine. Les chemins sont reecrits.": 'Restore SOMEWHERE ELSE than the original. Paths are rewritten.',
    'Inclure les arretes.': 'Include stopped ones.',
    'Supprime CONFIG_ROOT.': 'Deletes CONFIG_ROOT.',
    # -- messages de la ligne de commande ------------------------------------------
    # Poses par la console traduisante de `report.py`, qui joue pour la ligne de
    # commande le role de `tui/widgets.py` pour l'assistant.
    '[dim]Ouverte dans votre navigateur.[/dim]': '[dim]Opened in your browser.[/dim]',
    '[dim]Aucun navigateur disponible ici : ouvrez ce fichier a la main.[/dim]': '[dim]No browser available here: open this file by hand.[/dim]',
    "\n[dim]Vos medias ne sont jamais touches : seul l'etat ci-dessus le serait.[/dim]": '\n[dim]Your media is never touched: only the state above would be.[/dim]',
    '[dim]Configurations conservees.[/dim]': '[dim]Configurations kept.[/dim]',
    '[dim]Conservee (--yes ne supprime rien). Utilisez --reset-config pour repartir de zero.[/dim]': '[dim]Kept (--yes deletes nothing). Use --reset-config to start over.[/dim]',
    "[yellow]Un template a ete choisi mais Recyclarr n'est pas dans la selection : il ne sera pas applique.[/yellow]": '[yellow]A template was chosen but Recyclarr is not in the selection: it will not be applied.[/yellow]',
    '[red]--sabnzbd-vpn demande aussi --vpn.[/red]': '[red]--sabnzbd-vpn also requires --vpn.[/red]',
    '[red]--sabnzbd-vpn demande que SABnzbd soit selectionne.[/red]': '[red]--sabnzbd-vpn requires SABnzbd to be selected.[/red]',
    '[red]--vpn sans client de telechargement a proteger : choisissez un client torrent ou ajoutez --sabnzbd-vpn.[/red]': '[red]--vpn has no download client to protect: select a torrent client or add --sabnzbd-vpn.[/red]',
    '[cyan]--dry-run : aucune ecriture. Compose qui serait genere :[/cyan]': '[cyan]--dry-run: nothing written. The Compose that would be generated:[/cyan]',
    '[red]Des controles bloquants ont echoue.[/red]': '[red]Blocking checks failed.[/red]',
    '[dim]Diagnostic : `plugarr doctor`[/dim]': '[dim]Diagnostic: `plugarr doctor`[/dim]',
    'Aucun service connu detecte sur cette machine.': 'No known service detected on this machine.',
    "[red]Rien d'adoptable. Lancez `plugarr scan` pour comprendre.[/red]": '[red]Nothing to adopt. Run `plugarr scan` to find out why.[/red]',
    "[red]Impossible de determiner l'adresse de cette machine sur le reseau.[/red]\n[dim]Les conteneurs doivent pouvoir se joindre entre eux : `localhost` ne convient pas. Passez --host <adresse>.[/dim]": "[red]Cannot determine this machine's address on the network.[/red]\n[dim]The containers must be able to reach each other: `localhost` will not do. Pass --host <address>.[/dim]",
    '[dim]Le jeton change a chaque demarrage. Ctrl+C pour arreter.[/dim]': '[dim]The token changes on every start. Ctrl+C to stop.[/dim]',
    "[dim]Aucun navigateur : ouvrez l'URL ci-dessus.[/dim]": '[dim]No browser: open the URL above.[/dim]',
    'Serveur arrete.': 'Server stopped.',
    '[red]Huit caracteres au minimum.[/red]': '[red]Eight characters minimum.[/red]',
    'Mot de passe enregistre. La console demandera desormais ce mot de passe, et acceptera toujours le jeton affiche par `plugarr serve`.': 'Password saved. The console will now ask for it, and will still accept the token printed by `plugarr serve`.',
    'Mot de passe retire. Seul le jeton de session ouvre desormais la console.': 'Password removed. Only the session token opens the console now.',
    "[yellow]Aucun mot de passe n'est pose sur la console.[/yellow]": '[yellow]No password is set on the console.[/yellow]',
    "[dim]Lancee automatiquement, elle n'afficherait son jeton dans aucun terminal : personne ne pourrait y entrer. Posez-en un d'abord :[/dim]": '[dim]Started automatically, it would print its token in no terminal: nobody could get in. Set one first:[/dim]',
    '  plugarr admin-password': '  plugarr admin-password',
    "[dim]Une unite utilisateur s'arrete a la deconnexion. Pour qu'elle survive :[/dim]": '[dim]A user unit stops at logout. To make it survive:[/dim]',
    '  loginctl enable-linger $USER': '  loginctl enable-linger $USER',
    "[yellow]Sauvegarde a chaud.[/yellow] Une base SQLite copiee pendant qu'on ecrit dedans donne un fichier valide en apparence et inutilisable en pratique. Sans --live, PlugArr arrete les conteneurs le temps de la copie.": '[yellow]Hot backup.[/yellow] A SQLite database copied while it is being written to gives a file that looks valid and is unusable in practice. Without --live, PlugArr stops the containers for the duration of the copy.',
    '[yellow]Cette archive contient vos mots de passe et vos cles API en clair.[/yellow]\n[dim]Elle est en lecture seule pour vous (chmod 600). Rangez-la comme un secret.[/dim]': '[yellow]This archive holds your passwords and API keys in cleartext.[/yellow]\n[dim]It is readable by you only (chmod 600). Store it like a secret.[/dim]',
    '[yellow]Cette archive a ete prise A CHAUD, conteneurs en marche.[/yellow] Ses bases peuvent etre corrompues.': '[yellow]This archive was taken HOT, with containers running.[/yellow] Its databases may be corrupt.',
    '[green]Restauration terminee.[/green]': '[green]Restore complete.[/green]',
    "[bold]Proposees dans l'assistant[/bold]": '[bold]Offered in the wizard[/bold]',
    '[dim]Jellyfin et Silo acceptent tout code ISO ; la liste ci-dessus est celle que les *arr savent afficher.[/dim]': '[dim]Jellyfin and Silo accept any ISO code; the list above is the one the *arr can display.[/dim]',
    '[dim]Liste obtenue de Gluetun v3.41.3 lui-meme, pas recopiee.[/dim]\n': '[dim]List obtained from Gluetun v3.41.3 itself, not copied.[/dim]\n',
    "[dim]Choix a l'installation : `plugarr install --recyclarr-sonarr <nom> --recyclarr-radarr <nom>`.[/dim]": '[dim]Chosen at install time: `plugarr install --recyclarr-sonarr <name> --recyclarr-radarr <name>`.[/dim]',
    "Aucun indexeur configure.\n[dim]plugarr n'en fournit aucun : ajoutez les votres avec `plugarr indexers add`.[/dim]": 'No indexer configured.\n[dim]plugarr provides none: add your own with `plugarr indexers add`.[/dim]',
    # -- messages a champs nommes de la ligne de commande --------------------------
    "\n[yellow]Etat existant detecte[/yellow] pour [bold]{services}[/bold].\n[dim]Leurs mots de passe ne se relisent pas : plugarr ne peut pas les reprendre, et ceux qu'il va annoncer seront refuses.[/dim]": '\n[yellow]Existing state detected[/yellow] for [bold]{services}[/bold].\n[dim]Their passwords cannot be read back: plugarr cannot take them over, and the ones it is about to announce will be refused.[/dim]',
    'Supprimer cet etat et repartir de zero ?': 'Delete this state and start over?',
    '[red]Template inconnu pour {service} : {nom}[/red]\n[dim]`plugarr templates` liste les noms acceptes.[/dim]': '[red]Unknown template for {service}: {nom}[/red]\n[dim]`plugarr templates` lists the accepted names.[/dim]',
    '[yellow]Noms de templates non verifies : {cause}[/yellow]': '[yellow]Template names not verified: {cause}[/yellow]',
    "[red]VPN active mais incomplet : il manque {champs}.[/red]\n[dim]Sans cela Gluetun refuse de demarrer, et le client torrent reste injoignable puisqu'il partage sa pile reseau.[/dim]": '[red]VPN enabled but incomplete: missing {champs}.[/red]\n[dim]Without them Gluetun refuses to start, and the torrent client stays unreachable since it shares its network stack.[/dim]',
    "[yellow]PUID/PGID {uid}:{gid} - {origine}.[/yellow]\n[dim]C'est l'utilisateur Linux, a l'interieur des conteneurs, qui possedera vos fichiers. Sur un NAS, lancez `id` en tant que l'utilisateur voulu.[/dim]": '[yellow]PUID/PGID {uid}:{gid} - {origine}.[/yellow]\n[dim]That is the Linux user, inside the containers, that will own your files. On a NAS, run `id` as the user you want.[/dim]',
    'Ecrire les fichiers et demarrer la stack ?': 'Write the files and start the stack?',
    '\n[dim]Journal detaille : {chemin}[/dim]': '\n[dim]Detailed log: {chemin}[/dim]',
    '[yellow]{service} est present {nombre} fois ({noms}).[/yellow]\n[dim]Precisez lequel cabler : --pick {identifiant}=<conteneur>[/dim]': '[yellow]{service} is present {nombre} times ({noms}).[/yellow]\n[dim]Say which one to wire: --pick {identifiant}=<container>[/dim]',
    '[dim]Adresse retenue pour le cablage : {hote}[/dim]': '[dim]Address used for the wiring: {hote}[/dim]',
    '[red]{identifiant} est ambigu : {noms}.[/red] [dim]Ajoutez --pick {identifiant}=<conteneur>[/dim]': '[red]{identifiant} is ambiguous: {noms}.[/red] [dim]Add --pick {identifiant}=<container>[/dim]',
    'Appliquer uniquement cette etape de cablage. Repetable.': 'Apply only this wiring step. Repeatable.',
    'Proposer les correctifs un par un.': 'Offer fixes one at a time.',
    'etape(s) inconnue(s) : {etapes}': 'Unknown step(s): {etapes}',
    'Operations proposees :': 'Proposed operations:',
    "[red]Ce dossier contient deja stack.yml. Choisissez un autre dossier pour adopter cette pile, ou utilisez doctor pour l'installation existante.[/red]": '[red]This directory already contains stack.yml. Choose another directory to adopt this stack, or use doctor for the existing installation.[/red]',
    'Appliquer ce correctif ?': 'Apply this fix?',
    'Liaison {source} -> {target}': 'Connection {source} -> {target}',
    'Aucune action necessaire.': 'No action needed.',
    "Examinez la liaison dans {source}. Apres verification de l'adresse et des identifiants, confirmez la reapplication de {liaison}.": 'Inspect the connection in {source}. Check its address and credentials, then confirm reapplying {liaison}.',
    'Service adopte : corrigez la liaison {liaison} dans {source}.': 'Adopted service: correct connection {liaison} in {source}.',
    'Les fichiers Compose et .env correspondent au modele PlugArr.': 'The Compose and .env files match the PlugArr model.',
    'Les fichiers Compose ou .env divergent de la configuration PlugArr.': 'The Compose or .env files differ from the PlugArr configuration.',
    'Comparaison impossible ({erreur}).': 'Comparison failed ({erreur}).',
    'Derive des fichiers Docker': 'Docker file drift',
    'Sauvegardez le fichier, comparez-le a stack.yml, puis validez toute regeneration.': 'Back up the file, compare it with stack.yml, then approve any regeneration.',
    # -- doctor : constats orientes consequences, preuves et reparations -----------
    'Services dont le bloc Compose differe : {services}': 'Services whose Compose block differs: {services}',
    'Services attendus absents du fichier : {services}': 'Expected services missing from the file: {services}',
    'Services presents en plus dans le fichier : {services}': 'Extra services present in the file: {services}',
    'Autres sections differentes : {sections}': 'Other differing sections: {sections}',
    'Variables .env differentes (noms seulement) : {variables}': 'Differing .env variables (names only): {variables}',
    'docker-compose.yml ne contient pas un document Compose lisible.': 'docker-compose.yml does not contain a readable Compose document.',
    '{controle} : {detail}': '{controle}: {detail}',
    "Il reste peu d'espace libre sur le disque des donnees.": 'Little free space is left on the data disk.',
    'Le volume des donnees est absent, incomplet ou monte en lecture seule.': 'The data volume is missing, incomplete or mounted read-only.',
    'Le dossier des configurations est absent, monte en lecture seule, ou ne contient plus les fichiers des services.': 'The configuration directory is missing, mounted read-only, or no longer holds the services\' files.',
    'Les hardlinks entre torrents/ et media/ ne sont pas assures.': 'Hardlinks between torrents/ and media/ are not assured.',
    "La protection VPN de {service} n'est pas confirmee.": "{service}'s VPN protection is not confirmed.",
    "Le VPN n'a ouvert aucun port entrant.": 'The VPN opened no incoming port.',
    "Le port ouvert par le VPN n'est pas celui qu'ecoute le client.": 'The port opened by the VPN is not the one the client listens on.',
    'Constat': 'Finding',
    'Consequence pour vous': 'What it means for you',
    'Preuves': 'Evidence',
    'Correction proposee': 'Proposed fix',
    'Reparation possible': 'Available repair',
    'CRITIQUE': 'CRITICAL',
    'A SAVOIR': 'NOTE',
    'Aucun service de la pile ne peut etre demarre, controle ni joint tant que Docker ne repond pas.': 'No service in the stack can be started, checked or reached while Docker does not respond.',
    "Les clients proteges par le VPN n'ont plus aucun acces reseau : leurs telechargements sont a l'arret.": 'VPN-protected clients have no network access at all: their downloads are stopped.',
    "Prowlarr ne fournit plus d'indexeurs : Sonarr, Radarr et Lidarr ne trouvent plus de nouvelles sorties.": 'Prowlarr no longer provides indexers: Sonarr, Radarr and Lidarr no longer find new releases.',
    "{service} ne recherche plus et n'importe plus de nouveaux medias : demandes et sorties attendues restent en suspens.": '{service} no longer searches for or imports new media: requests and expected releases stay pending.',
    '{service} ne telecharge plus : les *arr ne peuvent plus lui confier de demandes et les telechargements en cours sont interrompus.': '{service} no longer downloads: the *arr can no longer hand it requests, and ongoing downloads are interrupted.',
    "{service} n'est plus joignable : la mediatheque ne se lit plus depuis vos appareils.": '{service} is unreachable: your library can no longer be played from your devices.',
    "Seerr n'accepte plus de demandes : personne ne peut demander de film ni de serie.": 'Seerr no longer accepts requests: nobody can request a movie or a series.',
    '{service} est une dependance de Silo : Silo ne peut pas fonctionner sans elle.': '{service} is a Silo dependency: Silo cannot work without it.',
    '{service} est indisponible : les fonctions qui dependent de lui sont interrompues.': '{service} is unavailable: the features that depend on it are interrupted.',
    'Demarrez Docker, puis relancez le diagnostic.': 'Start Docker, then run the diagnosis again.',
    'Le conteneur de {service} tourne, mais son API ne repond pas.': "{service}'s container is running, but its API does not respond.",
    'Docker ne repond pas a PlugArr.': 'Docker does not respond to PlugArr.',
    "Le conteneur de {service} n'est pas en service.": "{service}'s container is not running.",
    'Liaisons non verifiables tant que {service} est indisponible : {liaisons}': 'Connections that cannot be checked while {service} is unavailable: {liaisons}',
    '{service} indisponible': '{service} unavailable',
    'Consultez les journaux du service, puis relancez le diagnostic.': "Read the service's logs, then run the diagnosis again.",
    '{source} ne peut plus confier de telechargements a {cible} ni suivre leur progression : les demandes restent sans suite.': '{source} can no longer hand downloads to {cible} or follow their progress: requests go nowhere.',
    '{source} ne synchronise plus ses indexeurs vers {cible} : les recherches de {cible} ne trouvent plus de nouvelles sorties.': "{source} no longer syncs its indexers to {cible}: {cible}'s searches no longer find new releases.",
    "{cible} n'est plus prevenu des imports de {source} : les nouveaux medias n'apparaissent qu'au prochain scan de bibliotheque.": "{cible} is no longer told about {source}'s imports: new media only appear at the next library scan.",
    'La liaison {liaison} ne fonctionne plus.': 'Connection {liaison} no longer works.',
    'Reappliquer uniquement la liaison {liaison}, puis la retester': 'Reapply only connection {liaison}, then retest it',
    'Liaison {source} -> {cible} cassee': 'Connection {source} -> {cible} broken',
    'Le test reel de la liaison echoue : {detail}': 'The real test of the connection fails: {detail}',
    "Test lance par l'API de {source}, sans rien reappliquer": "Test run through {source}'s API, without reapplying anything",
    'Liaison attendue par le plan de cablage : {liaison}': 'Connection expected by the wiring plan: {liaison}',
    'Volume des donnees suspect': 'Suspicious data volume',
    "Quand le disque sera plein, les telechargements s'arreteront et les imports echoueront.": 'When the disk is full, downloads will stop and imports will fail.',
    'Les telechargements et les imports echouent, ou remplissent un autre disque que prevu ; les bibliotheques peuvent paraitre vides.': 'Downloads and imports fail, or fill a different disk than intended; libraries may look empty.',
    "Liberez de l'espace ou agrandissez le volume qui porte {racine}.": 'Free up space or grow the volume that holds {racine}.',
    'Verifiez que le disque ou le partage qui porte {racine} est monte en lecture-ecriture, puis redemarrez la pile.': 'Check that the disk or share holding {racine} is mounted read-write, then restart the stack.',
    'Hardlinks non verifiables sur cette pile adoptee': 'Hardlinks cannot be checked on this adopted stack',
    "torrents/ et media/ ne sont pas sous la racine declaree : l'arborescence de cette pile n'est pas celle de PlugArr.": "torrents/ and media/ are not under the declared root: this stack's directory tree is not PlugArr's.",
    "PlugArr ne peut pas dire si vos imports sont hardlinkes ; s'ils recopient, l'espace occupe double.": 'PlugArr cannot tell whether your imports are hardlinked; if they copy, used space doubles.',
    "Verifiez que la racine declaree a l'adoption ({racine}) est bien celle qui contient les telechargements et la mediatheque.": 'Check that the root declared at adoption ({racine}) really is the one holding downloads and the library.',
    'Volume des configurations suspect': 'Suspicious configuration volume',
    "Au prochain demarrage, les services concernes repartiraient d'une configuration vierge : cles API, liaisons et reglages perdus pour eux.": 'On their next start, the affected services would begin from a blank configuration: API keys, connections and settings lost for them.',
    'Verifiez que {racine} est bien le dossier monte par les conteneurs (disque ou partage monte, chemin inchange) avant tout redemarrage.': 'Check that {racine} really is the directory the containers mount (disk or share mounted, path unchanged) before any restart.',
    'Echantillon --deep-hardlinks : {nombre} lien(s) confirme(s) sur {examines} fichiers ({portee})': '--deep-hardlinks sample: {nombre} link(s) confirmed among {examines} files ({portee})',
    'Imports non hardlinkes': 'Imports not hardlinked',
    "Chaque import recopie le fichier au lieu de le lier : l'espace occupe double tant que le torrent est partage, et les gros imports durent.": 'Every import copies the file instead of linking it: used space doubles while the torrent is seeded, and large imports take a long time.',
    "Placez torrents/ et media/ sur le meme systeme de fichiers et montez {racine} d'un seul bloc sur /data dans chaque conteneur. Rien n'est deplace automatiquement.": 'Put torrents/ and media/ on the same filesystem and mount {racine} as a single block on /data in every container. Nothing is moved automatically.',
    'Aucun hardlink existant confirme': 'No existing hardlink confirmed',
    'Aucun fichier de media/ ne partage son inode avec un fichier de torrents/.': 'No file in media/ shares its inode with a file in torrents/.',
    "Resultat indetermine : des medias venus d'Usenet, ou hors de l'echantillon, n'ont pas de lien a montrer. Si vos imports torrent recopient, l'espace occupe double.": 'Inconclusive: media from Usenet, or outside the sample, have no link to show. If your torrent imports copy, used space doubles.',
    "Verifiez l'option des hardlinks dans la gestion des medias de chaque *arr, puis relancez `plugarr doctor --deep-hardlinks` apres un nouvel import.": 'Check the hardlink option in the media management settings of each *arr, then run `plugarr doctor --deep-hardlinks` again after a new import.',
    'Clients torrent hors VPN, par choix': 'Torrent clients outside the VPN, by choice',
    'Votre adresse IP publique est visible des autres pairs pour chaque torrent partage.': 'Your public IP address is visible to other peers for every shared torrent.',
    'stack.yml : aucun VPN active': 'stack.yml: no VPN enabled',
    "Si ce choix n'est pas voulu, reinstallez avec un VPN (option --vpn, ou l'ecran VPN de l'assistant).": "If this is not intended, reinstall with a VPN (--vpn option, or the wizard's VPN screen).",
    '{service} potentiellement hors VPN': '{service} possibly outside the VPN',
    "Tant que ce point n'est pas regle, un torrent lance par {service} peut sortir par votre connexion : votre adresse IP publique devient visible des autres pairs et de votre fournisseur d'acces.": 'Until this is fixed, a torrent started by {service} can leave through your own connection: your public IP address becomes visible to other peers and to your internet provider.',
    'Attendu : {service} dans la pile reseau du conteneur {gluetun}': "Expected: {service} inside the network stack of container {gluetun}",
    'PlugArr ne gere pas ce conteneur : recreez-le vous-meme avec network_mode: container:{gluetun}, puis relancez le diagnostic.': 'PlugArr does not manage this container: recreate it yourself with network_mode: container:{gluetun}, then run the diagnosis again.',
    'Mettez {service} en pause, verifiez que Gluetun tourne, puis recreez la pile avec `docker compose up -d` dans {dossier} et relancez le diagnostic.': 'Pause {service}, check that Gluetun is running, then recreate the stack with `docker compose up -d` in {dossier} and run the diagnosis again.',
    "Aucune connexion entrante n'arrive : le partage et le ratio baissent. Les telechargements continuent, et la protection VPN n'est pas en cause.": 'No incoming connection gets through: sharing and ratio drop. Downloads continue, and VPN protection is not at stake.',
    'Aucun port entrant obtenu': 'No incoming port obtained',
    'Verifiez que votre offre {fournisseur} autorise la redirection de port, puis redemarrez Gluetun et relancez le diagnostic.': 'Check that your {fournisseur} plan allows port forwarding, then restart Gluetun and run the diagnosis again.',
    'Port entrant desynchronise': 'Incoming port out of sync',
    'Rejouer la synchronisation du port Gluetun, puis relire le port ecoute par chaque client.': 'Rerun the Gluetun port synchronization, then read back the port each client listens on.',
    'Rejouer la synchronisation du port Gluetun': 'Rerun the Gluetun port synchronization',
    'Derive de configuration': 'Configuration drift',
    'Les conteneurs peuvent ne plus correspondre a stack.yml, et la prochaine regeneration par PlugArr (mise a jour, ajout de service) ecrasera les modifications faites a la main dans ces fichiers.': 'The containers may no longer match stack.yml, and the next regeneration by PlugArr (update, added service) will overwrite hand-made changes to these files.',
    "Relecture avant correction : aucun ecart de port a corriger, rien n'a ete modifie.": 'Read back before fixing: no port gap to correct, nothing was changed.',
    'Reparation refusee : liaison inconnue ou service adopte.': 'Repair refused: unknown connection or adopted service.',
    'Liaison retestee : {etat}': 'Connection retested: {etat}',
    'Controles du diagnostic': 'Diagnosis checks',
    'Aucun probleme detecte par les controles ci-dessus.': 'No problem detected by the checks above.',
    'Diagnostic de la pile': 'Stack diagnosis',
    '{libelle} :': '{libelle}:',
    '{problemes} probleme(s), {infos} information(s).': '{problemes} problem(s), {infos} note(s).',
    'CORRIGE': 'FIXED',
    'TOUJOURS EN ECHEC': 'STILL FAILING',
    'NON APPLIQUE': 'NOT APPLIED',
    "[dim]{nombre} correction(s) applicable(s) apres confirmation : `plugarr doctor --repair`. Ce diagnostic n'a rien modifie.[/dim]": '[dim]{nombre} fix(es) can be applied after confirmation: `plugarr doctor --repair`. This diagnosis changed nothing.[/dim]',
    "  Correction ignoree ; rien n'a ete modifie.": '  Fix skipped; nothing was changed.',
    '\nReparations : {corrigees} corrigee(s) a la relecture, {echecs} toujours en echec, {autres} non appliquee(s).': '\nRepairs: {corrigees} fixed on read-back, {echecs} still failing, {autres} not applied.',
    # Etat et API des services, relus par la console et par `doctor`.
    'Etat Docker': 'Docker status',
    'Docker Compose est injoignable : {erreur}': 'Docker Compose is unreachable: {erreur}',
    'Etat {service}': '{service} status',
    ' ; sante {sante}': '; health {sante}',
    'conteneur absent de cette pile Docker': 'container missing from this Docker stack',
    'etat Docker inconnu': 'unknown Docker state',
    'Consultez `docker compose logs --tail 100 {service}`, corrigez la cause puis redemarrez ce service.': 'Read `docker compose logs --tail 100 {service}`, fix the cause, then restart this service.',
    'API {service}': '{service} API',
    'repond, version {version}': 'responds, version {version}',
    'repond': 'responds',
    'Verifiez que {service} repond sur {adresse}, puis relancez le diagnostic.': 'Check that {service} responds at {adresse}, then run the diagnosis again.',
    "La base conserve probablement un autre mot de passe que le .env. Sauvegardez d'abord, puis restaurez le couple .env/volume d'origine ou utilisez la remise a zero Silo en acceptant la perte de sa seule base.": 'The database probably keeps a different password than .env. Back up first, then restore the original .env/volume pair, or use the Silo reset and accept losing its database alone.',
    "La version PostgreSQL ne correspond pas au volume. Ne supprimez pas la base : restaurez l'image precedente ou migrez le volume apres sauvegarde.": 'The PostgreSQL version does not match the volume. Do not delete the database: restore the previous image, or migrate the volume after a backup.',
    "Une migration Silo a echoue. Ne redemarrez pas en boucle et ne supprimez pas le volume : conservez la sauvegarde et revenez a l'image precedente.": 'A Silo migration failed. Do not restart in a loop and do not delete the volume: keep the backup and go back to the previous image.',
    "Silo n'atteint pas PostgreSQL ou Redis. Verifiez d'abord l'etat de ces deux dependances dans ce diagnostic.": 'Silo cannot reach PostgreSQL or Redis. First check the status of those two dependencies in this diagnosis.',
    'Consultez `docker compose logs --tail 100 silo silo-postgres silo-redis`. Sauvegardez avant toute remise a zero ; le diagnostic ne supprime rien.': 'Read `docker compose logs --tail 100 silo silo-postgres silo-redis`. Back up before any reset; the diagnosis deletes nothing.',
    # Constats de stockage en lecture seule : `doctor` n'ecrit aucun fichier d'essai.
    "{chemin} est introuvable : le disque ou le partage qui le porte n'est peut-etre pas monte.": '{chemin} cannot be found: the disk or share that holds it may not be mounted.',
    "{chemin} existe mais n'est pas un dossier.": '{chemin} exists but is not a directory.',
    "{chemin} est monte en lecture seule : aucune ecriture n'y reussira.": '{chemin} is mounted read-only: no write will succeed there.',
    "present ; constate sans ecriture d'essai": 'present; observed without a test write',
    'arborescence des donnees': 'data directory tree',
    '{dossiers} absent de {racine} : volume non monte, ou arborescence deplacee. Hardlinks non verifiables.': '{dossiers} missing from {racine}: volume not mounted, or tree moved. Hardlinks cannot be checked.',
    'lecture impossible de torrents/ ou media/ ({erreur}).': 'cannot read torrents/ or media/ ({erreur}).',
    "torrents/ et media/ sont sur deux systemes de fichiers differents : aucun hardlink n'est possible entre eux.": 'torrents/ and media/ are on two different filesystems: no hardlink is possible between them.',
    "torrents/ et media/ sur le meme systeme de fichiers ; constate sans ecriture d'essai": 'torrents/ and media/ on the same filesystem; observed without a test write',
    'configurations *arr': '*arr configurations',
    "config.xml absent pour {services} sous {racine} : ce dossier n'est peut-etre pas celui que voient les conteneurs.": 'config.xml missing for {services} under {racine}: this directory may not be the one the containers see.',
    'config.xml present pour {services}': 'config.xml present for {services}',
    '{service} : aucun montage /data, /downloads ou /media visible ; chemins a verifier.': '{service}: no /data, /downloads, or /media mount found; check paths.',
    "{service} : aucun montage de telechargements commun avec un client et un *arr ; verifiez les chemins d'import et les hardlinks avant tout cablage.": "{service}: no download mount shared by a client and an *arr; check import paths and hardlinks before wiring.",
    "Montage /downloads commun a {services} ({source}) ; les chemins actifs dans les applications et les hardlinks restent a verifier avant cablage.": "Shared /downloads mount for {services} ({source}); active application paths and hardlinks still need checking before wiring.",
    "Le montage de telechargements {source} est hors de la racine declaree {racine} ; verifiez les chemins et le systeme de fichiers avant cablage.": "The download mount {source} is outside the declared root {racine}; check paths and the filesystem before wiring.",
    '{service} : /data pointe vers {source}, different de la racine annoncee ({racine}).': '{service}: /data points to {source}, different from the specified root ({racine}).',
    'Instances en double : choisissez explicitement le conteneur a cabler.': 'Duplicate instances: explicitly choose the container to wire.',
    "[yellow]Ecoute sur {hote} : la page sera joignable depuis le reseau.[/yellow]\n[dim]Elle permet d'arreter vos services et affiche vos identifiants. Le jeton est la seule protection ; ne partagez pas l'URL.[/dim]": '[yellow]Listening on {hote}: the page will be reachable from the network.[/yellow]\n[dim]It can stop your services and shows your credentials. The token is the only protection; do not share the URL.[/dim]',
    "[red]Impossible d'ecouter sur {hote}:{port} : {erreur}[/red]": '[red]Cannot listen on {hote}:{port}: {erreur}[/red]',
    'Nouveau mot de passe': 'New password',
    '[dim]Deja installe : {chemin}. Reecriture.[/dim]': '[dim]Already installed: {chemin}. Rewriting.[/dim]',
    '[dim]Console : http://{hote}:{port} — au prochain demarrage de la machine.[/dim]': "[dim]Console: http://{hote}:{port} — at the machine's next boot.[/dim]",
    "Lancer avec la MACHINE et non a l'ouverture de session, pour administrer un serveur a distance. Demande root.": 'Start with the MACHINE rather than at login, to administer a server remotely. Needs root.',
    "[dim]Posez-en un d'abord :[/dim]": '[dim]Set one first:[/dim]',
    '[red]Ecoute sur le reseau sans mot de passe : refuse.[/red]': '[red]Listening on the network with no password: refused.[/red]',
    "une unite systeme s'installe en root. Relancez avec sudo :\n  sudo {commande}": (
        'a system unit is installed as root. Run it again with sudo:\n  sudo {commande}'
    ),
    'une unite systeme se retire en root. Relancez avec sudo.': 'a system unit is removed as root. Run it again with sudo.',
    "impossible de savoir a quel compte appartient stack.yml : l'unite tournerait sous un compte devine.": 'cannot tell which account owns stack.yml: the unit would run as a guessed account.',
    '[dim]Console : http://{hote}:{port} — au prochain demarrage de session.[/dim]': '[dim]Console: http://{hote}:{port} — at your next login session.[/dim]',
    "[dim]Vos medias dans {racine} ne sont PAS dedans, et c'est voulu.[/dim]": '[dim]Your media in {racine} is NOT in it, and that is deliberate.[/dim]',
    'Ecraser la configuration dans {config} et le projet dans {projet} ?': 'Overwrite the configuration in {config} and the project in {projet}?',
    '[dim]Demarrez la pile, puis `plugarr wire --project-dir {repertoire}` pour verifier que tout repond.[/dim]': '[dim]Start the stack, then run `plugarr wire --project-dir {repertoire}` to check that everything answers.[/dim]',
    'Supprimer definitivement {chemin} (bases, historiques, reglages) ?': 'Permanently delete {chemin} (databases, history, settings)?',
    'Confirmez une seconde fois : cette action est irreversible.': 'Confirm a second time: this action cannot be undone.',
    "[dim]Vos medias dans {racine} n'ont pas ete touches.[/dim]": '[dim]Your media in {racine} was not touched.[/dim]',
    '[dim]Aussi acceptees par --langue : {codes}[/dim]': '[dim]Also accepted by --langue: {codes}[/dim]',
    # -- preflight ---------------------------------------------------------------
    # Le premier tableau qu'on voit, en ligne de commande comme dans l'assistant.
    'binaire `docker` introuvable dans le PATH. Installez Docker Engine ou Docker Desktop, puis relancez.': '`docker` binary not found on PATH. Install Docker Engine or Docker Desktop, then run again.',
    'trouve : {chemin}': 'found: {chemin}',
    'daemon docker': 'docker daemon',
    'le binaire repond mais le daemon est injoignable ou trop lent. Demarrez Docker (Desktop, ou `systemctl start docker`). Detail : {detail}': 'the binary answers but the daemon is unreachable or too slow. Start Docker (Desktop, or `systemctl start docker`). Detail: {detail}',
    'version serveur {version}': 'server version {version}',
    'plugin `docker compose` absent. Installez docker-compose-plugin.': '`docker compose` plugin missing. Install docker-compose-plugin.',
    'libre': 'free',
    'deja utilise. Changez le port de {service} dans stack.yml.': "already in use. Change {service}'s port in stack.yml.",
    "publie deux fois par cette pile : {services}. `docker compose up` "
    "echouerait pour la pile entiere. Changez le port de l'un des deux "
    "dans stack.yml.": (
        "published twice by this stack: {services}. `docker compose up` would fail "
        "for the whole stack. Change one of the two ports in stack.yml."
    ),
    'occupe par votre propre pile plugarr': 'used by your own plugarr stack',
    'racine des donnees': 'data root',
    'racine des configurations': 'config root',
    'existe et est inscriptible': 'exists and is writable',
    'sera cree dans {parent}, qui est inscriptible': 'will be created in {parent}, which is writable',
    "{chemin} n'est pas dans un dossier : {obstacle} existe et n'en est pas un.": '{chemin} is not inside a directory: {obstacle} exists and is not one.',
    "impossible d'ecrire dans {obstacle} ({erreur}). Choisissez un autre emplacement : --data-root et --config-root, ou l'ecran des chemins dans l'assistant.": 'cannot write into {obstacle} ({erreur}). Pick another location: --data-root and --config-root, or the paths screen in the wizard.',
    'impossible de creer {source} ou {cible} : {erreur}': 'cannot create {source} or {cible}: {erreur}',
    'espace disque': 'disk space',
    'impossible de lire {chemin} : {erreur}': 'cannot read {chemin}: {erreur}',
    '{libres:.1f} Go libres': '{libres:.1f} GB free',
    ' - moins que le minimum conseille de {minimum} Go': ' - below the recommended minimum of {minimum} GB',
    'configuration existante': 'existing configuration',
    'aucune, installation neuve': 'none, fresh installation',
    'reprise : {services}': 'taking over: {services}',
    'dans {chemin}': 'in {chemin}',
    'dans le volume Docker {volumes}': 'in the Docker volume {volumes}',
    'dans {chemin}, et dans les volumes Docker {volumes}': 'in {chemin}, and in the Docker volumes {volumes}',
    '{services} ont deja un etat {ou}. Leurs mots de passe ne se relisent pas chez eux : PlugArr essaiera ceux de ses installations precedentes, et ne generera un mot de passe neuf que si aucun ne convient.': '{services} already have state {ou}. Their passwords cannot be read back from them: PlugArr will try those of its previous installations, and will only generate a new password if none fits.',
    'nom de projet': 'project name',
    'des conteneurs nommes {nom} tournent deja depuis {ailleurs}. Installer ici les REMPLACERA : Docker identifie une pile par son nom, pas par son repertoire. Les fichiers de {ailleurs} ne seront pas touches, mais ses services repartiront sur la configuration de {ici}.': 'containers named {nom} are already running from {ailleurs}. Installing here will REPLACE them: Docker identifies a stack by its name, not by its directory. The files in {ailleurs} will not be touched, but its services will restart on the configuration in {ici}.',
    # -- resultat de chaque etape de cablage ---------------------------------------
    # Ces fragments composent chaque ligne du rapport final : ce sont les plus
    # lus de tout le catalogue.
    'cree': 'created',
    'deja present': 'already present',
    'deja configure ({dossiers}), respecte': 'already configured ({dossiers}), respected',
    'aucun dossier racine configure': 'no root folder configured',
    'identifiants inconnus': 'credentials unknown',
    'identifiants mis a jour ({champs})': 'credentials updated ({champs})',
    'realigne ({champs})': 'realigned ({champs})',
    'client existant, categories laissees telles quelles': 'existing client, categories left as they are',
    'client existant, reglages laisses tels quels': 'existing client, settings left as they are',
    'creees : {noms}': 'created: {noms}',
    'aucune (deja presentes)': 'none (already present)',
    'posees : {noms}': 'set: {noms}',
    'aucune (deja completes)': 'none (already complete)',
    'assistant execute': 'wizard run',
    'assistant deja termine': 'wizard already completed',
    'accueil execute': 'setup run',
    'accueil deja termine': 'setup already completed',
    'utilisateur existant': 'existing user',
    'compte cree': 'account created',
    'compte cree, connexion toujours refusee meme apres redemarrage': 'account created, login still refused even after a restart',
    'aucun template choisi, rien a generer': 'no template chosen, nothing to generate',
    # -- boutons de chaque service sur la console ----------------------------------
    'etat inconnu': 'status unknown',
    'verification…': 'checking…',
    'demarrer': 'start',
    'redemarrer': 'restart',
    'arreter': 'stop',
    'renouveler': 'rotate',
    'Tirer un nouveau mot de passe et recabler': 'Draw a new password and re-wire',
    'Tirer une nouvelle cle API et recabler': 'Draw a new API key and re-wire',
    # -- erreurs de cablage --------------------------------------------------------
    # Ce qu'on ne voit que quand quelque chose casse : un service qui ne repond
    # pas, une reponse illisible, une session refusee. Ces phrases finissent dans
    # le rapport final et dans plugarr.log.
    'cause': 'cause',
    'action': 'action',
    'aucun': 'none',
    '{service} pret': '{service} ready',
    "{service} n'a pas repondu en {secondes:.0f}s. Dernier retour : {dernier}": '{service} did not answer within {secondes:.0f}s. Last result: {dernier}',
    "{service} n'est jamais devenu disponible": '{service} never became available',
    "Configurer mon telephone": "Set up my phone",
    "qbRemote 1.8.0 : serveur « {nom} » vers {schema}://{hote}:{port}.": "qbRemote 1.8.0: server “{nom}” at {schema}://{hote}:{port}.",
    "Fusion avec votre sauvegarde : ajoutees : {ajoutees} ; remplacees : {remplacees} ; gardees : {gardees}. Tout le reste de votre sauvegarde est conserve.": "Merged with your backup: added: {ajoutees}; replaced: {remplacees}; kept: {gardees}. Everything else in your backup is kept.",
    "Fichier impossible a produire : {erreur}": "File could not be produced: {erreur}",
    "Scannez avec l'appareil photo du telephone, connecte au meme Wi-Fi que ce serveur. Le lien sert une seule fois, pendant {minutes} min. Le fichier arrive dans Telechargements : restaurez-le ensuite dans l'application.": "Scan with the phone camera, on the same Wi-Fi as this server. The link works once, for {minutes} min. The file lands in Downloads: then restore it in the app.",
    "J'ai sauvegarde mes reglages nzb360. La restauration de ce ZIP remplace tous mes reglages nzb360.": "I backed up my nzb360 settings. Restoring this ZIP replaces all my nzb360 settings.",
    "J'ai sauvegarde mes reglages qbRemote. La restauration remplace tous mes serveurs qbRemote.": "I backed up my qbRemote settings. Restoring replaces all my qbRemote servers.",
    "{nombre} application(s) incluse(s) pour Dashboarr.": "{nombre} service(s) included for Dashboarr.",
    "Sur le Wi-Fi « {ssid} », {nombre} application(s) basculent sur l'adresse locale.": "On Wi-Fi “{ssid}”, {nombre} service(s) switch to the local address.",
    "nzb360 24.4.1 : {nombre} application(s).": "nzb360 24.4.1: {nombre} service(s).",
    "Client torrent": "Torrent client",
    "Profil « {nom} » {etat} (n° {id}), a cote de vos profils. Rien n'est remplace. Dans nzb360, choisissez « {nom} » en bas du menu.": "“{nom}” profile {etat} (no. {id}), next to your profiles. Nothing is replaced. In nzb360, pick “{nom}” at the bottom of the menu.",
    "Mot de passe incorrect pour cette sauvegarde qbRemote.": "Wrong password for this qbRemote backup.",
    "Ce fichier n'est pas une sauvegarde lisible pour cette application.": "This file is not a readable backup for this app.",
    "[green]Fichier enregistre : {chemin}[/green]\n[dim]Il contient vos secrets : gardez-le prive.[/dim]": "[green]File saved: {chemin}[/green]\n[dim]It contains your secrets: keep it private.[/dim]",
    "Choisissez votre application : PlugArr prepare le fichier a restaurer, ou les champs a recopier. [dim]Un test depuis le serveur ne remplace pas le test du telephone.[/dim]": "Choose your app: PlugArr prepares the file to restore, or the fields to copy. [dim]A check from the server does not replace a phone test.[/dim]",
    "Afficher les secrets": "Show secrets",
    "J'ai sauvegarde mes reglages : la restauration les remplace.": "I backed up my settings: restoring replaces them.",
    "Enregistrer le fichier": "Save the file",
    "Envoyer au telephone (QR code)": "Send to the phone (QR code)",
    "Dans Dashboarr : Parametres -> Sauvegarde -> Importer. Ce fichier contient vos secrets : gardez-le prive.": "In Dashboarr: Settings -> Backup -> Import. This file contains your secrets: keep it private.",
    "Export impossible : adresse ou identifiants de qBittorrent indisponibles pour ce reseau.": "Export unavailable: qBittorrent address or credentials missing for this network.",
    "Sur le Wi-Fi « {ssid} », qbRemote utilisera {hote}.": "On Wi-Fi “{ssid}”, qbRemote will use {hote}.",
    "Choisissez un mot de passe d'au moins {nombre} caracteres : qbRemote le demandera.": "Choose a password of at least {nombre} characters: qbRemote will ask for it.",
    "Fusion : saisissez le mot de passe de votre sauvegarde ; le fichier produit utilise le meme.": "Merge: enter your backup password; the produced file uses the same one.",
    "Aucune application compatible selectionnee.": "No compatible service selected.",
    "Adresse indisponible pour ce reseau.": "Address unavailable for this network.",
    "Connectez le telephone au meme reseau que le serveur.": "Connect the phone to the server's network.",
    "Testez depuis le telephone en 4G/5G.": "Test from the phone on mobile data.",
    "Ce fichier n'est pas une sauvegarde nzb360 lisible : export sans fusion.": "This file is not a readable nzb360 backup: export without merge.",
    "aucune": "none",
    "Adresse ou identifiants de qBittorrent indisponibles.": "qBittorrent address or credentials unavailable.",
    "Windows peut afficher une fenetre du pare-feu pour PlugArr : cliquez « Autoriser ».": "Windows may show a firewall window for PlugArr: click “Allow”.",
    "Export impossible : un champ depasse la taille prise en charge.": "Export unavailable: a field exceeds the supported size.",
    "Non incluses (adresse ou identifiants indisponibles) : {noms}.": "Not included (address or credentials unavailable): {noms}.",
    "Sur le Wi-Fi « {ssid} », {nombre} application(s) passent sur l'adresse locale.": "On Wi-Fi “{ssid}”, {nombre} service(s) switch to the local address.",
    "Exclues (adresse ou identifiants indisponibles) : {noms}.": "Excluded (address or credentials unavailable): {noms}.",
    "Nom": "Name",
    "URL complete": "Full URL",
    "Hote": "Host",
    "Remplacer {nom} ({adresse}) par celui de PlugArr": "Replace {nom} ({adresse}) with PlugArr's",
    "Active": "Enabled",
    "Desactive": "Disabled",
    "Chemin de base": "Base path",
    "Utilisateur": "Username",
    "mis a jour": "updated",
    "ajoute": "added",
    "Dans un profil separe « PlugArr » (rien n'est remplace)": "In a separate “PlugArr” profile (nothing is replaced)",
    "Dans mon profil Default, service par service": "In my Default profile, service by service",
    "Autre (champs a recopier)": "Other (fields to copy)",
    "Reseau local": "Local network",
    "A distance": "Remote",
    "Vos applications restent joignables depuis votre reseau seulement.": "Your applications stay reachable from your network only.",
    "Chaque application recoit une adresse HTTPS sur votre domaine. Les sous-domaines doivent pointer vers votre connexion publique, et la box doit transmettre les ports 80 et 443 a cette machine.": "Each application gets an HTTPS address on your domain. The subdomains must point to your public connection, and your router must forward ports 80 and 443 to this machine.",
    "Vos appareils rejoignent le reseau prive Tailscale de ce serveur. Sur Linux, PlugArr prepare Tailscale et donne le lien de connexion a la fin.": "Your devices join this server's private Tailscale network. On Linux, PlugArr sets up Tailscale and gives the login link at the end.",
    "[b]Acces distant[/b]  {mode}": "[b]Remote access[/b]  {mode}",
    "[b]Acces distant[/b]  {message}": "[b]Remote access[/b]  {message}",
    "Choisissez comment joindre vos applications hors de chez vous. [dim]Rien n'est active maintenant : l'activation se fait apres l'installation, depuis le rapport.[/dim]": "Choose how to reach your applications away from home. [dim]Nothing is enabled now: activation happens after installation, from the report.[/dim]",
    "Suivant": "Next",
    "Je comprends que cette passerelle rend ces applications joignables hors de chez moi.": "I understand this gateway makes these applications reachable away from home.",
    "  Lien d'association Tailscale : {lien}": "  Tailscale association link: {lien}",
    "Configuration de l'acces distant en cours...": "Configuring remote access...",
    "Local uniquement": "Local only",
    "HTTPS avec votre domaine": "HTTPS with your domain",
    "Tailscale (reseau prive)": "Tailscale (private network)",
    "Tunnel Cloudflare (sans port ouvert)": "Cloudflare Tunnel (no open port)",
    "Adresses HTTPS sur mon domaine gere par Cloudflare": "HTTPS addresses on my Cloudflare-managed domain",
    "Jeton d'API Cloudflare (Zone:Read et DNS:Edit sur la zone)": "Cloudflare API token (Zone:Read and DNS:Edit on the zone)",
    "Port HTTPS, 443 par defaut": "HTTPS port, 443 by default",
    "Port HTTPS invalide : un nombre entre 1 et 65535.": "Invalid HTTPS port: a number between 1 and 65535.",
    "Avec votre domaine : le certificat s'obtient par le DNS, sans ouvrir de port. Dans Cloudflare : My Profile, API Tokens, Create Token, Custom token, droits Zone Read et DNS Edit limites a votre zone. Ce n'est pas le jeton du tunnel. Les enregistrements A a creer sont donnes apres l'installation.": "With your domain: the certificate is obtained through DNS, without opening any port. In Cloudflare: My Profile, API Tokens, Create Token, Custom token, with Zone Read and DNS Edit permissions limited to your zone. This is not the tunnel token. The A records to create are listed after installation.",
    "  Enregistrements a creer (Cloudflare : DNS, Records, Add record, Proxy status DNS only) :": "  Records to create (Cloudflare: DNS, Records, Add record, Proxy status DNS only):",
    "    {nom} : Type A, IPv4 address {adresse}": "    {nom}: Type A, IPv4 address {adresse}",
    "[b]Sous-domaines[/b] [dim](modifiables)[/dim]": "[b]Subdomains[/b] [dim](editable)[/dim]",
    "Commande ou jeton du tunnel, copie depuis Cloudflare": "Tunnel command or token, copied from Cloudflare",
    "Jeton enregistre : laissez vide pour le garder": "Token saved: leave empty to keep it",
    "La console en conteneur ne connait pas encore cet acces distant. Desactivez-la, ou choisissez un autre acces.": "The containerized console does not know this remote access yet. Disable it, or choose another access.",
    "Adresses HTTPS sur votre domaine gere par Cloudflare, sans ouvrir de port, meme derriere un CGNAT. Dans Cloudflare : Networking, Tunnels, Create a tunnel, choisissez Docker et collez la commande affichee. Creez un tunnel reserve a PlugArr. Les routes a ajouter sont donnees apres l'installation.": "HTTPS addresses on your Cloudflare-managed domain, without opening any port, even behind CGNAT. In Cloudflare: Networking, Tunnels, Create a tunnel, choose Docker and paste the displayed command. Create a tunnel reserved for PlugArr. The routes to add are listed after installation.",
    "  Routes du tunnel (Cloudflare : Networking, Tunnels, onglet Routes, Add route, Published application) :": "  Tunnel routes (Cloudflare: Networking, Tunnels, Routes tab, Add route, Published application):",
    "    {service} : Subdomain {sous_domaine}, Domain {domaine}, Service URL {url}": "    {service}: Subdomain {sous_domaine}, Domain {domaine}, Service URL {url}",
    "Indiquez un domaine seul et choisissez au moins une application.": "Enter a domain only and choose at least one application.",
    "Activer l'acces distant": "Enable remote access",
    "Actualiser": "Refresh",
    "Desactiver": "Disable",
    "Verification distante impossible. Verifiez Docker, le reseau et les identifiants des applications.": "Remote check impossible. Check Docker, the network and the application credentials.",
    "Acces distant": "Remote access",
    "Importer la selection": "Import selection",
    "a importer": "to import",
    "inconnu de ce Prowlarr": "unknown to this Prowlarr",
    "[dim]{importables} indexeur(s) a importer sur {total} dans la sauvegarde.[/dim]": "[dim]{importables} indexer(s) to import out of {total} in the backup.[/dim]",
    "Examiner la sauvegarde": "Inspect backup",
    "[yellow]Indiquez le chemin de la sauvegarde Prowlarr.[/yellow]": "[yellow]Enter the path of the Prowlarr backup.[/yellow]",
    "[yellow]Prowlarr n'est pas encore pret.[/yellow]": "[yellow]Prowlarr is not ready yet.[/yellow]",
    "[red]Sauvegarde illisible : {erreur}[/red]": "[red]Unreadable backup: {erreur}[/red]",
    "[b]Mises a jour disponibles[/b]  [yellow]recherche impossible : {erreur}[/yellow]": "[b]Available updates[/b]  [yellow]search failed: {erreur}[/yellow]",
    "[b]Mises a jour disponibles[/b]  toutes les applications sont dans leur derniere version.": "[b]Available updates[/b]  every application is on its latest version.",
    "[dim]Elle reste disponible tant que l'assistant est ouvert ; ensuite, lancez administration.sh.[/dim]": "[dim]It stays available while the wizard is open; afterwards, run administration.sh.[/dim]",
    "[cyan]Reglages repris : les ecrans Chemins, VPN et Qualite ont ete passes.[/cyan] [dim]« Modifier les reglages » pour y revenir.[/dim]": "[cyan]Settings resumed: the Paths, VPN and Quality screens were skipped.[/cyan] [dim]“Change settings” to go back to them.[/dim]",
    "Modifier les reglages": "Change settings",
    "Revoir les reglages et reessayer": "Review settings and try again",
    "[b]Mises a jour disponibles[/b]  [dim]recherche...[/dim]": "[b]Available updates[/b]  [dim]searching...[/dim]",
    "Ouvrir l'administration": "Open administration",
    "[dim]PlugArr installe les versions qu'il a testees ; ces mises a jour se font ensuite depuis l'administration.[/dim]": "[dim]PlugArr installs the versions it has tested; these updates are then applied from the administration.[/dim]",
    "[dim]Non verifiees : {noms}[/dim]": "[dim]Not checked: {noms}[/dim]",
    "[green]Administration ouverte dans votre navigateur.[/green]": "[green]Administration opened in your browser.[/green]",
    "[yellow]Aucun navigateur ici : ouvrez cette adresse sur cette machine.[/yellow]": "[yellow]No browser here: open this address on this machine.[/yellow]",
    "[b]Mises a jour disponibles[/b]": "[b]Available updates[/b]",
    "Ces adresses ({hote}) ne sont joignables que depuis le reseau du serveur. Depuis ce poste, ouvrez un proxy SSH avec {commande}, puis un navigateur configure sur le proxy SOCKS {proxy}. L'acces Tailscale de PlugArr est l'autre voie.": "These addresses ({hote}) can only be reached from the server's network. From this computer, open an SSH proxy with {commande}, then a browser set to the SOCKS proxy {proxy}. PlugArr's Tailscale access is the other way.",
    "montee en lecture seule dans la console : controlee a l'installation": 'mounted read-only in the console: checked at install time',
    "test des hardlinks impossible : {source} n'accepte pas d'ecriture ici ({erreur}).": "hardlink test impossible: {source} is not writable here ({erreur}).",
    "{host}:{port} ({service}) ne repond pas depuis la machine elle-meme. Sur un VPS, l'IP publique est souvent traduite par le fournisseur et n'appartient pas a la machine : indiquez son adresse privee comme adresse de la machine.": "{host}:{port} ({service}) does not answer from the machine itself. On a VPS, the public IP is often translated by the provider and does not belong to the machine: enter its private address as the machine address.",
    "{host}:{port} ({service}) refuse les connexions venant des conteneurs. Le pare-feu de la machine les bloque probablement : autorisez les interfaces docker0 et br-* (cause : {cause}).": "{host}:{port} ({service}) refuses connections from containers. The machine firewall is probably blocking them: allow the docker0 and br-* interfaces (cause: {cause}).",
    'verifiez que {adresse} est joignable et que le conteneur tourne': 'check that {adresse} is reachable and that the container is running',
    'le config.xml pre-seme a peut-etre ete ecrase. Relancez `plugarr doctor`.': 'the pre-seeded config.xml may have been overwritten. Run `plugarr doctor`.',
    'le gabarit renvoye par /schema a peut-etre change de forme': 'the template returned by /schema may have changed shape',
    '{service} ne peut pas ecrire dans {dossier}': '{service} cannot write into {dossier}',
    "cote hote, ce dossier est {hote} : il existe deja et n'appartient pas a {puid}:{pgid}, les identifiants sous lesquels tournent vos conteneurs. Rendez-le lui avec `sudo chown {puid}:{pgid} {hote}` — le contenu peut rester tel quel — puis relancez l'installation.": 'on the host, that folder is {hote}: it already exists and does not belong to {puid}:{pgid}, the identifiers your containers run under. Hand it over with `sudo chown {puid}:{pgid} {hote}` — its contents can stay as they are — then run the installation again.',
    '{service} : implementation {implementation} absente de {ressource}/schema': '{service}: implementation {implementation} missing from {ressource}/schema',
    'implementations disponibles : {liste}': 'available implementations: {liste}',
    "la version de l'application ne propose peut-etre pas ce connecteur": 'this version of the application may not offer that connector',
    '{service} : aucun profil dans {ressource}': '{service}: no profile in {ressource}',
    'la liste est vide': 'the list is empty',
    "l'application a-t-elle fini son initialisation ?": 'has the application finished initialising?',
    '{service} : identifiants refuses': '{service}: credentials refused',
    'la WebUI a repondu "Fails."': 'the WebUI answered "Fails."',
    'le qBittorrent.conf pre-seme a peut-etre ete ecrase. Relancez `plugarr doctor`.': 'the pre-seeded qBittorrent.conf may have been overwritten. Run `plugarr doctor`.',
    'qbittorrent : reponse illisible sur les categories': 'qbittorrent: unreadable response on the categories',
    'les identifiants sont probablement refuses': 'the credentials are probably being refused',
    '{service} : creation de la categorie {categorie} refusee': '{service}: creating the category {categorie} was refused',
    'la version de qBittorrent expose-t-elle bien ces reglages ?': 'does this version of qBittorrent expose those settings?',
    'indexeur {nom} inconnu de votre Prowlarr': 'indexer {nom} unknown to your Prowlarr',
    'aucune definition de ce nom': 'no definition by that name',
    'utilisez `plugarr indexers search <terme>` pour trouver le nom exact': 'use `plugarr indexers search <term>` to find the exact name',
    'aucun detail renvoye par Prowlarr': 'no detail returned by Prowlarr',
    "l'assistant de demarrage a peut-etre deja ete termine manuellement": 'the startup wizard may already have been completed by hand',
    'aucun AccessToken dans la reponse': 'no AccessToken in the response',
    'Jellyfin : cle API introuvable apres creation': 'Jellyfin: API key not found after creation',
    'aucune entree {application} dans /Auth/Keys': 'no {application} entry in /Auth/Keys',
    "verifiez que l'utilisateur administrateur a bien ete cree": 'check that the administrator user really was created',
    "l'API d'autobrr a peut-etre change de forme": "autobrr's API may have changed shape",
    "l'API a peut-etre change de forme": 'the API may have changed shape',
    "autobrr : {service} n'est pas un type connu": 'autobrr: {service} is not a known type',
    'completez CLIENT_TYPES apres verification contre une instance': 'extend CLIENT_TYPES after verifying against a real instance',
    'qui : creation du compte initial impossible': 'qui: cannot create the initial account',
    "l'API de qui a peut-etre change de forme": "qui's API may have changed shape",
    'le mot de passe enregistre ne correspond pas au compte existant': 'the stored password does not match the existing account',
    'verifiez que qBittorrent est demarre': 'check that qBittorrent is running',
    'aucune instance a cette adresse': 'no instance at that address',
    "l'accueil a peut-etre deja ete termine manuellement": 'the setup may already have been completed by hand',
    'aucun jeton dans la reponse': 'no token in the response',
    'les identifiants annonces sont-ils bien ceux du compte ?': "are the announced credentials really the account's?",
    'completez LIBRARY_TYPES apres verification contre une instance': 'extend LIBRARY_TYPES after verifying against a real instance',
    'Audiobookshelf accepterait, mais laisserait le compte sans protection': 'Audiobookshelf would accept it, but would leave the account unprotected',
    'laissez PlugArr generer le mot de passe': 'let PlugArr generate the password',
    "le corps attendu est decrit dans /app/seerr-api.yml de l'image": "the expected body is described in the image's /app/seerr-api.yml",
    'la cle API est-elle la bonne ?': 'is the API key the right one?',
    "le nom d'hote appelant est-il dans host_whitelist ?": 'is the calling hostname in host_whitelist?',
    'depot des templates injoignable : {erreur}': 'template repository unreachable: {erreur}',
    'le depot des templates a repondu HTTP {code}': 'the template repository answered HTTP {code}',
    'manifeste des templates illisible': 'template manifest unreadable',
    # -- avertissements et echecs du cablage ---------------------------------------
    ' - introuvable a la relecture': ' - not found when read back',
    ', test OK': ', test OK',
    ' - le test de connexion a echoue': ' - the connection test failed',
    'connexion verifiee': 'login verified',
    'declaree': 'declared',
    'deja declaree': 'already declared',
    'generation impossible': 'cannot generate',
    'aucun detail': 'no detail',
    'aucun fichier rempli': 'no file filled in',
    'aucun identifiant genere, rien a verifier': 'no credentials generated, nothing to check',
    'synchronise, aucun profil a creer': 'synced, no profile to create',
    '{nombre} deja configure': '{nombre} already configured',
    '{nombre} deja configures': '{nombre} already configured',
    ', declares : {noms}': ', declared: {noms}',
    'aucun (deja presents)': 'none (already present)',
    'actif, rafraichi toutes les {minutes} min': 'on, refreshed every {minutes} min',
    ' (change : {champs})': ' (changed: {champs})',
    ' (deja actif)': ' (already on)',
    'conteneurs existants arretes avant pre-semis': 'existing containers stopped before pre-seeding',
    'aucun conteneur a arreter': 'no container to stop',
    'docker compose stop a echoue': 'docker compose stop failed',
    'telechargement ou verification de {nombre} images : {services}': 'downloading or checking {nombre} images: {services}',
    '{nombre} images pretes': '{nombre} images ready',
    'creation et demarrage des conteneurs Docker': 'creating and starting Docker containers',
    'attente de {service} : verification de son API': 'waiting for {service}: checking its API',
    "{service} n'a aucun dossier racine et plugarr ne peut pas deviner votre arborescence. Ajoutez-le dans {service} avant d'importer.": '{service} has no root folder and plugarr cannot guess your directory tree. Add one in {service} before importing.',
    "{service} a une configuration prealable dans {dossier}, et son mot de passe n'y est stocke que hache. PlugArr a essaye les {nombre} mots de passe qu'il connait pour ce service : aucun n'est accepte. Supprimez ce dossier pour repartir a zero — vous perdrez ce que ce service seul contenait, pas vos medias.": '{service} already has a configuration in {dossier}, and its password is stored hashed only. PlugArr tried the {nombre} passwords it knows for this service: none is accepted. Delete that folder to start over — you will lose what that service alone held, not your media.',
    "{service} a une configuration prealable dans {dossier}. Son mot de passe n'y est stocke que hache : PlugArr ne peut pas le retrouver, et celui qu'il annonce est refuse. Aucune installation precedente de PlugArr n'est connue sur cette machine — ce service a donc ete configure autrement. Supprimez ce dossier pour repartir a zero.": '{service} already has a configuration in {dossier}. Its password is stored hashed only: PlugArr cannot recover it, and the one it announces is refused. No previous PlugArr installation is known on this machine — so this service was configured some other way. Delete that folder to start over.',
    'Le mot de passe de {service} est hache dans sa configuration : plugarr ne peut pas le lire. Passez --dl-user et --dl-pass.': "{service}'s password is hashed in its configuration: plugarr cannot read it. Pass --dl-user and --dl-pass.",
    "le telechargement automatique RSS n'a pas pu etre active": 'RSS auto-downloading could not be turned on',
    '{service} -> jellyfin : cle API Jellyfin absente': '{service} -> jellyfin: Jellyfin API key missing',
    "l'etape jellyfin/setup ne s'est pas executee ou a echoue": 'the jellyfin/setup step did not run, or failed',
    'relancez `plugarr wire` : la cle est creee par cette etape': 'run `plugarr wire` again: the key is created by that step',
    "l'analyse des bibliotheques n'a pas pu etre lancee": 'the library scan could not be started',
    'categories sans repertoire : {noms}': 'categories with no directory: {noms}',
    "{fichier} ecarte : {service} etait configure par plusieurs fichiers, ce que Recyclarr refuse — il n'en synchronisait alors aucun. Le fichier est renomme, pas efface.": '{fichier} set aside: {service} was configured by several files, which Recyclarr refuses — it then synced none of them. The file is renamed, not deleted.',
    "{fichier} contient encore un marqueur : la synchronisation echouera tant qu'il est la": '{fichier} still holds a marker: the sync will fail as long as it is there',
    "Recyclarr a ecarte des instances en double : aucun profil n'a ete pose. Verifiez le contenu de configs/.": 'Recyclarr set aside duplicate instances: no profile was applied. Check the contents of configs/.',
    'premiere synchronisation echouee ({cause}). La configuration est ecrite : Recyclarr reessaiera a sa planification quotidienne.': 'first sync failed ({cause}). The configuration is written: Recyclarr will try again on its daily schedule.',
    "les identifiants annonces pour {service} n'ouvrent pas l'interface. Definissez-en depuis Settings > General.": 'the credentials announced for {service} do not open the UI. Set some from Settings > General.',
    'qui ne parvient pas a joindre {adresse} ({cause})': 'qui cannot reach {adresse} ({cause})',
    'erreur inattendue ({genre}) : {erreur}': 'unexpected error ({genre}): {erreur}',
    'ceci est un defaut de plugarr, pas de votre installation': 'this is a defect in plugarr, not in your installation',
    'le serveur de controle de Gluetun est injoignable depuis ce conteneur': "Gluetun's control server is unreachable from this container",
    'reponse illisible de Gluetun : {reponse}': 'unreadable response from Gluetun: {reponse}',
    'Gluetun ne rapporte aucune adresse publique : le tunnel est-il monte ?': 'Gluetun reports no public address: is the tunnel up?',
    'NON PROTEGE : le tunnel ressort sur VOTRE adresse publique ({pays}, {operateur}). Verifiez la configuration du fournisseur.': "NOT PROTECTED: the tunnel exits on YOUR own public address ({pays}, {operateur}). Check the provider's configuration.",
    "sortie par {pays}, {operateur} (adresse de l'hote indeterminable)": 'exits through {pays}, {operateur} (host address undeterminable)',
    'sortie par {pays}, {operateur}, differente de la votre': 'exits through {pays}, {operateur}, different from your own',
    'aucun VPN configure : {clients} sort par votre connexion': 'no VPN configured: {clients} goes out through your own connection',
    'conteneur arrete': 'container stopped',
    'NON PROTEGE : le conteneur est sur le reseau {reseau}, pas dans le tunnel. Tout torrent lance sort par votre connexion. Regenerez la pile puis redemarrez-la.': 'NOT PROTECTED: the container is on the {reseau} network, not in the tunnel. Any torrent started goes out through your own connection. Regenerate the stack and restart it.',
    "il partage la pile reseau d'un AUTRE conteneur que {attendu} ({reseau}...)": 'it shares the network stack of a DIFFERENT container than {attendu} ({reseau}...)',
    '[dim]{nombre} choix qui acceptent les connexions entrantes, sur les {total} de Gluetun {version}. Les autres sont masques : le tunnel ne demarrerait pas.[/dim]': '[dim]{nombre} choices that accept incoming connections, out of the {total} in Gluetun {version}. The others are hidden: the tunnel would not start.[/dim]',
    'Essayer la configuration': 'Try this configuration',
    "[dim]Tunnel d'essai en cours, jusqu'a {attente} secondes…[/dim]":  '[dim]Trial tunnel running, up to {attente} seconds…[/dim]',
    "[yellow]Completez d'abord : {manques}[/yellow]":  '[yellow]Fill in first: {manques}[/yellow]',
    'rien a essayer': 'nothing to try',
    "Gluetun n'a pas demarre : {cause}":  'Gluetun did not start: {cause}',
    'tunnel etabli avec {fournisseur}, sortie par {pays}': 'tunnel established with {fournisseur}, exiting through {pays}',
    'aucun tunnel etabli en {attente} secondes. La cle est peut-etre fausse, mais le fournisseur peut aussi etre indisponible.': 'no tunnel established in {attente} seconds. The key may be wrong, but the provider may also be unavailable.',
    '{fournisseur} refuse cette configuration : aucun serveur ne correspond au lieu et au port entrant demandes': '{fournisseur} rejects this configuration: no server matches the location and incoming port requested',
    "{fournisseur} refuse cette configuration : la cle privee WireGuard n'est pas valide":  '{fournisseur} rejects this configuration: the WireGuard private key is not valid',
    'aucun tunnel etabli en {attente} secondes. Les identifiants sont peut-etre faux, mais le fournisseur peut aussi etre indisponible.': 'no tunnel established in {attente} seconds. The credentials may be wrong, but the provider may also be unavailable.',
    "{fournisseur} refuse ces identifiants OpenVPN : l'identifiant ou le mot de passe n'est pas le bon": '{fournisseur} rejects these OpenVPN credentials: the username or the password is wrong',
    "Chez ProtonVPN en OpenVPN, le port entrant depend du suffixe de l'identifiant : essayez d'ajouter +pmp a la fin du votre.": 'With ProtonVPN over OpenVPN, the incoming port depends on the username suffix: try adding +pmp at the end of yours.',
    "NON PROTEGE : {conteneur} est sur le reseau {reseau}, pas dans le tunnel. plugarr ne gere pas ce conteneur et ne peut pas l'y placer : il faut le recreer vous-meme avec network_mode: container:{gluetun}.": 'NOT PROTECTED: {conteneur} is on network {reseau}, not in the tunnel. plugarr does not manage this container and cannot put it there: you have to recreate it yourself with network_mode: container:{gluetun}.',
    "{clients} n'ecoute toujours pas {port}": '{clients} is still not listening on {port}',
    "{clients} ecoute maintenant {port}": '{clients} is now listening on {port}',
    'aucun port obtenu aupres de {fournisseur} : le client ne recevra pas de connexions entrantes': 'no port obtained from {fournisseur}: the client will not receive incoming connections',
    'ecoute sur {port}': 'listening on {port}',
    "desynchronise : le VPN a ouvert {annonce}, le client ecoute {port}. Aucune connexion entrante n\'arrive.":  'out of sync: the VPN opened {annonce}, the client listens on {port}. No incoming connection gets through.',
    '{services} etaient accroches a un Gluetun detruit, rattaches au tunnel': '{services} were attached to a destroyed Gluetun, reconnected to the tunnel',
    'impossible de rattacher {services} au tunnel : lancez `plugarr doctor`': 'could not reattach {services} to the tunnel: run `plugarr doctor`',
    "{chemin} n'est pas sous {racine} : suppression refusee": '{chemin} is not under {racine}: deletion refused',
    '{chemin} est un lien symbolique : suppression refusee': '{chemin} is a symbolic link: deletion refused',
    '{chemin} existe encore apres le nettoyage': '{chemin} still exists after cleanup',
    'impossible de supprimer le volume Docker {volume} : {detail}': 'could not delete Docker volume {volume}: {detail}',
    "impossible de retirer l'ancienne pile Docker avant nettoyage : {detail}": 'could not remove the old Docker stack before cleanup: {detail}',
    'cause inconnue': 'unknown cause',
    'Le fichier compose genere est invalide : {cause}': 'The generated compose file is invalid: {cause}',
    'aucun service selectionne': 'no service selected',
    'le chemin ne peut pas etre vide': 'the path cannot be empty',
    'le fournisseur VPN (--vpn-provider)': 'the VPN provider (--vpn-provider)',
    'la cle privee WireGuard (--vpn-key)': 'the WireGuard private key (--vpn-key)',
    'les identifiants OpenVPN (--vpn-user et --vpn-pass)': 'the OpenVPN credentials (--vpn-user and --vpn-pass)',
    'le registre demande une authentification non geree': 'the registry demands an authentication we do not handle',
    'deja gere par plugarr': 'already managed by plugarr',
    'stack existante : plugarr ne gere pas ces conteneurs': 'existing stack: plugarr does not manage these containers',
    'Prowlarr est seul : aucune application a alimenter': 'Prowlarr is on its own: no application to feed',
    'aucun client de telechargement detecte : les *arr ne seront pas rattaches': 'no download client detected: the *arr will not be attached',
    "le volume /config n'est pas monte depuis l'hote : impossible de lire la cle API": 'the /config volume is not mounted from the host: cannot read the API key',
    'arret des conteneurs (une base copiee a chaud est corrompue)': 'stopping the containers (a database copied hot comes out corrupt)',
    'redemarrage des conteneurs': 'restarting the containers',
    'sauvegarde creee mais redemarrage des conteneurs echoue : {detail}': 'backup created, but restarting the containers failed: {detail}',
    "sabnzbd.ini existant, port et liste d'hotes deja alignes": 'sabnzbd.ini already there, port and host list already aligned',
    'Gerer vos indexeurs dans Prowlarr.': 'Manage your indexers in Prowlarr.',
    "Prowlarr n'est pas installe dans cette stack.": 'Prowlarr is not installed in this stack.',
    'Nom exact de la definition (voir `search`).': 'Exact name of the definition (see `search`).',
    'Identifiant sous la forme cle=valeur. Repetable.': 'Credential as key=value. Repeatable.',
    "[yellow]Aucun VPN n'est configure pour le client torrent.[/yellow]\n[dim]Le trafic BitTorrent sortira sur l'adresse IP publique de cette machine, visible par les autres pairs.[/dim]": "[yellow]No VPN is configured for the torrent client.[/yellow]\n[dim]BitTorrent traffic will leave through this machine's public IP address, visible to other peers.[/dim]",
    # -- derniers messages du chemin d'echec -----------------------------------------
    ' (deja posee)': ' (already set)',
    'deja configure': 'already configured',
    # -- import d'indexeurs depuis une sauvegarde Prowlarr ----------------------
    "client de telechargement {nom} absent : client par defaut de Prowlarr": (
        "download client {nom} missing: Prowlarr default client"
    ),
    "definition absente de ce Prowlarr": "definition missing from this Prowlarr",
    "etiquettes absentes de ce Prowlarr, retirees : {noms}": (
        "tags missing from this Prowlarr, removed: {noms}"
    ),
    "reglages absents de cette version de la definition, ignores : {noms}": (
        "settings missing from this version of the definition, ignored: {noms}"
    ),
    "Afficher ce qui serait importe, sans rien ecrire.": "Show what would be imported, without writing anything.",
    "Sauvegarde Prowlarr (.zip), archive PlugArr ou prowlarr.db.": (
        "Prowlarr backup (.zip), PlugArr archive or prowlarr.db."
    ),
    "[dim]Non importes, volontairement : {liste}[/dim]": "[dim]Deliberately not imported: {liste}[/dim]",
    "[dim]{nom} : deja configure[/dim]": "[dim]{nom}: already configured[/dim]",
    "[yellow]{nom} : definition absente de ce Prowlarr, ignore[/yellow]": (
        "[yellow]{nom}: definition missing from this Prowlarr, skipped[/yellow]"
    ),
    "{nom} : serait importe": "{nom}: would be imported",
    'introuvable a la relecture': 'not found when read back',
    'la session est-elle bien authentifiee ?': 'is the session properly authenticated?',
    'pas de profil de client de telechargement pour {service}. Connus : {liste}': 'no download client profile for {service}. Known: {liste}',
    '{chemin} introuvable depuis cette machine': '{chemin} not found from this machine',
    '{nombre} resultat(s) - source : votre Prowlarr': '{nombre} result(s) - source: your Prowlarr',
    '{service} ne repond pas : {cause}': '{service} is not answering: {cause}',
    # -- en-tetes des fichiers ecrits sur le disque ---------------------------------
    # Pas des messages a l'ecran, mais ils se lisent : on ouvre son .env pour
    # retrouver un mot de passe.
    '# Genere par plugarr - NE PAS EDITER A LA MAIN.\n# Modifiez stack.yml puis relancez `plugarr generate`.\n': '# Generated by plugarr - DO NOT EDIT BY HAND.\n# Edit stack.yml then run `plugarr generate` again.\n',
    '# Genere par plugarr. Contient des secrets : ne JAMAIS commiter.': '# Generated by plugarr. Holds secrets: NEVER commit it.',
    '# Cles API pre-semees - utilisees par le cablage automatique.': '# Pre-seeded API keys - used by the automatic wiring.',
    "# Stack ADOPTEE : plugarr cable ces services mais ne les gere pas.\n# Aucun docker-compose.yml n'est genere, `uninstall` ne s'y applique pas.\n": '# ADOPTED stack: plugarr wires these services but does not manage them.\n# No docker-compose.yml is generated, and `uninstall` does not apply.\n',
    # -- lancement automatique, console, chemins et mises a jour -------------------
    'aucun mecanisme connu sur cette plateforme': 'no known mechanism on this platform',
    'aucun mecanisme installe sur cette plateforme': 'no mechanism installed on this platform',
    'aucun lancement automatique installe': 'no automatic startup installed',
    'aucun mecanisme de lancement automatique connu sur cette plateforme. Lancez cette commande au demarrage de votre machine :\n  {commande}': 'no known automatic startup mechanism on this platform. Run this command when your machine starts:\n  {commande}',
    'Trop de tentatives. Reessayez dans {secondes} s.': 'Too many attempts. Try again in {secondes} s.',
    'service inconnu ou deja installe : {service}': 'unknown or already installed service: {service}',
    '{service} ne sait pas changer son mot de passe ici': '{service} cannot change its password here',
    "{service} n'a pas de cle API geree par plugarr": '{service} has no API key managed by plugarr',
    '{service} est deja installe': '{service} is already installed',
    'port {port} deja occupe ({service})': 'port {port} already in use ({service})',
    "aucun port de l'hote ne publie {port} : plugarr ne pourra pas le joindre": 'no host port publishes {port}: plugarr will not be able to reach it',
    'aucune cle API dans {chemin}': 'no API key in {chemin}',
    "« {chemin} » n'est pas un chemin Windows. Il sera cree dans {resolu}, ce qui n'est probablement pas voulu.": '« {chemin} » is not a Windows path. It will be created in {resolu}, which is probably not what you want.',
    "« {chemin} » est un chemin Windows, sur une machine qui ne l'est pas.": '« {chemin} » is a Windows path, on a machine that is not.',
    'aucun tag': 'no tag',
    'le tag deploye ({tag})': 'the deployed tag ({tag})',
    "{quoi} n'est pas une version comparable": '{quoi} is not a comparable version',
    'le registre a repondu HTTP {code}': 'the registry answered HTTP {code}',
    'creation de la cle API': 'creating the API key',
    '[yellow]Champs inconnus pour {indexeur}, ignores : {inconnus}[/yellow]\n[dim]Champs attendus : {attendus}[/dim]': '[yellow]Unknown fields for {indexeur}, ignored: {inconnus}[/yellow]\n[dim]Expected fields: {attendus}[/dim]',
    "{fichier} n'est pas une sauvegarde PlugArr": '{fichier} is not a PlugArr backup',
    'archive au format {trouve}, cette version lit le format {attendu}': 'archive in format {trouve}, this version reads format {attendu}',
    'identifiant invalide : {valeur}. Attendu 1 a 32 caracteres parmi lettres, chiffres, point, tiret et souligne, sans espace.': 'invalid username: {valeur}. Expected 1 to 32 characters among letters, digits, dot, dash and underscore, with no space.',
    # -- constantes portees par une variable ----------------------------------------
    'le mot de passe': 'the password',
    "Nom de la pile Docker. A changer pour installer une SECONDE pile a cote d'une premiere : Docker identifie une pile par ce nom, pas par son repertoire.": 'Docker stack name. Change it to install a SECOND stack alongside a first one: Docker identifies a stack by this name, not by its directory.',
    "Configuration existante : repartir de zero, ou la conserver. Sans l'option, la question est posee.": 'Existing configuration: start over, or keep it. Without the option, the question is asked.',
    'Silo est en pre-version : son API, sa configuration et ses migrations de base peuvent changer avant sa premiere version stable. Sauvegardez avant toute mise a jour.': 'Silo is pre-release: its API, its configuration and its database migrations may change before its first stable version. Back up before any update.',
    '# Ecrit par plugarr. Ces fichiers contiennent vos mots de passe, vos cles API\n# et, si le VPN est active, votre cle privee WireGuard. Ne les commitez pas.\n': '# Written by plugarr. These files hold your passwords, your API keys\n# and, if the VPN is on, your WireGuard private key. Do not commit them.\n',
    "Genere par plugarr. Ouvre la page d'administration : etat des|services, demarrage, arret, mises a jour.": 'Generated by plugarr. Opens the admin page: service status,|start, stop, updates.',
    "rem Genere par `plugarr autostart`. Supprimez ce fichier pour arreter\r\nrem le lancement automatique de la console d'administration.\r\n": 'rem Generated by `plugarr autostart`. Delete this file to stop\r\nrem the admin console from starting automatically.\r\n',
    # -- sauvegarde et restauration ---------------------------------------------------
    "Contenu de l'archive": 'Archive contents',
    'Date': 'Date',
    'Pile': 'Stack',
    'Volumes': 'Volumes',
    'Configuration vers': 'Configuration to',
    '[red]{fichier} introuvable.[/red]': '[red]{fichier} not found.[/red]',
    "{chemin} introuvable. Lancez d'abord `plugarr install`.": '{chemin} not found. Run `plugarr install` first.',
    "{fichier} n'est pas une archive lisible": '{fichier} is not a readable archive',
    "manifeste de sauvegarde anormalement volumineux": "abnormally large backup manifest",
    "manifeste de sauvegarde illisible": "unreadable backup manifest",
    "manifeste de sauvegarde invalide": "invalid backup manifest",
    "manifeste de sauvegarde incomplet ou invalide": "incomplete or invalid backup manifest",
    "chemin interdit dans l'archive : {chemin}": "forbidden path in archive: {chemin}",
    "liste de volumes invalide dans l'archive": "invalid volume list in archive",
    "fichier de projet interdit dans l'archive : {fichier}": "forbidden project file in archive: {fichier}",
    "volume interdit dans l'archive : {fichier}": "forbidden volume in archive: {fichier}",
    # -- mise a jour du pack et migrations de stack.yml -----------------------------
    "stack.yml est en version {trouvee}, cette version de PlugArr lit jusqu'a la {connue}. Mettez PlugArr a jour : continuer effacerait les reglages qu'il ne sait pas lire.": 'stack.yml is at version {trouvee}, this version of PlugArr reads up to {connue}. Update PlugArr: going on would erase the settings it cannot read.',
    'stack.yml migre en version {version}': 'stack.yml migrated to version {version}',
    'version de stack.yml illisible : {valeur}': 'unreadable stack.yml version: {valeur}',
    'aucune migration de la version {depuis} vers la {vers}': 'no migration from version {depuis} to {vers}',
    'Aligne une installation ancienne sur cette version de PlugArr.': 'Brings an older installation in line with this version of PlugArr.',
    'Ne pas rejouer le cablage a la fin.': 'Do not replay the wiring at the end.',
    'Images a aligner sur le catalogue': 'Images to bring in line with the catalogue',
    'Installee': 'Installed',
    'Catalogue': 'Catalogue',
    'meme version, re-epinglee': 'same version, re-pinned',
    'ignore': 'skipped',
    '{service} : {installee} est deja plus recent que {catalogue}': '{service}: {installee} is already newer than {catalogue}',
    '{service} : {installee} et {catalogue} ne se comparent pas': '{service}: {installee} and {catalogue} cannot be compared',
    '[green]Les images sont deja celles du catalogue.[/green]': "[green]The images are already the catalogue's.[/green]",
    '[dim]Rien a faire.[/dim]': '[dim]Nothing to do.[/dim]',
    '[dim]Le cablage est rejoue quand meme : il est idempotent.[/dim]': '[dim]The wiring is replayed anyway: it is idempotent.[/dim]',
    "[cyan]--dry-run : rien n'a ete ecrit.[/cyan]": '[cyan]--dry-run: nothing was written.[/cyan]',
    'Appliquer ces {nombre} mise(s) a jour ?': 'Apply these {nombre} update(s)?',
    '[red]{service} : telechargement echoue[/red]': '[red]{service}: download failed[/red]',
    '[dim]Rejeu du cablage...[/dim]': '[dim]Replaying the wiring...[/dim]',
    # -- reprise d'une installation existante ----------------------------------------
    'Reprendre les reglages du stack.yml deja present : identifiants, VPN, profils. Actif par defaut.': 'Reuse the settings from the stack.yml already there: credentials, VPN, profiles. On by default.',
    '[cyan]Installation existante detectee : reglages repris.[/cyan]': '[cyan]Existing installation detected: settings reused.[/cyan]',
    'Reglages': 'Settings',
    'Identifiants conserves': 'Credentials kept',
    'VPN ({fournisseur})': 'VPN ({fournisseur})',
    '[dim]`--repartir-de-zero` ignore tout cela.[/dim]': '[dim]`--repartir-de-zero` ignores all of it.[/dim]',
    'identifiant': 'username',
    'fuseau horaire': 'time zone',
    'adresse de la machine': 'machine address',
    'langue des services': 'services language',
    'langue de PlugArr': 'PlugArr language',
    'mot de passe de la console': 'console password',
    'profils de qualite': 'quality profiles',
    '{chemin} est illisible : {erreur}': '{chemin} is unreadable: {erreur}',
    'Reprendre ces reglages': 'Reuse these settings',
    'Repartir de zero': 'Start over',
    '[cyan]Une installation existe deja ici : ses reglages sont repris.[/cyan]': '[cyan]An installation already exists here: its settings are reused.[/cyan]',
    "[cyan]Une installation precedente a ete retrouvee dans {dossier}[/cyan]\n[dim]Ses reglages sont repris, et c'est la que PlugArr ecrira ses fichiers : une pile Docker ne peut pas vivre dans deux repertoires a la fois.[/dim]": '[cyan]A previous installation was found in {dossier}[/cyan]\n[dim]Its settings are reused, and that is where PlugArr will write its files: a Docker stack cannot live in two directories at once.[/dim]',
    '[cyan]Installation precedente retrouvee dans {dossier}.[/cyan]\n[dim]Les fichiers du projet y seront ecrits : une pile Docker ne peut pas vivre dans deux repertoires a la fois.[/dim]': '[cyan]Previous installation found in {dossier}.[/cyan]\n[dim]The project files will be written there: a Docker stack cannot live in two directories at once.[/dim]',
    # -- mot de passe repris d'une installation precedente -------------------
    ", mot de passe repris de l'installation precedente": ', password reused from the previous installation',
    '{service} : aucun mot de passe accepte': '{service}: no password accepted',
    "ni celui qui vient d'etre genere, ni ceux des installations precedentes": 'neither the freshly generated one nor those of previous installations',
    'supprimez la configuration de ce service pour repartir a zero': "delete this service's configuration to start over",
    # -- une nouvelle version de PlugArr lui-meme ------------------------------------
    '[yellow]PlugArr {disponible} est disponible[/yellow] [dim](vous avez la {courante})[/dim]': '[yellow]PlugArr {disponible} is available[/yellow] [dim](you have {courante})[/dim]',
    "[dim]Cette commande aligne les services sur le catalogue de la version que VOUS lancez : telechargez la nouvelle d'abord.[/dim]": '[dim]This command aligns the services on the catalogue of the version YOU are running: download the new one first.[/dim]',
    '[dim]Version de PlugArr non verifiee : {cause}[/dim]': '[dim]PlugArr version not checked: {cause}[/dim]',
    'GitHub injoignable : {erreur}': 'GitHub unreachable: {erreur}',
    'GitHub a repondu HTTP {code}': 'GitHub answered HTTP {code}',
    "quota de l'API GitHub epuise, reessayez plus tard": 'GitHub API quota exhausted, try again later',
    'reponse illisible de GitHub': 'unreadable response from GitHub',
    'versions incomparables : {tag} et {courante}': 'incomparable versions: {tag} and {courante}',
    # -- sauvegarder depuis l'assistant --------------------------------------
    'Sauvegarder': 'Back up',
    'Sauvegarder une installation existante': 'Back up an existing installation',
    'Installation a sauvegarder': 'Installation to back up',
    "Fichier d'archive a ecrire (.zip)": 'Archive file to write (.zip)',
    'Sauvegarder a chaud, sans arreter les conteneurs': 'Back up live, without stopping the containers',
    'Sauvegarde en cours. Ne fermez pas cette fenetre.': 'Backup in progress. Do not close this window.',
    "Une archive contient votre [b]stack.yml[/b], la configuration de chaque service et les volumes Docker : indexeurs, profils, bibliotheques, mots de passe.\n\n[b]Vos medias n'y sont pas[/b] : ils pesent des teraoctets et ne sont pas une configuration.": "An archive holds your [b]stack.yml[/b], every service's configuration and the Docker volumes: indexers, profiles, libraries, passwords.\n\n[b]Your media are not in it[/b]: they weigh terabytes and are not a configuration.",
    "[dim]Une base SQLite copiee pendant qu'on ecrit dedans donne un fichier valide en apparence et inutilisable en pratique. Sans cette case, PlugArr arrete les conteneurs le temps de la copie puis les redemarre.[/dim]": '[dim]An SQLite database copied while it is being written to gives a file that looks valid and is unusable in practice. Without this box, PlugArr stops the containers for the duration of the copy, then restarts them.[/dim]',
    '[dim]stack.yml : {stack}\nConfigurations : {config}\nServices : {services}[/dim]': '[dim]stack.yml: {stack}\nConfigurations: {config}\nServices: {services}[/dim]',
    '[yellow]Aucune installation trouvee.[/yellow]\n[dim]Indiquez ci-dessus le dossier qui contient stack.yml, puis validez avec Entree.[/dim]': '[yellow]No installation found.[/yellow]\n[dim]Enter above the folder holding stack.yml, then confirm with Enter.[/dim]',
    '[green]Sauvegarde terminee.[/green]\n\n{archive}\n{taille} Mo, {fichiers} fichiers, volumes : {volumes}': '[green]Backup complete.[/green]\n\n{archive}\n{taille} MB, {fichiers} files, volumes: {volumes}',
}

EN.update({
    "Aucun terminal interactif. Utilisez plugarr web --no-open.": "No interactive terminal. Use plugarr web --no-open.",
    "Choisir l'interface : web (graphique) ou tui (terminal).": "Choose an interface: web (graphical) or tui (terminal).",
    "Mode d'interface": "Interface mode",
    "Memoriser ce choix sur cet ordinateur ?": "Remember this choice on this computer?",
    "« {chemin} » est un chemin Linux. Sous Windows, PlugArr l'ecrirait dans {resolu}, mais Docker Desktop monterait un autre dossier, dans sa machine virtuelle : les services ne verraient pas leur configuration. Choisissez le profil windows ou un chemin C:\\...": "\"{chemin}\" is a Linux path. On Windows, PlugArr would write it to {resolu}, but Docker Desktop would mount another folder, inside its virtual machine: the services would not see their configuration. Choose the windows profile or a C:\\... path.",
    "impossible sous Windows : Docker Desktop ne monte pas un dossier C:\\... au meme chemin dans un conteneur Linux. Decochez-la ; la console s'ouvre sur ce PC avec {lanceur}.": "not possible on Windows: Docker Desktop cannot mount a C:\\... folder at the same path in a Linux container. Untick it; the console opens on this PC with {lanceur}.",
    "page de veille en conteneur": "containerized watch page",
    "impossible sous Windows : Docker Desktop ne monte pas un dossier C:\\... au meme chemin dans un conteneur Linux. Decochez-la.": "not possible on Windows: Docker Desktop cannot mount a C:\\... folder at the same path in a Linux container. Untick it.",
    "[cyan]Installation retrouvee dans {dossier} : ses applications sont cochees.[/cyan] [dim]En decocher une retire ses conteneurs de la pile, pas ses donnees.[/dim]": "[cyan]Installation found in {dossier}: its applications are ticked.[/cyan] [dim]Unticking one removes its containers from the stack, not its data.[/dim]",
})

# Assistant web : textes rendus par le serveur dans les DEUX langues, la page
# choisissant la sienne. Ceux de la demonstration n'etaient pas traduits du tout.
EN.update({
    "Verification simulee": "Simulated check",
    "Dossiers simules": "Simulated folders",
    "Demarrage simule": "Simulated start",
    "Cablage simule": "Simulated wiring",
    "Demonstration : aucune operation reelle.": "Demonstration: no real operation.",
    "Demonstration : conteneurs simules.": "Demonstration: simulated containers.",
    "Demonstration : etape simulee en cours.": "Demonstration: simulated step in progress.",
    "Demonstration : resultat simule, aucun test reel.": "Demonstration: simulated result, no real test.",
    "Demonstration : creation et hardlink simules.": "Demonstration: simulated creation and hardlink.",
    "Ajout simule : aucun indexeur contacte.": "Simulated addition: no indexer contacted.",
    "Liens en echec : {nom} : {detail}": "Failed links: {nom}: {detail}",
})


# PlugArr Administration (gestionnaire.py) et l'installateur Windows.
EN.update({
    "ADMINISTRATION": "ADMINISTRATION",
    "Plus": "More",
    "Mes installations": "My installations",
    "Chaque installation PlugArr connue de ce poste, sur cet ordinateur ou sur un serveur.": (
        "Every PlugArr installation this computer knows, on this computer or on a server."
    ),
    "Nouvelle installation": "New installation",
    "L'assistant s'ouvre dans une nouvelle fenetre.": "The wizard opens in a new window.",
    "Fermer PlugArr": "Close PlugArr",
    "Cet ordinateur": "This computer",
    "Serveur": "Server",
    "En marche": "Running",
    "En partie arretee": "Partly stopped",
    "Arretee": "Stopped",
    "Docker ne repond pas": "Docker is not responding",
    "Dossier introuvable": "Folder not found",
    "stack.yml illisible": "stack.yml unreadable",
    "Ecrite par une version plus recente de PlugArr": "Written by a newer version of PlugArr",
    "Connexion requise": "Sign-in required",
    "Docker refuse ou injoignable": "Docker refused or unreachable",
    "Verification...": "Checking...",
    "{n} sur {total} services en marche": "{n} of {total} services running",
    "Pack a jour": "Pack up to date",
    "{n} image(s) peuvent avancer": "{n} image(s) can move forward",
    "Pack inconnu": "Pack unknown",
    "Console": "Console",
    "Demarrer": "Start",
    "Arreter": "Stop",
    "Mettre a jour le pack": "Update the pack",
    "Diagnostiquer": "Diagnose",
    "Ouvrir le dossier": "Open the folder",
    "Ranger dans le dossier PlugArr": "Move into the PlugArr folder",
    "Renommer": "Rename",
    "Retirer de la liste": "Remove from the list",
    "Se connecter": "Sign in",
    "Se deconnecter": "Sign out",
    "Oublier le mot de passe garde": "Forget the saved password",
    "Mise a jour du pack": "Pack update",
    "Les images que le catalogue de PlugArr {version} fait avancer. Rien ne redescend : une image deja plus recente est laissee telle quelle.": (
        "The images that the PlugArr {version} catalog moves forward. Nothing goes back: "
        "an image that is already newer is left as it is."
    ),
    "Laissees telles quelles": "Left as they are",
    "Rien a mettre a jour : les images sont celles du catalogue, ou plus recentes.": (
        "Nothing to update: the images match the catalog, or are newer."
    ),
    "Appliquer": "Apply",
    "Annuler": "Cancel",
    "Confirmer": "Confirm",
    "Enregistrer": "Save",
    "Arreter tous les services de {nom} ?": "Stop every service of {nom}?",
    "Deplacer les fichiers de {nom} dans le dossier de PlugArr ? La pile est arretee le temps du deplacement, puis relancee. Vos medias ne bougent pas.": (
        "Move the files of {nom} into the PlugArr folder? The stack is stopped during the "
        "move, then started again. Your media do not move."
    ),
    "Retirer {nom} de la liste ? Rien n'est supprime, ni sur le disque ni sur le serveur.": (
        "Remove {nom} from the list? Nothing is deleted, neither on the disk nor on the server."
    ),
    "Appliquer {n} mise(s) a jour a {nom} ? Les services concernes redemarrent.": (
        "Apply {n} update(s) to {nom}? The services involved restart."
    ),
    "Installer PlugArr {version} ? Les consoles ouvertes depuis ce gestionnaire se fermeront, puis PlugArr redemarrera.": (
        "Install PlugArr {version}? The consoles opened from this manager will close, "
        "then PlugArr will restart."
    ),
    "Connexion a {nom}": "Sign in to {nom}",
    "L'empreinte SSH confirmee a l'installation est verifiee avant tout echange.": (
        "The SSH fingerprint confirmed at installation is checked before anything is exchanged."
    ),
    "Empreinte attendue": "Expected fingerprint",
    "Mot de passe SSH": "SSH password",
    "Fichier de cle privee": "Private key file",
    "Phrase de passe de la cle": "Key passphrase",
    "Mot de passe sudo (facultatif)": "sudo password (optional)",
    "Se souvenir sur ce PC (chiffre par Windows pour votre compte)": (
        "Remember on this PC (encrypted by Windows for your account)"
    ),
    "Nouveau nom": "New name",
    "En cours": "In progress",
    "Terminee": "Done",
    "Echec": "Failed",
    "Journal": "Log",
    "PlugArr {version} est disponible.": "PlugArr {version} is available.",
    "Installer la mise a jour": "Install the update",
    "Voir la version": "See the release",
    "Installation lancee : PlugArr va se fermer puis redemarrer.": (
        "Installation started: PlugArr will close, then restart."
    ),
    "Aucune installation connue sur ce poste.": "No installation known on this computer.",
    "Lancez l'assistant pour installer PlugArr sur cet ordinateur ou sur un serveur.": (
        "Start the wizard to install PlugArr on this computer or on a server."
    ),
    "Fichiers hors du dossier de PlugArr": "Files outside the PlugArr folder",
    "Donnees": "Data",
    "Session absente ou expiree. Relancez PlugArr.": "Session missing or expired. Restart PlugArr.",
    "Le gestionnaire ne repond plus. Relancez PlugArr.": "The manager no longer responds. Restart PlugArr.",
    "PlugArr est ferme. Vous pouvez fermer cette fenetre.": "PlugArr is closed. You can close this window.",
    "Aucune mise a jour installable pour cette version.": "No installable update for this version.",
    "Telechargement de {nom}...": "Downloading {nom}...",
    "Empreinte SHA256 verifiee.": "SHA256 checksum verified.",
    "Fermeture des consoles, puis lancement de l'installateur.": "Closing the consoles, then starting the installer.",
    "Installation inconnue.": "Unknown installation.",
    "Une operation est deja en cours sur cette installation.": "An operation is already running on this installation.",
    "La commande s'est terminee avec le code {code}.": "The command ended with code {code}.",
    "Action inconnue.": "Unknown action.",
    "Le dossier de cette installation n'existe plus.": "This installation's folder no longer exists.",
    "Demarrage de la pile {nom}...": "Starting the {nom} stack...",
    "Arret de la pile {nom}...": "Stopping the {nom} stack...",
    "Docker a refuse l'operation.": "Docker refused the operation.",
    "Termine.": "Done.",
    "Aucun explorateur de fichiers disponible.": "No file explorer available.",
    "Destination : {chemin}": "Destination: {chemin}",
    "Arret et retrait des conteneurs depuis l'ancien dossier...": (
        "Stopping and removing the containers from the old folder..."
    ),
    "Docker a refuse l'arret : rien n'a ete deplace.": "Docker refused to stop: nothing was moved.",
    "deplace : {nom}": "moved: {nom}",
    "Redemarrage depuis le nouveau dossier...": "Starting again from the new folder...",
    "Fichiers deplaces, mais la pile n'a pas redemarre. Utilisez Demarrer.": (
        "Files moved, but the stack did not start again. Use Start."
    ),
    "Mot de passe ou cle privee SSH requis.": "SSH password or private key required.",
    "L'empreinte SSH du serveur a change depuis l'installation : connexion refusee. Si le serveur a ete reinstalle, retirez-le de la liste puis reinstallez PlugArr dessus.": (
        "The server's SSH fingerprint has changed since installation: connection refused. "
        "If the server was reinstalled, remove it from the list, then install PlugArr on it again."
    ),
    "Aucune pile PlugArr lisible dans {dossier} sur ce serveur.": (
        "No readable PlugArr stack in {dossier} on this server."
    ),
    "Connectez-vous d'abord a ce serveur.": "Sign in to this server first.",
    "Cette installation n'a pas de console en conteneur.": "This installation has no console container.",
    "La session SSH est fermee. Reconnectez-vous.": "The SSH session is closed. Sign in again.",
    "ignore : {raison}": "skipped: {raison}",
    "Rien a mettre a jour.": "Nothing to update.",
    "Mise a jour appliquee, mais une etape du cablage a echoue.": (
        "Update applied, but a wiring step failed."
    ),
    "Tache inconnue.": "Unknown task.",
    "Requete trop volumineuse.": "Request too large.",
    "Requete illisible.": "Unreadable request.",
    "Ouvrez cette adresse dans votre navigateur.": "Open this address in your browser.",
    "Ouvre PlugArr Administration : toutes les installations de ce poste.": (
        "Opens PlugArr Administration: every installation on this computer."
    ),
    "Ouvrir la fenetre.": "Open the window.",
    "Ferme le gestionnaire ouvert, s'il y en a un.": "Closes the open manager, if there is one.",
    "Pile lancee depuis un autre dossier": "Stack started from another folder",
    "Les conteneurs de cette pile tournent depuis {chemin}. Ils ne sont pas pilotes d'ici.": (
        "This stack's containers run from {chemin}. They are not controlled from here."
    ),
    "La pile {nom} tourne depuis un autre dossier : {dossier}. Rien n'est lance d'ici.": (
        "The {nom} stack runs from another folder: {dossier}. Nothing is started from here."
    ),
})

EN.update({
    "Pré-rapport de compatibilité": "Compatibility pre-report",
    "Services concernés : {services}": "Affected services: {services}",
    "Conteneurs recréés : {services}": "Recreated containers: {services}",
    "Le câblage sera rejoué ; il peut modifier les réglages applicatifs.": "Wiring will be replayed; it may change application settings.",
    "[red]Câblage bloqué : des services adoptés ont une configuration externe non sauvegardée. Utilisez --skip-wire pour ne mettre à jour que les services gérés par PlugArr.[/red]": "[red]Wiring blocked: adopted services have external configuration that is not backed up. Use --skip-wire to update only PlugArr-managed services.[/red]",
    "Rejouer le câblage ?": "Replay wiring?",
    "[red]Câblage interrompu : {cause}[/red]": "[red]Wiring interrupted: {cause}[/red]",
    "La sauvegarde à froid arrête temporairement la pile ; chaque service recréé subit aussi une interruption.": "The cold backup temporarily stops the stack; each recreated service is also interrupted.",
    "Versions comparables uniquement ; compatibilité applicative et migrations non vérifiées.": "Only versions can be compared; application compatibility and migrations are unverified.",
    "Sauvegarde à froid du projet, des configurations et des volumes ; lecture et contrôle d'intégrité avant modification. Les médias et configurations des services adoptés sont exclus.": "Cold backup of the project, configurations and volumes; read-back and integrity check before changes. Media files and adopted-service configurations are excluded.",
    "État et santé Docker des services impactés, API disponibles et liaisons essentielles.": "Docker state and health of affected services, reachable APIs, and essential connections.",
    "Aucun retour automatique : les migrations de bases et données créées après la mise à jour ne sont pas restaurables sans risque démontré.": "No automatic rollback: database migrations and data created after the update cannot be restored with proven safety.",
    "[red]Sauvegarde non vérifiée : mise à jour annulée ({cause}).[/red]": "[red]Backup unverified: update cancelled ({cause}).[/red]",
    "Sauvegarde vérifiée : {archive}": "Backup verified: {archive}",
    "[red]Contrôles après mise à jour en échec. Aucun retour automatique.[/red]": "[red]Post-update checks failed. No automatic rollback.[/red]",
    "Contrôles après mise à jour": "Post-update checks",
    "Volume non sauvegarde : {volume}": "Volume not backed up: {volume}",
    "Sauvegarde stricte impossible a chaud": "Strict backup cannot run live",
    "Services encore actifs pendant la sauvegarde": "Services still running during backup",
    "Volume de configuration introuvable": "Configuration volume missing",
    "Dossier de configuration introuvable": "Configuration directory missing",
    "Configuration de service introuvable : {service}": "Service configuration missing: {service}",
    "{service} : service adopte, mise a jour externe": "{service}: adopted service, update externally",
    "Fichier de projet manquant : {fichier}": "Project file missing: {fichier}",
    "Fichier de configuration illisible : {fichier}": "Unreadable configuration file: {fichier}",
    "Sauvegarde incompatible ou faite a chaud": "Incompatible or live backup",
    "Volumes absents de la sauvegarde": "Volumes missing from the backup",
    "Sauvegarde incomplete ou corrompue": "Incomplete or corrupt backup",
    "Pré-rapport indisponible. Mise à jour annulée.": "Pre-report unavailable. Update cancelled.",
    "Sauvegarde vérifiée, services et liaisons vérifiés : ": "Backup verified, services and connections checked: ",
    "Échec ou contrôle après mise à jour en échec.": "Failure or failed post-update check.",
    # -- MCP / outils IA ------------------------------------------------------
    "Repertoire du stack.yml par defaut pour les outils MCP.": "Default directory containing stack.yml for MCP tools.",
    "Expose uniquement les outils en lecture seule.": "Expose read-only tools only.",
    "Jeton de confirmation manquant. Appelez d'abord plan_update.": "Missing confirmation token. Call plan_update first.",
    "Jeton de confirmation invalide ou deja utilise. Relancez plan_update.": "Invalid or already used confirmation token. Run plan_update again.",
    "Jeton de confirmation expire. Relancez plan_update.": "Expired confirmation token. Run plan_update again.",
    "Le jeton de confirmation ne correspond pas a cette instance ni a cette liste de services.": "Confirmation token does not match this instance or service list.",
    "Parametre(s) non autorise(s) : {params}": "Disallowed parameter(s): {params}",
    "project_dir doit etre un chemin non vide.": "project_dir must be a non-empty path.",
    "Aucune instance locale trouvee. Precisez project_dir.": "No local instance found. Specify project_dir.",
    "stack.yml introuvable dans {dossier}.": "stack.yml not found in {dossier}.",
    "{cle} doit etre un entier.": "{cle} must be an integer.",
    "{cle} doit etre un booleen.": "{cle} must be a boolean.",
    "{cle} doit etre une chaine non vide.": "{cle} must be a non-empty string.",
    "Service inconnu ou non configure : {service}": "Unknown or unconfigured service: {service}",
    "Service(s) inconnu(s) ou non configure(s) : {services}": "Unknown or unconfigured service(s): {services}",
    "services doit etre une liste de noms de services.": "services must be a list of service names.",
    "targets doit etre un objet service -> tag.": "targets must be a service -> tag mapping.",
    "Entree targets invalide.": "Invalid targets entry.",
    "Cible de mise a jour refusee pour {service}.": "Update target refused for {service}.",
    "config_root doit etre un chemin non vide.": "config_root must be a non-empty path.",
    "Prowlarr n'est pas installe dans cette stack.": "Prowlarr is not installed in this stack.",
    "Action refusee : {action}": "Action refused: {action}",
    "Liaison inconnue : {edge_id}": "Unknown connection: {edge_id}",
    "Reparation automatique refusee pour un service adopte.": "Automatic repair refused for an adopted service.",
    "Nom de sauvegarde invalide (attendu : fichier .tar.gz simple).": "Invalid backup filename (expected a simple .tar.gz filename).",
    "Destination de sauvegarde refusee.": "Backup destination refused.",
    "La sauvegarde ne peut pas ecrire dans DATA_ROOT.": "Backup cannot write inside DATA_ROOT.",
    "Outil inconnu : {nom}": "Unknown tool: {nom}",
    "Outil indisponible sans Docker : {nom}": "Tool unavailable without Docker: {nom}",
    "Outil d'ecriture desactive en mode lecture seule : {nom}": "Write tool disabled in read-only mode: {nom}",
    "Les arguments doivent etre un objet JSON.": "Arguments must be a JSON object.",
    "Erreur interne lors de l'execution de l'outil ({type}).": "Internal error while running tool ({type}).",
    # -- coffre / client IA embarque ------------------------------------------
    "URL de serveur IA invalide (http ou https attendu).": "Invalid AI server URL (expected http or https).",
    "Les identifiants dans base_url ne sont pas autorises.": "Credentials in base_url are not allowed.",
    "Fournisseur IA inconnu : {fournisseur}": "Unknown AI provider: {fournisseur}",
    "Aucune cle requise (serveur local)": "No API key required (local server)",
    "Windows DPAPI (chiffre pour ce compte)": "Windows DPAPI (encrypted for this account)",
    "Trousseau macOS (security)": "macOS Keychain (security)",
    "Trousseau Linux (libsecret / secret-tool)": "Linux Keyring (libsecret / secret-tool)",
    "Memoire vive de session uniquement": "Volatile session memory only",
    "Variable d'environnement PLUGARR_AI_API_KEY": "PLUGARR_AI_API_KEY environment variable",
    "Cle API IA refusee ou invalide (HTTP {code}).": "AI API key rejected or invalid (HTTP {code}).",
    "Limite de requetes du fournisseur IA atteinte (HTTP 429). Reessayez plus tard.": "AI provider rate limit reached (HTTP 429). Please retry later.",
    "Le fournisseur IA a repondu HTTP {code}.": "AI provider returned HTTP {code}.",
    "Delai depasse lors de l'appel au fournisseur IA.": "AI provider request timed out.",
    "Erreur reseau vers le fournisseur IA ({type}).": "Network error calling AI provider ({type}).",
    "Reponse inattendue du fournisseur IA.": "Unexpected response from AI provider.",
    "Aucune cle API IA configuree.": "No AI API key configured.",
    "Action {action} sur le service {service}.": "Action {action} on service {service}.",
    "Reapplique le cablage de la liaison {edge} puis verifie son fonctionnement.": "Reapply wiring for connection {edge} and verify it.",
    "Rejoue le cablage idempotent de la stack sans ecraser stack.yml.": "Replay idempotent stack wiring without overwriting stack.yml.",
    "Cree une archive de sauvegarde (sans toucher DATA_ROOT).": "Create a backup archive (without touching DATA_ROOT).",
    "Sauvegarde a froid, verification d'integrite et mise a jour de : {services}.": "Cold backup, integrity check, and update for: {services}.",
    "Execution de l'outil {outil}.": "Execute tool {outil}.",
    "Le message est vide.": "Message is empty.",
    "Actions refusees en mode lecture seule.": "Actions are disabled in read-only mode.",
    "Demande d'approbation introuvable ou deja traitee.": "Approval request not found or already handled.",
    "Conversation expiree.": "Conversation expired.",
    "Nombre maximal d'etapes atteint sans reponse finale.": "Maximum number of steps reached without a final answer.",
    "Route IA inconnue.": "Unknown AI route.",
    "approval_id manquant.": "Missing approval_id.",
    "approved doit etre un booleen.": "approved must be a boolean.",
    # -- auto-configuration MCP & Streamable HTTP -----------------------------
    "Activez ensuite PlugArr dans Settings -> MCP servers (modes Work / Codex).": "Then enable PlugArr under Settings -> MCP servers (Work / Codex modes).",
    "chat.deepseek.com ne supporte pas MCP. Utilisez l'IA integree avec votre cle DeepSeek ou le bouton Copier le diagnostic caviarde.": "chat.deepseek.com does not support MCP. Use the embedded AI with your DeepSeek key or the Copy redacted diagnostic button.",
    "Configuration JSON invalide : objet attendu dans {chemin}.": "Invalid JSON configuration: expected object in {chemin}.",
    "Champ mcpServers invalide dans {chemin}.": "Invalid mcpServers field in {chemin}.",
    "Client MCP non pris en charge pour l'ecriture : {client}": "MCP client does not support automatic writing: {client}",
    "Active l'endpoint MCP Streamable HTTP /mcp (protege par jeton Bearer dedie).": "Enable the /mcp Streamable HTTP endpoint (protected by a dedicated Bearer token).",
    "Active l'endpoint MCP Streamable HTTP /mcp (lecture seule forcee).": "Enable the /mcp Streamable HTTP endpoint (read-only forced).",
    "Demarre le serveur MCP stdio ou configure les assistants IA.": "Start the stdio MCP server or configure AI assistants.",
    "Liste les clients MCP detectes et leur etat de configuration.": "List detected MCP clients and their configuration state.",
    "Clients MCP": "MCP clients",
    "Detecte": "Detected",
    "Configure": "Configured",
    "Fichier": "File",
    "oui": "yes",
    "non": "no",
    "(copie manuelle)": "(manual copy)",
    "Connecte PlugArr MCP a un ou plusieurs assistants IA.": "Connect PlugArr MCP to one or more AI assistants.",
    "Client cible : claude, claude_code, antigravity, chatgpt ou all.": "Target client: claude, claude_code, antigravity, chatgpt, or all.",
    "Configure uniquement les clients deja detectes sur cette machine.": "Configure only clients already detected on this machine.",
    "Aucun client MCP detecte.": "No MCP client detected.",
    "mis a jour": "updated",
    "deja configure": "already configured",
    "Retire PlugArr MCP d'un ou plusieurs assistants IA.": "Remove PlugArr MCP from one or more AI assistants.",
    "Retire PlugArr MCP de tous les clients pris en charge.": "Remove PlugArr MCP from all supported clients.",
    "retire": "removed",
    "non configure": "not configured",
    # -- cross-seed -----------------------------------------------------------
    "Cross-seeding automatique via hardlinks sous /data. API locale sans interface web.": "Automatic cross-seeding via hardlinks under /data. Local API without web UI.",
    "service existant, configuration laissee telle quelle": "existing service, configuration left untouched",
    # -- bazarr ---------------------------------------------------------------
    "Sous-titres automatiques pour Sonarr et Radarr.": "Automatic subtitles for Sonarr and Radarr.",
    "verifiez la cle API dans config/config.yaml": "check the API key in config/config.yaml",
    "redemarrez Bazarr pour recharger config/config.yaml": "restart Bazarr to reload config/config.yaml",
    # -- wizarr ---------------------------------------------------------------
    "Invitations et accueil des utilisateurs pour Jellyfin.": "Invitations and user onboarding for Jellyfin.",
    "verifiez que Jellyfin est demarre et que sa cle API est valide": "check that Jellyfin is running and its API key is valid",
    "verifiez que le mot de passe respecte les regles Wizarr (8+ car., majuscule, minuscule, chiffre)": "check that the password meets Wizarr rules (8+ chars, uppercase, lowercase, digit)",
    "cle API Jellyfin absente : terminez d'abord jellyfin/setup": "Jellyfin API key missing: complete jellyfin/setup first",
    # -- deluge ---------------------------------------------------------------
    "Client BitTorrent avec greffon Label pre-seme.": "BitTorrent client with Label plugin pre-seeded.",
    "verifiez que le greffon Label est actif dans Deluge": "check that the Label plugin is enabled in Deluge",
    "labels deja a jour": "labels already up to date",
    # -- shelfmark ------------------------------------------------------------
    "Recherche et demande de livres. Sources et clients a configurer dans son interface.": "Book search and request UI. Configure sources and clients in its web UI.",
    # -- whisparr -------------------------------------------------------------
    "Gestion de scenes adultes (branche v2 derivee de Sonarr, opt-in).": "Adult scene manager (v2 Sonarr branch, opt-in).",
    "Gestion de scenes adultes (branche v3 Eros derivee de Radarr, port 6970, opt-in).": "Adult scene manager (v3 Eros Radarr branch, port 6970, opt-in).",
    # -- stockage personnalisable ---------------------------------------------
    "Affiche DATA_ROOT, les sous-dossiers et les categories.": "Show DATA_ROOT, subfolders, and categories.",
    "Bibliotheques": "Libraries",
    "Categorie": "Category",
    "Chemin /data": "/data path",
    "Consulter ou modifier DATA_ROOT, les sous-dossiers et les categories.": "View or update DATA_ROOT, subfolders, and categories.",
    "Format ID:SUBDIR[:CAT[:MANUAL]]. Repetable.": "Format ID:SUBDIR[:CAT[:MANUAL]]. Repeatable.",
    "Modifie DATA_ROOT, les sous-dossiers ou les categories.": "Update DATA_ROOT, subfolders, or categories.",
    "Ne pas recabler les services.": "Do not rewire services.",
    "Ne pas recreer les conteneurs.": "Do not recreate containers.",
    "Nom du dossier media.": "Media folder name.",
    "Nom du dossier torrents.": "Torrents folder name.",
    "Nom du dossier usenet.": "Usenet folder name.",
    "Nouveau chemin DATA_ROOT.": "New DATA_ROOT path.",
    "Repertoire de la stack.": "Stack directory.",
    "Sous-dossier": "Subfolder",
    "{service} : mise a jour de la categorie {categorie} refusee": "{service}: category {categorie} update refused",
    "bibliotheque inconnue : {noms}": "unknown library: {noms}",
    "categorie invalide : {valeur} (lettres, chiffres, espace, point, tiret ou souligne, sans '/' ni '..').": "invalid category: {valeur} (letters, digits, space, dot, hyphen or underscore, no '/' or '..').",
    "collision de categorie {nom} entre {a} et {b}.": "category collision {nom} between {a} and {b}.",
    "collision de sous-dossier {nom} entre {a} et {b}.": "subfolder collision {nom} between {a} and {b}.",
    "dossier racine invalide : {valeur} (sans '/' ni '..').": "invalid root folder: {valeur} (no '/' or '..').",
    "sous-dossier invalide : {valeur} (lettres, chiffres, point, tiret ou souligne, sans '/' ni '..').": "invalid subfolder: {valeur} (letters, digits, dot, hyphen or underscore, no '/' or '..').",
    "torrents_dir, usenet_dir et media_dir doivent etre distincts.": "torrents_dir, usenet_dir, and media_dir must be distinct.",
    # -- Gluetun dans la console d'administration -----------------------------
    "Confirmez le changement de serveur : Gluetun et les clients proteges seront recrees.": "Confirm server change: Gluetun and protected clients will be recreated.",
    "Application de la localisation et recreation…": "Applying location and recreating…",
    "Automatique": "Automatic",
    "Changer de serveur": "Change server",
    "Changer de serveur VPN ? Gluetun et les clients proteges vont etre recrees : les telechargements en cours seront interrompus.": "Change VPN server? Gluetun and protected clients will be recreated: active downloads will be interrupted.",
    "Reconnecter le tunnel": "Reconnect tunnel",
    "Reconnexion du tunnel VPN…": "Reconnecting VPN tunnel…",
    "Reconnexion rapide": "Quick reconnect",
    "Services interrompus : ": "Interrupted services: ",
    "Tunnel VPN actif.": "VPN tunnel active.",
    "Tunnel VPN — protege {clients}.": "VPN tunnel — protects {clients}.",
    "Tunnel et serveur VPN": "VPN tunnel and server",
    "serveur injoignable": "server unreachable",
    "Aucun VPN n'est configure sur cette pile.": "No VPN is configured on this stack.",
    "Gluetun injoignable": "Gluetun unreachable",
    "Gluetun refuse encore PUT /v1/vpn/status : redemarrez Gluetun une fois pour charger les nouvelles regles d'authentification.": "Gluetun still refuses PUT /v1/vpn/status: restart Gluetun once to load the updated authentication rules.",
    "Le serveur de controle de Gluetun a refuse la reconnexion (autorisation requise sur PUT /v1/vpn/status).": "Gluetun control server refused reconnection (authorization required on PUT /v1/vpn/status).",
    "Localisation VPN appliquee et controle de fuite valide.": "VPN location applied and leak check passed.",
    "Localisation appliquee mais le controle de fuite signale une anomalie.": "Location applied but leak check reported an issue.",
    "Localisation inconnue pour {fournisseur} : {lieu}": "Unknown location for {fournisseur}: {lieu}",
    "Reconnexion VPN echouee : {detail}": "VPN reconnection failed: {detail}",
    "Recreation de Gluetun echouee, localisation precedente retablie : {detail}": "Gluetun recreation failed, previous location restored: {detail}",
    "Tunnel VPN reconnecte et controle de fuite valide.": "VPN tunnel reconnected and leak check passed.",
    "Tunnel reconnecte mais le controle de fuite signale une anomalie.": "Tunnel reconnected but leak check reported an issue.",
    # -- Console vivante (dashboard._live_i18n) -------------------------------
    "Identifiants et clés API": "Credentials and API keys",
    "la cle API": "the API key",
    "en marche": "running",
    "arrete": "stopped",
    "cree": "created",
    "en pause": "paused",
    "conteneur absent": "container absent",
    "arret volontaire": "stopped intentionally",
    "en cours…": "working…",
    "echec : ": "failed: ",
    "inconnu": "unknown",
    "Renouveler la cle API de ce service ?\n\nLe service va REDEMARRER, puis toutes les liaisons seront recablees. Toute application exterieure utilisant l'ancien devra etre mise a jour.": "Rotate this service's API key?\n\nThe service will RESTART, then all connections will be rewired. Any external app using the old key will need to be updated.",
    "Renouveler le mot de passe de ce service ?\n\nLe nouveau sera applique puis toutes les liaisons seront recablees. Toute application exterieure utilisant l'ancien devra etre mise a jour.": "Rotate this service's password?\n\nThe new password will be applied and all connections will be rewired. Any external app using the old password will need to be updated.",
    "Installer ce service et le cabler ?\n\nSon image sera telechargee, ce qui peut prendre plusieurs minutes. Aucun service en marche n'est arrete, et aucun mot de passe existant n'est touche.": "Install and wire this service?\n\nIts image will be downloaded, which may take a few minutes. No running service is stopped, and no existing password is changed.",
    "installation…": "installing…",
    "installe, rechargement…": "installed, reloading…",
    "tag inconnu": "unknown tag",
    " (image reconstruite)": " (rebuilt image)",
    "installee : ": "installed: ",
    " · cible : ": " · target: ",
    " · verification incomplete": " · incomplete check",
    " · a jour": " · up to date",
    "mettre a jour": "update",
    "mise a jour…": "updating…",
    "interrogation des registres…": "querying registries…",
    "PlugArr {latest} disponible (vous avez la {current}). ": "PlugArr {latest} available (you have {current}). ",
    " mise(s) a jour disponible(s)": " update(s) available",
    "tout est a jour": "everything is up to date",
    " service(s) non verifiable(s)": " service(s) could not be checked",
    "Sauvegarder la configuration complete ?\n\nLes conteneurs seront ARRETES le temps de la copie, puis redemarres. Une base copiee a chaud est corrompue. Vos medias ne sont pas touches.": "Back up the full configuration?\n\nContainers will be STOPPED during the copy, then restarted. A hot-copied database gets corrupted. Your media files are untouched.",
    "conteneurs arretes, copie en cours…": "containers stopped, copying…",
    " fichiers, ": " files, ",
    " Mo — ": " MB — ",
    "diagnostic en cours…": "running diagnostics…",
    "  ECHEC ": "  FAIL  ",
    "aucun controle": "no checks",
    " controle(s) en echec": " check(s) failed",
    " port(s) entrant(s) a revoir": " forwarded port(s) to review",
    "protection en ordre, ": "protection OK, ",
    "tout est en ordre": "everything is OK",
    # -- Notifiarr, Jellystat, Tracearr ---------------------------------------
    "Base de donnees interne de Jellystat.": "Internal database for Jellystat.",
    "Notifications centralisees pour vos applications *arr (cle API notifiarr.com a saisir dans l'interface).": "Centralized notifications for your *arr apps (enter your notifiarr.com API key in the web UI).",
    "Statistiques de lecture et historique pour Jellyfin.": "Playback statistics and history for Jellyfin.",
    "Suivi des lectures et detection de partage de comptes (image supervised tout-en-un).": "Playback tracking and account-sharing detection (all-in-one supervised image).",
    "injoignable apres {secondes}s ({detail})": "unreachable after {secondes}s ({detail})",
    "interface joignable (HTTP {code})": "web UI reachable (HTTP {code})",
    # -- Plex & Tautulli ------------------------------------------------------
    "Serveur media Plex. Revendiquez votre serveur sur /web avec votre compte plex.tv.": "Plex Media Server. Claim your server at /web with your plex.tv account.",
    "Suivi des lectures et statistiques detaillees pour Plex.": "Playback tracking and detailed statistics for Plex.",
    "Jeton temporaire plex.tv/claim pour revendiquer Plex au premier demarrage (facultatif).": "Temporary plex.tv/claim token to claim Plex on first start (optional).",
    "Plex : jeton absent pour creer les bibliotheques": "Plex: missing token to create libraries",
    "revendiquez Plex sur /web puis relancez `plugarr wire`": "claim Plex at /web then re-run `plugarr wire`",
    "verifiez que Plex est revendique et que le jeton PlexOnlineToken est valide": "check that Plex is claimed and the PlexOnlineToken is valid",
    "Plex Claim (facultatif, plex.tv/claim — compte Google/Plex)": "Plex Claim (optional, plex.tv/claim — Google/Plex account)",
    ", bibliotheques creees : {noms}": ", libraries created: {noms}",
    "Plex pret ; revendiquez-le sur {url}/web (compte Google/Plex) puis relancez `plugarr wire`": "Plex ready; claim it at {url}/web (Google/Plex account) then re-run `plugarr wire`",
    "Plex revendique, jeton recupere": "Plex claimed, token retrieved",
    "en attente de revendication Plex (relancez `plugarr wire` apres connexion sur /web)": "waiting for Plex claim (re-run `plugarr wire` after signing in at /web)",
    # -- Journaux console -----------------------------------------------------
    "service inconnu : {service}": "unknown service: {service}",
    "(tronque aux dernieres lignes / 12 Kio)": "(truncated to last lines / 12 KiB)",
    "Journaux caviardes : ": "Redacted logs: ",
    "aucun journal": "no logs",
    "chargement des journaux…": "loading logs…",
    "fermer": "close",
    "journaux": "logs",
    "rafraichir": "refresh",
    "repond (HTTP {code})": "responds (HTTP {code})",
    # -- Modale de progression des mises a jour -------------------------------
    "Sauvegarde": "Backup",
    "Téléchargement de l'image": "Pulling image",
    "Recréation du conteneur": "Recreating container",
    "Vérification des services": "Verifying services",
    "Téléchargement de {service}…": "Pulling {service}…",
    "Téléchargement échoué": "Pull failed",
    "Image téléchargée": "Image pulled",
    "Recréation de {services}…": "Recreating {services}…",
    "Recréation échouée": "Recreation failed",
    "Conteneurs recréés": "Containers recreated",
    "Recréation de {service}…": "Recreating {service}…",
    "Conteneur recréé": "Container recreated",
    "image reconstruite": "rebuilt image",
    "Arrêt temporaire de la pile et copie de sécurité…": "Stopping stack temporarily and creating backup…",
    "Sauvegarde vérifiée": "Backup verified",
    "Mise à jour de {service}…": "Updating {service}…",
    "Contrôle de l'état Docker et des API…": "Checking Docker state and APIs…",
    "Tentative {cur}/{tot} : {passed}/{count} contrôles OK": "Attempt {cur}/{tot}: {passed}/{count} checks OK",
    "Services et liaisons vérifiés": "Services and links verified",
    "Contrôles en échec": "Checks failed",
    "Mise à jour interrompue": "Update interrupted",
    "Mise à jour du service": "Service update",
    "Lancer la mise à jour": "Start update",
    "Mise à jour : ": "Updating: ",
    "Chargement du pré-rapport…": "Loading preview…",
    "Tous les services ({n})": "All services ({n})",
    "{ok}/{total} service(s) mis à jour": "{ok}/{total} service(s) updated",
    "Tout mettre à jour ({n})": "Update all ({n})",
    # -- Installation multiple de services ------------------------------------
    "sélectionner": "select",
    "tout désélectionner": "clear selection",
    "Installer et câbler ({n})": "Install and wire ({n})",
    "Installation : ": "Installing: ",
    "Installation : {service}": "Installing: {service}",
    "Installation ({n} services)": "Installing ({n} services)",
    "Lancer l'installation": "Start installation",
    "Dépendances ajoutées automatiquement : {deps}": "Dependencies added automatically: {deps}",
    "Préparation et pré-semis": "Preparing and pre-seeding",
    "Téléchargement et démarrage Docker": "Pulling and starting Docker",
    "Attente des services": "Waiting for services",
    "Câblage des applications": "Wiring applications",
    "Installation interrompue": "Installation interrupted",
    "Fermer et actualiser": "Close and reload",
    "{service} attend sa migration v2 -> v3": "{service} is waiting for its v2 -> v3 migration",
    "ouvrez {url} dans le navigateur pour terminer la migration, puis relancez `plugarr wire`": "open {url} in your browser to finish the migration, then re-run `plugarr wire`",
    # -- Plex Claim modal & auto-wiring ---------------------------------------
    "Jeton Plex Claim (facultatif)": "Plex Claim token (optional)",
    "Collez un jeton depuis plex.tv/claim pour revendiquer et câbler Plex dès le démarrage. Sinon, connectez-vous sur /web après l'installation : PlugArr détectera automatiquement votre connexion.": "Paste a token from plex.tv/claim to claim and wire Plex on startup. Otherwise, sign in at /web after installing: PlugArr will detect your connection automatically.",
    "Jeton Plex Claim invalide (doit commencer par claim-).": "Invalid Plex Claim token (must start with claim-).",
    # -- Modale de sauvegarde et telechargement -------------------------------
    "Sauvegarde de la configuration": "Configuration backup",
    "Lancer la sauvegarde": "Start backup",
    "Sauvegarde terminée": "Backup complete",
    "Télécharger la sauvegarde": "Download backup",
    "Arrêt des conteneurs": "Stopping containers",
    "Copie des volumes Docker": "Copying Docker volumes",
    "Archivage des configurations": "Archiving configurations",
    "Redémarrage des conteneurs": "Restarting containers",
    "Préparation de l'arrêt à froid…": "Preparing cold stop…",
    "Sauvegarde interrompue": "Backup interrupted",
    # -- Nouveautes apres mise a jour & langue du gestionnaire ----------------
    "Nouveautes de PlugArr {version}": "What's new in PlugArr {version}",
    "PlugArr a ete mis a jour vers la version {version}.": "PlugArr has been updated to version {version}.",
    "PlugArr a ete mis a jour de {depuis} vers {version}.": "PlugArr has been updated from {depuis} to {version}.",
    "Historique des versions": "Release history",
    "Voir sur GitHub": "View on GitHub",
    "Compris": "Got it",
    "Aucune note locale pour cette version.": "No local release notes for this version.",
    "Langue": "Language",
    "Voir les nouveautes": "View what's new",
    "Langue non prise en charge.": "Unsupported language.",
    # -- Desinstallation de service (v0.23.0) ---------------------------------
    "retirer": "remove",
    "service inconnu ou non installe : {service}": "unknown or uninstalled service: {service}",
    "{service} est un composant interne gere avec son service parent.": "{service} is an internal component managed with its parent service.",
    "Impossible de retirer {service} : requis par {deps}.": "Cannot remove {service}: required by {deps}.",
    "Suppression Docker echouee : {detail}": "Docker removal failed: {detail}",
    "Mise a jour des fichiers de la pile": "Updating stack files",
    "Recablage des services restants": "Rewiring remaining services",
    "{services} retire, mais {n} liaison(s) en echec": "{services} removed, but {n} link(s) failed",
    "{services} retire proprement": "{services} removed cleanly",
    "Arrêt et suppression des conteneurs": "Stopping and removing containers",
    "Nettoyage des fichiers de configuration": "Cleaning configuration files",
    "Recâblage des services restants": "Rewiring remaining services",
    "Suppression : {service}": "Removing: {service}",
    "Suppression interrompue": "Removal interrupted",
    "Supprimer aussi la configuration du service (les médias /data ne sont jamais touchés)": "Also delete service configuration (/data media files are never touched)",
    "Désinstallation : ": "Removing: ",
    "Retirer le service": "Remove service",
    "Le conteneur sera arrêté et retiré, puis les services restants seront recâblés.": "The container will be stopped and removed, then remaining services will be rewired.",
    "Impossible de retirer ce service : il est requis par {deps}.": "Cannot remove this service: required by {deps}.",
    "Composants internes également retirés : {deps}.": "Internal components also removed: {deps}.",
    "Service adopté : il sera retiré de PlugArr sans arrêter le conteneur externe.": "Adopted service: it will be removed from PlugArr without stopping the external container.",
    # -- Restauration de sauvegarde (v0.23.1) ---------------------------------
    "Validation de l'archive": "Validating archive",
    "Sauvegarde de sécurité préalable": "Pre-restore safety backup",
    "Restauration des fichiers et volumes": "Restoring files and volumes",
    "Restauration de la configuration": "Configuration restore",
    "Restauration terminée (sauvegarde de sécurité : {nom})": "Restore complete (safety backup: {nom})",
    "Restauration terminée": "Restore complete",
    "Restauration interrompue": "Restore interrupted",
    "Créer une sauvegarde de sécurité avant restauration": "Create a safety backup before restoring",
    "Lancer la restauration": "Start restore",
    "Les conteneurs seront arrêtés, la configuration et les volumes restaurés, puis la pile redémarrée. Les médias /data ne sont pas touchés.": "Containers will be stopped, configuration and volumes restored, and the stack restarted. /data media files are untouched.",
    "Archive : {n} service(s), {vols} volume(s) — {date}": "Archive: {n} service(s), {vols} volume(s) — {date}",
    # -- Recablage, reparation & actions groupees (v0.23.2) -------------------
    "{n} service(s) : action {action} effectuée.": "{n} service(s): action {action} completed.",
    "{ok}/{total} service(s) ok, échec sur : {failed}": "{ok}/{total} service(s) succeeded, failed: {failed}",
    "Finalisation de la configuration": "Finalizing configuration",
    "Recâblage complet de la pile": "Full stack rewire",
    "Vérification des API…": "Checking APIs…",
    "Exécution du câblage…": "Running wiring…",
    "Écriture des artefacts…": "Writing artifacts…",
    "{n} étape(s) de câblage réussie(s).": "{n} wiring step(s) succeeded.",
    "{ok}/{total} étape(s) OK — échec : {failed}": "{ok}/{total} step(s) OK — failed: {failed}",
    "Recâblage interrompu": "Rewire interrupted",
    "Réparation des liaisons API": "Repairing API links",
    "Vérification du port entrant VPN": "Checking VPN incoming port",
    "Réparation automatique": "Automatic repair",
    "Test des liaisons…": "Testing links…",
    "Contrôle VPN…": "Checking VPN…",
    "{n} liaison(s) réparée(s).": "{n} link(s) repaired.",
    "{rep} réparée(s), {fail} encore en échec.": "{rep} repaired, {fail} still failing.",
    "Réparation interrompue": "Repair interrupted",
    # -- Notifications externes & espace disque (v0.23.3) ---------------------
    "URL de notification invalide.": "Invalid notification URL.",
    "L'URL doit commencer par http:// ou https://.": "URL must start with http:// or https://.",
    "Valeur de notification invalide.": "Invalid notification value.",
    "Configuration de notifications invalide.": "Invalid notification configuration.",
    "Fournisseur de notification inconnu.": "Unknown notification provider.",
    "Jeton Telegram ou chat_id manquant.": "Missing Telegram bot token or chat_id.",
    "Topic ntfy manquant.": "Missing ntfy topic.",
    "Jeton Gotify manquant.": "Missing Gotify token.",
    "Notification envoyée ({code}).": "Notification sent ({code}).",
    "Refus du serveur ({code}).": "Server rejected request ({code}).",
    "Message de test PlugArr": "PlugArr test message",
    # -- Parametres generaux & transcodage GPU (v0.23.4) ----------------------
    "mode GPU inconnu : {valeur}": "unknown GPU mode: {valeur}",
    "Transcodage materiel GPU pour Jellyfin et Plex : cpu, intel, amd ou nvidia.": "GPU hardware transcoding for Jellyfin and Plex: cpu, intel, amd, or nvidia.",
    "[red]--gpu-accel attend cpu, intel, amd ou nvidia.[/red]": "[red]--gpu-accel expects cpu, intel, amd, or nvidia.[/red]",
    "Le mot de passe doit contenir au moins 8 caractères.": "Password must be at least 8 characters long.",
    "Suppression du mot de passe interdite hors 127.0.0.1.": "Clearing the password is not allowed outside 127.0.0.1.",
    "Paramètres enregistrés.": "Settings saved.",
    # -- Export reverse proxy (v0.23.5) ---------------------------------------
    "Nom de domaine invalide.": "Invalid domain name.",
    "Format de reverse proxy inconnu.": "Unknown reverse proxy format.",
    # -- Cockpit VPN, audit preflight et console v2 (v0.23.6) -----------------
    "Dossier absent : {chemin}": "Missing directory: {chemin}",
    "Droits lecture/ecriture manquants sur {chemin}": "Missing read/write permissions on {chemin}",
    "Proprietaire {actuel} sur {chemin} (attendu {attendu})": "Owner {actuel} on {chemin} (expected {attendu})",
    "Les dossiers sous /data sont sur des volumes differents : hardlinks impossibles.": "Folders under /data are on different volumes: hardlinks cannot work.",
    "Un disque depasse 90 % d'occupation.": "A disk exceeds 90% usage.",
    "Client torrent actif sans VPN Gluetun.": "Torrent client active without Gluetun VPN.",
    # -- Verification manuelle des mises a jour dans le gestionnaire (v0.23.9) -
    "Verifier les mises a jour": "Check for updates",
    "Verification des mises a jour...": "Checking for updates...",
    "PlugArr {version} est a jour.": "PlugArr {version} is up to date.",
    "Verification des mises a jour impossible pour le moment.": "Unable to check for updates right now.",
    # -- Bibliotheques synchronisees Plex / Jellyfin / Silo / Console (v0.23.10)
    "Spectacles": "Shows",
    "Livres": "Books",
    "Livres audio": "Audiobooks",
})
