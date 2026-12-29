"""Application Textual : l'assistant interactif.

L'application ne porte que l'etat saisi par l'utilisateur et delegue tout le reste
a orchestrator.py, exactement comme la CLI.
"""

from __future__ import annotations

from pathlib import Path

from textual.app import App
from textual.theme import Theme

from .. import i18n, journal, orchestrator, reprise
from ..layout import default_profile
from ..models import PlatformProfile, StackConfig, VpnConfig
from ..wiring import StepResult
from .screens import WelcomeScreen

#: Les couleurs de la marque, relevees sur le logo. Textual construit ses
#: nuances — `$primary-darken-2`, `$accent-lighten-1` — a partir de ces deux
#: valeurs : les poser ici suffit a teinter tout l'assistant.
THEME = Theme(
    name="plugarr",
    primary="#8B36C9",
    secondary="#E4638A",
    accent="#F79B45",
    success="#3FB984",
    warning="#F79B45",
    error="#E4485C",
    dark=True,
)


class PlugArrApp(App):
    CSS_PATH = "app.tcss"
    TITLE = "PlugArr"

    def __init__(self, project_dir: Path | None = None) -> None:
        super().__init__()
        self.project_dir = project_dir or Path.cwd()
        #: Ou l'executable a ete lance. `project_dir` peut basculer vers une
        #: installation retrouvee ailleurs ; refuser la reprise doit alors
        #: ramener ici, sinon l'assistant ecrirait dans le repertoire d'une
        #: installation qu'on vient justement de decider d'ignorer.
        self._project_dir_lance = self.project_dir
        # Etat collecte au fil des ecrans.
        self.selection: list[str] = []
        self.config_root: str | None = None
        self.data_root: str | None = None
        self.timezone: str = "Etc/UTC"
        self.username: str = "plugarr"
        #: Nom de la pile Docker. Docker identifie une pile par ce nom et non
        #: par son repertoire : deux installations qui le partagent partagent
        #: leurs conteneurs, et la seconde recree ceux de la premiere.
        self.project_name: str = "plugarr"
        #: Langue des SERVICES : celle que Sonarr, Jellyfin et les autres
        #: afficheront dans leur propre interface. A ne pas confondre avec
        #: `ui_language` juste en dessous.
        self.language: str = i18n.langue()
        #: Langue de PlugArr lui-meme. Deduite du systeme au premier
        #: demarrage, changeable des l'ecran d'accueil. Un francophone trouve
        #: l'assistant en francais sans rien regler, tout le monde d'autre en
        #: anglais.
        self.ui_language: str = i18n.langue()
        #: Hote des URL du rapport final. `localhost` ne vaut que si le
        #: navigateur tourne sur la machine qui heberge la stack.
        self.host: str = "localhost"
        self.vpn: VpnConfig = VpnConfig()
        #: Client prefere entre clients du meme protocole ; vide = automatique.
        self.client_prefere: str = ""
        #: Interface web de qBittorrent. None = pas encore demandee : l'ecran
        #: du VPN pre-coche alors le choix de l'installation en place.
        self.qbittorrent_ui: str | None = None
        #: Veille en conteneur. None = pas encore demandee : l'ecran des
        #: chemins pre-coche alors ce que porte l'installation en place.
        self.veille_enabled: bool | None = None
        self.veille_port: int = 7374
        #: Vue Docker en lecture seule de la veille, par un proxy.
        self.veille_socket: bool = False
        #: Console d'administration en conteneur. Elle exige le socket Docker :
        #: reservee aux hotes sans systemd.
        self.console_enabled: bool | None = None
        self.console_port: int = 7373
        #: Jeton temporaire plex.tv/claim (facultatif).
        self.plex_claim: str = ""
        # Le profil de la machine, comme l'ecran Chemins et la ligne de
        # commande. `generic-linux` en dur valait sous Windows des qu'un ecran
        # sautait l'ecran Chemins (essai reel du 26/09/2026).
        self.platform: PlatformProfile = default_profile()
        #: Template TRaSH choisi par service. Vide = celui par defaut.
        self.recyclarr_templates: dict[str, str] = {}
        #: Acces distant choisi a l'ecran (None : pas encore demande, la reprise
        #: garde alors celui de l'installation en place).
        self.remote_access = None
        self.stack_config: StackConfig | None = None
        #: Ce qui a ete repris, pour que le recapitulatif le montre.
        self.reprise: object | None = None
        #: D'ou vient ce qui a ete repris. Quand ce n'est pas le repertoire
        #: courant, il FAUT le montrer : l'assistant va ecrire ses artefacts
        #: la-bas, pas ici, et l'utilisateur doit savoir ou chercher son
        #: stack.yml.
        self.reprise_depuis: Path | None = None
        self.results: list[StepResult] = []
        #: Reprendre les reglages d'une installation deja presente. Vrai par
        #: defaut : perdre un VPN en silence est pire que reprendre sans
        #: demander, et l'ecran de recapitulatif montre ce qui a ete repris.
        self.reprendre: bool = True
        #: Ouvrir la page d'acces a la fin. Mis a False par le generateur de
        #: captures et par les tests : lancer un navigateur pendant une CI
        #: n'aurait aucun sens.
        self.auto_open_page: bool = True

    def _handle_exception(self, error: Exception) -> None:
        """Dernier filet : consigner avant de mourir.

        Textual arrete l'application sur TOUTE exception non rattrapee, y
        compris celles levees dans un worker ou renvoyees par
        `call_from_thread`. Signale a l'usage, deux fois : « le script s'est
        ferme » — et le journal s'arretait a la derniere etape reussie, sans une
        ligne sur la cause. Une panne qui ne laisse pas de trace n'est pas
        diagnosticable ; celle-ci en laissera une.

        On delegue ensuite a Textual, qui arrete l'application comme prevu :
        ce point de passage sert a consigner, pas a survivre.
        """
        journal.LOGGER.error("assistant interrompu", exc_info=error)
        for handler in journal.LOGGER.handlers:
            handler.flush()
        super()._handle_exception(error)

    def on_mount(self) -> None:
        # Le theme AVANT le premier ecran : l'enregistrer apres ferait clignoter
        # l'assistant des couleurs par defaut de Textual aux notres.
        self.register_theme(THEME)
        self.theme = "plugarr"
        self.push_screen(WelcomeScreen())

    def build_config(self) -> StackConfig:
        """Materialise la saisie en StackConfig. Les secrets sont generes ici."""
        # `build_config` est rejoue quand on bascule le choix de reprise : on
        # repart du repertoire de lancement, sinon un « repartir de zero »
        # ecrirait quand meme dans l'installation qu'on vient d'ecarter.
        self.project_dir = self._project_dir_lance
        # Le `CONFIG_ROOT` que l'utilisateur vient de saisir sert de cle : il
        # designe les services en place, et c'est lui qui permet de retrouver
        # le stack.yml de l'installation d'origine meme si l'executable a ete
        # lance depuis un autre dossier.
        trouvee = reprise.trouver(self.project_dir, self.config_root) if self.reprendre else None
        # Ecran Chemins pas encore vu, parce que la reprise l'a saute : le
        # profil, les chemins et le nom de pile sont ceux de l'installation
        # retrouvee. Essai reel du 26/09/2026 sous Windows : on partait des
        # valeurs par defaut, `generic-linux` et `/opt/plugarr/config`, et la
        # pile reprise etait recreee a cote de ses propres configurations.
        herite = trouvee.cfg if trouvee is not None and self.config_root is None else None
        cfg = orchestrator.build_config(
            services=self.selection,
            config_root=herite.config_root if herite else self.config_root,
            data_root=herite.data_root if herite else self.data_root,
            platform=herite.platform if herite else self.platform,
            timezone=self.timezone,
            username=self.username,
            project_name=herite.project_name if herite else self.project_name,
            language=self.language,
            host=self.host,
        )
        cfg.ui_language = self.ui_language
        cfg.recyclarr_templates = dict(self.recyclarr_templates)
        cfg.vpn = self.vpn
        from ..downloadclients import concurrents

        cfg.client_prefere = (
            self.client_prefere if self.client_prefere in concurrents(cfg.services) else ""
        )
        if "qbittorrent" in cfg.services:
            cfg.qbittorrent_ui = self.qbittorrent_ui or ""
        if self.veille_enabled is not None:
            cfg.veille_enabled = self.veille_enabled
            cfg.veille_port = self.veille_port
            cfg.veille_socket = self.veille_socket
        if self.console_enabled is not None:
            cfg.console_enabled = self.console_enabled
            cfg.console_port = self.console_port
        if self.plex_claim.strip() and "plex" in cfg.services:
            cfg.plex_claim = self.plex_claim.strip()
        if self.remote_access is not None:
            cfg.remote_access = self.remote_access.model_copy(deep=True)

        # Une installation deja presente : on reprend ce qu'elle portait plutot
        # que de l'effacer. Le VPN est le cas grave — sans cela il disparait en
        # silence, et le trafic torrent sort en clair.
        #
        # Ce que l'assistant a REELLEMENT demande prime : la langue, le VPN et
        # les profils viennent de ses ecrans, pas de l'heritage.
        self.reprise = None
        self.reprise_depuis = None
        if trouvee is not None:
            self.reprise = reprise.appliquer(
                cfg,
                trouvee.cfg,
                imposes=(
                    {"vpn", "language", "ui_language", "recyclarr_templates"}
                    if self.vpn.enabled
                    else {"language", "ui_language", "recyclarr_templates"}
                )
                | ({"client_prefere"} if cfg.client_prefere else set())
                # Demande a l'ecran, qui partait du choix en place :
                # « interface d'origine » est alors un choix, pas un oubli.
                | ({"qbittorrent_ui"} if self.qbittorrent_ui is not None else set())
                # Meme raison : decocher la veille est un choix.
                | (
                    {"veille_enabled", "veille_port", "veille_socket"}
                    if self.veille_enabled is not None
                    else set()
                )
                | (
                    {"console_enabled", "console_port"}
                    if self.console_enabled is not None
                    else set()
                )
                | ({"remote_access"} if self.remote_access is not None else set()),
            )
            # Ecrire ici les artefacts d'une pile installee ailleurs
            # donnerait DEUX repertoires de projet portant le meme nom de
            # pile Docker, et le second recreerait les conteneurs du
            # premier. On suit l'installation d'origine.
            if trouvee.project_dir != Path(self.project_dir):
                self.reprise_depuis = trouvee.project_dir
                self.project_dir = trouvee.project_dir
        return cfg


def run_wizard(project_dir: Path | None = None, *, open_page: bool = True) -> int:
    """Lance l'assistant. Renvoie le code de sortie."""
    app = PlugArrApp(project_dir)
    app.auto_open_page = open_page
    result = app.run()
    return int(result) if isinstance(result, int) else 0
