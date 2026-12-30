"""Persistent local maintenance. Events never contain credentials or raw API errors."""
import json
import logging
import re
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

from . import sauvegarde

#: Periode de grace apres une sauvegarde a froid pour laisser les conteneurs
#: redemarrer et passer leurs healthchecks sans declencher de fausses alertes.
GRACE_REPRISE_SECONDES = 180.0


def stamp():
    return datetime.now(UTC).isoformat()


class Maintenance:
    def __init__(self, cfg, project_dir: Path, *, persistent=True):
        self.persistent = persistent
        self.cfg, self.project_dir = cfg, project_dir
        #: Prises COURTES, autour des seules mutations de `state`. Rien de long
        #: ne doit s'executer dessous : la console lit `state` a chaque
        #: rafraichissement.
        self.lock = threading.RLock()
        self._plex_last_try = 0.0
        #: Une seule operation longue a la fois (sauvegarde manuelle,
        #: sauvegarde planifiee). Ce verrou-la peut etre tenu des minutes, mais
        #: il n'empeche aucune lecture d'etat.
        self.operation = threading.RLock()
        #: Leve pendant qu'une sauvegarde a froid arrete volontairement la pile.
        #: Sans lui, la console sonnait l'alarme sur SA PROPRE sauvegarde.
        self.arret_pour_sauvegarde = threading.Event()
        self._surveillance_en_pause_jusqua = 0.0
        self.stop = threading.Event()
        self.path = project_dir / '.plugarr-maintenance.json'
        self.state = {'events': [], 'connections': {}, 'alerts': {}, 'last_backup': None,
                      'schedule': {'enabled': False, 'days': 1, 'hour': 3, 'keep': 7},
                      'notifications': {'services': True, 'backup': True, 'vpn': True},
                      'last_attempt': None, 'last_backup_error': None,
                      'intentional_stops': [], 'archives': []}
        if persistent and self.path.exists():
            loaded = json.loads(self.path.read_text(encoding='utf-8'))
            self.state.update({k: loaded[k] for k in self.state if k in loaded})

    def save(self):
        if not self.persistent:
            return
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.state, ensure_ascii=False), encoding='utf-8')
        tmp.chmod(0o600)
        tmp.replace(self.path)

    def snapshot(self):
        with self.lock:
            return json.loads(json.dumps(self.state))

    def event(self, action, ok, service=''):
        with self.lock:
            self.state['events'].append({'at': stamp(), 'action': action, 'ok': bool(ok),
                                         'service': service})
            self.state['events'] = self.state['events'][-300:]
            self.save()

    def record_connection(self, edge_id, result):
        """Resultat d'un test de liaison, sous le verrou d'etat.

        L'ecriture se faisait directement dans `state['connections']` depuis le
        gestionnaire HTTP. Tant que chaque requete tenait le verrou d'etat, elle
        etait couverte par accident ; elle ne l'est plus depuis que les lectures
        passent en parallele, et `snapshot()` serialise ce meme dictionnaire.
        """
        with self.lock:
            self.state['connections'][edge_id] = result
            self.save()

    def pause_surveillance(self, duree: float = GRACE_REPRISE_SECONDES) -> None:
        """Suspend temporairement les alertes de services (reprise apres arret)."""
        with self.lock:
            self._surveillance_en_pause_jusqua = max(
                self._surveillance_en_pause_jusqua,
                time.monotonic() + max(0.0, float(duree)),
            )

    def fin_pause_surveillance(self) -> None:
        """Met fin a la periode de grace des que la pile est entierement active."""
        with self.lock:
            self._surveillance_en_pause_jusqua = 0.0

    def surveillance_en_pause(self) -> bool:
        """Vrai pendant une sauvegarde a froid ou sa fenetre de reprise."""
        if self.arret_pour_sauvegarde.is_set():
            return True
        with self.lock:
            return time.monotonic() < self._surveillance_en_pause_jusqua

    def alert(self, key, active, title):
        with self.lock:
            previous = self.state['alerts'].get(key)
            if previous and previous['active'] == active:
                return
            if not previous and not active:
                return
            self.state['alerts'][key] = {'active': active, 'title': title, 'at': stamp()}
            self.event('alerte' if active else 'retour a la normale', not active, key)

    def configure(self, payload):
        schedule, notifications = payload.get('schedule', {}), payload.get('notifications', {})
        if not isinstance(schedule, dict) or not isinstance(notifications, dict):
            raise TypeError('Parametres invalides')
        if set(schedule) - {'enabled', 'days', 'hour', 'keep'}:
            raise ValueError('Parametre de planification inconnu')
        for key, low, high in [('days', 1, 30), ('hour', 0, 23), ('keep', 1, 90)]:
            if key in schedule and (type(schedule[key]) is not int or not low <= schedule[key] <= high):
                raise ValueError(f'{key}: valeur hors limites')
        if 'enabled' in schedule and type(schedule['enabled']) is not bool:
            raise ValueError('enabled doit etre un booleen')
        if set(notifications) - {'services', 'backup', 'vpn'} or any(type(v) is not bool for v in notifications.values()):
            raise ValueError('Preferences de notification invalides')
        with self.lock:
            self.state['schedule'].update(schedule)
            self.state['notifications'].update(notifications)
            self.save()

    def safe_error(self, exc: Exception) -> str:
        """Detail local et actionnable, sans laisser passer un identifiant."""
        detail = next(iter(str(exc).splitlines()), "cause inconnue").strip()
        secrets = []
        for inst in self.cfg.services.values():
            secrets.extend(
                getattr(inst, key, "") for key in ("password", "api_key", "secret_key")
            )
        secrets.extend(
            getattr(self.cfg.vpn, key, "")
            for key in ("wireguard_private_key", "openvpn_password", "openvpn_user")
        )
        claim = getattr(self.cfg, "plex_claim", "")
        if claim:
            secrets.append(claim)
        for secret in sorted(filter(None, secrets), key=len, reverse=True):
            detail = detail.replace(secret, "<masque>")
        detail = re.sub(
            r"(?i)((?:api_?key|token|password|passkey)=)[^&\s]+",
            r"\1<masque>",
            detail,
        )
        return f"{type(exc).__name__} : {detail}"[:300]

    def backup(self, *, strict=False, on_progress=None):
        """Archive la pile. L'ecriture se fait HORS du verrou d'etat.

        Panne mesuree : `do_GET` et `do_POST` s'executaient tous les deux sous
        `self.lock`, et `backup()` le gardait pendant toute la duree de
        l'archivage. Un `/api/status` demande pendant une sauvegarde attendait
        donc la fin de celle-ci — huit secondes sur une pile de test, des
        minutes sur un CONFIG_ROOT reel. La console entiere paraissait figee :
        ni etat des services, ni graphe, ni historique, ni bouton utilisable.
        """
        with self.operation:
            directory = self.project_dir / 'backups'
            directory.mkdir(exist_ok=True)
            destination = directory / ('plugarr-' + datetime.now(UTC).strftime('%Y%m%d-%H%M%S-%f') + '.zip')
            with self.lock:
                self.state['last_attempt'] = time.time()
                self.save()
            self.arret_pour_sauvegarde.set()
            try:
                options = {}
                if strict:
                    options["strict"] = True
                if on_progress is not None:
                    options["on_progress"] = on_progress
                report = sauvegarde.sauvegarder(
                    self.cfg, self.project_dir, destination, **options
                )
            except Exception as exc:
                with self.lock:
                    self.state['last_backup_error'] = self.safe_error(exc)
                    self.save()
                self.event('sauvegarde', False)
                self.alert('backup', True, 'Sauvegarde echouee')
                raise
            finally:
                # Laisser une fenetre de reprise avant de lever le drapeau
                # d'arret : aucun sondage ne peut glisser une fausse alerte
                # entre la fin de la sauvegarde et le retour des healthchecks.
                self.pause_surveillance()
                self.arret_pour_sauvegarde.clear()
            with self.lock:
                self.state['last_backup'] = stamp()
                self.state['last_backup_error'] = None
                self.state['archives'].append(destination.name)
                # A pre-update backup must not prune earlier recovery points.
                expired = (
                    [] if strict
                    else self.state['archives'][:-self.state['schedule']['keep']]
                )
                for name in expired:
                    old = directory / name
                    if old.parent.resolve() == directory.resolve() and old.name.startswith('plugarr-'):
                        try:
                            old.unlink(missing_ok=True)
                        except OSError:
                            self.event('suppression ancienne archive', False, name)
                            continue
                        self.state['archives'].remove(name)
                self.save()
            self.event('sauvegarde', True)
            self.alert('backup', False, 'Sauvegarde echouee')
            return report

    def restore(
        self,
        archive: Path,
        *,
        safety_backup: bool = True,
        on_progress=None,
    ) -> dict:
        """Restaure une archive PlugArr avec sauvegarde de securite optionnelle."""
        from . import dashboard, migrations
        from .runner import Compose

        dire = on_progress or (lambda _stage, _msg: None)
        with self.operation:
            dire("validate", "Validation de l'archive")
            manifeste = sauvegarde.lire_manifeste(archive)
            safety_archive: str | None = None
            self.arret_pour_sauvegarde.set()
            try:
                if safety_backup:
                    dire("safety", "Creation d'une sauvegarde de securite")
                    directory = self.project_dir / "backups"
                    directory.mkdir(exist_ok=True)
                    safety_path = directory / (
                        "plugarr-pre-restore-"
                        + datetime.now(UTC).strftime("%Y%m%d-%H%M%S-%f")
                        + ".zip"
                    )
                    sauvegarde.sauvegarder(
                        self.cfg,
                        self.project_dir,
                        safety_path,
                        on_progress=lambda m: dire("safety", m),
                    )
                    safety_archive = safety_path.name

                dire("restore", "Restauration des fichiers et volumes")
                runner = Compose(self.project_dir, self.cfg.project_name)
                runner.stop(sauf=("console",))
                sauvegarde.restaurer(
                    archive,
                    self.project_dir,
                    config_root=self.cfg.config_root,
                    on_progress=lambda m: dire("restore", m),
                )

                stack_file = self.project_dir / "stack.yml"
                if stack_file.is_file():
                    restored_cfg, _notes = migrations.lire(stack_file)
                    for field in type(self.cfg).model_fields:
                        if field == "project_dir":
                            continue
                        setattr(self.cfg, field, getattr(restored_cfg, field))
                    self.cfg.project_dir = self.project_dir

                dire("restart", "Redemarrage des conteneurs")
                runner = Compose(self.project_dir, self.cfg.project_name)
                ok, detail = runner.up()
                if not ok:
                    raise OSError(detail or "redemarrage apres restauration echoue")
                dashboard.write(self.cfg, self.project_dir)
            except Exception:
                self.event("restauration", False, archive.name)
                raise
            finally:
                self.pause_surveillance()
                self.arret_pour_sauvegarde.clear()
            self.event("restauration", True, archive.name)
            return {
                "manifest": manifeste,
                "safety_archive": safety_archive,
            }

    def check_plex_claim(self) -> bool:
        """Detecte une revendication Plex manuelle et cable les integrations automatiquement."""
        if (
            not self.cfg.enabled("plex")
            or self.cfg.services["plex"].adopted
            or self.cfg.services["plex"].api_key
        ):
            return False
        now_m = time.monotonic()
        if self._plex_last_try and (now_m - self._plex_last_try) < 60.0:
            return False

        from .clients import plex as plex_mod

        token = plex_mod.read_token(Path(self.cfg.config_path("plex")))
        if not token:
            return False
        if not self.operation.acquire(blocking=False):
            return False
        try:
            if self.cfg.services["plex"].api_key:
                return False
            self._plex_last_try = time.monotonic()
            self.cfg.services["plex"].api_key = token
            self.cfg.project_dir = self.project_dir

            from . import compose, dashboard
            from .wiring import Wirer

            wanted = {
                "plex/setup",
                "sonarr/notification/plex",
                "radarr/notification/plex",
                "lidarr/notification/plex",
                "tautulli/setup",
                "seerr/setup",
                "notifiarr/ready",
            }
            wirer = Wirer(self.cfg)
            try:
                plan_names = {s.name for s in wirer.build_plan()}
                selected = wanted & plan_names
                results = wirer.execute(selected_steps=selected)
            finally:
                wirer.close()

            plex_step = next((r for r in results if r.name == "plex/setup"), None)
            if plex_step is not None and not plex_step.ok:
                self.cfg.services["plex"].api_key = ""
                self.event("cablage automatique Plex", False, "plex")
                return False

            compose.write_artifacts(self.cfg, self.project_dir)
            dashboard.write(self.cfg, self.project_dir)
            self.event("cablage automatique Plex", all(r.ok for r in results), "plex")
            return True
        finally:
            self.operation.release()

    def tick(self, now=None):
        now = now or datetime.now().astimezone()
        with self.lock:
            schedule, last = dict(self.state['schedule']), self.state['last_attempt']
            due = (schedule['enabled'] and now.hour == schedule['hour'] and
                   (last is None or (now.date() - datetime.fromtimestamp(last, now.tzinfo).date()).days >= schedule['days']))
        # Hors du verrou d'etat : une sauvegarde planifiee ne doit pas plus
        # figer la console qu'une sauvegarde demandee a la main.
        if due:
            self.backup()
        try:
            self.check_plex_claim()
        except Exception:  # noqa: BLE001 - ne doit jamais perturber la maintenance
            logging.getLogger(__name__).warning('Auto Plex wiring failed; see console history')

    def run(self):
        while not self.stop.wait(15):
            try:
                self.tick()
            except Exception:  # noqa: BLE001 - keep API/worker failures contained and secrets out of responses
                logging.getLogger(__name__).warning('Scheduled maintenance failed; see console history')
