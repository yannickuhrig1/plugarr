"""Local console additions, embedded so frozen builds need no extra data files."""

from . import connection_map

STYLE = '''<style>
:root{
  --brand-orange:#f79b45;--brand-pink:#e4638a;--brand-purple:#8b36c9;
  --brand-grad:linear-gradient(110deg,#f79b45,#e4638a 48%,#8b36c9);
  --ok:#3fb984;--warn:#f59e0b;--err:#e4485c;
  --bg:#090a10;--rail:#0e1018;--panel:#131520;--canvas:#0d0f18;
  --text:#f1f2f7;--muted:#8e92a8;--line:#222536;--line-strong:#2d3147;
  --warn-bg:#281e12;--warn-line:#f59e0b;--info-bg:#1a1529;--info-line:#a85fd5;
  color-scheme:dark;
}
[data-theme=brand],[data-theme=dark]{
  color-scheme:dark;--bg:#090a10;--rail:#0e1018;--panel:#131520;--canvas:#0d0f18;
  --text:#f1f2f7;--muted:#8e92a8;--line:#222536;--line-strong:#2d3147;
  --warn-bg:#281e12;--warn-line:#f59e0b;--info-bg:#1a1529;--info-line:#a85fd5;
}
[data-theme=light]{
  color-scheme:light;--bg:#f5f7fa;--rail:#eef1f6;--panel:#fff;--canvas:#f8fafc;
  --text:#18232e;--muted:#536372;--line:#d5dde6;--line-strong:#bcc7d4;
  --warn-bg:#fff1e4;--warn-line:#a4510b;--info-bg:#f5ecff;--info-line:#7e3daf;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:24px}
body{
  margin:0;padding:0;
  font:15px/1.55 Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
  background:radial-gradient(ellipse at 85% 0%,rgba(139,54,201,.09),transparent 34rem),var(--bg);
  color:var(--text);
}
.wrap{
  width:100%;max-width:none;margin:0;min-width:0;
  display:grid;grid-template-columns:228px minmax(0,1fr);
  min-height:100vh;padding:0;
}
.wrap>:not(.console-nav){grid-column:2;min-width:0;padding-left:clamp(20px,3.2vw,44px);padding-right:clamp(20px,3.2vw,44px)}
/* Sidebar fixe */
.console-nav{
  grid-column:1;grid-row:1/span 40;position:sticky;top:0;align-self:start;height:100vh;
  margin:0;padding:22px 14px;background:var(--rail);border-right:1px solid var(--line);
  display:flex;flex-direction:column;align-items:stretch;gap:4px;z-index:10;
}
.console-nav .brand{
  display:flex;align-items:center;gap:10px;padding:4px 10px 22px;margin:0;
  font-size:1.38rem;font-weight:800;letter-spacing:-.045em;color:var(--text);text-decoration:none;
}
.console-nav .brand svg{width:28px;height:28px;flex:none}
.console-nav .brand .brand-word{display:inline-flex;align-items:baseline}
.console-nav .brand .brand-word span{background:var(--brand-grad);background-clip:text;-webkit-background-clip:text;color:transparent}
.console-kicker{margin:6px 10px 6px;color:var(--muted);font-size:.68rem;font-weight:700;letter-spacing:.14em;text-transform:uppercase}
.console-nav a:not(.brand){
  display:flex;align-items:center;justify-content:space-between;gap:10px;
  padding:9px 12px;border-radius:9px;color:var(--muted);font-size:.89rem;font-weight:550;
  text-decoration:none;transition:background .15s,color .15s;
}
.console-nav a:not(.brand):hover,.console-nav a:not(.brand):focus-visible{background:rgba(255,255,255,.04);color:var(--text);outline:none}
.console-nav a:not(.brand).active{
  background:rgba(139,54,201,.16);color:#f5edff;
  box-shadow:inset 0 0 0 1px rgba(168,95,213,.32);
}
.nav-badge{
  font-size:.72rem;font-weight:650;font-variant-numeric:tabular-nums;
  padding:1px 7px;border-radius:999px;background:#1d2030;color:#c9c6da;border:1px solid var(--line-strong);
}
.console-nav a.active .nav-badge{background:rgba(139,54,201,.32);color:#f5edff;border-color:rgba(168,95,213,.45)}
.console-local{margin-top:auto;padding:14px 10px 2px;border-top:1px solid var(--line);color:var(--muted);font-size:.76rem;line-height:1.5}
.sidebar-vpn{
  margin-top:auto;padding:10px 11px;border-radius:10px;border:1px solid var(--line);
  background:var(--canvas);display:grid;gap:3px;font-size:.77rem;line-height:1.35;
}
.sidebar-vpn[hidden]{display:none!important}
.sidebar-vpn:not([hidden])+.console-local{margin-top:8px}
.sidebar-vpn.is-ok,.vpn-live-pill.is-ok{border-color:rgba(63,185,132,.42);background:rgba(63,185,132,.1)}
.sidebar-vpn.is-err,.vpn-live-pill.is-err{border-color:rgba(228,72,92,.45);background:rgba(228,72,92,.11)}
.vpn-head{display:flex;align-items:center;gap:7px;font-weight:660;color:var(--text)}
.vpn-dot{width:8px;height:8px;border-radius:50%;flex:none;background:var(--muted);display:inline-block}
.is-ok .vpn-dot,.vpn-dot.ok{background:var(--ok);box-shadow:0 0 0 3px rgba(63,185,132,.2)}
.is-err .vpn-dot,.vpn-dot.err{background:var(--err);box-shadow:0 0 0 3px rgba(228,72,92,.22)}
.vpn-ip{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:.78rem;color:var(--text);font-weight:600;overflow-wrap:anywhere}
.vpn-loc{color:var(--muted);font-size:.75rem;overflow-wrap:anywhere}
.vpn-live-pill{
  display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:8px 0 4px;
  padding:8px 12px;border-radius:10px;border:1px solid var(--line);
  background:var(--canvas);font-size:.82rem;line-height:1.4;color:var(--text);
}
.vpn-live-pill[hidden]{display:none!important}
/* En-tete sobre */
header{
  padding:28px 0 16px;border-bottom:1px solid var(--line);margin-bottom:24px;
  display:grid;gap:8px;
}
header h1{margin:0;font-size:clamp(1.4rem,2.4vw,1.85rem);font-weight:720;letter-spacing:-.03em}
header p{margin:0;color:var(--muted);font-size:.9rem}
.banner{border-radius:10px;padding:12px 14px;border:1px solid var(--line);background:var(--info-bg);border-left:3px solid var(--info-line);font-size:.88rem}
.banner.warn{background:var(--warn-bg);border-left-color:var(--warn-line)}
h2{margin:28px 0 12px;color:var(--muted);font-size:.75rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase}
/* Navigation multi-vues : les sections inactives sont masquees */
.pa-hidden{display:none!important}
/* Panneaux et cartes */
.console-panel{
  margin:0 0 22px;padding:22px;border:1px solid var(--line);border-radius:14px;
  background:var(--panel);scroll-margin-top:24px;
}
.console-panel h2{margin:0 0 16px;color:var(--text);font-size:1.1rem;font-weight:680;letter-spacing:-.015em;text-transform:none}
.console-panel h3{margin:20px 0 10px;font-size:.92rem;font-weight:650;color:var(--text)}
.console-panel button,.console-panel input,.console-panel select,.console-nav select{
  font:inherit;font-size:.88rem;padding:8px 13px;min-height:40px;
  border:1px solid var(--line-strong);border-radius:9px;background:var(--canvas);color:var(--text);
}
.console-panel button{cursor:pointer;font-weight:580;transition:border-color .15s,background .15s}
.console-panel button:hover:not(:disabled){border-color:#a85fd5;background:#191c2b}
.console-panel button:disabled{opacity:.48;cursor:wait}
.console-panel label{display:inline-flex;align-items:center;gap:8px;margin:6px 14px 6px 0;flex-wrap:wrap;font-size:.88rem}
.console-panel input[type=number]{width:82px}
.console-panel .actions{display:flex;gap:8px;flex-wrap:wrap}
.console-panel pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.82rem;background:var(--canvas);border:1px solid var(--line);border-radius:10px;padding:12px}
/* Vue d'ensemble bento */
#overview{background:transparent;border:0;padding:0;margin:0 0 24px}
.summary-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
.metric{
  padding:16px 18px;background:var(--panel);border:1px solid var(--line);border-radius:13px;
  font-size:.82rem;color:var(--muted);min-width:0;
}
.metric strong{
  display:block;font-size:1.38rem;font-weight:720;color:var(--text);margin-top:6px;
  letter-spacing:-.02em;font-variant-numeric:tabular-nums;
}
.metric small{display:block;color:var(--muted);margin-top:4px;font-size:.78rem;overflow-wrap:anywhere}
.overview-strip{
  margin-top:14px;padding:12px 16px;border-radius:12px;border:1px solid var(--line);
  background:var(--panel);display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;
  font-size:.86rem;color:var(--muted);
}
.overview-shortcuts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:14px}
.shortcut-card{
  display:grid;gap:4px;padding:14px 16px;border-radius:12px;border:1px solid var(--line);
  background:var(--panel);color:var(--text);text-decoration:none;transition:border-color .15s,background .15s;
}
.shortcut-card:hover{border-color:#7d4da6;background:#171a29}
.shortcut-card strong{font-size:.92rem;font-weight:650}
.shortcut-card span{font-size:.78rem;color:var(--muted)}
#alerts{margin-top:12px;display:grid;gap:8px}
#alerts p{
  margin:0;padding:10px 14px;border-radius:10px;
  background:var(--warn-bg);border:1px solid rgba(245,158,11,.35);color:#ffd599;font-size:.86rem;
}
/* Barre de filtres Services */
.pa-toolbar{
  display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;
  margin:0 0 16px;
}
.pa-search{
  flex:1 1 220px;max-width:340px;min-height:38px;padding:7px 12px;
  background:var(--canvas);border:1px solid var(--line-strong);border-radius:9px;
  color:var(--text);font:inherit;font-size:.86rem;outline:none;
}
.pa-search:focus{border-color:#9333ea;box-shadow:0 0 0 3px rgba(139,54,201,.18)}
.pa-pills{display:flex;gap:6px;flex-wrap:wrap}
.pa-pill{
  min-height:34px;padding:5px 12px;border-radius:999px;font-size:.8rem;font-weight:600;
  background:var(--panel);border:1px solid var(--line);color:var(--muted);cursor:pointer;
}
.pa-pill:hover{color:var(--text);border-color:var(--line-strong)}
.pa-pill.active{background:rgba(139,54,201,.18);border-color:rgba(168,95,213,.48);color:#f5edff}
/* Cartes Services compactes */
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.card,.grid,.row,.v{min-width:0}
.card{
  padding:18px;border:1px solid var(--line);border-radius:13px;
  background:var(--panel);box-shadow:none;align-self:start;
  border-top:1px solid var(--line);border-left:3px solid var(--accent,var(--line-strong));
  transition:border-color .15s;
}
.card:hover{border-color:var(--line-strong);border-left-color:var(--accent,var(--brand-purple))}
.card .title{display:flex;align-items:center;gap:12px;text-decoration:none;color:var(--text)}
.card .title>span:last-child{min-width:0;display:grid;gap:2px}
.card .title strong{line-height:1.3;font-size:1rem;font-weight:660}
.card .badge{
  width:38px;height:38px;flex:none;border-radius:10px;display:grid;place-items:center;
  background:var(--accent,#262a3e);color:#fff;font-weight:750;font-size:1rem;
}
.card .badge.app-icon{background:var(--canvas);border:1px solid var(--line)}
.card .badge.app-icon img{width:26px;height:26px;object-fit:contain;display:block}
.card .url{display:block;line-height:1.4;font-size:.8rem;color:#c89ef0;font-family:ui-monospace,SFMono-Regular,Consolas,monospace;overflow-wrap:anywhere}
.card .note{line-height:1.5;font-size:.84rem;min-height:2.2em;color:var(--muted);margin:.65rem 0 .45rem}
.card .state{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:.6rem 0 .25rem;font-size:.82rem;color:var(--muted)}
.card .dot{width:8px;height:8px;border-radius:50%;background:#6b7280;flex:none;display:inline-block}
.card .state .label{flex:1;min-width:0;line-height:1.4}
.card .state .upd{flex:1 0 100%;display:flex;flex-wrap:wrap;gap:8px;margin:2px 0}
.card .state .upd[hidden]{display:none}
.card .state .actions{flex:1 0 100%;margin:4px 0 0;display:flex;flex-wrap:wrap;gap:6px}
.card .upd .tag{white-space:normal;overflow-wrap:anywhere;line-height:1.3;padding:3px 9px;border-radius:999px;font-size:.72rem;font-weight:650;color:#ffd093;background:var(--warn-bg);border:1px solid rgba(245,158,11,.38)}
.card details{
  margin:12px 0 0;background:var(--canvas);border:1px solid var(--line);
  border-radius:10px;padding:0 12px;
}
.card summary{cursor:pointer;min-height:38px;padding:8px 0;font-size:.82rem;font-weight:600;color:var(--muted);line-height:1.4}
.card .creds{padding:8px 0 10px;border-top:1px solid var(--line)}
.card .row{display:grid;grid-template-columns:minmax(0,1fr);gap:5px;padding:7px 0;border-bottom:1px solid rgba(255,255,255,.04)}
.card .row:last-child{border-bottom:0}
.card .k{white-space:nowrap;font-size:.74rem;font-weight:650;color:var(--muted);text-transform:uppercase;letter-spacing:.05em}
.card .v{display:flex;flex-wrap:wrap;align-items:center;gap:6px;line-height:1.4;font-size:.84rem}
.card .secret{display:inline-block;max-width:100%;overflow-wrap:anywhere}
.card .secret .dots{white-space:nowrap}
.card :is(button.copy,button.rotate,button.act,button.upgrade){
  flex:0 0 auto;white-space:nowrap;margin:0;min-height:32px;padding:5px 10px;
  border-radius:7px;font-size:.76rem;line-height:1.2;font-weight:600;
}
.card :is(button.copy,button.rotate,button.act){color:var(--text);background:var(--panel);border:1px solid var(--line-strong)}
.card :is(button.copy,button.rotate,button.act):hover:not(:disabled){border-color:#a85fd5}
.card.add{border-style:dashed;border-left-style:dashed;opacity:.92}
.dot.up{background:var(--ok)}.dot.down{background:var(--err)}.dot.busy{background:var(--warn)}
/* Veille */
#veille-debits{grid-template-columns:repeat(auto-fit,minmax(220px,1fr));margin-bottom:16px}
.veille-disque{margin:12px 0;padding:12px 14px;background:var(--canvas);border:1px solid var(--line);border-radius:10px}
.veille-disque strong{font-size:.88rem;font-variant-numeric:tabular-nums}
.veille-bar{height:7px;border-radius:999px;background:#1d2030;overflow:hidden;margin:8px 0 6px}
.veille-bar>i{display:block;height:100%;border-radius:999px;background:var(--ok);transition:width .35s ease}
.veille-bar>i.warn{background:var(--warn)}.veille-bar>i.err{background:var(--err)}
.veille-disque small{display:block;color:var(--muted);font-size:.78rem}
#veille-conteneurs{width:100%;border-collapse:collapse;background:var(--canvas);border:1px solid var(--line);border-radius:10px;overflow:hidden}
#veille-conteneurs th,#veille-conteneurs td{text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);font-size:.84rem;font-variant-numeric:tabular-nums}
#veille-conteneurs th{font-size:.72rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}
#veille-conteneurs tr:last-child td{border-bottom:0}
#veille-conteneurs tr.veille-alerte td{color:#ffd093;font-weight:600}
/* Maintenance : 3 cartes en haut + constats + historique filtrable */
.maint-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-bottom:20px}
.maint-card{
  padding:16px 18px;border:1px solid var(--line);border-radius:12px;background:var(--canvas);
  display:flex;flex-direction:column;gap:10px;
}
.maint-card h3{margin:0;font-size:.95rem}
.maint-card p{margin:0;font-size:.82rem;color:var(--muted);line-height:1.45}
.maint-card .actions{margin-top:auto}
#install-self{background:var(--brand-grad);color:#fff;border:0}
.check-card{
  border-radius:10px;border:1px solid var(--line);border-left:3px solid var(--brand-orange);
  padding:14px 16px;margin:10px 0;background:var(--canvas);font-size:.86rem;
}
.check-card.finding-critical,.check-card.finding-error{border-left-color:var(--err)}
.check-card.finding-info{border-left-color:var(--brand-purple)}
.check-card ul{margin:6px 0 10px;padding-left:20px}
.check-card li{margin:4px 0}
#history{list-style:none;padding:0;margin:10px 0 0;border:1px solid var(--line);border-radius:10px;background:var(--canvas);overflow:hidden}
#history li{
  display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;
  margin:0;padding:10px 14px;border-bottom:1px solid var(--line);font-size:.83rem;color:var(--text);
}
#history li:last-child{border-bottom:0}
#history li small{color:var(--muted);font-variant-numeric:tabular-nums}
.hist-tag{padding:2px 8px;border-radius:999px;font-size:.72rem;font-weight:650}
.hist-tag.ok{color:#3fb984;background:#0f241c;border:1px solid #1f4f3c}
.hist-tag.warn{color:#f79b45;background:#281e12;border:1px solid #5c4022}
/* Indexeurs Prowlarr */
.idx-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px;margin-top:12px}
.idx-item{padding:12px 14px;border:1px solid var(--line);border-radius:10px;background:var(--canvas);margin:8px 0}
.idx-item-head{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.idx-form{display:grid;gap:8px;margin-top:10px;padding-top:10px;border-top:1px solid var(--line)}
.idx-form label{display:grid;gap:4px;margin:0;color:var(--muted);font-size:.82rem}
.idx-form input{width:100%}
.idx-tag{display:inline-block;padding:2px 8px;border-radius:999px;font-size:.72rem;font-weight:600;border:1px solid var(--line-strong);color:var(--muted);margin-left:6px}
.idx-tag.ok{color:#3fb984;background:#0f241c;border-color:#1f4f3c}
.idx-tag.warn{color:#f79b45;background:#281e12;border-color:#5c4022}
.idx-table{width:100%;border-collapse:collapse;background:var(--canvas);border:1px solid var(--line);border-radius:10px;overflow:hidden;margin-top:10px}
.idx-table th,.idx-table td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);font-size:.84rem}
.idx-table tr:last-child td{border-bottom:0}
/* Tableaux Dossiers & pied de page */
table{border-radius:12px;background:var(--panel);border:1px solid var(--line)}
/* Section Telephone */
#mobile label{display:grid;gap:6px;margin:10px 0;width:100%}
#mobile label.inline-choice{display:flex;align-items:center;gap:10px;width:auto}
#mobile select,#mobile input:not([type=checkbox]){width:100%;max-width:560px}
#mobile .mobile-export{margin:18px 0 0;padding:16px 18px;border:1px solid var(--line);border-radius:12px;background:var(--canvas);display:grid;gap:10px}
#mobile .mobile-export[hidden]{display:none!important}
#mobile .mobile-export .primary{background:var(--brand-grad);color:#fff;border:0}
#mobile .mobile-field{display:flex;align-items:end;gap:8px;margin:10px 0;flex-wrap:wrap}
#mobile .mobile-field label{flex:1 1 260px;margin:0}
#mobile .phone-qr{margin-top:10px;padding:14px;border:1px solid var(--line);border-radius:10px;background:var(--panel);display:grid;gap:10px;justify-items:start}
#mobile .phone-qr[hidden]{display:none!important}
#mobile .phone-qr svg{width:220px;max-width:100%;height:auto;border-radius:8px}
#mobile .phone-qr code{font-size:.8rem;color:var(--muted);word-break:break-all}
#mobile .notice{margin:6px 0;color:var(--muted);font-size:.86rem}
th{font-size:.72rem;letter-spacing:.08em}
footer{margin:28px 0 40px;padding-top:18px;border-top:1px solid var(--line);font-size:.82rem;color:var(--muted)}
#connections #wiring-graph{--primaire:#8b36c9;--secondaire:#e4638a;--accent:#f79b45;--scene:#0d0f18;--disque:#131520;--ligne:#262a3e;--texte:#f1f2f7;--attenue:#8e92a8}
.mono,.url,.v{overflow-wrap:anywhere}
/* Responsive */
@media(max-width:1040px){
  .summary-grid,.overview-shortcuts{grid-template-columns:repeat(2,minmax(0,1fr))}
  .maint-grid{grid-template-columns:1fr}
  .grid{grid-template-columns:1fr}
}
@media(max-width:740px){
  .wrap{display:block}
  .wrap>:not(.console-nav){padding-left:16px;padding-right:16px}
  .console-nav{
    position:static;height:auto;border-right:0;border-bottom:1px solid var(--line);
    padding:14px 16px;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;
  }
  .console-nav .brand,.console-kicker,.sidebar-vpn,.console-local{grid-column:1/-1}
  .sidebar-vpn{margin-top:6px}
  .console-nav .brand{padding-bottom:10px}
  .console-local{margin-top:6px;padding-top:10px}
  .summary-grid,.overview-shortcuts{grid-template-columns:1fr}
  .console-panel{padding:16px}
  table{display:block;overflow-x:auto}
}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;transition:none!important}}
</style>'''

ADMIN_REDESIGN = ''

LOGO_SVG = '<svg viewBox="0 0 256 256" aria-hidden="true"><defs><linearGradient id="pa-g" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#F79B45"/><stop offset="52%" stop-color="#E4638A"/><stop offset="100%" stop-color="#8B36C9"/></linearGradient></defs><path fill="url(#pa-g)" d="M128 30 h26 l62 172 h-44 l-13-38 h-19 l-11-32 h19 L128 92 100 202 H56 Z"/><g fill="none" stroke="url(#pa-g)" stroke-width="13" stroke-linecap="round"><path d="M74 178 C 104 150, 146 150, 172 122"/><path d="M182 152 C 152 180, 110 180, 84 208"/></g><g fill="url(#pa-g)"><path d="M172 122 l30 -6 -12 26 z"/><path d="M84 208 l-30 6 12 -26 z"/></g></svg>'

MARKUP = (
    '<nav class="console-nav" aria-label="Console">'
    f'<a class="brand" href="#overview">{LOGO_SVG}<span class="brand-word">Plug<span>Arr</span></span></a>'
    '<p class="console-kicker">Administration</p>'
    '<a href="#overview" data-view="overview">Vue d’ensemble</a>'
    '<a href="#services" data-view="services">Services <span class="nav-badge" id="nav-services-count">—</span></a>'
    '<a href="#indexers" data-view="indexers">Indexeurs <span class="nav-badge" id="nav-indexers-count">—</span></a>'
    '<a href="#connections" data-view="connections">Connexions</a>'
    '<a href="#veille" data-view="veille">Veille &amp; Métriques</a>'
    '<a href="#mobile" data-view="mobile">Téléphone</a>'
    '<a href="#maintenance" data-view="maintenance">Maintenance</a>'
    '<a href="#preferences" data-view="preferences">Paramètres</a>'
    '<div id="sidebar-vpn" class="sidebar-vpn" hidden aria-live="polite"></div>'
    '<p class="console-local">Console locale · les identifiants restent sur cette machine.</p>'
    '</nav>'
)

OVERVIEW = '''<section id="overview" class="console-panel">
  <div class="summary-grid">
    <div class="metric">Services actifs<strong id="metric-services">Non vérifiés</strong><small id="metric-services-sub">Docker en cours de lecture</small></div>
    <div class="metric">Liaisons vérifiées<strong id="metric-connections">Non vérifiées</strong><small>Tests API enregistrés</small></div>
    <div class="metric">Débit réseau<strong id="metric-bandwidth">—</strong><small id="metric-vpn-sub">Sortie VPN en attente</small></div>
    <div class="metric">Dernière sauvegarde<strong id="metric-backup">Aucune enregistrée</strong><small id="metric-disk-sub">Stockage en lecture</small></div>
  </div>
  <div class="overview-shortcuts">
    <a class="shortcut-card" href="#services"><strong>Services &amp; clés</strong><span>Ouvrir, redémarrer et copier vos accès</span></a>
    <a class="shortcut-card" href="#indexers"><strong>Indexeurs</strong><span>Rechercher, ajouter et importer dans Prowlarr</span></a>
    <a class="shortcut-card" href="#connections"><strong>Connexions</strong><span>Inspecter et tester le graphe de câblage</span></a>
    <a class="shortcut-card" href="#veille"><strong>Veille &amp; Métriques</strong><span>Débits, VPN, disques et conteneurs</span></a>
    <a class="shortcut-card" href="#mobile"><strong>Téléphone</strong><span>Configurer Dashboarr, nzb360 et qbRemote</span></a>
    <a class="shortcut-card" href="#maintenance"><strong>Maintenance</strong><span>Sauvegarde, diagnostic et mises à jour</span></a>
  </div>
  <div id="alerts" aria-live="polite"></div>
</section>'''

VEILLE = '''<section class="console-panel" id="veille">
  <h2>Veille &amp; Métriques</h2>
  <p class="note">Lecture seule, rafraîchie toutes les 5 secondes tant que cette page est affichée.</p>
  <h3>Débits</h3>
  <div id="veille-debits" class="summary-grid"></div>
  <h3>Sortie du VPN</h3>
  <p id="veille-vpn" class="metric">Lecture…</p>
  <h3>Disques</h3>
  <div id="veille-disques"></div>
  <div id="veille-conteneurs-bloc" hidden>
    <h3>Conteneurs</h3>
    <table id="veille-conteneurs"><thead><tr><th>Conteneur</th><th>État</th><th>Processeur</th><th>Mémoire</th><th>Redémarrages</th></tr></thead><tbody></tbody></table>
  </div>
  <p id="veille-etat" class="note" role="status"></p>
</section>'''

PANELS = connection_map.MARKUP + '''
<section class="console-panel" id="indexers">
  <h2>Indexeurs Prowlarr</h2>
  <p id="idx-banner" class="banner warn" hidden></p>
  <div class="maint-card">
    <div class="idx-item-head">
      <h3>Indexeurs configurés</h3>
      <button type="button" id="idx-refresh">Actualiser</button>
    </div>
    <div id="idx-configured"><p class="note">Ouvrez cette section pour charger les indexeurs.</p></div>
  </div>
  <div class="idx-grid">
    <div class="maint-card">
      <h3>Rechercher et ajouter</h3>
      <p>PlugArr n’héberge ni ne recommande aucun indexeur : la liste provient de votre propre Prowlarr. L’ajout contacte le tracker pour valider vos identifiants.</p>
      <form id="idx-search-form" class="actions">
        <input id="idx-query" class="pa-search" type="search" minlength="2" maxlength="100" placeholder="Nom de l’indexeur (ex. nzbgeek)…" aria-label="Rechercher un indexeur" required>
        <button type="submit" id="idx-search-btn">Rechercher</button>
      </form>
      <p id="idx-search-status" class="note" role="status"></p>
      <div id="idx-results"></div>
    </div>
    <div class="maint-card">
      <h3>Importer depuis une sauvegarde</h3>
      <p>Chargez une sauvegarde Prowlarr (<code>.zip</code>), une archive <code>plugarr backup</code> ou un fichier <code>prowlarr.db</code>. Les liaisons *arr existantes ne sont pas remplacées.</p>
      <div class="actions">
        <input id="idx-backup-file" type="file" accept=".zip,.db" aria-label="Fichier de sauvegarde Prowlarr">
        <button type="button" id="idx-backup-btn">Analyser la sauvegarde</button>
      </div>
      <p id="idx-backup-status" class="note" role="status"></p>
      <div id="idx-backup-preview"></div>
    </div>
  </div>
</section>
<section class="console-panel" id="mobile">
  <div class="idx-item-head">
    <h2 style="margin:0">Configurer mon téléphone</h2>
    <button type="button" id="mobile-refresh">Actualiser les accès</button>
  </div>
  <p class="note">Générez un fichier de configuration prêt à importer dans <strong>Dashboarr</strong>, <strong>nzb360</strong> ou <strong>qbRemote</strong>, ou envoyez-le directement au téléphone par QR code. Les secrets actuels de votre stack sont utilisés.</p>
  <label>Application mobile
    <select id="mobile-client">
      <option value="nzb360">nzb360</option>
      <option value="qbremote">qbRemote (Android)</option>
      <option value="other">Autre</option>
    </select>
  </label>
  <label>Application
    <select id="mobile-service"></select>
  </label>
  <label>Connexion
    <select id="mobile-network">
      <option value="local">Local</option>
      <option value="remote">Remote</option>
    </select>
  </label>
  <p id="mobile-help" class="note"></p>
  <div id="mobile-fields"></div>
  <p id="mobile-copy-status" class="note" role="status"></p>
</section>
<section class="console-panel" id="maintenance">
  <h2>Maintenance</h2>
  <div class="maint-grid">
    <div class="maint-card">
      <h3>Sauvegarde</h3>
      <p>Inclut les configurations et volumes Docker, sans les médias.</p>
      <label><input type="checkbox" id="backup-first" checked>Sauvegarder avant chaque MAJ</label>
      <div id="legacy-tools" class="actions"></div>
      <div id="backup-archives" style="margin-top:12px;display:grid;gap:6px"></div>
      <div class="actions" style="margin-top:10px;padding-top:10px;border-top:1px solid var(--line)">
        <input id="restore-upload-file" type="file" accept=".zip" aria-label="Importer une sauvegarde à restaurer" style="max-width:100%">
        <button id="btn-restore-upload" type="button">Importer et restaurer</button>
      </div>
    </div>
    <div class="maint-card">
      <h3>Diagnostic</h3>
      <p>Contrôle Docker, les liaisons entre services et la sortie VPN.</p>
      <div id="doctor-slot" class="actions"></div>
      <div class="actions" style="margin-top:6px">
        <button id="btn-rewire" type="button">Recâbler la pile</button>
        <button id="btn-doctor-repair" type="button">Réparer automatiquement</button>
      </div>
    </div>
    <div class="maint-card">
      <h3>PlugArr lui-même</h3>
      <p id="self-status" aria-live="polite">Vérifiez les nouvelles versions sur GitHub.</p>
      <div class="actions"><button id="check-self" type="button">Rechercher sur GitHub</button><button id="install-self" type="button" hidden>Mettre à jour</button></div>
    </div>
  </div>
  <pre id="release-notes" hidden></pre>
  <h3>Constats du diagnostic</h3>
  <div id="guided-doctor"><p class="note">Lancez un diagnostic pour afficher les constats guidés.</p></div>
  <div class="pa-toolbar" style="margin-top:24px">
    <h3 style="margin:0">Historique des interventions</h3>
    <div class="pa-pills" id="history-filters">
      <button type="button" class="pa-pill active" data-filter="all">Toutes</button>
      <button type="button" class="pa-pill" data-filter="ok">Réussies</button>
      <button type="button" class="pa-pill" data-filter="warn">À vérifier</button>
    </div>
  </div>
  <ul id="history"></ul>
</section>
<section class="console-panel" id="preferences">
  <h2>Paramètres</h2>
  <form id="general-settings-form">
    <h3>Configuration générale, Interface &amp; GPU</h3>
    <p class="note">Ajustez les langues, l’interface qBittorrent (VueTorrent), le transcodage matériel GPU (Jellyfin / Plex) et le mot de passe de la console.</p>
    <div class="actions">
      <label>Langue de PlugArr
        <select id="gs-ui-language">
          <option value="fr">Français</option>
          <option value="en">English</option>
        </select>
      </label>
      <label>Langue des services
        <select id="gs-language"></select>
      </label>
    </div>
    <div class="actions">
      <label id="gs-qbt-ui-wrap">Interface qBittorrent
        <select id="gs-qbt-ui">
          <option value="">Interface d’origine</option>
          <option value="vuetorrent">VueTorrent</option>
        </select>
      </label>
      <label id="gs-gpu-wrap">Transcodage matériel GPU (Jellyfin / Plex)
        <select id="gs-gpu-accel">
          <option value="">CPU uniquement</option>
          <option value="intel">Intel QuickSync (/dev/dri)</option>
          <option value="amd">AMD VAAPI (/dev/dri)</option>
          <option value="nvidia">NVIDIA (runtime GPU)</option>
        </select>
      </label>
    </div>
    <p id="gs-gpu-hint" class="note"></p>
    <label>Nouveau mot de passe console (laisser vide pour conserver, min. 8 caractères)
      <input id="gs-admin-password" type="password" autocomplete="new-password" minlength="8">
    </label>
    <label><input id="gs-apply-live" type="checkbox" checked>Recréer les conteneurs concernés si qBittorrent UI ou GPU change</label>
    <p><button type="submit">Enregistrer la configuration</button></p>
    <p id="gs-status" class="note" role="status"></p>
  </form>
  <form id="schedule-form">
    <h3>Sauvegardes planifiées</h3>
    <p class="note">La console doit rester ouverte. L’heure est celle de la machine qui exécute PlugArr. Une sauvegarde manquée attend la prochaine plage prévue.</p>
    <label><input id="schedule-enabled" type="checkbox">Activer</label>
    <label>Tous les <input id="schedule-days" type="number" min="1" max="30" value="1" required> jours</label>
    <label>À <input id="schedule-hour" type="number" min="0" max="23" value="3" required> heures</label>
    <label>Conserver <input id="schedule-keep" type="number" min="1" max="90" value="7" required> archives</label>
    <h3>Alertes dans la console</h3>
    <p class="note">Les services sont contrôlés pendant l’ouverture de la page. Le VPN est contrôlé lors d’un diagnostic.</p>
    <label><input id="notify-services" type="checkbox" checked>Services</label>
    <label><input id="notify-backup" type="checkbox" checked>Sauvegardes</label>
    <label><input id="notify-vpn" type="checkbox" checked>VPN</label>
    <label><input id="notify-disk" type="checkbox" checked>Espace disque</label>
    <div class="actions">
      <label>Seuil disque (Go) <input id="disk-threshold-gb" type="number" min="1" max="5000" value="20" required></label>
      <label>Seuil disque (%) <input id="disk-threshold-pct" type="number" min="1" max="50" value="10" required></label>
    </div>
    <p><button type="submit">Enregistrer les préférences</button></p>
    <p id="settings-status" class="note" role="status"></p>
  </form>
  <form id="notif-channels-form">
    <h3>Notifications externes</h3>
    <p class="note">Recevez les alertes sur Discord, Telegram, ntfy, Gotify ou un webhook. Les secrets déjà enregistrés restent masqués : laissez un champ secret vide pour le conserver.</p>
    <div class="idx-item">
      <label><input id="nc-discord-enabled" type="checkbox"> <strong>Discord</strong></label>
      <label>Webhook URL <input id="nc-discord-webhook_url" type="password" autocomplete="off" placeholder="https://discord.com/api/webhooks/…"></label>
      <button type="button" class="outil" data-test-notif="discord">Envoyer un test</button>
    </div>
    <div class="idx-item">
      <label><input id="nc-telegram-enabled" type="checkbox"> <strong>Telegram</strong></label>
      <div class="actions">
        <label>Bot Token <input id="nc-telegram-bot_token" type="password" autocomplete="off"></label>
        <label>Chat ID <input id="nc-telegram-chat_id" type="text" autocomplete="off"></label>
      </div>
      <button type="button" class="outil" data-test-notif="telegram">Envoyer un test</button>
    </div>
    <div class="idx-item">
      <label><input id="nc-ntfy-enabled" type="checkbox"> <strong>ntfy</strong></label>
      <div class="actions">
        <label>URL serveur <input id="nc-ntfy-url" type="url" placeholder="https://ntfy.sh"></label>
        <label>Topic <input id="nc-ntfy-topic" type="text"></label>
        <label>Jeton (optionnel) <input id="nc-ntfy-token" type="password" autocomplete="off"></label>
      </div>
      <button type="button" class="outil" data-test-notif="ntfy">Envoyer un test</button>
    </div>
    <div class="idx-item">
      <label><input id="nc-gotify-enabled" type="checkbox"> <strong>Gotify</strong></label>
      <div class="actions">
        <label>URL serveur <input id="nc-gotify-url" type="url" placeholder="https://gotify.exemple.fr"></label>
        <label>App Token <input id="nc-gotify-token" type="password" autocomplete="off"></label>
      </div>
      <button type="button" class="outil" data-test-notif="gotify">Envoyer un test</button>
    </div>
    <div class="idx-item">
      <label><input id="nc-webhook-enabled" type="checkbox"> <strong>Webhook générique</strong></label>
      <div class="actions">
        <label>URL <input id="nc-webhook-url" type="url" placeholder="https://…"></label>
        <label>En-tête secret (optionnel) <input id="nc-webhook-secret_header" type="password" autocomplete="off"></label>
      </div>
      <button type="button" class="outil" data-test-notif="webhook">Envoyer un test</button>
    </div>
    <p><button type="submit">Enregistrer les canaux</button></p>
    <p id="notif-channels-status" class="note" role="status"></p>
  </form>
  <form id="storage-form">
    <h3>Répertoires de téléchargement et catégories</h3>
    <p class="note">Tous les dossiers restent sous le même montage <code>/data</code> pour préserver les hardlinks. Aucun fichier existant n’est supprimé.</p>
    <label>DATA_ROOT <input id="storage-data-root" type="text" required></label>
    <div class="actions">
      <label>Dossier torrents <input id="storage-torrents-dir" type="text" required></label>
      <label>Dossier usenet <input id="storage-usenet-dir" type="text" required></label>
      <label>Dossier médias <input id="storage-media-dir" type="text" required></label>
    </div>
    <table class="idx-table">
      <thead><tr><th>Bibliothèque</th><th>Sous-dossier</th><th>Catégorie</th><th>Catégorie manuelle</th><th>Chemin /data</th></tr></thead>
      <tbody id="storage-libraries-body"></tbody>
    </table>
    <label><input id="storage-apply-live" type="checkbox" checked>Recréer les conteneurs si DATA_ROOT change et recâbler les services</label>
    <p><button type="submit">Appliquer les répertoires</button></p>
    <p id="storage-status" class="note" role="status"></p>
  </form>
  <form id="reverse-proxy-form">
    <h3>Export Reverse Proxy (HTTPS)</h3>
    <p class="note">Générez un fichier prêt à l’emploi pour exposer vos interfaces web derrière Caddy, Traefik, Nginx ou Tailscale Serve.</p>
    <div class="actions">
      <label>Domaine <input id="rp-domain" type="text" placeholder="media.exemple.fr" required></label>
      <label>Format
        <select id="rp-format">
          <option value="caddy">Caddyfile</option>
          <option value="traefik">Traefik (YAML)</option>
          <option value="nginx">Nginx</option>
          <option value="tailscale">Tailscale Serve</option>
        </select>
      </label>
    </div>
    <div class="actions">
      <button type="submit">Générer</button>
      <button type="button" class="outil" id="rp-copy" hidden>Copier</button>
      <button type="button" class="outil" id="rp-download" hidden>Télécharger</button>
    </div>
    <p id="rp-status" class="note" role="status"></p>
    <pre id="rp-output" class="rapport" hidden></pre>
  </form>
</section>'''

SCRIPT = r'''<script>
(()=>{
const $=id=>document.getElementById(id);
const nativeFetch=window.fetch.bind(window);
document.documentElement.dataset.theme='brand';

// Groupement propre des blocs Services / Ajouts / Dossiers generes par dashboard.py
const servicesTitle=$('services');
const servicesView=document.createElement('section');
servicesView.id='services-view';
if(servicesTitle){
  servicesTitle.parentNode.insertBefore(servicesView,servicesTitle);
  const toolbar=document.createElement('div');
  toolbar.className='pa-toolbar';
  toolbar.innerHTML='<input id="pa-service-search" class="pa-search" type="search" placeholder="Rechercher un service…" aria-label="Rechercher un service"><select id="pa-service-cat" aria-label="Filtrer par catégorie" style="max-width:12rem"><option value="all">Toutes catégories</option><option value="download">Téléchargement</option><option value="arr">Automatisation (*arr)</option><option value="media">Média</option><option value="ui">Interfaces</option><option value="vpn">VPN</option></select><div class="pa-pills" id="pa-service-filters"><button type="button" class="pa-pill active" data-filter="all">Tous</button><button type="button" class="pa-pill" data-filter="up">En marche</button><button type="button" class="pa-pill" data-filter="down">Arrêtés</button><button type="button" class="pa-pill" data-filter="upd">MAJ dispo</button><button type="button" class="pa-pill" data-filter="add">À ajouter</button></div><div class="actions" id="pa-batch-actions"><button type="button" class="outil" data-batch="start">Tout démarrer</button><button type="button" class="outil" data-batch="restart">Tout redémarrer</button><button type="button" class="outil" data-batch="stop">Tout arrêter</button></div><button type="button" class="upgrade js-upd-all" id="pa-btn-maj-all" hidden></button>';
  servicesView.append(servicesTitle,toolbar);
  let node=servicesView.nextSibling;
  while(node&&!(node.nodeType===1&&(node.id==='indexers'||node.id==='connections'||node.id==='mobile'||node.id==='maintenance'||node.id==='preferences'||node.tagName==='FOOTER'))){
    const next=node.nextSibling;
    servicesView.append(node);
    node=next;
  }
}

// Deplacement des outils existants dans les cartes Maintenance
const tools=document.querySelector('.outils'),report=$('rapport-doctor');
const btnDoc=$('btn-doctor');
if(btnDoc)$('doctor-slot').append(btnDoc);
if(tools)$('legacy-tools').append(tools);
if(report)$('doctor-slot').after(report);

// Routeur multi-vues cote client (#hash)
const VIEWS={
  overview:['overview'],
  services:['services-view'],
  indexers:['indexers'],
  connections:['connections'],
  veille:['veille'],
  mobile:['mobile'],
  maintenance:['maintenance'],
  preferences:['preferences']
};
let activeView='overview';
let indexersLoaded=false;
function showView(name){
  const target=VIEWS[name]?name:'overview';
  activeView=target;
  document.querySelectorAll('.console-nav a[data-view]').forEach(a=>{
    a.classList.toggle('active',a.dataset.view===target);
    if(a.dataset.view===target)a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  });
  Object.entries(VIEWS).forEach(([v,ids])=>{
    ids.forEach(id=>{const node=$(id);if(node)node.classList.toggle('pa-hidden',v!==target);});
  });
  if(target==='indexers'&&!indexersLoaded){loadIndexers();}
  if(target==='mobile'){loadMobile();}
  if(target==='preferences'&&!storageLoaded){loadStorage();loadGeneralSettings();}
  if(target==='connections'&&window.PlugArrMap&&typeof window.PlugArrMap.updateStatus==='function'){
    setTimeout(()=>window.dispatchEvent(new Event('resize')),40);
  }
}
window.addEventListener('hashchange',()=>{let mobileLoaded=false;
async function phoneShareRequest(url,body){
  const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/octet-stream'},body});
  const d=await r.json();
  if(!r.ok||d.error)throw new Error(d.error||'Envoi au téléphone impossible');
  return d;
}
async function loadMobile(){
  try{
    const d=await api('mobile');
    if(window.PlugArrRemote&&typeof window.PlugArrRemote.mountMobile==='function'){
      window.PlugArrRemote.mountMobile(d,{request:phoneShareRequest});
      if(!mobileLoaded){
        const sel=$('mobile-client');
        if(sel&&[...sel.options].some(o=>o.value==='dashboarr')){sel.value='dashboarr';sel.dispatchEvent(new Event('change'));}
      }
      mobileLoaded=true;
    }
  }catch(err){
    const h=$('mobile-help');if(h)h.textContent=err.message||'Impossible de charger les accès mobiles.';
  }
}
const mobileRefresh=$('mobile-refresh');
if(mobileRefresh)mobileRefresh.onclick=()=>loadMobile();

showView((location.hash||'#overview').slice(1));});
document.querySelectorAll('.console-nav a[data-view],.shortcut-card').forEach(a=>{
  a.addEventListener('click',()=>{
    const h=(a.getAttribute('href')||'').slice(1);
    if(VIEWS[h])showView(h);
  });
});

// Filtres de recherche, categorie et etat sur Services
let svcFilter='all',svcQuery='',svcCat='all';
function applyServiceFilters(){
  if(!servicesView)return;
  servicesView.querySelectorAll('.card').forEach(card=>{
    const isAdd=card.classList.contains('add');
    const dot=card.querySelector('.dot');
    const isUp=dot&&dot.classList.contains('up');
    const hasUpd=!!card.querySelector('button.upgrade');
    const cat=card.dataset.category||'';
    const text=(card.textContent||'').toLowerCase();
    const matchQuery=!svcQuery||text.includes(svcQuery);
    const matchCat=svcCat==='all'||isAdd||cat===svcCat;
    let matchFilter=true;
    if(svcFilter==='up')matchFilter=!isAdd&&isUp;
    else if(svcFilter==='down')matchFilter=!isAdd&&!isUp;
    else if(svcFilter==='upd')matchFilter=!isAdd&&hasUpd;
    else if(svcFilter==='add')matchFilter=isAdd;
    card.classList.toggle('pa-hidden',!(matchQuery&&matchCat&&matchFilter));
  });
}
const searchInput=$('pa-service-search');
if(searchInput)searchInput.addEventListener('input',e=>{svcQuery=(e.target.value||'').trim().toLowerCase();applyServiceFilters();});
const catSelect=$('pa-service-cat');
if(catSelect)catSelect.addEventListener('change',e=>{svcCat=e.target.value||'all';applyServiceFilters();});
document.querySelectorAll('#pa-service-filters .pa-pill').forEach(btn=>{
  btn.addEventListener('click',()=>{
    document.querySelectorAll('#pa-service-filters .pa-pill').forEach(b=>b.classList.toggle('active',b===btn));
    svcFilter=btn.dataset.filter||'all';
    applyServiceFilters();
  });
});
document.querySelectorAll('#pa-batch-actions [data-batch]').forEach(btn=>{
  btn.addEventListener('click',async()=>{
    const action=btn.dataset.batch;
    if((action==='stop'||action==='restart')&&!window.confirm('Appliquer « '+btn.textContent+' » à tous les services gérés ?'))return;
    btn.disabled=true;
    const status=$('outil-etat');
    try{
      const d=await api('action-all',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action})});
      if(status)status.textContent=d.message||d.error||'OK';
      window.dispatchEvent(new CustomEvent('plugarr:refresh-status'));
    }catch(err){if(status)status.textContent=err.message||'Erreur';}
    finally{btn.disabled=false;}
  });
});
async function runMaintAction(path,btn){
  btn.disabled=true;
  const status=$('outil-etat');
  if(status)status.textContent='En cours…';
  try{
    const d=await api(path,{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    if(status)status.textContent=d.message||d.error||(d.ok?'Terminé':'Échec');
  }catch(err){if(status)status.textContent=err.message||'Erreur';}
  finally{btn.disabled=false;}
}
const btnRewire=$('btn-rewire');
if(btnRewire)btnRewire.onclick=()=>runMaintAction('rewire',btnRewire);
const btnRepair=$('btn-doctor-repair');
if(btnRepair)btnRepair.onclick=()=>runMaintAction('doctor/repair',btnRepair);

// Intercepteur fetch existant + mise a jour des compteurs
window.fetch=async(input,options)=>{
  let o=options;
  if(input==='/api/update'&&o&&o.body){const body=JSON.parse(o.body);body.backup_first=$('backup-first').checked;o={...o,body:JSON.stringify(body)};}
  let r;
  try{r=await nativeFetch(input,o)}catch(e){if(input==='/api/status')window.PlugArrMap.updateStatus({engine_available:false});throw e;}
  if(input==='/api/status'&&r.ok)r.clone().json().then(d=>{
    const up=d.services.filter(s=>s.up).length,total=d.services.length;
    $('metric-services').textContent=d.engine_available===false?'Docker inaccessible':up+' / '+total;
    const sub=$('metric-services-sub');
    if(sub)sub.textContent=d.engine_available===false?'Vérifiez le service Docker':(up===total?'Tous les services sont en ligne':(total-up)+' service(s) arrêté(s)');
    const badge=$('nav-services-count');if(badge)badge.textContent=String(total);
    window.PlugArrMap.updateStatus(d);
    setTimeout(applyServiceFilters,20);
  }).catch(()=>window.PlugArrMap.updateStatus({engine_available:false}));
  if(input==='/api/status'&&!r.ok)window.PlugArrMap.updateStatus({engine_available:false});
  if(input==='/api/doctor'&&r.ok)r.clone().json().then(renderFindings).catch(()=>{});
  return r;
};

function renderFindings(d){
  const box=$('guided-doctor'),L=d.labels||{};box.replaceChildren();const f=d.findings||[];
  if(!f.length){const ok=document.createElement('p');ok.className='check-card';ok.textContent='✓ Aucun problème détecté par les contrôles.';box.append(ok);return}
  f.forEach(x=>{
    const card=document.createElement('div');card.className='check-card finding-'+x.severity;
    const title=document.createElement('strong');title.textContent=(L[x.severity]||x.severity)+' · '+x.title;card.append(title);
    [['finding',x.finding],['consequence',x.consequence]].forEach(([k,v])=>{
      const p=document.createElement('p');const b=document.createElement('b');b.textContent=(L[k]||k)+' : ';p.append(b,v);card.append(p);
    });
    if(x.evidence.length){
      const b=document.createElement('b');b.textContent=L.evidence||'evidence';
      const ul=document.createElement('ul');x.evidence.forEach(e=>{const li=document.createElement('li');li.textContent=e;ul.append(li)});
      card.append(b,ul);
    }
    const fix=document.createElement('p');const fb=document.createElement('b');fb.textContent=(L.fix||'fix')+' : ';fix.append(fb,x.fix);card.append(fix);
    if(x.repair){const rp=document.createElement('p');rp.className='note';rp.textContent=(L.repair||'repair')+' : '+x.repair.label+(x.kind==='link'?' (section Connexions, ou plugarr doctor --repair)':' (plugarr doctor --repair)');card.append(rp)}
    box.append(card);
  });
}

const api=async(path,body)=>{const r=await fetch('/api/'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const d=await r.json();if(!r.ok||d.error)throw new Error(d.error||'Opération impossible');return d};

let loadedSettings=false,historyEvents=[],historyFilter='all';
function renderHistory(){
  const ul=$('history');if(!ul)return;ul.replaceChildren();
  const rows=historyEvents.slice(-50).reverse().filter(e=>historyFilter==='all'||(historyFilter==='ok'?e.ok:!e.ok));
  if(!rows.length){const li=document.createElement('li');li.innerHTML='<small>Aucune intervention pour ce filtre.</small>';ul.append(li);return}
  rows.forEach(e=>{
    const li=document.createElement('li');
    const left=document.createElement('span');left.textContent=(e.action||'')+' '+((e.service||'').trim());
    const right=document.createElement('span');right.style.display='inline-flex';right.style.gap='10px';right.style.alignItems='center';
    const dt=document.createElement('small');dt.textContent=new Date(e.at).toLocaleString();
    const tag=document.createElement('span');tag.className='hist-tag '+(e.ok?'ok':'warn');tag.textContent=e.ok?'Réussi':'À vérifier';
    right.append(dt,tag);li.append(left,right);ul.append(li);
  });
}
document.querySelectorAll('#history-filters .pa-pill').forEach(btn=>{
  btn.addEventListener('click',()=>{
    document.querySelectorAll('#history-filters .pa-pill').forEach(b=>b.classList.toggle('active',b===btn));
    historyFilter=btn.dataset.filter||'all';renderHistory();
  });
});

async function loadBackups(){
  const box=$('backup-archives');if(!box)return;
  try{
    const d=await api('backups');
    const list=(d.archives||[]).slice(0,5);
    box.replaceChildren();
    if(!list.length)return;
    const h=el('small','Dernières sauvegardes téléchargeables :');
    h.style.color='var(--muted)';box.append(h);
    list.forEach(a=>{
      const row=document.createElement('div');
      row.style.cssText='display:flex;align-items:center;justify-content:space-between;gap:8px;padding:6px 10px;border:1px solid var(--line);border-radius:8px;background:var(--canvas);font-size:.82rem';
      const meta=el('span',a.name+' ('+a.mega+' Mo)');
      meta.style.cssText='overflow-wrap:anywhere;min-width:0';
      const btns=document.createElement('span');
      btns.style.cssText='display:inline-flex;gap:6px;flex:none';
      const link=document.createElement('a');
      link.className='upd-btn';
      link.href=a.download_url;
      link.download=a.name;
      link.textContent='Télécharger';
      const rst=document.createElement('button');
      rst.type='button';
      rst.className='upd-btn';
      rst.textContent='Restaurer';
      rst.onclick=()=>window.dispatchEvent(new CustomEvent('plugarr:open-restore',{detail:{filename:a.name}}));
      btns.append(link,rst);
      row.append(meta,btns);
      box.append(row);
    });
  }catch(_e){}
}
const btnRestoreUpload=$('btn-restore-upload');
if(btnRestoreUpload)btnRestoreUpload.onclick=()=>{
  const inp=$('restore-upload-file');
  const file=inp&&inp.files&&inp.files[0];
  if(!file)return;
  window.dispatchEvent(new CustomEvent('plugarr:open-restore',{detail:{file}}));
};
window.addEventListener('plugarr:backups-updated',loadBackups);

async function refresh(){
  try{
    const d=await api('maintenance');
    $('metric-backup').textContent=d.last_backup?new Date(d.last_backup).toLocaleString():'Aucune enregistrée';
    historyEvents=d.events||[];renderHistory();
    loadBackups();
    $('alerts').replaceChildren();
    Object.entries(d.alerts).filter(([k,v])=>v.active&&d.notifications[k.split(':')[0]]).forEach(([k,a])=>{
      const p=document.createElement('p');p.textContent='⚠ '+a.title+(k==='backup'&&d.last_backup_error?' — '+d.last_backup_error:'');$('alerts').append(p);
    });
    if(!loadedSettings){
      ['enabled','days','hour','keep'].forEach(k=>{const el=$('schedule-'+k);if(k==='enabled')el.checked=d.schedule[k];else el.value=d.schedule[k]});
      ['services','backup','vpn','disk'].forEach(k=>{const el=$('notify-'+k);if(el&&k in d.notifications)el.checked=!!d.notifications[k]});
      if($('disk-threshold-gb')&&d.notifications.disk_threshold_gb)$('disk-threshold-gb').value=d.notifications.disk_threshold_gb;
      if($('disk-threshold-pct')&&d.notifications.disk_threshold_pct)$('disk-threshold-pct').value=d.notifications.disk_threshold_pct;
      const ch=d.notification_channels||{};
      ['discord','telegram','ntfy','gotify','webhook'].forEach(p=>{
        const c=ch[p]||{};
        const en=$('nc-'+p+'-enabled');if(en)en.checked=!!c.enabled;
        Object.entries(c).forEach(([k,v])=>{
          if(k==='enabled'||k.startsWith('has_'))return;
          const inp=$('nc-'+p+'-'+k);
          if(inp&&typeof v==='string'&&v)inp.value=v;
        });
      });
      loadedSettings=true;
    }
  }catch(e){$('settings-status').textContent=e.message}
}
$('schedule-form').onsubmit=async e=>{
  e.preventDefault();
  try{
    await api('maintenance',{schedule:{enabled:$('schedule-enabled').checked,days:+$('schedule-days').value,hour:+$('schedule-hour').value,keep:+$('schedule-keep').value},notifications:{services:$('notify-services').checked,backup:$('notify-backup').checked,vpn:$('notify-vpn').checked,disk:$('notify-disk').checked,disk_threshold_gb:+$('disk-threshold-gb').value,disk_threshold_pct:+$('disk-threshold-pct').value}});
    $('settings-status').textContent='Préférences enregistrées.';
  }catch(err){$('settings-status').textContent=err.message}
};
function readChannelForm(p){
  const map={
    discord:['webhook_url'],
    telegram:['bot_token','chat_id'],
    ntfy:['url','topic','token'],
    gotify:['url','token'],
    webhook:['url','secret_header']
  };
  const cfg={enabled:!!($('nc-'+p+'-enabled')&&$('nc-'+p+'-enabled').checked)};
  (map[p]||[]).forEach(f=>{const inp=$('nc-'+p+'-'+f);if(inp)cfg[f]=inp.value||'';});
  return cfg;
}
const ncForm=$('notif-channels-form');
if(ncForm)ncForm.onsubmit=async e=>{
  e.preventDefault();
  const channels={};
  ['discord','telegram','ntfy','gotify','webhook'].forEach(p=>{channels[p]=readChannelForm(p);});
  try{
    await api('maintenance',{channels});
    $('notif-channels-status').textContent='Canaux enregistrés.';
  }catch(err){$('notif-channels-status').textContent=err.message;}
};
document.querySelectorAll('[data-test-notif]').forEach(btn=>{
  btn.onclick=async()=>{
    const p=btn.dataset.testNotif;
    btn.disabled=true;
    $('notif-channels-status').textContent='Envoi du test ('+p+')…';
    try{
      const d=await api('notifications/test',{provider:p,config:readChannelForm(p)});
      $('notif-channels-status').textContent=d.message||d.error||(d.ok?'OK':'Échec');
    }catch(err){$('notif-channels-status').textContent=err.message;}
    finally{btn.disabled=false;}
  };
});

async function loadGeneralSettings(){
  try{
    const d=await api('settings/general');
    const ui=$('gs-ui-language');if(ui)ui.value=d.ui_language||'fr';
    const langSel=$('gs-language');
    if(langSel){
      langSel.replaceChildren();
      (d.languages||[]).forEach(l=>{const o=document.createElement('option');o.value=l.code;o.textContent=l.label;langSel.append(o);});
      langSel.value=d.language||'en';
    }
    const qbtWrap=$('gs-qbt-ui-wrap');if(qbtWrap)qbtWrap.hidden=!d.has_qbittorrent;
    const qbt=$('gs-qbt-ui');if(qbt)qbt.value=d.qbittorrent_ui||'';
    const gpuWrap=$('gs-gpu-wrap');if(gpuWrap)gpuWrap.hidden=!d.has_media_transcoder;
    const gpu=$('gs-gpu-accel');if(gpu)gpu.value=d.gpu_accel||'';
    const hint=$('gs-gpu-hint');
    if(hint&&d.gpu_hints){
      const parts=[];
      if(d.gpu_hints.dri)parts.push('/dev/dri détecté');
      if(d.gpu_hints.nvidia)parts.push('nvidia-smi détecté');
      hint.textContent=parts.length?'Matériel détecté : '+parts.join(', '):'Aucun périphérique GPU détecté automatiquement sur cet hôte.';
    }
  }catch(_e){}
}
const gsForm=$('general-settings-form');
if(gsForm)gsForm.onsubmit=async e=>{
  e.preventDefault();
  const payload={
    ui_language:$('gs-ui-language').value,
    language:$('gs-language').value,
    qbittorrent_ui:$('gs-qbt-ui').value,
    gpu_accel:$('gs-gpu-accel').value,
    apply_live:$('gs-apply-live').checked
  };
  const pw=$('gs-admin-password').value;
  if(pw)payload.admin_password=pw;
  try{
    const d=await api('settings/general',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    $('gs-admin-password').value='';
    $('gs-status').textContent=d.message||'Paramètres enregistrés.';
  }catch(err){$('gs-status').textContent=err.message;}
};

const rpForm=$('reverse-proxy-form');
let rpLast={content:'',filename:''};
if(rpForm){
  rpForm.onsubmit=async e=>{
    e.preventDefault();
    const dom=($('rp-domain').value||'').trim();
    const fmt=$('rp-format').value;
    try{
      const d=await api('reverse-proxy?format='+encodeURIComponent(fmt)+'&domain='+encodeURIComponent(dom));
      rpLast={content:d.content||'',filename:d.filename||'proxy.conf'};
      const out=$('rp-output');out.textContent=rpLast.content;out.hidden=false;
      $('rp-copy').hidden=false;$('rp-download').hidden=false;
      $('rp-status').textContent=d.services.length+' service(s) exporté(s) ('+rpLast.filename+').';
    }catch(err){$('rp-status').textContent=err.message;}
  };
  $('rp-copy').onclick=()=>{if(rpLast.content)navigator.clipboard.writeText(rpLast.content).then(()=>{$('rp-status').textContent='Copié !';});};
  $('rp-download').onclick=()=>{
    if(!rpLast.content)return;
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([rpLast.content],{type:'text/plain;charset=utf-8'}));
    a.download=rpLast.filename;a.click();
  };
}
const graph=()=>window.PlugArrMap.load(api,refresh);
$('check-self').onclick=async()=>{
  const button=$('check-self');button.disabled=true;$('self-status').textContent='Recherche…';
  try{
    const d=await api('self-update');
    $('self-status').textContent='Installée : '+d.current+' · GitHub : '+d.latest+(d.available?' · Mise à jour disponible.':' · À jour.');
    $('release-notes').textContent=d.notes||'';$('release-notes').hidden=!d.notes;
    $('install-self').hidden=!(d.available&&d.verified_asset);
  }catch(e){$('self-status').textContent=e.message}finally{button.disabled=false}
};
$('install-self').onclick=async()=>{
  const b=$('install-self');b.disabled=true;
  try{const d=await api('self-update',{});$('self-status').textContent=d.message}catch(e){$('self-status').textContent=e.message}finally{b.disabled=false}
};

const nb=(x,d)=>x.toLocaleString('fr-FR',{minimumFractionDigits:d,maximumFractionDigits:d});
const debit=o=>o==null?'non mesuré':o<1024?o+' o/s':o<1048576?nb(o/1024,0)+' Ko/s':nb(o/1048576,1)+' Mo/s';
const taille=o=>o>=1099511627776?nb(o/1099511627776,2)+' To':nb(o/1073741824,1)+' Go';
const octets=o=>o<1048576?nb(o/1024,0)+' Ko':o<1073741824?nb(o/1048576,0)+' Mo':nb(o/1073741824,2)+' Go';
const el=(tag,text)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;return e};
function fillVpnPill(node,prefix,v){
  if(!node)return;
  node.hidden=v==null;
  node.classList.toggle('is-ok',Boolean(v&&v.ok));
  node.classList.toggle('is-err',Boolean(v&&!v.ok));
  node.replaceChildren();
  if(v==null)return;
  const loc=[v.ville,v.pays].filter(Boolean).join(', ');
  const org=v.operateur||'';
  const dot=el('span');dot.className='vpn-dot';
  node.append(dot,el('strong',prefix+(v.ok?'protégé':'à vérifier')));
  if(v.ok){
    const ip=el('span',v.ip||'IP inconnue');ip.className='vpn-ip';
    node.append(ip);
    const meta=[loc,org].filter(Boolean).join(' · ');
    if(meta){const m=el('span',meta);m.className='vpn-loc';node.append(m);}
  }else{
    const d=el('span',v.detail||'Tunnel injoignable');d.className='vpn-loc';
    node.append(d);
  }
}
function renderVpn(v){
  const loc=v?[v.ville,v.pays].filter(Boolean).join(', '):'';
  const org=v&&v.operateur?v.operateur:'';
  const side=$('sidebar-vpn');
  if(side){
    side.hidden=v==null;
    side.classList.toggle('is-ok',Boolean(v&&v.ok));
    side.classList.toggle('is-err',Boolean(v&&!v.ok));
    side.replaceChildren();
    if(v!=null){
      const head=el('div');head.className='vpn-head';
      const dot=el('span');dot.className='vpn-dot';
      head.append(dot,el('span',v.ok?'VPN protégé':'VPN à vérifier'));
      side.append(head);
      if(v.ok&&v.ip){const ip=el('span',v.ip);ip.className='vpn-ip';side.append(ip);}
      const meta=v.ok?[loc,org].filter(Boolean).join(' · '):(v.detail||'Tunnel injoignable');
      if(meta){const m=el('span',meta);m.className='vpn-loc';side.append(m);}
    }
  }
  const veilleVpn=$('veille-vpn');
  if(veilleVpn){
    veilleVpn.replaceChildren();
    if(v==null){
      veilleVpn.textContent='Aucun VPN configuré : les téléchargements sortent par votre propre adresse.';
    }else{
      const dot=el('span');dot.className='vpn-dot '+(v.ok?'ok':'err');
      veilleVpn.append(dot,el('span',' '+(v.ok?'VPN protégé · '+[v.ip,loc,org].filter(Boolean).join(' · '):'Non vérifiée : '+(v.detail||'Tunnel injoignable'))));
    }
  }
  const vpnSub=$('metric-vpn-sub');
  if(vpnSub){
    vpnSub.replaceChildren();
    if(v==null){
      vpnSub.textContent='Sans VPN';
    }else if(v.ok){
      const dot=el('span');dot.className='vpn-dot ok';
      vpnSub.append(dot,el('span',' VPN protégé · '+[v.ip,loc].filter(Boolean).join(' · ')));
    }else{
      const dot=el('span');dot.className='vpn-dot err';
      vpnSub.append(dot,el('span',' VPN à vérifier'+(v.detail?' · '+v.detail:'')));
    }
  }
  fillVpnPill($('gluetun-live-vpn'),'VPN ',v);
  fillVpnPill($('map-vpn-banner'),'Tunnel VPN ',v);
}
let veilleEnCours=false;
async function veille(){
  if(document.hidden||veilleEnCours)return;veilleEnCours=true;
  try{
    const d=await api('veille');
    $('veille-debits').replaceChildren(...(d.debits.length?d.debits.map(c=>{const m=el('div');m.className='metric';m.append(c.name,el('strong',c.ok?'↓ '+debit(c.down)+(c.up==null?'':' · ↑ '+debit(c.up)):'Injoignable'),el('small',c.detail));return m}):[el('p','Aucun client de téléchargement installé.')]));
    const totalDown=d.debits.reduce((s,c)=>s+(c.ok&&typeof c.down==='number'?c.down:0),0);
    const bw=$('metric-bandwidth');if(bw)bw.textContent='↓ '+debit(totalDown);
    renderVpn(d.vpn);
    $('veille-disques').replaceChildren(...d.disques.map(g=>{
      const b=el('div');b.className='veille-disque';
      const bar=el('div');bar.className='veille-bar';const fill=el('i');fill.style.width=Math.min(100,Math.max(0,g.utilise_pct))+'%';
      if(g.utilise_pct>=90)fill.className='err';else if(g.utilise_pct>=80)fill.className='warn';
      bar.append(fill);
      const noms=g.dossiers.length>4?g.dossiers.slice(0,4).join(', ')+' et '+(g.dossiers.length-4)+' autres':g.dossiers.join(', ');
      b.append(el('strong',taille(g.libre)+' libres sur '+taille(g.total)+' ('+nb(g.utilise_pct,1)+' % utilisés)'),bar,el('small',g.chemin+' · '+noms));
      return b;
    }));
    if(d.disques&&d.disques[0]){const ds=$('metric-disk-sub');if(ds)ds.textContent=taille(d.disques[0].libre)+' libres ('+nb(100-d.disques[0].utilise_pct,0)+' %)'}
    const cs=d.conteneurs||[];$('veille-conteneurs-bloc').hidden=cs.length===0;
    $('veille-conteneurs').tBodies[0].replaceChildren(...cs.map(c=>{
      const r=el('tr');const alerte=c.oom||c.statut!=='running'||c.redemarrages>2;
      const etat=[c.statut,c.sante,c.oom?'arrêté faute de mémoire':'',c.statut!=='running'&&c.code?'code '+c.code:''].filter(Boolean).join(' · ');
      r.append(el('td',c.service),el('td',etat),el('td',c.cpu_pct==null?'—':nb(c.cpu_pct,1)+' %'),el('td',c.memoire==null?'—':octets(c.memoire)+(c.memoire_max?' sur '+octets(c.memoire_max):'')),el('td',c.redemarrages==null?'—':String(c.redemarrages)));
      if(alerte)r.className='veille-alerte';return r;
    }));
    $('veille-etat').textContent='Relevé à '+new Date().toLocaleTimeString();
  }catch(e){$('veille-etat').textContent='Veille indisponible : '+e.message}finally{veilleEnCours=false}
}

let idxDownloadClients=[];
function renderConfiguredIndexers(rows,clients){
  if(Array.isArray(clients))idxDownloadClients=clients;
  const box=$('idx-configured');if(!box)return;
  const badge=$('nav-indexers-count');
  if(badge)badge.textContent=String((rows||[]).length);
  box.replaceChildren();
  if(!rows||!rows.length){
    const p=el('p','Aucun indexeur configuré dans Prowlarr.');p.className='note';box.append(p);return;
  }
  const showRouting=idxDownloadClients.length>=2;
  const tbl=el('table');tbl.className='idx-table';
  const thead=el('thead'),hr=el('tr');
  (showRouting?['Nom','Protocole','Client','État']:['Nom','Protocole','État']).forEach(h=>hr.append(el('th',h)));
  thead.append(hr);tbl.append(thead);
  const tbody=el('tbody');
  rows.forEach(r=>{
    const tr=el('tr');
    const st=el('span',r.enable?'Actif':'Désactivé');st.className='idx-tag '+(r.enable?'ok':'warn');
    const tdSt=el('td');tdSt.append(st);
    tr.append(el('td',r.name||'?'),el('td',r.protocol||'—'));
    if(showRouting){
      const tdCli=el('td');
      const sel=document.createElement('select');
      const optAuto=document.createElement('option');optAuto.value='0';optAuto.textContent='Automatique';sel.append(optAuto);
      idxDownloadClients.filter(c=>!r.protocol||!c.protocol||c.protocol.toLowerCase()===r.protocol.toLowerCase()).forEach(c=>{
        const o=document.createElement('option');o.value=String(c.id);o.textContent=c.name;sel.append(o);
      });
      sel.value=String(r.download_client_id||0);
      sel.onchange=async()=>{
        sel.disabled=true;
        try{
          await api('indexers/download-client',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({indexer_id:r.id,download_client_id:+sel.value})});
        }catch(err){alert(err.message||'Erreur');}
        finally{sel.disabled=false;}
      };
      tdCli.append(sel);
      tr.append(tdCli);
    }
    tr.append(tdSt);
    tbody.append(tr);
  });
  tbl.append(tbody);box.append(tbl);
}

function setIndexersControlsEnabled(enabled){
  ['idx-query','idx-search-btn','idx-backup-file','idx-backup-btn'].forEach(id=>{
    const node=$(id);if(node)node.disabled=!enabled;
  });
}

async function loadIndexers(){
  indexersLoaded=true;
  const banner=$('idx-banner');
  try{
    const d=await api('indexers');
    if(!d.available){
      banner.textContent='Prowlarr n’est pas installé dans cette stack.';
      banner.hidden=false;
      setIndexersControlsEnabled(false);
      renderConfiguredIndexers([]);
      return;
    }
    if(!d.reachable){
      banner.textContent='Prowlarr est injoignable : '+(d.error||'erreur inconnue');
      banner.hidden=false;
      setIndexersControlsEnabled(false);
      renderConfiguredIndexers([]);
      return;
    }
    banner.hidden=true;
    setIndexersControlsEnabled(true);
    renderConfiguredIndexers(d.configured||[],d.download_clients||[]);
  }catch(err){
    banner.textContent=err.message||'Impossible de lire Prowlarr.';
    banner.hidden=false;
    setIndexersControlsEnabled(false);
  }
}

const idxRefresh=$('idx-refresh');
if(idxRefresh)idxRefresh.onclick=()=>loadIndexers();

const idxSearchForm=$('idx-search-form');
if(idxSearchForm)idxSearchForm.onsubmit=async e=>{
  e.preventDefault();
  const q=($('idx-query').value||'').trim();
  const status=$('idx-search-status'),list=$('idx-results');
  if(q.length<2){status.textContent='Saisissez au moins deux caractères.';return;}
  $('idx-search-btn').disabled=true;status.textContent='Recherche dans Prowlarr…';list.replaceChildren();
  try{
    const d=await api('indexers/search',{query:q});
    const results=d.results||[];
    status.textContent=results.length+' résultat(s). Cliquez sur un indexeur pour saisir vos identifiants.';
    results.forEach(item=>{
      const card=el('div');card.className='idx-item';
      const head=el('div');head.className='idx-item-head';
      const title=el('strong',item.name);
      const tag=el('span',(item.privacy||'')+' · '+(item.protocol||''));tag.className='idx-tag';
      const left=el('span');left.append(title,tag);
      const openBtn=el('button','Configurer');openBtn.type='button';
      head.append(left,openBtn);card.append(head);
      if(item.description){const desc=el('p',item.description);desc.className='note';card.append(desc);}
      const form=el('form');form.className='idx-form';form.hidden=true;
      const inputs={};
      (item.fields||[]).forEach(f=>{
        const lbl=el('label',f.label||f.name);
        const inp=el('input');inp.type=f.secret?'password':'text';inp.autocomplete='off';inp.spellcheck=false;
        if(f.prefill)inp.value=f.prefill;
        lbl.append(inp);form.append(lbl);inputs[f.name]=inp;
      });
      if(item.mirrors&&item.mirrors.length>1){
        const mh=el('small','Miroirs connus : '+item.mirrors.join(' · '));mh.className='note';form.append(mh);
      }
      const submit=el('button','Ajouter et valider');submit.type='submit';
      const msg=el('p');msg.className='note';msg.hidden=true;
      form.append(submit,msg);
      openBtn.onclick=()=>{form.hidden=!form.hidden;};
      form.onsubmit=async ev=>{
        ev.preventDefault();submit.disabled=true;msg.hidden=false;msg.textContent='Validation par Prowlarr…';
        const values={};
        Object.entries(inputs).forEach(([k,inp])=>{values[k]=inp.value;});
        try{
          const res=await api('indexers/add',{key:item.key,values});
          msg.textContent=(res.ok?'✓ ':'× ')+(res.message||'');
          if(res.configured)renderConfiguredIndexers(res.configured);
          if(res.ok)refresh();
        }catch(err){
          msg.textContent='× '+err.message;
        }finally{submit.disabled=false;}
      };
      card.append(form);list.append(card);
    });
  }catch(err){
    status.textContent=err.message||'Recherche impossible.';
  }finally{$('idx-search-btn').disabled=false;}
};

const idxBackupBtn=$('idx-backup-btn');
if(idxBackupBtn)idxBackupBtn.onclick=async()=>{
  const fileInput=$('idx-backup-file'),status=$('idx-backup-status'),preview=$('idx-backup-preview');
  const file=fileInput&&fileInput.files&&fileInput.files[0];
  if(!file){status.textContent='Sélectionnez d’abord un fichier .zip ou prowlarr.db.';return;}
  idxBackupBtn.disabled=true;status.textContent='Analyse de la sauvegarde…';preview.replaceChildren();
  try{
    const r=await fetch('/api/indexers/backup',{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file});
    const d=await r.json();
    if(!r.ok||d.error)throw new Error(d.error||'Analyse impossible');
    const rows=d.indexers||[];
    const importables=rows.filter(x=>x.key);
    status.textContent='Source : '+d.source+' · '+rows.length+' indexeur(s), '+importables.length+' importable(s).';
    if(!rows.length)return;
    const tbl=el('table');tbl.className='idx-table';
    const thead=el('thead'),hr=el('tr');
    ['Nom','Définition','Statut','Action'].forEach(h=>hr.append(el('th',h)));
    thead.append(hr);tbl.append(thead);
    const tbody=el('tbody');
    const buttons=[];
    async function runImport(row,btn,cell){
      btn.disabled=true;cell.textContent='Import…';
      try{
        const res=await api('indexers/backup/import',{key:row.key});
        cell.textContent=(res.ok?'✓ ':'× ')+(res.message||'');
        if(res.configured)renderConfiguredIndexers(res.configured);
        if(res.ok){row.key=null;refresh();}
      }catch(err){
        cell.textContent='× '+err.message;btn.disabled=false;
      }
    }
    rows.forEach(row=>{
      const tr=el('tr');
      const tdAct=el('td');
      if(row.key){
        const btn=el('button','Importer');btn.type='button';
        btn.onclick=()=>runImport(row,btn,tdAct);
        tdAct.append(btn);buttons.push([row,btn,tdAct]);
      }else{
        tdAct.textContent='—';
      }
      tr.append(el('td',row.name||'?'),el('td',row.definition||'—'),el('td',row.status||'—'),tdAct);
      tbody.append(tr);
    });
    tbl.append(tbody);
    if(buttons.length>1){
      const allBtn=el('button','Importer tous les importables ('+buttons.length+')');allBtn.type='button';
      allBtn.onclick=async()=>{
        allBtn.disabled=true;
        for(const [row,btn,cell] of buttons){if(row.key)await runImport(row,btn,cell);}
      };
      preview.append(allBtn);
    }
    preview.append(tbl);
  }catch(err){
    status.textContent=err.message||'Analyse impossible.';
  }finally{idxBackupBtn.disabled=false;}
};

let storageLoaded=false;
let storageSnapshot=null;
function renderStorage(snap){
  storageSnapshot=snap;
  const dr=$('storage-data-root'),td=$('storage-torrents-dir'),ud=$('storage-usenet-dir'),md=$('storage-media-dir');
  if(!dr||!td||!ud||!md)return;
  dr.value=snap.data_root||'';
  td.value=(snap.storage&&snap.storage.torrents_dir)||'torrents';
  ud.value=(snap.storage&&snap.storage.usenet_dir)||'usenet';
  md.value=(snap.storage&&snap.storage.media_dir)||'media';
  const body=$('storage-libraries-body');
  if(!body)return;
  body.replaceChildren();
  (snap.libraries||[]).forEach(lib=>{
    const tr=el('tr');
    const inSub=el('input');inSub.type='text';inSub.value=lib.subdir||lib.id;inSub.dataset.field='subdir';inSub.dataset.lib=lib.id;
    const inCat=el('input');inCat.type='text';inCat.value=lib.category||lib.subdir||lib.id;inCat.dataset.field='category';inCat.dataset.lib=lib.id;
    const inMan=el('input');inMan.type='text';inMan.value=lib.manual_category||'';inMan.dataset.field='manual_category';inMan.dataset.lib=lib.id;inMan.disabled=!lib.media;
    const tdSub=el('td');tdSub.append(inSub);
    const tdCat=el('td');tdCat.append(inCat);
    const tdMan=el('td');tdMan.append(inMan);
    tr.append(el('td',lib.nom||lib.id),tdSub,tdCat,tdMan,el('td',lib.torrents||''));
    body.append(tr);
  });
}
async function loadStorage(){
  storageLoaded=true;
  const status=$('storage-status');
  try{
    const d=await api('storage');
    renderStorage(d);
    if(status)status.textContent='';
  }catch(err){
    if(status)status.textContent=err.message||'Impossible de lire la configuration stockage.';
  }
}
const storageForm=$('storage-form');
if(storageForm)storageForm.onsubmit=async e=>{
  e.preventDefault();
  const status=$('storage-status');
  const libraries={};
  storageForm.querySelectorAll('tbody input[data-lib]').forEach(inp=>{
    const id=inp.dataset.lib,field=inp.dataset.field;
    if(!libraries[id])libraries[id]={subdir:'',category:'',manual_category:''};
    libraries[id][field]=(inp.value||'').trim();
  });
  const applyLive=$('storage-apply-live')?$('storage-apply-live').checked:true;
  if(status)status.textContent='Application en cours…';
  try{
    const res=await api('storage',{
      data_root:($('storage-data-root').value||'').trim(),
      storage:{
        torrents_dir:($('storage-torrents-dir').value||'').trim(),
        usenet_dir:($('storage-usenet-dir').value||'').trim(),
        media_dir:($('storage-media-dir').value||'').trim(),
        libraries
      },
      rewire:applyLive,
      recreate_containers:applyLive
    });
    if(res.snapshot)renderStorage(res.snapshot);
    const warn=res.warnings&&res.warnings.length?' · Avertissements : '+res.warnings.join(' | '):'';
    if(status)status.textContent='Enregistré ('+(res.created_dirs||[]).length+' dossier(s) créé(s))'+warn;
  }catch(err){
    if(status)status.textContent='× '+(err.message||'Échec');
  }
};

let mobileLoaded=false;
async function phoneShareRequest(url,body){
  const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/octet-stream'},body});
  const d=await r.json();
  if(!r.ok||d.error)throw new Error(d.error||'Envoi au téléphone impossible');
  return d;
}
async function loadMobile(){
  try{
    const d=await api('mobile');
    if(window.PlugArrRemote&&typeof window.PlugArrRemote.mountMobile==='function'){
      window.PlugArrRemote.mountMobile(d,{request:phoneShareRequest});
      if(!mobileLoaded){
        const sel=$('mobile-client');
        if(sel&&[...sel.options].some(o=>o.value==='dashboarr')){sel.value='dashboarr';sel.dispatchEvent(new Event('change'));}
      }
      mobileLoaded=true;
    }
  }catch(err){
    const h=$('mobile-help');if(h)h.textContent=err.message||'Impossible de charger les accès mobiles.';
  }
}
const mobileRefresh=$('mobile-refresh');
if(mobileRefresh)mobileRefresh.onclick=()=>loadMobile();

showView((location.hash||'#overview').slice(1));
refresh();graph();veille();setInterval(refresh,15000);setInterval(veille,5000);document.addEventListener('visibilitychange',veille);api('status').catch(()=>{});
})();
</script>'''


def enhance(page):
    page = page.replace('<html ', '<html data-theme="brand" ', 1)
    page = page.replace('</head>', STYLE + ADMIN_REDESIGN + connection_map.STYLE + '</head>')
    page = page.replace('<div class="wrap">', '<div class="wrap">' + MARKUP, 1)
    page = page.replace('</header>', '</header>' + OVERVIEW + VEILLE, 1)
    page = page.replace('  <h2>Services</h2>', '  <h2 id="services">Services</h2>')
    page = page.replace('  <footer>', PANELS + '  <footer>')
    return page.replace('</body>', connection_map.script() + SCRIPT + '</body>')
