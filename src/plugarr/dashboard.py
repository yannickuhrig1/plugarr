"""Page d'acces generee a la fin de l'installation.

Le tableau du terminal disparait des qu'on ferme la fenetre. Cette page reste, et
evite d'avoir a retrouver quel service ecoute sur quel port.

Trois pieges traites ici :

- **Les secrets.** La page contient mots de passe et cles API. Elle est ecrite en
  chmod 600 et couverte par le .gitignore genere, et les valeurs sensibles sont
  masquees jusqu'au clic : une page qu'on montre a quelqu'un ne doit pas afficher
  une cle API d'entree.
- **`localhost` ment.** Installee sur un NAS et ouverte depuis un portable, une URL
  en localhost pointe vers le portable. On detecte l'adresse du LAN.
- **Les liens `file://` ne marchent qu'en local.** Sur un NAS ils sont morts. Le
  chemin est donc donne en texte copiable AVANT d'etre donne en lien, et la limite
  est ecrite noir sur blanc.
"""

from __future__ import annotations

import base64
import html
import json
import socket
import sys
import traceback
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from . import __version__, catalog, i18n, vpn_admin
from .i18n import t
from .layout import container_paths_for, resolve_libraries
from .models import Category, StackConfig

FILENAME = "acces-plugarr.html"

#: Couleur d'accent par categorie, pour distinguer les cartes d'un coup d'oeil.
_ACCENTS = {
    Category.ARR: "#4c8dff",
    Category.DOWNLOAD: "#31c48d",
    Category.MEDIA: "#a855f7",
    Category.UI: "#f59e0b",
}


# Palette orange, rose et violet du site PlugArr, pour la console pilotee.
_BRAND_ACCENTS = {Category.ARR: "#ec5794", Category.DOWNLOAD: "#ff9e45",
                  Category.MEDIA: "#ad64e5", Category.UI: "#ff9e45"}


@lru_cache(maxsize=1)
def _application_icons() -> dict[str, str]:
    """Logos autonomes déjà utilisés par le graphe, sans requête externe."""
    path = Path(__file__).parent / "data" / "connection_icons.json"
    return json.loads(path.read_text(encoding="utf-8"))


def plugarr_icon() -> str:
    """Logo PlugArr en data URI SVG, celui de la barre laterale.

    C'est aussi l'icone des pages : sans elle, un onglet montrait un globe, et
    la fenetre de PlugArr Administration (Edge en mode application, qui prend
    son icone dans la page) n'avait pas celle de PlugArr dans la barre des taches.
    """
    return _application_icons().get("plugarr", "")


def plugarr_icon_svg() -> bytes:
    """Le meme logo en SVG brut, pour `/favicon.svg`."""
    entete, _, contenu = plugarr_icon().partition(",")
    return base64.b64decode(contenu) if entete == "data:image/svg+xml;base64" else b""


def _badge(spec) -> str:
    """Logo d'application, avec l'initiale comme repli vérifiable."""
    icon = _application_icons().get(spec.id)
    if icon:
        return (
            '<span class="badge app-icon">'
            f'<img src="{html.escape(icon, quote=True)}" alt="" width="30" height="30">'
            "</span>"
        )
    return f'<span class="badge">{html.escape(spec.display_name[0])}</span>'


def primary_lan_ip() -> str | None:
    """Adresse de la machine sur le reseau local.

    Le connect UDP n'envoie aucun paquet : il se contente de demander au noyau par
    quelle interface il sortirait. 192.0.2.0/24 est TEST-NET-1, jamais routee.
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(0.5)
            sock.connect(("192.0.2.1", 80))
            address = sock.getsockname()[0]
    except OSError:
        return None
    return None if address.startswith("127.") else address


def resolve_host(cfg: StackConfig) -> tuple[str, str | None]:
    """Hote a utiliser dans les liens, et note explicative eventuelle."""
    if cfg.host not in ("localhost", "127.0.0.1"):
        return cfg.host, None
    lan = primary_lan_ip()
    if lan:
        return lan, t(
            "Les liens utilisent {adresse}, l'adresse de cette machine sur le "
            "reseau local, et non localhost : la page reste donc valable depuis "
            "un autre appareil.",
            adresse=lan,
        )
    return cfg.host, t(
        "Les liens pointent vers localhost. Depuis un autre appareil, "
        "remplacez-le par l'adresse de cette machine sur le reseau."
    )


def _copiable(valeur: str) -> str:
    """Une valeur affichee en clair, avec son bouton de copie.

    L'identifiant n'est pas un secret : le masquer n'aurait pas de sens. Mais
    on le recopie autant que le mot de passe — dans un formulaire de connexion,
    juste avant lui — et il n'avait pas de bouton.

    Le meme bouton que partout ailleurs : c'est le script de la page qui
    l'anime, sur `button.copy[data-value]`.
    """
    safe = html.escape(valeur)
    return (
        f"{safe}"
        f'<button class="copy" data-value="{safe}" title="{t("Copier")}">'
        f'{t("copier")}</button>'
    )


def _secret(value: str | None, label: str) -> str:
    if not value:
        return '<span class="none">—</span>'
    safe = html.escape(value)
    return (
        f'<span class="secret" data-value="{safe}" '
        f'title="{t("Cliquer pour afficher {quoi}", quoi=label)}">'
        f"<span class=\"dots\">••••••••</span></span>"
        f'<button class="copy" data-value="{safe}" title="{t("Copier")}">'
        f'{t("copier")}</button>'
    )


#: Ce que chaque rotation sait faire, et pour qui. Un secret dont le
#: renouvellement n'a pas ete verifie contre le service n'a pas de bouton : un
#: bouton qui casse vaut moins que pas de bouton.
_ROTATIONS = {
    "password": (
        catalog.ROTATABLE_FAMILIES,
        "Tirer un nouveau mot de passe et recabler",
    ),
    # Seuls les *arr ont une cle API que plugarr choisit. Celle de Jellyfin est
    # emise par Jellyfin lui-meme, lors de son assistant de demarrage.
    "api_key": (("arr",), "Tirer une nouvelle cle API et recabler"),
}


def _bouton_rotation(spec, quoi: str, live: bool) -> str:
    """Bouton de renouvellement, sur la page PILOTEE uniquement.

    La page statique n'execute rien : un bouton mort y serait pire que pas de
    bouton du tout.
    """
    familles, infobulle = _ROTATIONS[quoi]
    if not live or spec.api_family not in familles:
        return ""
    return (
        f'<button class="rotate" data-service="{spec.id}" data-what="{quoi}" '
        f'title="{t(infobulle)}">{t("renouveler")}</button>'
    )


_CONTROLS = """        <div class="state" data-service="{sid}">
          <span class="dot" title="{etat_inconnu}"></span><span class="label">{verification}</span>
          <span class="upd" data-service="{sid}" hidden></span>
          <span class="actions">
            <button class="act" data-service="{sid}" data-action="start">{demarrer}</button>
            <button class="act" data-service="{sid}" data-action="restart">{redemarrer}</button>
            <button class="act danger" data-service="{sid}" data-action="stop">{arreter}</button>
            <button class="logs" type="button" data-service="{sid}">{journaux}</button>{remove_btn}
          </span>
        </div>
"""


def _controls(sid: str, *, removable: bool = True) -> str:
    """Boutons d'un service, formes A L'AFFICHAGE.

    Meme raison que pour la barre d'outils : les former a l'import figerait
    leurs libelles dans la langue chargee a ce moment-la.
    """
    remove_btn = (
        f'\n            <button class="act danger remove-svc" type="button" '
        f'data-service="{sid}">{t("retirer")}</button>'
        if removable
        else ""
    )
    return _CONTROLS.format(
        sid=sid,
        etat_inconnu=t("etat inconnu"),
        verification=t("verification…"),
        demarrer=t("demarrer"),
        redemarrer=t("redemarrer"),
        arreter=t("arreter"),
        journaux=t("journaux"),
        remove_btn=remove_btn,
    )


def _gluetun_badge() -> str:
    icon = _application_icons().get("gluetun")
    if icon:
        return (
            '<span class="badge app-icon">'
            f'<img src="{html.escape(icon, quote=True)}" alt="" width="30" height="30">'
            "</span>"
        )
    return '<span class="badge">G</span>'


def _gluetun_card(cfg: StackConfig, live: bool) -> str:
    """Carte dediee a Gluetun quand le VPN est actif."""
    info = vpn_admin.vpn_info(cfg)
    protected_names = [p["name"] for p in info.get("protected", [])]
    note = (
        t("Tunnel VPN — protege {clients}.", clients=", ".join(protected_names))
        if protected_names
        else t("Tunnel VPN actif.")
    )
    subtitle = f"{info['provider']} · {info['vpn_type']}"
    current_loc = info.get("countries") or t("Automatique")
    controls = _controls("gluetun", removable=False) if live else ""
    vpn_controls = ""
    if live:
        options = "".join(
            f'<option value="{html.escape(choice, quote=True)}"></option>'
            for choice in info.get("choices", [])
        )
        managed = ", ".join(
            p["name"] for p in info.get("protected", []) if not p.get("adopted")
        )
        vpn_controls = (
            '        <details class="vpn-panel">'
            f'<summary>{html.escape(t("Tunnel et serveur VPN"))}</summary>'
            '<div class="creds">'
            f'<div class="row"><span class="k">{html.escape(info["filter_label"])}</span>'
            f'<span class="v mono" id="vpn-current-loc">{html.escape(current_loc)}</span></div>'
            '<div class="row"><span class="k">'
            f'{html.escape(t("Reconnexion rapide"))}</span>'
            '<span class="v"><button class="vpn-reconnect" type="button">'
            f'{html.escape(t("Reconnecter le tunnel"))}</button></span></div>'
            '<div class="row"><span class="k">'
            f'{html.escape(t("Changer de serveur"))}</span>'
            '<span class="v">'
            f'<input id="vpn-loc-input" type="text" list="vpn-loc-choices" '
            f'value="{html.escape(info.get("countries", ""), quote=True)}" '
            f'placeholder="{html.escape(t("Automatique"), quote=True)}" '
            'style="max-width:13rem;padding:.3rem .5rem;border-radius:6px;border:1px solid var(--line,#2e334a);background:#0d0f18;color:inherit">'
            f'<datalist id="vpn-loc-choices">{options}</datalist> '
            f'<button class="vpn-loc-save" type="button" '
            f'data-protected="{html.escape(managed, quote=True)}">'
            f'{html.escape(t("Appliquer"))}</button>'
            '</span></div>'
            '<p class="note vpn-msg" id="vpn-msg" style="margin:.4rem 0 0"></p>'
            '</div></details>\n'
        )
    accent = "#31c48d" if not live else "#10b981"
    live_vpn = (
        '        <p class="vpn-live-pill" id="gluetun-live-vpn" hidden aria-live="polite"></p>\n'
        if live
        else ""
    )
    return (
        f'      <article class="card" data-service="gluetun" data-category="vpn" style="--accent:{accent}">\n'
        f'        <div class="title headless">{_gluetun_badge()}'
        f'<span><strong>Gluetun</strong>'
        f'<span class="url">{html.escape(subtitle)}</span></span></div>\n'
        f'        <p class="note">{html.escape(note)}</p>\n'
        f'{live_vpn}'
        f'{controls}'
        f'{vpn_controls}'
        '      </article>'
    )


_WEB_PATHS = {"plex": "/web"}
_API_ONLY_SERVICES = frozenset({"cross-seed"})


def _cards(cfg: StackConfig, host: str, live: bool = False) -> str:
    blocks = []
    if cfg.vpn_enabled:
        blocks.append(_gluetun_card(cfg, live=live))
    for sid in catalog.STARTUP_ORDER:
        if not cfg.enabled(sid):
            continue
        spec, inst = catalog.get(sid), cfg.services[sid]
        url = f"http://{host}:{inst.host_port}{_WEB_PATHS.get(spec.id, '')}"
        accent = (_BRAND_ACCENTS if live else _ACCENTS).get(spec.category, "#64748b")
        rows = ""
        if inst.username:
            # L'identifiant se copie comme le reste. Il n'est pas secret, donc
            # il reste affiche en clair : c'est le BOUTON qui manquait, pas le
            # masquage. Demande a l'usage.
            rows += (
                f'<div class="row"><span class="k">{t("Identifiant")}</span>'
                f'<span class="v mono">{_copiable(inst.username)}</span></div>'
            )
        if inst.password:
            rows += (
                f'<div class="row"><span class="k">{t("Mot de passe")}</span>'
                f'<span class="v" data-secret="{spec.id}:password">'
                f'{_secret(inst.password, t("le mot de passe"))}'
                f'{_bouton_rotation(spec, "password", live)}</span></div>'
            )
        if inst.api_key:
            rows += (
                f'<div class="row"><span class="k">{t("Cle API")}</span>'
                f'<span class="v" data-secret="{spec.id}:api_key">'
                f'{_secret(inst.api_key, t("la cle API"))}'
                f'{_bouton_rotation(spec, "api_key", live)}</span></div>'
            )
        controls = _controls(spec.id) if live else ""
        # Un service sans port publie n'a pas d'interface a ouvrir. Recyclarr
        # tourne sur une planification. Lui donner un lien vers le port 0 offrirait
        # une carte cliquable qui n'aboutit nulle part : le lecteur en conclurait
        # que l'installation a echoue, alors qu'elle a reussi.
        if inst.has_web_ui and spec.id not in _API_ONLY_SERVICES:
            title = (
                f'<a class="title" href="{url}" target="_blank" rel="noopener">'
                f'{_badge(spec)}'
                f"<span><strong>{html.escape(spec.display_name)}</strong>"
                f'<span class="url">{html.escape(url)}</span></span></a>'
            )
        else:
            title = (
                '<div class="title headless">'
                f'{_badge(spec)}'
                f"<span><strong>{html.escape(spec.display_name)}</strong>"
                f'<span class="url">{t("tache de fond, sans interface")}</span>'
                "</span></div>"
            )
        blocks.append(
            f"""      <article class="card" data-service="{spec.id}" data-category="{spec.category.value}" style="--accent:{accent}">
        {title}
        <p class="note">{html.escape(t(spec.notes))}</p>
{controls}        <details><summary>{html.escape(t("Identifiants et clés API"))}</summary><div class="creds">{rows}</div></details>
      </article>"""
        )
    return "\n".join(blocks)


def _ajouts(cfg: StackConfig) -> str:
    """Section « ajouter un service », sur la page pilotee uniquement.

    Une stack grandit. Jusqu'ici, ajouter Lidarr six mois apres imposait de
    relancer l'installation entiere en cochant tout — avec le risque de perdre
    les mots de passe des services qui ne stockent que des empreintes.
    """
    absents = [
        sid
        for sid in catalog.STARTUP_ORDER
        if not cfg.enabled(sid) and not catalog.get(sid).internal
    ]
    if not absents:
        return ""
    lignes = ""
    for sid in absents:
        spec = catalog.get(sid)
        # Afficher les dépendances réellement choisies par le même résolveur que
        # l'installation, y compris les alternatives (Flood choisit qBittorrent
        # si aucun client compatible n'est déjà présent).
        prerequis = [
            dep
            for dep in catalog.resolve_dependencies([sid, *cfg.services])
            if dep != sid and not cfg.enabled(dep)
        ]
        note = html.escape(t(spec.notes))
        dep_names = [catalog.get(d).display_name for d in prerequis]
        if dep_names:
            noms = ", ".join(dep_names)
            note += (
                ' <span class="dim">'
                + html.escape(t("— tirera aussi {noms}", noms=noms))
                + "</span>"
            )
        deps_attr = html.escape(",".join(dep_names), quote=True)
        name_attr = html.escape(spec.display_name, quote=True)
        lignes += (
            f'      <article class="card add" data-add="{spec.id}">\n'
            f'        <div class="title headless">{_badge(spec)}'
            f"<span><strong>{html.escape(spec.display_name)}</strong>"
            f'<span class="url">{t("pas encore installe")}</span></span></div>\n'
            f'        <p class="note">{note}</p>\n'
            f'        <div class="state"><span class="actions">'
            f'<label class="add-pick"><input type="checkbox" class="add-check" '
            f'value="{spec.id}" data-name="{name_attr}" data-deps="{deps_attr}"> '
            f'{t("sélectionner")}</label>'
            f'<button class="install" data-service="{spec.id}" '
            f'data-name="{name_attr}" data-deps="{deps_attr}">'
            f'{t("installer et cabler")}</button>'
            f"</span></div>\n      </article>\n"
        )
    return (
        "\n  <h2>" + t("Ajouter un service") + "</h2>\n"
        + '  <p class="note">'
        + t(
            "Le service est installe puis <b>cable dans les deux sens</b> : il "
            "apprend a parler aux autres, et les autres apprennent a lui parler. "
            "Rien n'est arrete, et aucun mot de passe existant n'est touche."
        )
        + "</p>\n"
        + '  <div class="add-toolbar" id="add-toolbar">\n'
        + '    <button type="button" class="upgrade" id="btn-install-selected" hidden></button>\n'
        + '    <button type="button" class="outil" id="btn-clear-selected" hidden>'
        + t("tout désélectionner")
        + "</button>\n"
        + '    <span class="outil-etat" id="add-selection-hint"></span>\n'
        + "  </div>\n"
        f'  <div class="grid">\n{lignes}  </div>\n'
    )


def _has_download_client(cfg: StackConfig) -> bool:
    return any(cfg.enabled(sid) for sid in catalog.DOWNLOAD_CLIENTS)


def _has_torrent_client(cfg: StackConfig) -> bool:
    return any(cfg.enabled(sid) for sid in catalog.TORRENT_CLIENTS)


def _paths(cfg: StackConfig) -> str:
    paths = container_paths_for(cfg)
    libs = {lib.id: lib for lib in resolve_libraries(cfg)}
    media_dir = cfg.storage.media_dir
    entries = [
        (t("Films"), f"{cfg.data_root}/{media_dir}/{libs['movies'].subdir}", paths["media_movies"]),
        (t("Series"), f"{cfg.data_root}/{media_dir}/{libs['tv'].subdir}", paths["media_tv"]),
        ("Anime", f"{cfg.data_root}/{media_dir}/{libs['anime'].subdir}", paths["media_anime"]),
        (t("Spectacles"), f"{cfg.data_root}/{media_dir}/{libs['shows'].subdir}", paths["media_shows"]),
        (t("Musique"), f"{cfg.data_root}/{media_dir}/{libs['music'].subdir}", paths["media_music"]),
        (t("Livres"), f"{cfg.data_root}/{media_dir}/{libs['books'].subdir}", paths["media_books"]),
        (
            t("Livres audio"),
            f"{cfg.data_root}/{media_dir}/{libs['audiobooks'].subdir}",
            paths["media_audiobooks"],
        ),
    ]
    if cfg.enabled("whisparr"):
        entries.append(
            ("Whisparr", f"{cfg.data_root}/{media_dir}/whisparr-v2", f"/data/{media_dir}/whisparr-v2")
        )
    if cfg.enabled("whisparr-v3"):
        entries.append(
            ("Whisparr v3", f"{cfg.data_root}/{media_dir}/whisparr-v3", f"/data/{media_dir}/whisparr-v3")
        )
    entries.extend([
        (
            t("Telechargements"),
            f"{cfg.data_root}/{cfg.storage.torrents_dir}",
            paths["torrents_root"],
        ),
        (t("Configurations"), cfg.config_root, "—"),
    ])

    rows = ""
    for label, host_path, container_path in entries:
        safe = html.escape(host_path)
        link = html.escape("file:///" + host_path.lstrip("/").replace("\\", "/"))
        rows += f"""        <tr>
          <td>{html.escape(label)}</td>
          <td class="mono">{safe} <button class="copy" data-value="{safe}">{t("copier")}</button></td>
          <td class="mono dim">{html.escape(container_path)}</td>
          <td><a href="{link}">{t("ouvrir")}</a></td>
        </tr>"""
    return rows


def render(cfg: StackConfig, *, failed: int = 0, live: bool = False, remote_report=None, demo=False, console_password: str = "", aide_acces: dict | None = None) -> str:
    """Rend la page.

    `live=False` produit le fichier statique ecrit apres l'installation.
    `live=True` ajoute l'etat des services et les boutons de controle ; cette
    forme n'est servie que par `plugarr serve`, qui apporte le serveur capable
    de repondre aux appels.
    """
    host, host_note = resolve_host(cfg)
    # Le format de date suit la langue : jour/mois pour le francais, mois/jour
    # pour l'anglais. Afficher « 05/09 » a un anglophone se lit « 9 mai ».
    generated = datetime.now().astimezone().strftime(t("%d/%m/%Y a %H:%M"))
    count = sum(1 for sid in catalog.STARTUP_ORDER if cfg.enabled(sid))

    banner = ""
    if failed:
        banner = (
            '<div class="banner warn"><strong>'
            + t("{nombre} lien(s) n\'ont pas pu etre etablis.", nombre=failed)
            + "</strong> "
            + t("Lancez <code>plugarr doctor</code> pour un diagnostic.")
            + "</div>"
        )
    if host_note:
        banner += f'<div class="banner info">{html.escape(host_note)}</div>'
    if aide_acces:
        # Installation distante sur une adresse privee : sans cela, des liens
        # injoignables depuis le poste, et aucune explication.
        banner += (
            '<div class="banner info">'
            + t(
                "Ces adresses ({hote}) ne sont joignables que depuis le reseau du "
                "serveur. Depuis ce poste, ouvrez un proxy SSH avec {commande}, puis "
                "un navigateur configure sur le proxy SOCKS {proxy}. L'acces Tailscale "
                "de PlugArr est l'autre voie.",
                hote=html.escape(aide_acces["host"]),
                commande=f"<code>{html.escape(aide_acces['ssh'])}</code>",
                proxy=f"<code>{html.escape(aide_acces['proxy'])}</code>",
            )
            + "</div>"
        )
    if not cfg.vpn_enabled and _has_torrent_client(cfg):
        banner += (
            '<div class="banner warn"><strong>'
            + t("Aucun VPN.")
            + "</strong> "
            + t(
                "Le trafic BitTorrent sort sur l'adresse IP publique de "
                "cette machine."
            )
            + "</div>"
        )
    if not cfg.ids_certain:
        banner += (
            f'<div class="banner warn"><strong>PUID/PGID {cfg.puid}:{cfg.pgid}</strong> — '
            f"{html.escape(t(cfg.ids_source))}. "
            + t("Cette valeur decide de qui possede vos medias.")
            + "</div>"
        )

    if not live:
        banner += (
            '<div class="banner info">'
            + t(
                "Cette page est un <b>fichier fige</b> : elle ne montre ni "
                "l'etat des services, ni les mises a jour disponibles, et ses "
                "boutons n'existent pas ici.<br>Pour tout cela, ouvrez "
                "<code>{lanceur}</code>, depose a cote de cette page.",
                lanceur=LAUNCHER_NAME,
            )
            + "</div>"
        )
        if cfg.console_enabled and console_password:
            console_url = html.escape(
                f"http://{host}:{cfg.console_port}/", quote=True
            )
            banner += (
                '<div class="banner info"><strong>'
                + t("Administration PlugArr")
                + '</strong><br><a href="'
                + console_url
                + '" target="_blank" rel="noopener noreferrer">'
                + console_url
                + '</a><br>'
                + t("Mot de passe de la console")
                + " : "
                + _secret(console_password, t("le mot de passe"))
                + "</div>"
            )

    # Importe ici et non en tete : `orchestrator` importe `dashboard`.
    from .orchestrator import prochaine_etape

    page = _TEMPLATE.format(
        generated=generated,
        count=count,
        cards=_cards(cfg, host, live=live),
        paths=_paths(cfg),
        ajouts=_ajouts(cfg) if live else "",
        outils=_outils() if live else "",
        banner=banner,
        data_root=html.escape(cfg.data_root),
        # Le conseil de fin depend de ce qui est REELLEMENT installe : citer
        # Prowlarr a qui n'a installe que Silo envoyait chercher un ecran
        # inexistant.
        prochaine_etape=html.escape(" ".join(prochaine_etape(cfg))),
        version=__version__,
        icone=html.escape(plugarr_icon(), quote=True),
        update_modal=_update_modal() if live else "",
        live_script=_live_script() if live else "",
        ai_head=(
            '<link rel="stylesheet" href="/ai-panel.css">'
            '<script src="/ai-panel.js" defer></script>'
            '<script src="/remote.js" defer></script>'
            if live
            else ""
        ),
        ai_section=(
            f'<div id="plugarr-ai-root" data-plugarr-ai="auto" data-lang="{i18n.langue()}"></div>'
            if live
            else ""
        ),
        title=t("Administration") if live else t("Acces"),
        # Le bouton « copier » change de libelle une seconde apres le clic.
        copie=t("copie"),
        langue=i18n.langue(),
        titre_page=t("Votre stack media"),
        sous_titre=t(
            "{nombre} services installes et cables le {date}.",
            nombre=count,
            date=generated,
        ),
        titre_services=t("Services"),
        titre_dossiers=t("Dossiers"),
        colonne_contenu=t("Contenu"),
        colonne_hote=t("Sur cette machine"),
        colonne_conteneur=t("Vu par les conteneurs"),
        note_liens=t(
            "Les liens « ouvrir » ne fonctionnent que si ce navigateur tourne "
            "sur la machine d'installation. Depuis un autre appareil, utilisez "
            "le chemin copiable, ou passez par un partage reseau."
        ),
        note_secrets=t(
            "Cette page contient vos mots de passe et vos cles API. Elle est "
            "en lecture seule pour vous (<code>chmod 600</code>) et exclue du "
            "depot git. Ne la partagez pas."
        ),
        note_generee=t(
            "Genere par plugarr {version} — donnees dans <code>{racine}</code>.",
            version=__version__,
            racine=html.escape(cfg.data_root),
        ),
    )

    if live:
        try:
            from .console_ui import enhance

            return enhance(page)
        except Exception:  # noqa: BLE001 - repli volontaire de la couche d'affichage
            # L'habillage de la console lit des ressources embarquees
            # (graphe, icones et JavaScript). Une image Docker incomplete ne
            # doit pas rendre toute l'administration inaccessible : la page
            # live standard conserve les controles essentiels.
            print(
                "AVERTISSEMENT PlugArr : habillage avance indisponible, "
                "affichage de la console standard.",
                file=sys.stderr,
                flush=True,
            )
            traceback.print_exc()
            return page
    from .mobile_access import append_to
    return append_to(page, cfg, host, remote=remote_report, demo=demo)


def write(cfg: StackConfig, target_dir: Path, *, failed: int = 0) -> Path:
    """Ecrit la page. Renvoie son chemin."""
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / FILENAME
    path.write_text(render(cfg, failed=failed), encoding="utf-8")
    try:
        # Meme regime que le .env : la page contient les memes secrets.
        path.chmod(0o600)
    except (OSError, NotImplementedError):
        pass
    return path


def open_in_browser(path: Path) -> bool:
    """Ouvre la page. Renvoie False sans bruit sur une machine sans navigateur,
    ce qui est le cas normal d'un NAS."""
    import webbrowser

    try:
        return webbrowser.open(path.resolve().as_uri())
    except Exception:  # noqa: BLE001 - un echec ici ne doit jamais interrompre
        return False


_TEMPLATE = """<!doctype html>
<html lang="{langue}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — stack media</title>
<link rel="icon" type="image/svg+xml" href="{icone}">
<style>
  :root {{
    --bg: #f6f7f9; --panel: #fff; --text: #16181d; --muted: #6b7280;
    --line: #e4e7ec; --warn-bg: #fff7ed; --warn-line: #f59e0b;
    --info-bg: #eff6ff; --info-line: #4c8dff;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{
      --bg: #101216; --panel: #181b21; --text: #e8eaed; --muted: #9aa3af;
      --line: #272b33; --warn-bg: #2a2015; --info-bg: #15202f;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 2.5rem 1.5rem 4rem; background: var(--bg); color: var(--text);
    font: 15px/1.55 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  }}
  .wrap {{ max-width: 1080px; margin: 0 auto; }}
  header h1 {{ margin: 0 0 .3rem; font-size: 1.6rem; letter-spacing: -.02em; }}
  header p {{ margin: 0 0 1.6rem; color: var(--muted); }}
  .banner {{
    padding: .8rem 1rem; border-radius: 8px; margin-bottom: .7rem;
    background: var(--info-bg); border-left: 4px solid var(--info-line);
  }}
  .banner.warn {{ background: var(--warn-bg); border-left-color: var(--warn-line); }}
  h2 {{ font-size: 1rem; text-transform: uppercase; letter-spacing: .06em;
       color: var(--muted); margin: 2.2rem 0 .9rem; }}
  .grid {{ display: grid; gap: 1rem; grid-template-columns: repeat(auto-fill, minmax(310px, 1fr)); }}
  .card {{
    background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
    padding: 1rem 1.1rem; border-top: 3px solid var(--accent);
  }}
  .title {{ display: flex; gap: .75rem; align-items: center; text-decoration: none; color: inherit; }}
  .title:hover .url {{ text-decoration: underline; }}
  .title.headless:hover .url {{ text-decoration: none; }}
  .title.headless .url {{ color: var(--muted); font-style: italic; }}
  .badge {{
    width: 38px; height: 38px; flex: none; border-radius: 9px; background: var(--accent);
    color: #fff; display: grid; place-items: center; font-weight: 700; font-size: 1.1rem;
  }}
  .title strong {{ display: block; font-size: 1.05rem; }}
  .url {{ color: var(--accent); font-size: .87rem; font-family: ui-monospace, monospace; }}
  .note {{ color: var(--muted); font-size: .85rem; margin: .7rem 0 .5rem; }}
  .creds {{ border-top: 1px solid var(--line); padding-top: .6rem; }}
  .row {{ display: flex; justify-content: space-between; align-items: center;
          gap: .5rem; padding: .22rem 0; font-size: .87rem; }}
  .k {{ color: var(--muted); }}
  .v {{ display: flex; align-items: center; gap: .4rem; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
  .dim {{ color: var(--muted); }}
  .none {{ color: var(--muted); }}
  .secret {{ cursor: pointer; font-family: ui-monospace, monospace; }}
  .secret .dots {{ letter-spacing: .1em; }}
  button.copy {{
    font: inherit; font-size: .75rem; padding: .1rem .45rem; cursor: pointer;
    background: transparent; color: var(--muted);
    border: 1px solid var(--line); border-radius: 5px;
  }}
  button.copy:hover {{ color: var(--text); }}
  table {{ width: 100%; border-collapse: collapse; background: var(--panel);
           border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }}
  @media (max-width: 700px) {{
    table {{ display: block; max-width: 100%; overflow-x: auto; }}
  }}
  th, td {{ text-align: left; padding: .6rem .8rem; border-bottom: 1px solid var(--line);
            font-size: .88rem; }}
  th {{ color: var(--muted); font-weight: 600; font-size: .78rem;
        text-transform: uppercase; letter-spacing: .05em; }}
  tr:last-child td {{ border-bottom: none; }}
  td a {{ color: var(--info-line); }}
  footer {{ margin-top: 2.5rem; color: var(--muted); font-size: .85rem;
            border-top: 1px solid var(--line); padding-top: 1.2rem; }}
  code {{ font-family: ui-monospace, monospace; background: var(--bg);
          padding: .1rem .35rem; border-radius: 4px; }}
  .state {{ display: flex; align-items: center; gap: .45rem; flex-wrap: wrap;
            margin: .6rem 0 .2rem; font-size: .84rem; }}
  .dot {{ width: 9px; height: 9px; border-radius: 50%; background: #9ca3af; flex: none; }}
  .dot.up {{ background: #22c55e; }}
  .dot.down {{ background: #ef4444; }}
  .dot.busy {{ background: #f59e0b; }}
  .state .label {{ color: var(--muted); }}
  .state .actions {{ margin-left: auto; display: flex; gap: .3rem; }}
  button.act {{
    font: inherit; font-size: .75rem; padding: .15rem .5rem; cursor: pointer;
    background: transparent; color: var(--muted);
    border: 1px solid var(--line); border-radius: 5px;
  }}
  button.act:hover:not(:disabled) {{ color: var(--text); border-color: var(--accent); }}
  button.act.danger:hover:not(:disabled) {{ color: #ef4444; border-color: #ef4444; }}
  button.act:disabled {{ opacity: .4; cursor: not-allowed; }}
  button.rotate {{
    margin-left: .5rem; font-size: .78rem; padding: .1rem .5rem; cursor: pointer;
    border: 1px solid var(--line); border-radius: 5px; background: none; color: var(--muted);
  }}
  button.rotate:hover:not(:disabled) {{ color: var(--text); border-color: var(--accent); }}
  button.rotate:disabled {{ opacity: .5; cursor: progress; }}
  .card.add {{ opacity: .85; border-style: dashed; }}
  .card.add:hover {{ opacity: 1; }}
  .card.add.selected {{ opacity: 1; border-style: solid; border-color: var(--info-line, #a85fd5); }}
  .add-toolbar {{
    display: flex; align-items: center; gap: .6rem; flex-wrap: wrap;
    margin: .6rem 0 .9rem; min-height: 2rem;
  }}
  .add-pick {{
    display: inline-flex; align-items: center; gap: .35rem; cursor: pointer;
    font-size: .82rem; color: var(--muted); margin-right: .45rem; user-select: none;
  }}
  .add-pick input {{ accent-color: var(--info-line, #a85fd5); cursor: pointer; }}
  button.install {{
    font-size: .82rem; padding: .3rem .8rem; cursor: pointer; border-radius: 6px;
    border: 1px solid var(--accent); background: none; color: var(--accent);
  }}
  button.install:hover:not(:disabled) {{ background: var(--accent); color: #fff; }}
  button.install:disabled {{ opacity: .5; cursor: progress; }}
  .echec {{ color: #ef4444; font-size: .8rem; margin-right: .4rem; }}
  .upd {{ display: inline-flex; align-items: center; gap: .35rem; }}
  .upd .tag {{
    font-size: .7rem; padding: .05rem .4rem; border-radius: 999px;
    background: var(--warn-bg); color: var(--warn-line);
    border: 1px solid var(--warn-line); font-weight: 600;
  }}
  button.upgrade {{
    font: inherit; font-size: .75rem; padding: .15rem .5rem; cursor: pointer;
    background: var(--warn-line); color: #1b1200; border: none; border-radius: 5px;
    font-weight: 600;
  }}
  button.upgrade:disabled {{ opacity: .5; cursor: not-allowed; }}
  .outils {{ display: flex; gap: .5rem; align-items: center; flex-wrap: wrap; margin-top: .75rem; }}
  button.outil {{
    font: inherit; padding: .35rem .8rem; border-radius: 6px; cursor: pointer;
    border: 1px solid var(--line); background: var(--panel); color: var(--text);
  }}
  button.outil:disabled {{ opacity: .5; cursor: progress; }}
  .outil-etat {{ font-size: .85rem; color: var(--muted); }}
  pre.rapport {{
    margin-top: .75rem; padding: .75rem 1rem; border: 1px solid var(--line);
    border-radius: 8px; background: var(--panel); overflow-x: auto;
    font-size: .85rem; line-height: 1.5; white-space: pre-wrap;
  }}
  dialog.upd-modal {{
    width: min(560px, calc(100vw - 2rem)); max-height: calc(100vh - 2rem);
    padding: 0; border: 1px solid var(--line-strong, var(--line));
    border-radius: 16px; background: var(--panel); color: var(--text);
    box-shadow: 0 28px 80px rgba(0, 0, 0, .55); overflow: hidden;
  }}
  dialog.upd-modal::backdrop {{
    background: rgba(6, 8, 14, .72); backdrop-filter: blur(4px);
  }}
  .upd-modal-head {{
    display: flex; align-items: flex-start; justify-content: space-between; gap: 1rem;
    padding: 1.1rem 1.3rem; border-bottom: 1px solid var(--line);
  }}
  .upd-modal-head h3 {{ margin: 0; font-size: 1.08rem; font-weight: 700; letter-spacing: -.01em; }}
  .upd-pill {{
    display: inline-block; margin-top: .3rem; font-size: .78rem; font-weight: 600;
    padding: .15rem .55rem; border-radius: 999px;
    background: var(--warn-bg); color: var(--warn-line); border: 1px solid var(--warn-line);
  }}
  .upd-timer {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: .84rem; color: var(--muted); white-space: nowrap; padding-top: .15rem;
  }}
  .upd-modal-body {{
    padding: 1.1rem 1.3rem; display: grid; gap: .9rem;
    max-height: 62vh; overflow-y: auto;
  }}
  .upd-plan-list {{ display: grid; gap: .5rem; margin: 0; padding: 0; list-style: none; font-size: .87rem; line-height: 1.45; }}
  .upd-plan-list li {{
    padding: .55rem .75rem; border-radius: 10px;
    background: var(--canvas, var(--bg)); border: 1px solid var(--line);
  }}
  .upd-plex-claim {{
    margin-top: .7rem; padding: .75rem .85rem; border-radius: 10px;
    background: var(--canvas, var(--bg)); border: 1px solid var(--line);
    display: grid; gap: .4rem;
  }}
  .upd-plex-claim label {{ font-size: .84rem; font-weight: 600; }}
  .upd-plex-claim input {{
    width: 100%; padding: .5rem .7rem; border-radius: 8px; font: inherit; font-size: .86rem;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    border: 1px solid var(--line-strong, var(--line));
    background: var(--panel); color: var(--text);
  }}
  .upd-plex-claim .note {{ margin: 0; font-size: .78rem; color: var(--muted); }}
  .upd-bar-track {{
    height: 10px; width: 100%; border-radius: 999px; overflow: hidden;
    background: var(--canvas, var(--bg)); border: 1px solid var(--line);
  }}
  .upd-bar-fill {{
    height: 100%; width: 0%; border-radius: 999px;
    background: var(--brand-grad, linear-gradient(110deg, #f79b45, #e4638a 48%, #8b36c9));
    transition: width .35s ease;
  }}
  .upd-bar-fill.ok {{ background: var(--ok, #3fb984); }}
  .upd-bar-fill.err {{ background: var(--err, #e4485c); }}
  .upd-steps {{ display: grid; gap: .45rem; margin: 0; padding: 0; list-style: none; }}
  .upd-step {{
    display: flex; align-items: flex-start; gap: .65rem;
    padding: .55rem .75rem; border-radius: 10px;
    background: var(--canvas, var(--bg)); border: 1px solid var(--line); font-size: .88rem;
  }}
  .upd-step .upd-ico {{
    width: 1.15rem; flex: none; text-align: center; font-weight: 700; color: var(--muted);
  }}
  .upd-step .upd-step-txt {{ display: grid; gap: .15rem; min-width: 0; }}
  .upd-step .upd-step-detail {{ font-size: .79rem; color: var(--muted); overflow-wrap: anywhere; }}
  .upd-step.running {{ border-color: var(--info-line, #a85fd5); }}
  .upd-step.running .upd-ico {{ color: var(--warn-line, #f59e0b); animation: upd-pulse 1.1s ease-in-out infinite; }}
  .upd-step.done .upd-ico {{ color: var(--ok, #3fb984); }}
  .upd-step.error {{ border-color: var(--err, #e4485c); }}
  .upd-step.error .upd-ico {{ color: var(--err, #e4485c); }}
  .upd-logs {{
    margin: 0; padding: .65rem .8rem; max-height: 150px; overflow-y: auto;
    border-radius: 10px; border: 1px solid var(--line); background: var(--canvas, var(--bg));
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: .76rem; line-height: 1.45; white-space: pre-wrap; color: var(--muted);
  }}
  .upd-verdict {{
    padding: .65rem .85rem; border-radius: 10px; font-size: .87rem; font-weight: 600;
    border: 1px solid var(--line); background: var(--canvas, var(--bg));
    overflow-wrap: anywhere;
  }}
  .upd-verdict.ok {{ border-color: var(--ok, #3fb984); color: var(--ok, #3fb984); }}
  .upd-verdict.err {{ border-color: var(--err, #e4485c); color: var(--err, #e4485c); }}
  .upd-modal-foot {{
    display: flex; justify-content: flex-end; gap: .6rem;
    padding: .9rem 1.3rem; border-top: 1px solid var(--line);
  }}
  .upd-btn {{
    font: inherit; font-size: .88rem; font-weight: 600; padding: .5rem 1rem;
    border-radius: 9px; cursor: pointer;
    border: 1px solid var(--line-strong, var(--line)); background: var(--canvas, var(--bg)); color: var(--text);
  }}
  .upd-btn:disabled {{ opacity: .48; cursor: not-allowed; }}
  .upd-btn-primary {{
    border: 0; color: #1b1200; background: var(--warn-line, #f59e0b);
  }}
  .upd-btn-primary:hover:not(:disabled) {{ filter: brightness(1.06); }}
  a.upd-btn {{ text-decoration: none; display: inline-flex; align-items: center; }}
  @keyframes upd-pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: .35; }} }}
  @media (prefers-reduced-motion: reduce) {{
    .upd-bar-fill {{ transition: none; }}
    .upd-step.running .upd-ico {{ animation: none; }}
  }}
</style>
{ai_head}
</head>
<body>
<div class="wrap">
  <header>
    <h1>{titre_page}</h1>
    <p>{sous_titre}</p>
    {banner}
    {outils}
  </header>

  <h2>{titre_services}</h2>
  <div class="grid">
{cards}
  </div>

{ajouts}
  <h2>{titre_dossiers}</h2>
  <table>
    <thead><tr><th>{colonne_contenu}</th><th>{colonne_hote}</th><th>{colonne_conteneur}</th><th></th></tr></thead>
    <tbody>
{paths}
    </tbody>
  </table>
  <p class="note">{note_liens}</p>
  {ai_section}

  <footer>
    <p><strong>{prochaine_etape}</strong></p>
    <p>{note_secrets}</p>
    <p>{note_generee}</p>
  </footer>
</div>
<script>
  document.querySelectorAll('.secret').forEach(function (el) {{
    el.addEventListener('click', function () {{
      var dots = el.querySelector('.dots');
      if (el.dataset.shown === '1') {{
        dots.textContent = '\\u2022'.repeat(8);
        el.dataset.shown = '0';
      }} else {{
        dots.textContent = el.dataset.value;
        el.dataset.shown = '1';
      }}
    }});
  }});
  document.querySelectorAll('button.copy').forEach(function (btn) {{
    btn.addEventListener('click', function () {{
      navigator.clipboard.writeText(btn.dataset.value).then(function () {{
        var before = btn.textContent;
        btn.textContent = '{copie}';
        setTimeout(function () {{ btn.textContent = before; }}, 1200);
      }});
    }});
  }});
</script>
{update_modal}
{live_script}</body>
</html>
"""

#: Barre d'outils de la console. Deux actions demandees a l'usage : lancer le
#: diagnostic, et forcer la recherche de mises a jour. Celle-ci tournait deja,
#: mais seule et en silence — toutes les quinze minutes, sans qu'on puisse la
#: declencher ni savoir quand elle avait eu lieu.
_OUTILS = """<div class="outils">
      <button class="outil" id="btn-doctor">{diagnostic}</button>
      <button class="outil" id="btn-maj">{maj}</button>
      <button type="button" class="upgrade js-upd-all" id="btn-maj-all" hidden></button>
      <button class="outil" id="btn-sauvegarde">{sauvegarde}</button>
      <span class="outil-etat" id="outil-etat"></span>
    </div>
    <pre class="rapport" id="rapport-doctor" hidden></pre>
    <div id="logs-panel" hidden>
      <div class="outils">
        <strong id="logs-title"></strong>
        <button class="outil" type="button" id="logs-refresh">{rafraichir}</button>
        <button class="outil" type="button" id="logs-close">{fermer}</button>
      </div>
      <pre class="rapport" id="rapport-logs"></pre>
    </div>"""

_UPDATE_MODAL = """<dialog id="update-modal" class="upd-modal" aria-labelledby="upd-modal-title">
  <div class="upd-modal-head">
    <div>
      <h3 id="upd-modal-title">{titre}</h3>
      <span class="upd-pill" id="upd-modal-target"></span>
    </div>
    <span class="upd-timer" id="upd-modal-timer"></span>
  </div>
  <div class="upd-modal-body">
    <div id="upd-preview" hidden>
      <p class="note" id="upd-preview-loading"></p>
      <ul class="upd-plan-list" id="upd-plan-list"></ul>
      <div class="upd-plex-claim" id="upd-plex-claim-box" hidden>
        <label for="upd-plex-claim-input">{plex_claim_label}</label>
        <input id="upd-plex-claim-input" type="text" autocomplete="off" spellcheck="false" placeholder="claim-xxxxxxxxxxxxxxxxxxxx">
        <p class="note">{plex_claim_help}</p>
      </div>
      <div class="upd-plex-claim" id="upd-remove-opts" hidden>
        <label class="add-pick" style="margin:0">
          <input id="upd-remove-delete-cfg" type="checkbox">
          <span>{remove_delete_cfg_label}</span>
        </label>
      </div>
      <div class="upd-plex-claim" id="upd-restore-opts" hidden>
        <label class="add-pick" style="margin:0">
          <input id="upd-restore-safety-chk" type="checkbox" checked>
          <span>{restore_safety_label}</span>
        </label>
      </div>
    </div>
    <div id="upd-progress" hidden>
      <div class="upd-bar-track" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0" id="upd-bar-track">
        <div class="upd-bar-fill" id="upd-bar-fill"></div>
      </div>
      <ul class="upd-steps" id="upd-steps"></ul>
      <pre class="upd-logs" id="upd-logs" hidden></pre>
      <div class="upd-verdict" id="upd-verdict" hidden></div>
    </div>
  </div>
  <div class="upd-modal-foot">
    <button type="button" class="upd-btn" id="upd-cancel">{annuler}</button>
    <button type="button" class="upd-btn upd-btn-primary" id="upd-confirm" hidden>{lancer}</button>
    <a class="upd-btn upd-btn-primary" id="upd-download" hidden download>{telecharger}</a>
    <button type="button" class="upd-btn" id="upd-close" hidden>{fermer}</button>
  </div>
</dialog>"""


def _update_modal() -> str:
    return _UPDATE_MODAL.format(
        titre=t("Mise à jour du service"),
        annuler=t("Annuler"),
        lancer=t("Lancer la mise à jour"),
        telecharger=t("Télécharger la sauvegarde"),
        fermer=t("Fermer"),
        plex_claim_label=t("Jeton Plex Claim (facultatif)"),
        plex_claim_help=t(
            "Collez un jeton depuis plex.tv/claim pour revendiquer et câbler Plex dès le démarrage. "
            "Sinon, connectez-vous sur /web après l'installation : PlugArr détectera automatiquement votre connexion."
        ),
        remove_delete_cfg_label=t(
            "Supprimer aussi la configuration du service (les médias /data ne sont jamais touchés)"
        ),
        restore_safety_label=t(
            "Créer une sauvegarde de sécurité avant restauration"
        ),
    )


def _commentaire_lanceur(marque: str, fin: str) -> str:
    """En-tete du script lanceur, dans la langue de l'installation.

    Les deux variantes ne different que par leur marque de commentaire et leur
    fin de ligne : Windows veut `rem` et CRLF, le reste `#` et LF.
    """
    return "".join(
        f"{marque} {ligne}{fin}"
        for ligne in t(
            "Genere par plugarr. Ouvre la page d'administration : etat des|"
            "services, demarrage, arret, mises a jour."
        ).split("|")
    )


def _outils() -> str:
    """Barre d'outils formee A L'AFFICHAGE.

    `str.format` ne recurse pas : passee telle quelle au gabarit, cette chaine
    aurait affiche ses champs en clair sur la page. Et la former a l'import
    figerait ses libelles dans la langue chargee a ce moment-la, avant meme
    que l'utilisateur ait choisi la sienne.
    """
    return _OUTILS.format(
        diagnostic=t("diagnostic"),
        maj=t("chercher les mises a jour"),
        sauvegarde=t("sauvegarder la configuration"),
        rafraichir=t("rafraichir"),
        fermer=t("fermer"),
    )


_LIVE_SCRIPT = """<script>
  // Sert uniquement quand la page vient de `plugarr serve` : c'est ce serveur
  // qui expose /api/status et /api/action. Le jeton voyage en cookie HttpOnly,
  // pose lors du chargement de la page.
  var L = __LIVE_I18N__;
  var LIBELLES = L.states;

  function peindre(services) {
    services.forEach(function (s) {
      var bloc = document.querySelector('.state[data-service="' + s.id + '"]');
      if (!bloc) return;
      var dot = bloc.querySelector('.dot');
      dot.className = 'dot ' + (s.up ? 'up' : 'down');
      dot.title = s.status;
      bloc.querySelector('.label').textContent =
        (s.intentional_stop && !s.up ? L.intentional_stop : (LIBELLES[s.state] || s.state))
        + (s.status ? ' — ' + s.status : '');
      bloc.querySelectorAll('button.act').forEach(function (b) {
        b.disabled = (b.dataset.action === 'start') ? s.up : !s.up;
      });
    });
  }

  function rafraichir() {
    fetch('/api/status', {credentials: 'same-origin'})
      .then(function (r) { return r.json(); })
      .then(function (d) { peindre(d.services); })
      .catch(function () {});
  }

  // Renouvellement d'un mot de passe. L'operation dure : elle change le mot de
  // passe DANS le service, puis rejoue tout le cablage pour que les *arr et
  // Prowlarr apprennent le nouveau. Sans ce recablage, six liaisons casseraient
  // en silence et leur bouton Test echouerait sans rien expliquer.
  document.querySelectorAll('button.rotate').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var cellule = btn.closest('[data-secret]');
      var quoi = btn.dataset.what;
      var question = (quoi === 'api_key') ? L.rotate_confirm_api : L.rotate_confirm_pass;
      if (!window.confirm(question)) {
        return;
      }
      var avant = btn.textContent;
      btn.disabled = true;
      btn.textContent = L.in_progress;
      fetch('/api/rotate', {
        method: 'POST', credentials: 'same-origin',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({service: btn.dataset.service, what: quoi})
      }).then(function (r) { return r.json(); })
        .then(function (d) {
          btn.disabled = false;
          btn.textContent = avant;
          if (!d.ok) {
            btn.insertAdjacentHTML('beforebegin',
              '<span class="echec"></span>');
            cellule.querySelector('.echec').textContent = d.message || d.error;
            return;
          }
          // Le nouveau secret remplace l'ancien sur place, deja devoile : c'est
          // le seul moment ou l'utilisateur peut le noter.
          var secret = cellule.querySelector('.secret');
          secret.dataset.value = d.secret;
          secret.textContent = d.secret;
          secret.classList.add('devoile');
          var copie = cellule.querySelector('button.copy');
          if (copie) copie.dataset.value = d.secret;
        })
        .catch(function (e) {
          btn.disabled = false;
          btn.textContent = avant;
        });
    });
  });

  // Ajout d'un ou plusieurs services absents de l'installation.
  var btnInstallSel = document.getElementById('btn-install-selected');
  var btnClearSel = document.getElementById('btn-clear-selected');
  var addSelHint = document.getElementById('add-selection-hint');

  function selectionsAjout() {
    var items = [];
    document.querySelectorAll('input.add-check:checked').forEach(function (cb) {
      items.push({
        id: cb.value,
        name: cb.dataset.name || cb.value,
        deps: (cb.dataset.deps || '').split(',').filter(Boolean)
      });
    });
    return items;
  }

  function majSelectionAjout() {
    var items = selectionsAjout();
    var ids = {};
    items.forEach(function (it) { ids[it.name] = true; });
    var extra = [];
    var extraSeen = {};
    items.forEach(function (it) {
      it.deps.forEach(function (d) {
        if (!ids[d] && !extraSeen[d]) { extraSeen[d] = true; extra.push(d); }
      });
    });
    document.querySelectorAll('input.add-check').forEach(function (cb) {
      var card = cb.closest('.card.add');
      if (card) card.classList.toggle('selected', cb.checked);
      cb.disabled = updateRunning;
    });
    document.querySelectorAll('button.install').forEach(function (btn) {
      btn.disabled = updateRunning;
    });
    if (btnInstallSel) {
      btnInstallSel.hidden = items.length === 0;
      btnInstallSel.disabled = updateRunning;
      btnInstallSel.textContent = L.install_selected_btn.replace('{n}', String(items.length));
    }
    if (btnClearSel) {
      btnClearSel.hidden = items.length === 0;
      btnClearSel.disabled = updateRunning;
    }
    if (addSelHint) {
      addSelHint.textContent = (items.length && extra.length)
        ? L.install_deps_hint.replace('{deps}', extra.join(', '))
        : '';
    }
  }

  document.querySelectorAll('input.add-check').forEach(function (cb) {
    cb.addEventListener('change', majSelectionAjout);
  });
  if (btnClearSel) {
    btnClearSel.addEventListener('click', function () {
      document.querySelectorAll('input.add-check:checked').forEach(function (cb) { cb.checked = false; });
      majSelectionAjout();
    });
  }
  if (btnInstallSel) {
    btnInstallSel.addEventListener('click', function () {
      var items = selectionsAjout();
      if (items.length) lancerInstall(items);
    });
  }
  document.querySelectorAll('button.install').forEach(function (btn) {
    btn.addEventListener('click', function () {
      lancerInstall([{
        id: btn.dataset.service,
        name: btn.dataset.name || btn.dataset.service,
        deps: (btn.dataset.deps || '').split(',').filter(Boolean)
      }]);
    });
  });

  document.querySelectorAll('button.act').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var bloc = btn.closest('.state');
      bloc.querySelector('.dot').className = 'dot busy';
      bloc.querySelector('.label').textContent = L.in_progress;
      bloc.querySelectorAll('button.act').forEach(function (b) { b.disabled = true; });
      fetch('/api/action', {
        method: 'POST', credentials: 'same-origin',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({service: btn.dataset.service, action: btn.dataset.action})
      }).then(function (r) { return r.json(); })
        .then(function (d) {
          if (!d.ok) { bloc.querySelector('.label').textContent = L.fail_prefix + (d.message || d.error); }
          setTimeout(rafraichir, 900);
        })
        .catch(function () { bloc.querySelector('.label').textContent = L.server_unreachable; });
    });
  });

  var pendingUpdates = [];

  function majBoutonsTout() {
    var label = L.update_all_btn.replace('{n}', String(pendingUpdates.length));
    document.querySelectorAll('.js-upd-all').forEach(function (btn) {
      btn.hidden = pendingUpdates.length === 0;
      btn.disabled = updateRunning;
      btn.textContent = label;
    });
  }

  function peindreMaj(services) {
    pendingUpdates = (services || []).filter(function (s) { return !!s.available; });
    services.forEach(function (s) {
      var zone = document.querySelector('.upd[data-service="' + s.id + '"]');
      if (!zone) return;
      zone.hidden = false;
      var actuel = s.current || L.unknown_tag;
      var cible = s.latest || (s.rebuilt ? actuel + L.rebuilt_suffix : actuel);
      var probleme = (s.problems || []).join(' · ');
      var libelle = L.installed_prefix + actuel + L.target_mid + cible;
      if (!s.available) libelle += probleme ? L.check_incomplete : L.up_to_date_suffix;
      zone.replaceChildren();
      var tag = document.createElement('span');
      tag.className = 'tag';
      tag.title = probleme || libelle;
      tag.textContent = libelle;
      zone.appendChild(tag);
      if (s.available) {
        var bouton = document.createElement('button');
        bouton.className = 'upgrade';
        bouton.textContent = L.update_btn;
        bouton.addEventListener('click', function () { lancerMaj(s, zone); });
        zone.appendChild(bouton);
      }
    });
    majBoutonsTout();
  }

  var updModal = document.getElementById('update-modal');
  var updTitle = document.getElementById('upd-modal-title');
  var updTarget = document.getElementById('upd-modal-target');
  var updTimer = document.getElementById('upd-modal-timer');
  var updPreview = document.getElementById('upd-preview');
  var updPreviewLoading = document.getElementById('upd-preview-loading');
  var updPlanList = document.getElementById('upd-plan-list');
  var updPlexClaimBox = document.getElementById('upd-plex-claim-box');
  var updPlexClaimInput = document.getElementById('upd-plex-claim-input');
  var updRemoveOpts = document.getElementById('upd-remove-opts');
  var updRemoveDeleteCfg = document.getElementById('upd-remove-delete-cfg');
  var updRestoreOpts = document.getElementById('upd-restore-opts');
  var updRestoreSafetyChk = document.getElementById('upd-restore-safety-chk');
  var updProgress = document.getElementById('upd-progress');
  var updBarTrack = document.getElementById('upd-bar-track');
  var updBarFill = document.getElementById('upd-bar-fill');
  var updSteps = document.getElementById('upd-steps');
  var updLogs = document.getElementById('upd-logs');
  var updVerdict = document.getElementById('upd-verdict');
  var updCancel = document.getElementById('upd-cancel');
  var updConfirm = document.getElementById('upd-confirm');
  var updDownload = document.getElementById('upd-download');
  var updClose = document.getElementById('upd-close');
  var updateRunning = false;
  var updNeedsReload = false;
  var updActiveKind = 'update';
  var updPollId = null;
  var updTickId = null;
  var updStartedMs = 0;
  var updPendingCtx = null;

  function ouvrirModal() {
    if (!updModal) return;
    if (!updModal.open) {
      if (typeof updModal.showModal === 'function') updModal.showModal();
      else updModal.setAttribute('open', '');
    }
  }

  function fermerModal() {
    if (!updModal || updateRunning) return;
    arreterSuiviMaj();
    var reloadNow = updNeedsReload;
    updNeedsReload = false;
    if (typeof updModal.close === 'function') updModal.close();
    else updModal.removeAttribute('open');
    if (reloadNow) window.location.reload();
  }

  function arreterSuiviMaj() {
    if (updPollId !== null) { clearInterval(updPollId); updPollId = null; }
    if (updTickId !== null) { clearInterval(updTickId); updTickId = null; }
  }

  function formaterDuree(sec) {
    var s = Math.max(0, Math.floor(sec));
    var m = Math.floor(s / 60);
    var r = s % 60;
    return m + ':' + (r < 10 ? '0' : '') + r;
  }

  function majChrono(elapsedOverride) {
    if (!updTimer) return;
    var sec = typeof elapsedOverride === 'number'
      ? elapsedOverride
      : (updStartedMs ? (Date.now() - updStartedMs) / 1000 : 0);
    updTimer.textContent = formaterDuree(sec);
  }

  function rendreEtapesMaj(steps) {
    if (!updSteps) return;
    updSteps.replaceChildren();
    var icones = {pending: '○', running: '◌', done: '✓', error: '✕'};
    (steps || []).forEach(function (st) {
      var li = document.createElement('li');
      var state = st.status || 'pending';
      li.className = 'upd-step ' + state;
      var ico = document.createElement('span');
      ico.className = 'upd-ico';
      ico.textContent = icones[state] || '○';
      var txt = document.createElement('div');
      txt.className = 'upd-step-txt';
      var lbl = document.createElement('strong');
      lbl.textContent = st.label || st.id || '';
      txt.appendChild(lbl);
      if (st.detail) {
        var det = document.createElement('span');
        det.className = 'upd-step-detail';
        det.textContent = st.detail;
        txt.appendChild(det);
      }
      li.appendChild(ico);
      li.appendChild(txt);
      updSteps.appendChild(li);
    });
  }

  function appliquerProgression(d) {
    if (!d) return;
    if (d.kind) updActiveKind = d.kind;
    if (d.service_name && updTitle) {
      var noPrefix = d.kind === 'install' || d.kind === 'backup' || d.kind === 'remove' || d.kind === 'restore';
      updTitle.textContent = (noPrefix ? '' : L.upd_modal_title_prefix) + d.service_name;
    }
    if (d.target && updTarget) updTarget.textContent = d.target;
    var pct = Math.max(0, Math.min(100, Number(d.percent || 0)));
    if (updBarFill) {
      updBarFill.style.width = pct + '%';
      updBarFill.classList.toggle('ok', !d.active && d.ok === true);
      updBarFill.classList.toggle('err', !d.active && d.ok === false);
    }
    if (updBarTrack) updBarTrack.setAttribute('aria-valuenow', String(pct));
    if (d.steps && d.steps.length) rendreEtapesMaj(d.steps);
    if (updLogs && d.logs && d.logs.length) {
      updLogs.hidden = false;
      updLogs.textContent = d.logs.join('\\n');
      updLogs.scrollTop = updLogs.scrollHeight;
    }
    if (updDownload && d.download_url && !d.active && d.ok === true) {
      updDownload.href = d.download_url;
      updDownload.download = d.download_name || '';
      updDownload.hidden = false;
    }
    if (typeof d.elapsed_s === 'number' && !updateRunning) majChrono(d.elapsed_s);
  }

  function passerModeProgression(nom, cible, customSteps, kind) {
    updActiveKind = kind || 'update';
    var noPrefix = updActiveKind === 'install' || updActiveKind === 'backup' || updActiveKind === 'remove' || updActiveKind === 'restore';
    if (updTitle) updTitle.textContent = (noPrefix ? '' : L.upd_modal_title_prefix) + nom;
    if (updTarget) updTarget.textContent = cible;
    if (updPreview) updPreview.hidden = true;
    if (updProgress) updProgress.hidden = false;
    if (updCancel) updCancel.hidden = true;
    if (updConfirm) updConfirm.hidden = true;
    if (updDownload) { updDownload.hidden = true; updDownload.removeAttribute('href'); }
    if (updClose) { updClose.hidden = false; updClose.disabled = true; updClose.textContent = L.close_btn; }
    if (updVerdict) { updVerdict.hidden = true; updVerdict.className = 'upd-verdict'; updVerdict.textContent = ''; }
    if (updLogs) { updLogs.hidden = true; updLogs.textContent = ''; }
    if (updBarFill) { updBarFill.style.width = '5%'; updBarFill.className = 'upd-bar-fill'; }
    if (updBarTrack) updBarTrack.setAttribute('aria-valuenow', '5');
    rendreEtapesMaj(customSteps || [
      {id: 'backup', label: L.upd_step_backup, status: 'pending', detail: ''},
      {id: 'pull', label: L.upd_step_pull, status: 'pending', detail: ''},
      {id: 'recreate', label: L.upd_step_recreate, status: 'pending', detail: ''},
      {id: 'verify', label: L.upd_step_verify, status: 'pending', detail: ''}
    ]);
    updStartedMs = Date.now();
    majChrono(0);
    arreterSuiviMaj();
    updTickId = setInterval(function () { majChrono(); }, 1000);
    updPollId = setInterval(function () {
      fetch('/api/update/progress', {credentials: 'same-origin'})
        .then(function (r) { return r.json(); })
        .then(function (p) {
          appliquerProgression(p);
          if (updateRunning && !p.active && p.ok !== null) {
            terminerModalMaj(p.ok, p.message || '', p.validation || null, null, nom, p.kind || updActiveKind);
          }
        })
        .catch(function () {});
    }, 700);
    ouvrirModal();
  }

  function terminerModalMaj(ok, message, validation, zone, nom, kind, downloadUrl, downloadName) {
    var mode = kind || updActiveKind || 'update';
    updateRunning = false;
    majBoutonsTout();
    majSelectionAjout();
    arreterSuiviMaj();
    if (updBarFill) {
      updBarFill.style.width = '100%';
      updBarFill.classList.toggle('ok', !!ok);
      updBarFill.classList.toggle('err', !ok);
    }
    if (updBarTrack) updBarTrack.setAttribute('aria-valuenow', '100');
    if (updDownload) {
      if (mode === 'backup' && ok && downloadUrl) {
        updDownload.href = downloadUrl;
        updDownload.download = downloadName || '';
        updDownload.hidden = false;
      } else {
        updDownload.hidden = true;
      }
    }
    if ((mode === 'install' || mode === 'remove' || mode === 'restore') && ok) {
      updNeedsReload = true;
      if (updClose) { updClose.disabled = false; updClose.textContent = L.close_and_reload; }
    } else if (updClose) {
      updClose.disabled = false;
      updClose.textContent = L.close_btn;
    }
    var failures = ((validation || {}).checks || []).filter(function (c) { return !c.ok; })
      .map(function (c) { return c.name; }).join(', ');
    if (updVerdict) {
      updVerdict.hidden = false;
      updVerdict.className = 'upd-verdict ' + (ok ? 'ok' : 'err');
      if (mode === 'install' || mode === 'backup' || mode === 'remove' || mode === 'restore') {
        updVerdict.textContent = ok
          ? (message || (mode === 'backup' ? L.backup_done : L.installed_reloading))
          : L.fail_prefix + (message || L.unknown);
      } else {
        updVerdict.textContent = ok
          ? L.update_success + (message || '')
          : L.update_failure + (message ? ' ' + message : '') + (failures ? ' — ' + failures : '');
      }
    }
    if (zone) {
      zone.replaceChildren();
      var resultat = document.createElement('span');
      resultat.className = 'tag';
      resultat.textContent = ok ? L.update_success + message : L.update_failure;
      zone.appendChild(resultat);
    }
    if (mode === 'backup') {
      window.dispatchEvent(new CustomEvent('plugarr:backups-updated'));
      setTimeout(rafraichir, 800);
    } else if (mode !== 'install' && mode !== 'remove' && mode !== 'restore') {
      setTimeout(function () { rafraichir(); verifierMaj(); }, 1500);
    }
  }

  if (updModal) {
    updModal.addEventListener('cancel', function (e) {
      if (updateRunning) e.preventDefault();
    });
  }
  if (updCancel) updCancel.addEventListener('click', fermerModal);
  if (updClose) updClose.addEventListener('click', fermerModal);
  if (updConfirm) {
    updConfirm.addEventListener('click', function () {
      if (!updPendingCtx) return;
      if (updPendingCtx.restore) appliquerRestauration(updPendingCtx.restore);
      else if (updPendingCtx.remove) appliquerSuppression(updPendingCtx.remove);
      else if (updPendingCtx.backup) appliquerSauvegarde();
      else if (updPendingCtx.install) appliquerInstall(updPendingCtx.install);
      else if (updPendingCtx.all) appliquerMajTout(updPendingCtx.all);
      else appliquerMaj(updPendingCtx.service, updPendingCtx.zone);
    });
  }

  function cacherOptionsSpecifiques() {
    if (updPlexClaimBox) updPlexClaimBox.hidden = true;
    if (updRemoveOpts) updRemoveOpts.hidden = true;
    if (updRemoveDeleteCfg) updRemoveDeleteCfg.checked = false;
    if (updRestoreOpts) updRestoreOpts.hidden = true;
    if (updRestoreSafetyChk) updRestoreSafetyChk.checked = true;
  }

  function lancerRestauration(detail) {
    if (updateRunning) { ouvrirModal(); return; }
    var label = detail.filename || (detail.file && detail.file.name) || 'archive.zip';
    updPendingCtx = {restore: detail};
    cacherOptionsSpecifiques();
    if (updTitle) updTitle.textContent = L.restore_title;
    if (updTarget) updTarget.textContent = label;
    if (updTimer) updTimer.textContent = '';
    if (updPreview) updPreview.hidden = false;
    if (updProgress) updProgress.hidden = true;
    if (updPlanList) updPlanList.replaceChildren();
    if (updCancel) updCancel.hidden = false;
    if (updDownload) updDownload.hidden = true;
    if (updConfirm) { updConfirm.hidden = false; updConfirm.disabled = true; updConfirm.textContent = L.restore_confirm_btn; }
    if (updClose) updClose.hidden = true;
    ouvrirModal();

    if (detail.file) {
      if (updPreviewLoading) updPreviewLoading.hidden = true;
      if (updPlanList) {
        var li = document.createElement('li');
        li.textContent = L.restore_confirm_msg;
        updPlanList.appendChild(li);
      }
      if (updRestoreOpts) updRestoreOpts.hidden = false;
      if (updConfirm) updConfirm.disabled = false;
      return;
    }

    if (updPreviewLoading) { updPreviewLoading.hidden = false; updPreviewLoading.textContent = L.upd_loading_plan; }
    fetch('/api/backup/inspect?name=' + encodeURIComponent(detail.filename), {credentials: 'same-origin'})
      .then(function (r) { return r.json().then(function (d) { return {ok: r.ok, d: d}; }); })
      .then(function (res) {
        if (updPreviewLoading) updPreviewLoading.hidden = true;
        if (!res.ok) {
          if (updPreviewLoading) { updPreviewLoading.hidden = false; updPreviewLoading.textContent = (res.d && res.d.error) || L.update_preview_error; }
          return;
        }
        var m = (res.d && res.d.manifest) || {};
        if (updPlanList) {
          updPlanList.replaceChildren();
          [
            L.restore_confirm_msg,
            L.restore_meta_services.replace('{n}', String((m.services || []).length))
              .replace('{vols}', String((m.volumes || []).length))
              .replace('{date}', m.date || '?')
          ].forEach(function (line) {
            var li = document.createElement('li');
            li.textContent = line;
            updPlanList.appendChild(li);
          });
        }
        if (updRestoreOpts) updRestoreOpts.hidden = false;
        if (updConfirm) updConfirm.disabled = false;
      })
      .catch(function () {
        if (updPreviewLoading) { updPreviewLoading.hidden = false; updPreviewLoading.textContent = L.server_unreachable; }
      });
  }

  function appliquerRestauration(detail) {
    var safety = !(updRestoreSafetyChk && !updRestoreSafetyChk.checked);
    var label = detail.filename || (detail.file && detail.file.name) || 'archive.zip';
    updateRunning = true;
    updNeedsReload = false;
    majBoutonsTout();
    majSelectionAjout();
    var steps = [
      {id: 'validate', label: L.restore_step_validate, status: 'pending', detail: ''},
      {id: 'safety', label: L.restore_step_safety, status: 'pending', detail: ''},
      {id: 'restore', label: L.restore_step_restore, status: 'pending', detail: ''},
      {id: 'restart', label: L.restore_step_restart, status: 'pending', detail: ''}
    ];
    passerModeProgression(L.restore_title, label, steps, 'restore');
    var req;
    if (detail.file) {
      req = fetch('/api/backup/restore?safety_backup=' + (safety ? '1' : '0'), {
        method: 'POST', credentials: 'same-origin',
        headers: {'Content-Type': 'application/octet-stream'},
        body: detail.file
      });
    } else {
      req = fetch('/api/backup/restore', {
        method: 'POST', credentials: 'same-origin',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({filename: detail.filename, safety_backup: safety})
      });
    }
    req.then(function (r) { return r.json(); })
      .then(function (d) {
        fetch('/api/update/progress', {credentials: 'same-origin'})
          .then(function (rp) { return rp.json(); })
          .then(function (p) { appliquerProgression(p); })
          .catch(function () {})
          .then(function () {
            terminerModalMaj(!!d.ok, d.message || d.error || '', null, null, label, 'restore');
          });
      })
      .catch(function () {
        terminerModalMaj(false, L.server_unreachable, null, null, label, 'restore');
      });
  }

  window.addEventListener('plugarr:open-restore', function (e) {
    if (e && e.detail) lancerRestauration(e.detail);
  });

  function lancerSuppression(serviceId) {
    if (updateRunning) { ouvrirModal(); return; }
    updPendingCtx = {remove: {id: serviceId, name: serviceId}};
    cacherOptionsSpecifiques();
    if (updTitle) updTitle.textContent = L.remove_title_one + serviceId;
    if (updTarget) updTarget.textContent = serviceId;
    if (updTimer) updTimer.textContent = '';
    if (updPreview) updPreview.hidden = false;
    if (updProgress) updProgress.hidden = true;
    if (updPreviewLoading) { updPreviewLoading.hidden = false; updPreviewLoading.textContent = L.upd_loading_plan; }
    if (updPlanList) updPlanList.replaceChildren();
    if (updCancel) updCancel.hidden = false;
    if (updDownload) updDownload.hidden = true;
    if (updConfirm) { updConfirm.hidden = false; updConfirm.disabled = true; updConfirm.textContent = L.remove_confirm_btn; }
    if (updClose) updClose.hidden = true;
    ouvrirModal();

    fetch('/api/remove-plan?service=' + encodeURIComponent(serviceId), {credentials: 'same-origin'})
      .then(function (r) { return r.json().then(function (d) { return {ok: r.ok, d: d}; }); })
      .then(function (res) {
        if (updPreviewLoading) updPreviewLoading.hidden = true;
        if (!res.ok) {
          if (updPreviewLoading) { updPreviewLoading.hidden = false; updPreviewLoading.textContent = (res.d && res.d.error) || L.update_preview_error; }
          return;
        }
        var plan = res.d;
        updPendingCtx = {remove: {id: plan.service, name: plan.name}};
        if (updTitle) updTitle.textContent = L.remove_title_one + plan.name;
        if (updTarget) updTarget.textContent = plan.service;
        if (updPlanList) {
          updPlanList.replaceChildren();
          var lines = [];
          if (plan.blocked_by_names && plan.blocked_by_names.length) {
            lines.push(L.remove_blocked_msg.replace('{deps}', plan.blocked_by_names.join(', ')));
          } else {
            lines.push(L.remove_confirm_msg);
            if (plan.also_removed_names && plan.also_removed_names.length) {
              lines.push(L.remove_also_msg.replace('{deps}', plan.also_removed_names.join(', ')));
            }
            if (plan.adopted) lines.push(L.remove_adopted_msg);
          }
          lines.forEach(function (line) {
            var li = document.createElement('li');
            li.textContent = line;
            updPlanList.appendChild(li);
          });
        }
        var blocked = plan.blocked_by_names && plan.blocked_by_names.length > 0;
        if (updRemoveOpts) updRemoveOpts.hidden = blocked || !!plan.adopted;
        if (updConfirm) updConfirm.disabled = blocked;
      })
      .catch(function () {
        if (updPreviewLoading) { updPreviewLoading.hidden = false; updPreviewLoading.textContent = L.server_unreachable; }
      });
  }

  function appliquerSuppression(item) {
    var delCfg = !!(updRemoveDeleteCfg && updRemoveDeleteCfg.checked);
    updateRunning = true;
    updNeedsReload = false;
    majBoutonsTout();
    majSelectionAjout();
    var steps = [
      {id: 'stop', label: L.remove_step_stop, status: 'pending', detail: ''},
      {id: 'clean', label: L.remove_step_clean, status: 'pending', detail: ''},
      {id: 'wire', label: L.remove_step_wire, status: 'pending', detail: ''}
    ];
    passerModeProgression(L.remove_title_one + item.name, item.name, steps, 'remove');
    fetch('/api/remove', {
      method: 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({service: item.id, delete_config: delCfg})
    }).then(function (r) { return r.json(); })
      .then(function (d) {
        fetch('/api/update/progress', {credentials: 'same-origin'})
          .then(function (rp) { return rp.json(); })
          .then(function (p) { appliquerProgression(p); })
          .catch(function () {})
          .then(function () {
            terminerModalMaj(!!d.ok, d.message || d.error || '', null, null, item.name, 'remove');
          });
      })
      .catch(function () {
        terminerModalMaj(false, L.server_unreachable, null, null, item.name, 'remove');
      });
  }

  document.addEventListener('click', function (e) {
    var btnRm = e.target && e.target.closest ? e.target.closest('button.remove-svc') : null;
    if (btnRm && !btnRm.disabled) lancerSuppression(btnRm.dataset.service);
  });

  function lancerSauvegarde() {
    if (updateRunning) { ouvrirModal(); return; }
    updPendingCtx = {backup: true};
    if (!updModal) {
      appliquerSauvegarde();
      return;
    }
    if (updTitle) updTitle.textContent = L.backup_title;
    if (updTarget) updTarget.textContent = '.zip';
    if (updTimer) updTimer.textContent = '';
    if (updPreview) updPreview.hidden = false;
    if (updProgress) updProgress.hidden = true;
    if (updPreviewLoading) updPreviewLoading.hidden = true;
    if (updPlexClaimBox) updPlexClaimBox.hidden = true;
    if (updRemoveOpts) updRemoveOpts.hidden = true;
    if (updRestoreOpts) updRestoreOpts.hidden = true;
    if (updDownload) updDownload.hidden = true;
    if (updPlanList) {
      updPlanList.replaceChildren();
      var li = document.createElement('li');
      li.textContent = L.backup_confirm;
      updPlanList.appendChild(li);
    }
    if (updCancel) updCancel.hidden = false;
    if (updConfirm) {
      updConfirm.hidden = false;
      updConfirm.disabled = false;
      updConfirm.textContent = L.backup_confirm_btn;
    }
    if (updClose) updClose.hidden = true;
    ouvrirModal();
  }

  function appliquerSauvegarde() {
    var btnSauvEl = document.getElementById('btn-sauvegarde');
    if (btnSauvEl) btnSauvEl.disabled = true;
    etat.textContent = L.backup_running;
    updateRunning = true;
    majBoutonsTout();
    majSelectionAjout();
    var backupSteps = [
      {id: 'stop', label: L.backup_step_stop, status: 'pending', detail: ''},
      {id: 'volumes', label: L.backup_step_volumes, status: 'pending', detail: ''},
      {id: 'files', label: L.backup_step_files, status: 'pending', detail: ''},
      {id: 'restart', label: L.backup_step_restart, status: 'pending', detail: ''}
    ];
    passerModeProgression(L.backup_title, '.zip', backupSteps, 'backup');
    fetch('/api/backup', {method: 'POST', credentials: 'same-origin'})
      .then(function (r) { return r.json(); })
      .then(function (d) {
        var summary = d.ok
          ? d.fichiers + L.backup_files_mid + d.mega + L.backup_mb_mid + (d.filename || d.archive)
          : (d.error || L.unknown);
        etat.textContent = d.ok ? summary : L.fail_prefix + summary;
        fetch('/api/update/progress', {credentials: 'same-origin'})
          .then(function (rp) { return rp.json(); })
          .then(function (p) { appliquerProgression(p); })
          .catch(function () {})
          .then(function () {
            terminerModalMaj(!!d.ok, summary, null, null, L.backup_title, 'backup', d.download_url || '', d.filename || '');
          });
      })
      .catch(function () {
        etat.textContent = L.server_unreachable;
        terminerModalMaj(false, L.server_unreachable, null, null, L.backup_title, 'backup');
      })
      .then(function () { if (btnSauvEl) btnSauvEl.disabled = false; });
  }

  function lancerInstall(items) {
    if (updateRunning) { ouvrirModal(); return; }
    updPendingCtx = {install: items};
    var titre = items.length === 1
      ? L.install_title_one + items[0].name
      : L.install_selected_btn.replace('{n}', String(items.length));
    var names = {};
    items.forEach(function (it) { names[it.name] = true; });
    var extra = [];
    var seen = {};
    items.forEach(function (it) {
      it.deps.forEach(function (d) {
        if (!names[d] && !seen[d]) { seen[d] = true; extra.push(d); }
      });
    });
    var cible = items.map(function (it) { return it.name; }).join(', ');
    if (!updModal) {
      appliquerInstall(items);
      return;
    }
    if (updTitle) updTitle.textContent = titre;
    if (updTarget) updTarget.textContent = cible;
    if (updTimer) updTimer.textContent = '';
    if (updPreview) updPreview.hidden = false;
    if (updProgress) updProgress.hidden = true;
    if (updPreviewLoading) updPreviewLoading.hidden = true;
    if (updPlanList) {
      updPlanList.replaceChildren();
      var lines = [L.install_confirm];
      if (extra.length) lines.push(L.install_deps_hint.replace('{deps}', extra.join(', ')));
      lines.forEach(function (line) {
        var li = document.createElement('li');
        li.textContent = line;
        updPlanList.appendChild(li);
      });
    }
    var hasPlex = items.some(function (it) { return it.id === 'plex'; });
    if (updPlexClaimBox) updPlexClaimBox.hidden = !hasPlex;
    if (updRemoveOpts) updRemoveOpts.hidden = true;
    if (updPlexClaimInput) updPlexClaimInput.value = '';
    if (updCancel) updCancel.hidden = false;
    if (updDownload) updDownload.hidden = true;
    if (updConfirm) {
      updConfirm.hidden = false;
      updConfirm.disabled = false;
      updConfirm.textContent = L.install_confirm_btn;
    }
    if (updClose) updClose.hidden = true;
    ouvrirModal();
  }

  function appliquerInstall(items) {
    var ids = items.map(function (it) { return it.id; });
    var titre = items.length === 1
      ? L.install_title_one + items[0].name
      : L.install_selected_btn.replace('{n}', String(items.length));
    var cible = items.map(function (it) { return it.name; }).join(', ');
    updateRunning = true;
    updNeedsReload = false;
    majBoutonsTout();
    majSelectionAjout();
    var installSteps = [
      {id: 'prepare', label: L.install_step_prepare, status: 'pending', detail: ''},
      {id: 'start', label: L.install_step_start, status: 'pending', detail: ''},
      {id: 'wait', label: L.install_step_wait, status: 'pending', detail: ''},
      {id: 'wire', label: L.install_step_wire, status: 'pending', detail: ''}
    ];
    passerModeProgression(titre, cible, installSteps, 'install');
    var payload = ids.length === 1 ? {service: ids[0]} : {services: ids};
    var hasPlex = ids.indexOf('plex') !== -1;
    var claimVal = (hasPlex && updPlexClaimInput) ? updPlexClaimInput.value.trim() : '';
    if (claimVal) payload.plex_claim = claimVal;
    fetch('/api/add', {
      method: 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    }).then(function (r) { return r.json(); })
      .then(function (d) {
        fetch('/api/update/progress', {credentials: 'same-origin'})
          .then(function (rp) { return rp.json(); })
          .then(function (p) { appliquerProgression(p); })
          .catch(function () {})
          .then(function () {
            terminerModalMaj(!!d.ok, d.message || d.error || '', null, null, titre, 'install');
          });
      })
      .catch(function () {
        terminerModalMaj(false, L.server_unreachable, null, null, titre, 'install');
      });
  }
  document.addEventListener('click', function (e) {
    var btnAll = e.target && e.target.closest ? e.target.closest('.js-upd-all') : null;
    if (btnAll && !btnAll.disabled) lancerMajTout();
  });

  function lancerMajTout() {
    if (updateRunning) { ouvrirModal(); return; }
    var items = pendingUpdates.slice();
    if (!items.length) return;
    updPendingCtx = {all: items};
    var titre = L.update_all_btn.replace('{n}', String(items.length));
    if (!updModal) {
      appliquerMajTout(items);
      return;
    }
    if (updTitle) updTitle.textContent = titre;
    if (updTarget) {
      updTarget.textContent = items.map(function (s) {
        return s.name + ' ' + (s.latest || (s.current || L.unknown_tag));
      }).join(', ');
    }
    if (updTimer) updTimer.textContent = '';
    if (updPreview) updPreview.hidden = false;
    if (updProgress) updProgress.hidden = true;
    if (updPreviewLoading) { updPreviewLoading.hidden = false; updPreviewLoading.textContent = L.upd_loading_plan; }
    if (updPlanList) updPlanList.replaceChildren();
    if (updPlexClaimBox) updPlexClaimBox.hidden = true;
    if (updCancel) updCancel.hidden = false;
    if (updDownload) updDownload.hidden = true;
    if (updConfirm) { updConfirm.hidden = false; updConfirm.disabled = true; updConfirm.textContent = L.update_confirm_btn; }
    if (updClose) updClose.hidden = true;
    ouvrirModal();

    var ids = items.map(function (s) { return s.id; }).join(',');
    fetch('/api/update-plan?services=' + encodeURIComponent(ids), {credentials: 'same-origin'})
      .then(function (r) { if (!r.ok) throw new Error('preview'); return r.json(); })
      .then(function (plan) {
        if (updPreviewLoading) updPreviewLoading.hidden = true;
        if (updPlanList) {
          updPlanList.replaceChildren();
          [
            plan.impact,
            plan.recreation_detail,
            plan.interruption,
            plan.compatibility,
            plan.backup,
            plan.checks,
            plan.rollback
          ].filter(Boolean).forEach(function (line) {
            var li = document.createElement('li');
            li.textContent = line;
            updPlanList.appendChild(li);
          });
        }
        if (updConfirm) updConfirm.disabled = false;
      }).catch(function () {
        if (updPreviewLoading) { updPreviewLoading.hidden = false; updPreviewLoading.textContent = L.update_preview_error; }
      });
  }

  function appliquerMajTout(items) {
    items.forEach(function (s) {
      var zone = document.querySelector('.upd[data-service="' + s.id + '"]');
      if (!zone) return;
      zone.replaceChildren();
      var pending = document.createElement('span');
      pending.className = 'tag';
      pending.textContent = L.updating;
      zone.appendChild(pending);
    });
    updateRunning = true;
    majBoutonsTout();
    var titre = L.update_all_btn.replace('{n}', String(items.length));
    var cible = items.map(function (s) { return s.name; }).join(', ');
    passerModeProgression(titre, cible);
    fetch('/api/update-all', {
      method: 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        items: items.map(function (s) { return {service: s.id, target: s.latest || null}; }),
        backup_first: true
      })
    }).then(function (r) { return r.json(); })
      .then(function (d) {
        (d.results || []).forEach(function (res) {
          var zone = document.querySelector('.upd[data-service="' + res.service + '"]');
          if (!zone) return;
          zone.replaceChildren();
          var tag = document.createElement('span');
          tag.className = 'tag';
          tag.textContent = res.ok ? L.update_success + (res.message || '') : L.update_failure;
          zone.appendChild(tag);
        });
        fetch('/api/update/progress', {credentials: 'same-origin'})
          .then(function (rp) { return rp.json(); })
          .then(function (p) { appliquerProgression(p); })
          .catch(function () {})
          .then(function () {
            terminerModalMaj(!!d.ok, d.message || d.error || '', d.validation || null, null, titre);
          });
      })
      .catch(function () {
        terminerModalMaj(false, L.server_unreachable, null, null, titre);
      });
  }

  function lancerMaj(s, zone) {
    if (updateRunning) { ouvrirModal(); return; }
    updPendingCtx = {service: s, zone: zone};
    if (!updModal) {
      appliquerMaj(s, zone);
      return;
    }
    var cible = s.latest || s.current || L.unknown_tag;
    if (updTitle) updTitle.textContent = L.upd_modal_title_prefix + s.name;
    if (updTarget) updTarget.textContent = s.latest ? (s.current + ' → ' + s.latest) : (cible + L.rebuilt_suffix);
    if (updTimer) updTimer.textContent = '';
    if (updPreview) updPreview.hidden = false;
    if (updProgress) updProgress.hidden = true;
    if (updPreviewLoading) { updPreviewLoading.hidden = false; updPreviewLoading.textContent = L.upd_loading_plan; }
    if (updPlanList) updPlanList.replaceChildren();
    if (updPlexClaimBox) updPlexClaimBox.hidden = true;
    if (updCancel) updCancel.hidden = false;
    if (updDownload) updDownload.hidden = true;
    if (updConfirm) { updConfirm.hidden = false; updConfirm.disabled = true; updConfirm.textContent = L.update_confirm_btn; }
    if (updClose) updClose.hidden = true;
    ouvrirModal();

    fetch('/api/update-plan?service=' + encodeURIComponent(s.id)
      + '&target=' + encodeURIComponent(s.latest || ''), {credentials: 'same-origin'})
      .then(function (r) { if (!r.ok) throw new Error('preview'); return r.json(); })
      .then(function (plan) {
        if (updPreviewLoading) updPreviewLoading.hidden = true;
        if (updPlanList) {
          updPlanList.replaceChildren();
          [
            plan.impact,
            plan.recreation_detail,
            plan.interruption,
            plan.compatibility,
            plan.backup,
            plan.checks,
            plan.rollback
          ].filter(Boolean).forEach(function (line) {
            var li = document.createElement('li');
            li.textContent = line;
            updPlanList.appendChild(li);
          });
        }
        if (updConfirm) updConfirm.disabled = false;
      }).catch(function () {
        if (updPreviewLoading) { updPreviewLoading.hidden = false; updPreviewLoading.textContent = L.update_preview_error; }
      });
  }

  function appliquerMaj(s, zone) {
    zone.replaceChildren();
    var pending = document.createElement('span');
    pending.className = 'tag';
    pending.textContent = L.updating;
    zone.appendChild(pending);
    updateRunning = true;
    majBoutonsTout();
    var cible = s.latest ? (s.current + ' → ' + s.latest) : ((s.current || L.unknown_tag) + L.rebuilt_suffix);
    passerModeProgression(s.name, cible);
    fetch('/api/update', {
      method: 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        service: s.id,
        target: s.latest || null,
        backup_first: true
      })
    }).then(function (r) { return r.json(); })
      .then(function (d) {
        fetch('/api/update/progress', {credentials: 'same-origin'})
          .then(function (rp) { return rp.json(); })
          .then(function (p) { appliquerProgression(p); })
          .catch(function () {})
          .then(function () {
            terminerModalMaj(!!d.ok, d.message || d.error || '', d.validation || null, zone, s.name);
          });
      })
      .catch(function () {
        terminerModalMaj(false, L.server_unreachable, null, zone, s.name);
      });
  }

  function verifierMaj() {
    fetch('/api/updates', {credentials: 'same-origin'})
      .then(function (r) { return r.json(); })
      .then(function (d) { peindreMaj(d.services); })
      .catch(function () {});
  }

  rafraichir();
  setInterval(rafraichir, 5000);
  // Le controle interroge les registres : lent, et sans urgence.
  verifierMaj();
  setInterval(verifierMaj, 900000);
  if (updModal) {
    fetch('/api/update/progress', {credentials: 'same-origin'})
      .then(function (r) { return r.json(); })
      .then(function (p) {
        if (p && p.active) {
          updateRunning = true;
          majBoutonsTout();
          majSelectionAjout();
          passerModeProgression(p.service_name || p.service || '', p.target || '', p.steps || null, p.kind || 'update');
          appliquerProgression(p);
        }
      })
      .catch(function () {});
  }

  // -- barre d'outils ------------------------------------------------------

  var etat = document.getElementById('outil-etat');

  function heure() {
    return new Date().toLocaleTimeString();
  }

  var btnMaj = document.getElementById('btn-maj');
  if (btnMaj) {
    btnMaj.addEventListener('click', function () {
      btnMaj.disabled = true;
      etat.textContent = L.querying_registries;
      // La verification tournait deja toutes les 15 minutes, en silence. Ce
      // bouton ne l'ajoute pas : il la rend declenchable et DATEE.
      fetch('/api/updates?force=1', {credentials: 'same-origin'})
        .then(function (r) { return r.json(); })
        .then(function (d) {
          var liste = d.services || [];
          peindreMaj(liste);
          var n = liste.filter(function (s) { return s.available; }).length;
          var soucis = liste.filter(function (s) { return (s.problems || []).length; }).length;
          // PlugArr lui-meme. Le bouton ne regardait que les images des
          // services : on pouvait tout avoir a jour sauf l'outil qui le dit.
          var moi = d.plugarr || {};
          var mien = moi.available
            ? L.plugarr_available.replace('{latest}', moi.latest).replace('{current}', moi.current)
            : '';
          var resumeText = mien
            + (n ? n + L.updates_available_suffix : L.all_up_to_date)
            + (soucis ? ', ' + soucis + L.unchecked_suffix : '')
            + ' — ' + heure();
          var safeUrl = (moi.available && typeof moi.url === 'string' && /^https:\\/\\//i.test(moi.url))
            ? moi.url : '';
          var needle = 'PlugArr ' + moi.latest;
          if (safeUrl && resumeText.indexOf(needle) !== -1) {
            var idx = resumeText.indexOf(needle);
            etat.replaceChildren();
            if (idx > 0) etat.appendChild(document.createTextNode(resumeText.slice(0, idx)));
            var link = document.createElement('a');
            link.href = safeUrl;
            link.target = '_blank';
            link.rel = 'noopener noreferrer';
            link.textContent = needle;
            etat.appendChild(link);
            etat.appendChild(document.createTextNode(resumeText.slice(idx + needle.length)));
          } else {
            etat.textContent = resumeText;
          }
        })
        .catch(function () { etat.textContent = L.server_unreachable; })
        .then(function () { btnMaj.disabled = false; });
    });
  }

  var btnSauv = document.getElementById('btn-sauvegarde');
  if (btnSauv) {
    btnSauv.addEventListener('click', function () { lancerSauvegarde(); });
  }

  var btnDoc = document.getElementById('btn-doctor');
  var rapport = document.getElementById('rapport-doctor');
  if (btnDoc) {
    btnDoc.addEventListener('click', function () {
      if (!rapport.hidden && rapport.dataset.rempli === '1') {
        rapport.hidden = true;
        rapport.dataset.rempli = '0';
        etat.textContent = '';
        return;
      }
      btnDoc.disabled = true;
      etat.textContent = L.doctor_running;
      fetch('/api/doctor', {credentials: 'same-origin'})
        .then(function (r) { return r.json(); })
        .then(function (d) {
          var lignes = (d.checks || []).map(function (c) {
            // Trois marques et non deux : un port entrant desynchronise coute
            // du partage, pas de l'exposition. Le ranger sous ECHEC a cote d'un
            // tunnel tombe ferait craindre une fuite la ou il n'y en a aucune.
            var marque = c.ok ? L.mark_ok : (c.partage ? L.mark_port : L.mark_fail);
            var action = !c.ok && c.next_step ? '\\n          → ' + c.next_step : '';
            return marque + c.name + ' : ' + c.detail + action;
          });
          rapport.textContent = lignes.join('\\n') || L.no_checks;
          rapport.hidden = false;
          rapport.dataset.rempli = '1';
          var resume;
          if (d.failed) {
            resume = d.failed + L.checks_failed_suffix;
            if (d.partage) resume += ', ' + d.partage + L.ports_to_check_suffix;
          } else if (d.partage) {
            resume = L.protection_ok_prefix + d.partage + L.ports_to_check_suffix;
          } else {
            resume = L.all_ok;
          }
          etat.textContent = resume + ' — ' + heure();
        })
        .catch(function () { etat.textContent = L.server_unreachable; })
        .then(function () { btnDoc.disabled = false; });
    });
  }
  var btnVpnReconnect = document.querySelector('button.vpn-reconnect');
  if (btnVpnReconnect) {
    btnVpnReconnect.addEventListener('click', function () {
      var msg = document.getElementById('vpn-msg');
      btnVpnReconnect.disabled = true;
      if (msg) msg.textContent = L.vpn_reconnecting;
      fetch('/api/vpn/reconnect', {
        method: 'POST', credentials: 'same-origin',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({})
      }).then(function (r) { return r.json(); })
        .then(function (d) {
          if (msg) msg.textContent = d.message || d.error || '';
          setTimeout(rafraichir, 1000);
        })
        .catch(function () { if (msg) msg.textContent = L.server_unreachable; })
        .then(function () { btnVpnReconnect.disabled = false; });
    });
  }

  var btnVpnLoc = document.querySelector('button.vpn-loc-save');
  if (btnVpnLoc) {
    btnVpnLoc.addEventListener('click', function () {
      var input = document.getElementById('vpn-loc-input');
      var msg = document.getElementById('vpn-msg');
      var cur = document.getElementById('vpn-current-loc');
      var prot = btnVpnLoc.dataset.protected || '';
      var warn = L.vpn_loc_confirm + (prot ? '\\n\\n' + L.vpn_loc_interrupted + prot : '');
      if (!window.confirm(warn)) return;
      btnVpnLoc.disabled = true;
      if (msg) msg.textContent = L.vpn_loc_applying;
      fetch('/api/vpn/location', {
        method: 'POST', credentials: 'same-origin',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({countries: input ? input.value : '', confirmed: true})
      }).then(function (r) { return r.json(); })
        .then(function (d) {
          if (msg) msg.textContent = d.message || d.error || '';
          if (d.ok && cur) cur.textContent = d.countries || L.vpn_auto;
          setTimeout(rafraichir, 1200);
        })
        .catch(function () { if (msg) msg.textContent = L.server_unreachable; })
        .then(function () { btnVpnLoc.disabled = false; });
    });
  }

  var logsPanel = document.getElementById('logs-panel');
  var logsTitle = document.getElementById('logs-title');
  var logsBody = document.getElementById('rapport-logs');
  var logsRefresh = document.getElementById('logs-refresh');
  var logsClose = document.getElementById('logs-close');
  var activeLogService = '';

  function chargerJournaux(service) {
    if (!logsPanel || !logsBody) return;
    activeLogService = service;
    logsPanel.hidden = false;
    if (logsTitle) logsTitle.textContent = L.logs_title + service;
    logsBody.textContent = L.logs_loading;
    if (logsRefresh) logsRefresh.disabled = true;
    fetch('/api/logs?service=' + encodeURIComponent(service) + '&tail=120', {credentials: 'same-origin'})
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (!d.ok) {
          logsBody.textContent = L.fail_prefix + (d.error || L.unknown);
          return;
        }
        var txt = d.content || L.logs_empty;
        if (d.truncated) txt += '\\n' + L.logs_truncated;
        logsBody.textContent = txt;
      })
      .catch(function () { logsBody.textContent = L.server_unreachable; })
      .then(function () { if (logsRefresh) logsRefresh.disabled = false; });
  }

  document.querySelectorAll('button.logs').forEach(function (btn) {
    btn.addEventListener('click', function () {
      chargerJournaux(btn.dataset.service);
      if (logsPanel && logsPanel.scrollIntoView) {
        logsPanel.scrollIntoView({behavior: 'smooth', block: 'nearest'});
      }
    });
  });
  if (logsRefresh) {
    logsRefresh.addEventListener('click', function () {
      if (activeLogService) chargerJournaux(activeLogService);
    });
  }
  if (logsClose) {
    logsClose.addEventListener('click', function () {
      if (logsPanel) logsPanel.hidden = true;
      activeLogService = '';
    });
  }
</script>
"""


def _live_i18n() -> dict:
    """Libelles du script de la console, resolus au rendu dans la langue active."""
    return {
        "states": {
            "running": t("en marche"),
            "exited": t("arrete"),
            "created": t("cree"),
            "paused": t("en pause"),
            "absent": t("conteneur absent"),
            "unknown": t("etat inconnu"),
        },
        "intentional_stop": t("arret volontaire"),
        "in_progress": t("en cours…"),
        "fail_prefix": t("echec : "),
        "unknown": t("inconnu"),
        "server_unreachable": t("serveur injoignable"),
        "rotate_confirm_api": t(
            "Renouveler la cle API de ce service ?\n\n"
            "Le service va REDEMARRER, puis toutes les liaisons seront recablees. "
            "Toute application exterieure utilisant l'ancien devra etre mise a jour."
        ),
        "rotate_confirm_pass": t(
            "Renouveler le mot de passe de ce service ?\n\n"
            "Le nouveau sera applique puis toutes les liaisons seront recablees. "
            "Toute application exterieure utilisant l'ancien devra etre mise a jour."
        ),
        "install_confirm": t(
            "Installer ce service et le cabler ?\n\n"
            "Son image sera telechargee, ce qui peut prendre plusieurs minutes. "
            "Aucun service en marche n'est arrete, et aucun mot de passe existant "
            "n'est touche."
        ),
        "installing": t("installation…"),
        "install_and_wire": t("installer et cabler"),
        "install_selected_btn": t("Installer et câbler ({n})"),
        "install_title_one": t("Installation : "),
        "install_confirm_btn": t("Lancer l'installation"),
        "install_deps_hint": t("Dépendances ajoutées automatiquement : {deps}"),
        "install_step_prepare": t("Préparation et pré-semis"),
        "install_step_start": t("Téléchargement et démarrage Docker"),
        "install_step_wait": t("Attente des services"),
        "install_step_wire": t("Câblage des applications"),
        "update_confirm_btn": t("Lancer la mise à jour"),
        "close_btn": t("Fermer"),
        "close_and_reload": t("Fermer et actualiser"),
        "installed_reloading": t("installe, rechargement…"),
        "unknown_tag": t("tag inconnu"),
        "rebuilt_suffix": t(" (image reconstruite)"),
        "installed_prefix": t("installee : "),
        "target_mid": t(" · cible : "),
        "check_incomplete": t(" · verification incomplete"),
        "up_to_date_suffix": t(" · a jour"),
        "update_btn": t("mettre a jour"),
        "update_all_btn": t("Tout mettre à jour ({n})"),
        "updating": t("mise a jour…"),
        "update_preview_error": t("Pré-rapport indisponible. Mise à jour annulée."),
        "update_success": t("Sauvegarde vérifiée, services et liaisons vérifiés : "),
        "update_failure": t("Échec ou contrôle après mise à jour en échec."),
        "upd_modal_title_prefix": t("Mise à jour : "),
        "upd_loading_plan": t("Chargement du pré-rapport…"),
        "upd_step_backup": t("Sauvegarde"),
        "upd_step_pull": t("Téléchargement de l'image"),
        "upd_step_recreate": t("Recréation du conteneur"),
        "upd_step_verify": t("Vérification des services"),
        "querying_registries": t("interrogation des registres…"),
        "plugarr_available": t("PlugArr {latest} disponible (vous avez la {current}). "),
        "updates_available_suffix": t(" mise(s) a jour disponible(s)"),
        "all_up_to_date": t("tout est a jour"),
        "unchecked_suffix": t(" service(s) non verifiable(s)"),
        "backup_confirm": t(
            "Sauvegarder la configuration complete ?\n\n"
            "Les conteneurs seront ARRETES le temps de la copie, puis redemarres. "
            "Une base copiee a chaud est corrompue. Vos medias ne sont pas touches."
        ),
        "backup_running": t("conteneurs arretes, copie en cours…"),
        "backup_title": t("Sauvegarde de la configuration"),
        "backup_confirm_btn": t("Lancer la sauvegarde"),
        "backup_done": t("Sauvegarde terminée"),
        "backup_step_stop": t("Arrêt des conteneurs"),
        "backup_step_volumes": t("Copie des volumes Docker"),
        "backup_step_files": t("Archivage des configurations"),
        "backup_step_restart": t("Redémarrage des conteneurs"),
        "backup_files_mid": t(" fichiers, "),
        "backup_mb_mid": t(" Mo — "),
        "doctor_running": t("diagnostic en cours…"),
        "mark_ok": "  OK    ",
        "mark_port": "  PORT  ",
        "mark_fail": t("  ECHEC "),
        "no_checks": t("aucun controle"),
        "checks_failed_suffix": t(" controle(s) en echec"),
        "ports_to_check_suffix": t(" port(s) entrant(s) a revoir"),
        "protection_ok_prefix": t("protection en ordre, "),
        "all_ok": t("tout est en ordre"),
        "vpn_reconnecting": t("Reconnexion du tunnel VPN…"),
        "vpn_loc_confirm": t(
            "Changer de serveur VPN ? Gluetun et les clients proteges vont etre "
            "recrees : les telechargements en cours seront interrompus."
        ),
        "vpn_loc_interrupted": t("Services interrompus : "),
        "vpn_loc_applying": t("Application de la localisation et recreation…"),
        "vpn_auto": t("Automatique"),
        "logs_title": t("Journaux caviardes : "),
        "logs_loading": t("chargement des journaux…"),
        "logs_empty": t("aucun journal"),
        "logs_truncated": t("(tronque aux dernieres lignes / 12 Kio)"),
        "remove_title_one": t("Désinstallation : "),
        "remove_confirm_btn": t("Retirer le service"),
        "remove_confirm_msg": t("Le conteneur sera arrêté et retiré, puis les services restants seront recâblés."),
        "remove_blocked_msg": t("Impossible de retirer ce service : il est requis par {deps}."),
        "remove_also_msg": t("Composants internes également retirés : {deps}."),
        "remove_adopted_msg": t("Service adopté : il sera retiré de PlugArr sans arrêter le conteneur externe."),
        "remove_step_stop": t("Arrêt et suppression des conteneurs"),
        "remove_step_clean": t("Nettoyage des fichiers de configuration"),
        "remove_step_wire": t("Recâblage des services restants"),
        "restore_title": t("Restauration de la configuration"),
        "restore_confirm_btn": t("Lancer la restauration"),
        "restore_confirm_msg": t("Les conteneurs seront arrêtés, la configuration et les volumes restaurés, puis la pile redémarrée. Les médias /data ne sont pas touchés."),
        "restore_meta_services": t("Archive : {n} service(s), {vols} volume(s) — {date}"),
        "restore_step_validate": t("Validation de l'archive"),
        "restore_step_safety": t("Sauvegarde de sécurité préalable"),
        "restore_step_restore": t("Restauration des fichiers et volumes"),
        "restore_step_restart": t("Redémarrage des conteneurs"),
    }


def _live_script() -> str:
    return _LIVE_SCRIPT.replace(
        "__LIVE_I18N__", json.dumps(_live_i18n(), ensure_ascii=False)
    )


#: Nom du lanceur ecrit a cote des artefacts, selon la plateforme.
LAUNCHER_NAME = "administration.cmd" if sys.platform == "win32" else "administration.sh"


def admin_command(project_dir: Path) -> str:
    """Commande capable de relancer la page d'administration.

    Un utilisateur qui a double-clique un executable n'a pas `plugarr` dans son
    PATH : lui dire « lancez plugarr serve » ne l'avance a rien. On note donc le
    chemin reellement utilise pour cette installation.
    """
    cible = f'"{Path(project_dir).resolve()}"'
    if getattr(sys, "frozen", False):
        # `moteur()` et non `sys.executable` : ecrit depuis le gestionnaire
        # fenetre (plugarr-admin.exe), le lanceur aurait rouvert le
        # gestionnaire au lieu de la console.
        from .chemins import moteur

        return f'"{Path(moteur()[0]).resolve()}" serve --project-dir {cible}'
    return f'"{Path(sys.executable).resolve()}" -m plugarr serve --project-dir {cible}'


def write_admin_launcher(project_dir: Path, cfg: StackConfig | None = None) -> Path:
    """Ecrit un lanceur double-cliquable pour la page d'administration.

    C'est elle qui porte l'etat des services, les boutons demarrer / arreter /
    redemarrer et les mises a jour disponibles. La page d'acces, elle, est un
    fichier fige : signale a l'usage, personne ne devine qu'il faut lancer une
    commande pour obtenir le reste.
    """
    project_dir = Path(project_dir)
    project_dir.mkdir(parents=True, exist_ok=True)
    cible = project_dir / LAUNCHER_NAME
    if cfg is not None and cfg.console_enabled:
        # Installation distante reelle du 25/09/2026 : ecrit depuis le conteneur
        # d'installation, le lanceur pointait vers SON Python, absent de la
        # machine (« /usr/local/bin/python3.12: not found »). La console existe
        # deja en conteneur : on la demarre et on donne son adresse.
        conteneur = f"{cfg.project_name}-console"
        adresse = f"http://{cfg.host}:{cfg.console_port}/"
        if sys.platform == "win32":
            contenu = (
                "@echo off\r\n"
                + _commentaire_lanceur("rem", "\r\n")
                + f"docker start {conteneur} >nul\r\n"
                f"echo {adresse}\r\n"
                "pause\r\n"
            )
            cible.write_text(contenu, encoding="utf-8", newline="")
        else:
            contenu = (
                "#!/bin/sh\n"
                + _commentaire_lanceur("#", "\n")
                + f"docker start {conteneur} >/dev/null && echo {adresse}\n"
            )
            cible.write_text(contenu, encoding="utf-8")
            cible.chmod(0o755)
        return cible
    commande = admin_command(project_dir)

    if sys.platform == "win32":
        contenu = (
            "@echo off\r\n"
            + _commentaire_lanceur("rem", "\r\n")
            +             "title plugarr - administration\r\n"
            f"{commande}\r\n"
            "pause\r\n"
        )
        cible.write_text(contenu, encoding="utf-8", newline="")
    else:
        contenu = (
            "#!/bin/sh\n"
            + _commentaire_lanceur("#", "\n")
            +             f"exec {commande}\n"
        )
        cible.write_text(contenu, encoding="utf-8")
        cible.chmod(0o755)
    return cible
