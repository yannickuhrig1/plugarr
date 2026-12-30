"""Persistent local maintenance. Events never contain credentials or raw API errors."""
import json
import logging
import re
import shutil
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

from . import notifications, sauvegarde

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
                      'notifications': {
                          'services': True, 'backup': True, 'vpn': True,
                          'disk': True, 'disk_threshold_gb': 20, 'disk_threshold_pct': 10,
                      },
                      'notification_channels': {},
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
            snap = json.loads(json.dumps(self.state))
        snap['notification_channels'] = notifications.redact_channels(
            snap.get('notification_channels')
        )
        return snap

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
        dispatch_payload = None
        with self.lock:
            previous = self.state['alerts'].get(key)
            if previous and previous['active'] == active:
                return
            if not previous and not active:
                return
            self.state['alerts'][key] = {'active': active, 'title': title, 'at': stamp()}
            self.event('alerte' if active else 'retour a la normale', not active, key)
            category = str(key).split(':')[0]
            if self.state['notifications'].get(category) is True:
                channels = json.loads(json.dumps(self.state.get('notification_channels') or {}))
                if any(isinstance(v, dict) and v.get('enabled') for v in channels.values()):
                    dispatch_payload = (channels, str(self.cfg.project_name), str(key), bool(active), str(title))
        if dispatch_payload is not None:
            channels, project, akey, aactive, atitle = dispatch_payload
            threading.Thread(
                target=self._send_external_alert,
                args=(channels, project, akey, aactive, atitle),
                daemon=True,
            ).start()

    @staticmethod
    def _send_external_alert(channels, project, key, active, title):
        try:
            notifications.dispatch_alert(
                channels, project=project, key=key, active=active, title=title
            )
        except Exception:  # noqa: BLE001 - ne doit jamais perturber la maintenance
            logging.getLogger(__name__).warning('External notification dispatch failed')

    def configure(self, payload):
        schedule, notif = payload.get('schedule', {}), payload.get('notifications', {})
        channels_in = payload.get('channels')
        if not isinstance(schedule, dict) or not isinstance(notif, dict):
            raise TypeError('Parametres invalides')
        if set(schedule) - {'enabled', 'days', 'hour', 'keep'}:
            raise ValueError('Parametre de planification inconnu')
        for key, low, high in [('days', 1, 30), ('hour', 0, 23), ('keep', 1, 90)]:
            if key in schedule and (type(schedule[key]) is not int or not low <= schedule[key] <= high):
                raise ValueError(f'{key}: valeur hors limites')
        if 'enabled' in schedule and type(schedule['enabled']) is not bool:
            raise ValueError('enabled doit etre un booleen')
        allowed_notif = {'services', 'backup', 'vpn', 'disk', 'disk_threshold_gb', 'disk_threshold_pct'}
        if set(notif) - allowed_notif:
            raise ValueError('Preferences de notification invalides')
        for key in ('services', 'backup', 'vpn', 'disk'):
            if key in notif and type(notif[key]) is not bool:
                raise ValueError('Preferences de notification invalides')
        for key, low, high in [('disk_threshold_gb', 1, 5000), ('disk_threshold_pct', 1, 50)]:
            if key in notif and (type(notif[key]) is not int or not low <= notif[key] <= high):
                raise ValueError(f'{key}: valeur hors limites')
        with self.lock:
            merged_channels = None
            if channels_in is not None:
                merged_channels = notifications.merge_channels(
                    self.state.get('notification_channels'), channels_in
                )
            self.state['schedule'].update(schedule)
            self.state['notifications'].update(notif)
            if merged_channels is not None:
                self.state['notification_channels'] = merged_channels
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
        with self.lock:
            secrets.extend(
                notifications.collect_secrets(self.state.get("notification_channels"))
            )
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

    def check_disk_space(self) -> list[dict]:
        """Controle l'espace libre des racines DATA_ROOT et CONFIG_ROOT."""
        with self.lock:
            notif = dict(self.state['notifications'])
        if not notif.get('disk', True):
            return []
        min_gb = int(notif.get('disk_threshold_gb', 20))
        min_pct = int(notif.get('disk_threshold_pct', 10))
        seen_devs: set[int] = set()
        checks: list[dict] = []
        for label, raw_path in (('data', self.cfg.data_root), ('config', self.cfg.config_root)):
            p = Path(raw_path)
            while not p.exists() and p != p.parent:
                p = p.parent
            if not p.exists():
                continue
            try:
                dev = p.stat().st_dev
                if dev in seen_devs:
                    continue
                seen_devs.add(dev)
                usage = shutil.disk_usage(p)
            except OSError:
                continue
            free_gb = usage.free / 1_073_741_824
            free_pct = (usage.free / usage.total * 100.0) if usage.total else 100.0
            low = free_gb < min_gb or free_pct < min_pct
            title = (
                f"Espace disque faible ({label}) : {free_gb:.1f} Go libres ({free_pct:.0f} %)"
                if low
                else f"Espace disque ({label})"
            )
            self.alert(f"disk:{label}", low, title)
            checks.append({"label": label, "free_gb": round(free_gb, 1), "free_pct": round(free_pct, 1), "low": low})
        return checks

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
            self.check_disk_space()
        except Exception:  # noqa: BLE001
            logging.getLogger(__name__).warning('Disk space check failed; see console history')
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
