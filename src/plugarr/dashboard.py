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
            <button class="logs" type="button" data-service="{sid}">{journaux}</button>
          </span>
        </div>
"""


def _controls(sid: str) -> str:
    """Boutons d'un service, formes A L'AFFICHAGE.

    Meme raison que pour la barre d'outils : les former a l'import figerait
    leurs libelles dans la langue chargee a ce moment-la.
    """
    return _CONTROLS.format(
        sid=sid,
        etat_inconnu=t("etat inconnu"),
        verification=t("verification…"),
        demarrer=t("demarrer"),
        redemarrer=t("redemarrer"),
        arreter=t("arreter"),
        journaux=t("journaux"),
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
    controls = _controls("gluetun") if live else ""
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
    return (
        f'      <article class="card" data-service="gluetun" style="--accent:{accent}">\n'
        f'        <div class="title headless">{_gluetun_badge()}'
        f'<span><strong>Gluetun</strong>'
        f'<span class="url">{html.escape(subtitle)}</span></span></div>\n'
        f'        <p class="note">{html.escape(note)}</p>\n'
        f'{controls}'
        f'{vpn_controls}'
        '      </article>'
    )


def _cards(cfg: StackConfig, host: str, live: bool = False) -> str:
    blocks = []
    if cfg.vpn_enabled:
        blocks.append(_gluetun_card(cfg, live=live))
    for sid in catalog.STARTUP_ORDER:
        if not cfg.enabled(sid):
            continue
        spec, inst = catalog.get(sid), cfg.services[sid]
        url = f"http://{host}:{inst.host_port}"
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
        if inst.has_web_ui:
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
            f"""      <article class="card" style="--accent:{accent}">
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
        if prerequis:
            noms = ", ".join(catalog.get(d).display_name for d in prerequis)
            note += (
                ' <span class="dim">'
                + html.escape(t("— tirera aussi {noms}", noms=noms))
                + "</span>"
            )
        lignes += (
            f'      <article class="card add" data-add="{spec.id}">\n'
            f'        <div class="title headless">{_badge(spec)}'
            f"<span><strong>{html.escape(spec.display_name)}</strong>"
            f'<span class="url">{t("pas encore installe")}</span></span></div>\n'
            f'        <p class="note">{note}</p>\n'
            f'        <div class="state"><span class="actions">'
            f'<button class="install" data-service="{spec.id}">'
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
        f'  <div class="grid">\n{lignes}  </div>\n'
    )


def _has_download_client(cfg: StackConfig) -> bool:
    return any(cfg.enabled(sid) for sid in catalog.DOWNLOAD_CLIENTS)


def _has_torrent_client(cfg: StackConfig) -> bool:
    return any(cfg.enabled(sid) for sid in catalog.TORRENT_CLIENTS)


def _paths(cfg: StackConfig) -> str:
    paths = container_paths_for(cfg)
    libs = {lib.id: lib for lib in resolve_libraries(cfg)}
    movies_sub = f"{cfg.storage.media_dir}/{libs['movies'].subdir}"
    tv_sub = f"{cfg.storage.media_dir}/{libs['tv'].subdir}"
    music_sub = f"{cfg.storage.media_dir}/{libs['music'].subdir}"
    entries = [
        (t("Films"), f"{cfg.data_root}/{movies_sub}", paths["media_movies"]),
        (t("Series"), f"{cfg.data_root}/{tv_sub}", paths["media_tv"]),
        (
            t("Telechargements"),
            f"{cfg.data_root}/{cfg.storage.torrents_dir}",
            paths["torrents_root"],
        ),
        (t("Configurations"), cfg.config_root, "—"),
    ]
    if cfg.enabled("lidarr"):
        entries.insert(
            2, (t("Musique"), f"{cfg.data_root}/{music_sub}", paths["media_music"])
        )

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

  // Ajout d'un service absent de l'installation. L'operation est longue : elle
  // telecharge une image, demarre le conteneur, puis rejoue tout le cablage —
  // c'est la seule facon de relier le nouveau venu aux anciens DANS LES DEUX
  // SENS. Un client de telechargement ajoute doit apparaitre dans les quatre
  // *arr, et un *arr ajoute doit apparaitre dans Prowlarr et dans autobrr.
  document.querySelectorAll('button.install').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var carte = btn.closest('.card');
      if (!window.confirm(L.install_confirm)) {
        return;
      }
      btn.disabled = true;
      btn.textContent = L.installing;
      fetch('/api/add', {
        method: 'POST', credentials: 'same-origin',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({service: btn.dataset.service})
      }).then(function (r) { return r.json(); })
        .then(function (d) {
          if (!d.ok) {
            btn.disabled = false;
            btn.textContent = L.install_and_wire;
            carte.insertAdjacentHTML('beforeend', '<p class="echec"></p>');
            carte.querySelector('.echec').textContent = d.message || d.error;
            return;
          }
          // La carte du nouveau service doit apparaitre avec son adresse et ses
          // identifiants : seul un rechargement les connait.
          btn.textContent = L.installed_reloading;
          window.location.reload();
        })
        .catch(function () {
          btn.disabled = false;
          btn.textContent = L.install_and_wire;
        });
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

  function peindreMaj(services) {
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
  }

  function lancerMaj(s, zone) {
    fetch('/api/update-plan?service=' + encodeURIComponent(s.id)
      + '&target=' + encodeURIComponent(s.latest || ''), {credentials: 'same-origin'})
      .then(function (r) { if (!r.ok) throw new Error('preview'); return r.json(); })
      .then(function (plan) {
        var question = s.name + ' : ' + (s.latest || s.current)
          + '\\n\\n' + plan.impact + '\\n' + plan.recreation_detail
          + '\\n' + plan.interruption + '\\n' + plan.compatibility
          + '\\n\\n' + plan.backup + '\\n' + plan.checks
          + '\\n\\n' + plan.rollback;
        if (confirm(question)) appliquerMaj(s, zone);
      }).catch(function () { alert(L.update_preview_error); });
  }

  function appliquerMaj(s, zone) {
    zone.replaceChildren();
    var pending = document.createElement('span');
    pending.className = 'tag';
    pending.textContent = L.updating;
    zone.appendChild(pending);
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
        zone.replaceChildren();
        var resultat = document.createElement('span');
        resultat.className = 'tag';
        resultat.textContent = d.ok
          ? L.update_success + d.message
          : L.update_failure;
        zone.appendChild(resultat);
        if (!d.ok) {
          var failures = ((d.validation || {}).checks || []).filter(function (c) { return !c.ok; })
            .map(function (c) { return c.name; }).join(', ');
          alert(s.name + ' : ' + (d.message || d.error) + (failures ? '\\n' + failures : ''));
        }
        setTimeout(function () { rafraichir(); verifierMaj(); }, 1500);
      })
      .catch(function () {
        zone.replaceChildren();
        var err = document.createElement('span');
        err.className = 'tag';
        err.textContent = L.server_unreachable;
        zone.appendChild(err);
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
    btnSauv.addEventListener('click', function () {
      if (!confirm(L.backup_confirm)) return;
      btnSauv.disabled = true;
      etat.textContent = L.backup_running;
      fetch('/api/backup', {method: 'POST', credentials: 'same-origin'})
        .then(function (r) { return r.json(); })
        .then(function (d) {
          etat.textContent = d.ok
            ? d.fichiers + L.backup_files_mid + d.mega + L.backup_mb_mid + d.archive
            : L.fail_prefix + (d.error || L.unknown);
          if (d.ok) { rafraichir(); }
        })
        .catch(function () { etat.textContent = L.server_unreachable; })
        .then(function () { btnSauv.disabled = false; });
    });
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
        "installed_reloading": t("installe, rechargement…"),
        "unknown_tag": t("tag inconnu"),
        "rebuilt_suffix": t(" (image reconstruite)"),
        "installed_prefix": t("installee : "),
        "target_mid": t(" · cible : "),
        "check_incomplete": t(" · verification incomplete"),
        "up_to_date_suffix": t(" · a jour"),
        "update_btn": t("mettre a jour"),
        "updating": t("mise a jour…"),
        "update_preview_error": t("Pré-rapport indisponible. Mise à jour annulée."),
        "update_success": t("Sauvegarde vérifiée, services et liaisons vérifiés : "),
        "update_failure": t("Échec ou contrôle après mise à jour en échec."),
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
