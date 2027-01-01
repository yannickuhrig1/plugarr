"""Administration adapter for the same offline SVG renderer as the wizard."""
import json
from functools import lru_cache
from pathlib import Path

WEB = Path(__file__).parent / 'web'
STYLE = '<style>' + (WEB / 'graph.css').read_text(encoding='utf-8') + '''
#connections{padding:24px;overflow:hidden}#connections #wiring-graph{margin:0}
#connections #map-logo{width:32px;height:32px;flex:none}
#connections .graph-header{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
#connections .map-test-all{margin-left:auto;background:linear-gradient(110deg,#f79b45,#e4638a 48%,#8b36c9);color:#fff;border:0;font-weight:600;padding:8px 14px;border-radius:9px;cursor:pointer;min-height:38px}
#connections .map-test-all:disabled{opacity:.5;cursor:wait}
#connections .map-layout{display:grid;grid-template-columns:minmax(0,1fr);gap:18px;align-items:start}
#connections .map-bottom{display:grid;gap:14px;min-width:0}
#connections .map-detail{padding:20px;background:#0d0f18;border:1px solid var(--line);border-radius:14px}
#connections .map-detail h3{margin:0 0 10px;font-size:1.1rem;letter-spacing:-.015em}
#connections .map-detail p{overflow-wrap:anywhere;line-height:1.55;margin:.55rem 0}
#connections .map-detail .actions{display:grid;gap:8px;margin-top:16px}
#connections .map-detail .actions button{width:100%;font-weight:600}
#connections .map-detail .actions button:first-child{background:linear-gradient(110deg,#f79b45,#e4638a 48%,#8b36c9);color:#fff;border:0}
#connections .node-meta{display:grid;gap:8px;margin:14px 0 4px;padding:12px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line);font-size:.82rem}
#connections .node-meta-row{display:flex;justify-content:space-between;align-items:baseline;gap:12px}
#connections .node-meta-row span{color:var(--muted)}
#connections .node-meta-row code{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;color:var(--text);text-align:right;overflow-wrap:anywhere}
#connections .map-kicker{color:var(--muted);font-size:.82rem}
#connections .map-result{font-weight:650;display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:999px;font-size:.8rem;background:#1a1d2d;border:1px solid var(--line)}
#connections .map-result[data-state=verified]{color:#3fb984;background:#0f241c;border-color:#1f4f3c}
#connections .map-result[data-state=failed]{color:#ff9da8;background:#2e1720;border-color:#6e2c3f}
#connections .map-result[data-state=pending]{color:#f79b45;background:#281e12;border-color:#5c4022}
#connections details{margin-top:14px;background:#0d0f18;border:1px solid var(--line);border-radius:12px;padding:4px 14px}
#connections details summary{cursor:pointer;min-height:40px;display:flex;align-items:center;font-weight:600;font-size:.88rem;color:var(--text)}
#connections .connection-row{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 0;border-bottom:1px solid var(--line)}
#connections .connection-row:last-child{border-bottom:0}
#connections .connection-row p{font-size:.82rem;color:var(--muted);margin:4px 0 0}
#connections .connection-row button{flex-shrink:0;min-height:34px;padding:5px 12px;font-size:.8rem}
#connections #wiring-graph .graph-count{color:var(--text)}
#connections #wiring-graph progress.graph-progress{appearance:none;-webkit-appearance:none;width:100%;height:7px;border:0;border-radius:999px;background:#1d2030;overflow:hidden;margin-top:8px}
#connections #wiring-graph progress.graph-progress::-webkit-progress-bar{background:#1d2030;border-radius:999px}
#connections #wiring-graph progress.graph-progress::-webkit-progress-value{background:linear-gradient(90deg,#f79b45,#e4638a,#8b36c9);border-radius:999px}
#connections #wiring-graph progress.graph-progress::-moz-progress-bar{background:linear-gradient(90deg,#f79b45,#e4638a,#8b36c9);border-radius:999px}
#connections .map-note{color:var(--muted);font-size:.8rem;line-height:1.55;margin:4px 0 0}
#connections #wiring-graph .graph-status,#connections #wiring-graph .graph-legend,#connections #wiring-graph .graph-state-list{color:var(--muted)}
#connections [hidden]{display:none!important}
@media(min-width:1080px){
  #connections .map-layout{grid-template-columns:minmax(0,2.35fr) minmax(270px,1fr);gap:20px}
  #connections .map-bottom{position:sticky;top:24px}
}
@media(max-width:650px){#connections{padding:16px}#connections .map-detail{padding:16px}}
</style>'''

MARKUP = '''<section class="console-panel" id="connections">
<div class="map-layout">
<div id="wiring-graph">
<div class="graph-header"><svg id="map-logo" viewBox="0 0 40 40" aria-hidden="true"><defs><linearGradient id="map-brand-gradient" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f79b45"/><stop offset=".5" stop-color="#e4638a"/><stop offset="1" stop-color="#8b36c9"/></linearGradient></defs><rect x="2" y="2" width="36" height="36" rx="11" fill="url(#map-brand-gradient)"/><path d="M12 27V13h8.3c4.4 0 7.2 2.3 7.2 6.1 0 3.9-2.8 6.2-7.2 6.2h-3.6V27H12zm4.7-5.5h3.2c1.8 0 2.8-.8 2.8-2.4 0-1.5-1-2.3-2.8-2.3h-3.2v4.7z" fill="#fff"/></svg><h2>Carte des connexions</h2><button type="button" id="btn-test-all-connections" class="map-test-all">Tester les connexions</button></div>
<div id="map-vpn-banner" class="vpn-live-pill" hidden aria-live="polite"></div>
<p id="map-count" class="graph-status" role="status">Chargement de la configuration…</p>
<div class="scene" tabindex="0" role="region" aria-label="Schéma des connexions, défilement horizontal sur petit écran"><div id="graph"></div></div>
<div class="graph-legend" aria-label="Légende"><span class="done">Dernier test réussi</span><span>À vérifier</span><span class="failed">Test en échec</span><span class="running">Test en cours ou extrémité indisponible</span><span class="structural">Configuration · sans test</span></div>
<div id="map-progress" class="graph-count"></div><progress id="map-bar" class="graph-progress" max="1" value="0" aria-label="Liaisons testées"></progress>
<details><summary>État des applications</summary><ul id="map-states" class="graph-state-list"></ul></details>
</div>
<div class="map-bottom"><div id="map-detail" class="map-detail" tabindex="-1" aria-live="polite"></div><details><summary id="map-list-title">Liste des liaisons</summary><div id="connection-list"></div></details><p class="map-note">Les états des conteneurs et les résultats enregistrés sont actualisés toutes les 5 secondes. Sélectionnez un câble pour lancer un test. Un test réussi est daté ; il n’est pas relancé automatiquement. Les animations représentent les états affichés, pas un débit réseau. Le lien VPN décrit la configuration, sans certifier le tunnel.</p></div>
</div>
</section>'''


@lru_cache(maxsize=1)
def script():
    icons = json.loads((WEB.parent / 'data' / 'connection_icons.json').read_text(encoding='utf-8'))
    adapter = (WEB / 'admin-graph.js').read_text(encoding='utf-8')
    adapter = adapter.replace('__ICONS__', json.dumps(icons).replace('/', r'\/'))
    return '<script>' + (WEB / 'graph.js').read_text(encoding='utf-8') + '</script><script>' + adapter + '</script>'
