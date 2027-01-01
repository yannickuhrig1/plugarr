"""Connections from the wiring plan. Verification invokes real source API tests."""
from . import catalog
from .clients.arr import ArrClient
from .clients.recyclarr import DEFAULT_TEMPLATES
from .compose import flood_client
from .maintenance import stamp
from .wiring import Wirer

RESOURCES = {'downloadclient': 'downloadclient', 'application': 'applications', 'notification': 'notification'}

LABELS = {
    'downloadclient': ('Téléchargements', 'Envoie les téléchargements au client et suit leur progression.'),
    'application': ('Indexeurs', 'Synchronise les indexeurs Prowlarr vers cette application.'),
    'notification': ('Bibliothèque', 'Notifie Jellyfin après un import ; les médias restent dans les dossiers partagés.'),
}
ROLES = {
    'prowlarr': (0, 'Indexeurs'), 'autobrr': (0, 'Annonces IRC'),
    'cross-seed': (0, 'Cross-seeding'),
    'bazarr': (0, 'Sous-titres'),
    'seerr': (0, 'Demandes'), 'wizarr': (0, 'Invitations'), 'recyclarr': (0, 'Profils de qualité'),
    'jellystat': (3, 'Statistiques Jellyfin'), 'tracearr': (3, 'Suivi de lecture'),
    'qui': (0, 'Interface torrent'), 'flood': (0, 'Interface torrent'),
    'sonarr': (1, 'Séries et anime'), 'radarr': (1, 'Films'),
    'lidarr': (1, 'Musique'), 'whisparr': (1, 'Scènes (v2)'), 'whisparr-v3': (1, 'Scènes (v3 / Eros)'), 'droppedneedle': (1, 'Musique Usenet'),
    'qbittorrent': (2, 'Torrents'), 'transmission': (2, 'Torrents'), 'deluge': (2, 'Torrents'),
    'sabnzbd': (2, 'Usenet'), 'jellyfin': (3, 'Serveur multimédia'),
    'audiobookshelf': (3, 'Livres audio et podcasts'), 'silo': (3, 'Serveur multimédia'),
    'silo-postgres': (3, 'Base de Silo'), 'silo-redis': (3, 'Cache de Silo'),
    'shelfarr': (1, 'Livres et livres audio'),
    'shelfmark': (1, 'Demandes de livres'),
    'shelfarr-libation': (3, 'Sauvegarde Audible interne'),
}


def topology(cfg, saved=None):
    """Expected topology from StackConfig, never a claim of runtime discovery.

    Only the three *arr resources have per-link API tests. Other relationships
    mirror wiring.py / compose.py and remain explicitly untested. No shared
    volume is misrepresented as a service-to-service API connection.
    """
    nodes = []
    default_net = f'{cfg.project_name}_default'
    for sid in catalog.STARTUP_ORDER:
        if not cfg.enabled(sid):
            continue
        spec = catalog.get(sid)
        inst = cfg.services[sid]
        group, role = ROLES.get(sid, (3, 'Service'))
        vpn_protected = bool(not inst.adopted and cfg.vpn.protects(sid))
        network = (
            'externe (adopté)'
            if inst.adopted
            else ('service:gluetun' if vpn_protected else default_net)
        )
        ports: list[str] = []
        if inst.has_web_ui and inst.host_port:
            suffix = ' (via gluetun)' if vpn_protected else ''
            ports.append(f'{inst.host_port}{suffix}')
        elif spec.internal_port:
            ports.append(f'{spec.internal_port} (interne)')
        kill_switch = (
            'Protégé par Gluetun'
            if vpn_protected
            else ('Externe' if inst.adopted else 'Réseau local')
        )
        nodes.append({
            'id': sid,
            'name': spec.display_name,
            'group': group,
            'role': role,
            'adopted': inst.adopted,
            'network': network,
            'ports': ports,
            'vpn_protected': vpn_protected,
            'kill_switch': kill_switch,
            'has_logs': not inst.adopted,
        })
    edges = []
    for edge in entries(cfg):
        label, description = LABELS[edge['kind']]
        result = (saved or {}).get(edge['id'], {})
        edges.append({**edge, **{k: result[k] for k in ('state', 'checked_at', 'detail') if k in result},
                      'label': label, 'description': description, 'basis': 'Plan de câblage',
                      'testable': True, 'repairable': not cfg.services[edge['source']].adopted})

    def add(source, target, kind, label, description, basis='Plan de câblage'):
        if not cfg.enabled(source) or not cfg.enabled(target):
            return
        edges.append({'id': f'{source}/{kind}/{target}', 'source': source, 'target': target,
                      'kind': kind, 'label': label, 'description': description, 'basis': basis,
                      'state': 'non verifiee', 'checked_at': None, 'testable': False, 'repairable': False})

    # autobrr sait pousser vers les *arr et les clients TORRENT. Son API ne
    # connait aucun type SABnzbd/Usenet : dessiner cette liaison revenait a
    # promettre celle qui faisait echouer le cablage en conditions reelles.
    for sid in (*catalog.MANAGED_ARRS, *catalog.TORRENT_CLIENTS):
        add('autobrr', sid, 'dispatch', 'Annonces', 'Transmet les annonces aux applications et clients sélectionnés.')
    for sid in catalog.TORRENT_CLIENTS:
        add('cross-seed', sid, 'cross_seed_client', 'Cross-seeding', 'Injecte les correspondances via hardlinks sous /data.')
    for sid in ('sonarr', 'radarr'):
        add('cross-seed', sid, 'cross_seed_arr', 'Recherche ID', 'Interroge les identifiants IMDb/TMDB pour améliorer les correspondances.')
    add('cross-seed', 'prowlarr', 'cross_seed_indexers', 'Flux Torznab', 'Utilise les flux Torznab des indexeurs torrent actifs.')
    for sid in ('sonarr', 'radarr'):
        add('bazarr', sid, 'subtitles', 'Sous-titres', 'Télécharge automatiquement les sous-titres des médias suivis.')
    add('wizarr', 'jellyfin', 'invitations', 'Invitations', 'Crée des liens d’invitation et accueille les utilisateurs Jellyfin.')
    add('jellystat', 'jellyfin', 'statistics', 'Statistiques', 'Suit l’historique et les statistiques de lecture Jellyfin.')
    add('tracearr', 'jellyfin', 'tracearr_media', 'Suivi lecture', 'Suit les lectures et sessions Jellyfin en temps réel.')
    add('tracearr', 'plex', 'tracearr_media', 'Suivi lecture', 'Suit les lectures et sessions Plex en temps réel.')
    for sid in ('sonarr', 'radarr'):
        add('seerr', sid, 'request', 'Demandes', 'Envoie les demandes ; le câblage nécessite un profil de qualité disponible.')
        if cfg.recyclarr_templates.get(sid, DEFAULT_TEMPLATES.get(sid, '')):
            add('recyclarr', sid, 'profiles', 'Profils', 'Synchronise les profils du modèle TRaSH choisi.')
    add('seerr', 'jellyfin', 'authentication', 'Compte et bibliothèque', 'Utilise Jellyfin pour la connexion et la bibliothèque.')
    add('qui', 'qbittorrent', 'control', 'Pilotage', 'Pilote cette instance qBittorrent.')
    target = flood_client(cfg)
    if target and not cfg.services['flood'].adopted:
        add('flood', target, 'control', 'Pilotage', 'Flood pilote un seul client ; qBittorrent est prioritaire si les deux sont sélectionnés.', 'Configuration Compose')
    add('droppedneedle', 'sabnzbd', 'music', 'Musique Usenet', 'Envoie les téléchargements à la catégorie musique de SABnzbd.')
    if cfg.enabled('jellyfin') and cfg.services['jellyfin'].api_key:
        add('droppedneedle', 'jellyfin', 'library', 'Bibliothèque', 'Déclare Jellyfin avec la clé disponible dans la configuration.')
    add('shelfarr', 'prowlarr', 'indexers', 'Indexeurs', 'Shelfarr interroge Prowlarr après la configuration du premier compte administrateur.')
    shelfarr_client = next((sid for sid in ('qbittorrent', 'transmission', 'sabnzbd') if cfg.enabled(sid)), None)
    if shelfarr_client:
        add('shelfarr', shelfarr_client, 'download', 'Téléchargements', 'Shelfarr envoie les livres à ce client après sa configuration dans l’interface.')
    add('shelfarr', 'audiobookshelf', 'library', 'Bibliothèque', 'Shelfarr range les livres dans les dossiers lus par Audiobookshelf.')
    add('shelfmark', 'audiobookshelf', 'library', 'Bibliothèque', 'Shelfmark dépose les livres dans le dossier partagé lu par Audiobookshelf.', 'Configuration Compose')
    add('shelfarr', 'shelfarr-libation', 'dependency', 'Sauvegarde Audible', 'Compagnon officiel interne, sans port hôte et inactif tant que la fonction bêta reste désactivée.', 'Configuration Compose')
    for sid in catalog.STARTUP_ORDER:
        if not cfg.enabled(sid) or cfg.services[sid].adopted:
            continue
        spec = catalog.get(sid)
        for dependency in spec.depends_on_healthy:
            add(sid, dependency, 'dependency', 'Dépendance', 'Attend cette dépendance saine au démarrage.', 'Configuration Compose')
        if cfg.vpn.protects(sid):
            edges.append({'id': f'{sid}/vpn/gluetun', 'source': sid, 'target': 'gluetun',
                          'kind': 'vpn', 'label': 'Réseau VPN', 'description': 'Partage le réseau de Gluetun. Ce lien ne prouve pas que le tunnel VPN fonctionne.',
                          'basis': 'Configuration Compose', 'state': 'non verifiee', 'checked_at': None,
                          'testable': False, 'repairable': False})
    if cfg.vpn_enabled:
        gluetun_ports = ['8000 (contrôle interne)']
        for sid in catalog.STARTUP_ORDER:
            if cfg.enabled(sid) and not cfg.services[sid].adopted and cfg.vpn.protects(sid):
                hp = cfg.services[sid].host_port
                if hp:
                    gluetun_ports.append(f'{hp} ({sid})')
        nodes.append({
            'id': 'gluetun',
            'name': 'Gluetun',
            'group': 2,
            'role': 'Passerelle VPN',
            'adopted': False,
            'network': f'{default_net} (passerelle VPN)',
            'ports': gluetun_ports,
            'vpn_protected': True,
            'kill_switch': 'Armé (pare-feu strict)',
            'has_logs': True,
        })
    return {'nodes': nodes, 'connections': edges}


def entries(cfg):
    wirer = Wirer(cfg)
    try:
        result = []
        for step in wirer.build_plan():
            parts = step.name.split('/')
            if len(parts) == 3 and parts[1] in RESOURCES and cfg.enabled(parts[2]):
                if (
                    parts[1] == 'notification'
                    and parts[2] == 'plex'
                    and not (cfg.services['plex'].api_key)
                ):
                    continue
                result.append({'id': step.name, 'source': parts[0], 'target': parts[2],
                               'kind': parts[1], 'state': 'non verifiee', 'checked_at': None})
        return result
    finally:
        wirer.close()


def test(cfg, edge):
    source = edge['source']
    spec, inst = catalog.get(source), cfg.services[source]
    try:
        with ArrClient(inst.url(cfg.host), inst.api_key or '', api_version=spec.api_version, name=source) as client:
            resource = RESOURCES[edge['kind']]
            item = client.find_by_name(resource, catalog.get(edge['target']).display_name)
            if item is None:
                return {'state': 'en echec', 'checked_at': stamp(), 'detail': 'Connexion absente dans le service source.'}
            ok, _ = client.test_resource(resource, item)
            return {'state': 'verifiee' if ok else 'en echec', 'checked_at': stamp(),
                    'detail': 'Test reussi.' if ok else 'Test refuse. Verifiez adresse, port et identifiants dans le service source.'}
    except Exception:  # noqa: BLE001 - keep API/worker failures contained and secrets out of responses
        return {'state': 'en echec', 'checked_at': stamp(),
                'detail': 'Verification impossible. Controlez le service source et son acces API.'}


def repair(cfg, edge):
    wirer = Wirer(cfg)
    try:
        step = next(s for s in wirer.build_plan() if s.name == edge['id'])
        return step.run().ok
    finally:
        wirer.close()
