"""Authenticated maintenance routes; called under the console operation lock."""
from concurrent.futures import ThreadPoolExecutor
from http import HTTPStatus

from . import connections, diagnostics, notifications, selfupdate, veille, wizard_graph

GET_ROUTES = {'/api/maintenance', '/api/connections', '/api/self-update', '/api/veille', '/api/preflight-audit'}
POST_ROUTES = {
    '/api/maintenance',
    '/api/notifications/test',
    '/api/connections/test',
    '/api/connections/test-all',
    '/api/connections/repair',
    '/api/self-update',
}


def get(handler, route):
    if route == '/api/maintenance':
        handler._json(handler.maintenance.snapshot())
    elif route == '/api/connections':
        saved = handler.maintenance.snapshot()['connections']
        handler._json(wizard_graph.administration(handler.cfg, saved))
    elif route == '/api/veille':
        handler._json(veille.payload(handler.cfg))
    elif route == '/api/preflight-audit':
        handler._json(diagnostics.preflight_audit(handler.cfg, handler.project_dir))
    else:
        try:
            handler._json(selfupdate.check())
        except Exception:  # noqa: BLE001 - keep API/worker failures contained and secrets out of responses
            handler._json({'error': 'Recherche GitHub indisponible. Reessayez plus tard.'}, HTTPStatus.BAD_GATEWAY)


def post(handler, route, payload):
    maintenance = handler.maintenance
    if route == '/api/maintenance':
        try:
            maintenance.configure(payload)
            handler._json({'ok': True})
        except (ValueError, TypeError) as exc:
            handler._json({'error': str(exc)}, HTTPStatus.BAD_REQUEST)
        return
    if route == '/api/notifications/test':
        provider = str(payload.get('provider') or '').strip()
        raw_cfg = payload.get('config') if isinstance(payload.get('config'), dict) else {}
        if provider not in notifications.PROVIDERS:
            handler._json({'ok': False, 'error': 'Fournisseur de notification inconnu.'}, HTTPStatus.BAD_REQUEST)
            return
        with maintenance.lock:
            existing = maintenance.state.get('notification_channels') or {}
        try:
            merged = notifications.merge_channels(existing, {provider: raw_cfg})
        except ValueError as exc:
            handler._json({'ok': False, 'error': str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        ok, message = notifications.test_channel(
            provider, merged[provider], project=handler.cfg.project_name
        )
        maintenance.event('test notification', ok, provider)
        handler._json({'ok': ok, 'message': message}, HTTPStatus.OK if ok else HTTPStatus.BAD_GATEWAY)
        return
    if route == '/api/self-update':
        try:
            selfupdate.stage(selfupdate.check())
            maintenance.event('mise a jour PlugArr preparee', True)
            handler._json({'ok': True, 'message': 'Installation a la fermeture de PlugArr, activation au prochain lancement.'})
        except Exception:  # noqa: BLE001 - keep API/worker failures contained and secrets out of responses
            handler._json({'error': 'Mise a jour impossible : binaire local protege, plateforme incompatible ou release non verifiable.'}, HTTPStatus.BAD_REQUEST)
        return
    if route == '/api/connections/test-all':
        edges = connections.entries(handler.cfg)
        if len(edges) <= 1:
            pairs = [(e['id'], connections.test(handler.cfg, e)) for e in edges]
        else:
            with ThreadPoolExecutor(max_workers=min(8, len(edges))) as pool:
                outcomes = list(pool.map(lambda e: connections.test(handler.cfg, e), edges))
            pairs = [(e['id'], res) for e, res in zip(edges, outcomes, strict=True)]
        results = {}
        for edge_id, res in pairs:
            maintenance.record_connection(edge_id, res)
            results[edge_id] = res
        total = len(pairs)
        passed = sum(1 for _eid, res in pairs if res['state'] == 'verifiee')
        failed = total - passed
        maintenance.event('test connexions', failed == 0, f'{passed}/{total}')
        handler._json({
            'ok': failed == 0,
            'total': total,
            'passed': passed,
            'failed': failed,
            'results': results,
        })
        return
    edge = next((e for e in connections.entries(handler.cfg) if e['id'] == payload.get('id')), None)
    if edge is None:
        handler._json({'error': 'Liaison inconnue'}, HTTPStatus.BAD_REQUEST)
        return
    if route.endswith('/repair'):
        if payload.get('confirmed') is not True:
            handler._json({'error': 'Confirmez la reapplication du cablage de cette liaison.'}, HTTPStatus.BAD_REQUEST)
            return
        if handler.cfg.services[edge['source']].adopted:
            handler._json({'error': 'Reparation automatique refusee pour un service adopte.'}, HTTPStatus.BAD_REQUEST)
            return
        try:
            ok = connections.repair(handler.cfg, edge)
        except Exception:  # noqa: BLE001 - keep API/worker failures contained and secrets out of responses
            ok = False
        maintenance.event('reparation connexion', ok, edge['id'])
    result = connections.test(handler.cfg, edge)
    maintenance.record_connection(edge['id'], result)
    maintenance.event('test connexion', result['state'] == 'verifiee', edge['id'])
    handler._json({'ok': result['state'] == 'verifiee', **result})
