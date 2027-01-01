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
/* Barre de filtres et vue Services */
#services-view{display:grid;gap:16px}
.svc-header{display:flex;align-items:flex-end;justify-content:space-between;gap:14px 20px;flex-wrap:wrap}
#services-view h2#services{margin:0;font-size:1.35rem;font-weight:740;letter-spacing:-.025em;color:var(--text);text-transform:none}
.svc-sub{margin:4px 0 0;color:var(--muted);font-size:.88rem}
.svc-tabs{
  display:flex;gap:6px;flex-wrap:wrap;padding:5px;
  background:var(--rail);border:1px solid var(--line);border-radius:12px;
}
.svc-tab{
  display:inline-flex;align-items:center;gap:8px;min-height:36px;padding:7px 14px;
  border:1px solid transparent;border-radius:8px;background:transparent;
  color:var(--muted);font-size:.84rem;font-weight:600;cursor:pointer;
  transition:background .15s,color .15s,border-color .15s;
}
.svc-tab:hover{color:var(--text);background:rgba(255,255,255,.04)}
.svc-tab.active{background:rgba(139,54,201,.18);color:#f5edff;border-color:rgba(168,95,213,.42)}
.svc-tab-count{
  font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:.72rem;
  padding:1px 7px;border-radius:999px;background:var(--canvas);border:1px solid var(--line-strong);color:var(--muted);
}
.svc-tab.active .svc-tab-count{background:rgba(139,54,201,.32);border-color:rgba(168,95,213,.45);color:#f5edff}
.svc-pane{display:grid;gap:14px}
.svc-pane[hidden]{display:none!important}
.pa-toolbar{
  display:flex;align-items:center;justify-content:space-between;gap:10px 12px;flex-wrap:wrap;
  padding:12px 14px;background:var(--panel);border:1px solid var(--line);border-radius:13px;
}
.pa-search{
  flex:1 1 210px;max-width:320px;min-height:38px;padding:7px 12px;
  background:var(--canvas);border:1px solid var(--line-strong);border-radius:9px;
  color:var(--text);font:inherit;font-size:.86rem;outline:none;
}
.pa-search:focus{border-color:#9333ea;box-shadow:0 0 0 3px rgba(139,54,201,.18)}
#pa-service-cat{
  min-height:38px;padding:7px 11px;background:var(--canvas);border:1px solid var(--line-strong);
  border-radius:9px;color:var(--text);font:inherit;font-size:.84rem;
}
.pa-pills{display:flex;gap:6px;flex-wrap:wrap}
.pa-pill{
  min-height:34px;padding:5px 12px;border-radius:999px;font-size:.8rem;font-weight:600;
  background:var(--canvas);border:1px solid var(--line);color:var(--muted);cursor:pointer;
  transition:border-color .15s,color .15s,background .15s;
}
.pa-pill:hover{color:var(--text);border-color:var(--line-strong)}
.pa-pill.active{background:rgba(139,54,201,.2);border-color:rgba(168,95,213,.48);color:#f5edff}
#pa-batch-actions{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
#pa-batch-actions button.outil{
  min-height:34px;padding:5px 11px;border-radius:8px;font-size:.78rem;font-weight:600;
  background:var(--panel);border:1px solid var(--line-strong);color:var(--text);cursor:pointer;
}
#pa-batch-actions button.outil:hover:not(:disabled){border-color:#a85fd5;background:#191c2b}
#pa-btn-maj-all{
  min-height:34px;padding:6px 13px;border-radius:8px;font-size:.8rem;font-weight:650;
  background:var(--brand-grad);color:#fff;border:0;cursor:pointer;
}
/* Cartes Services soignees */
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.card,.grid,.row,.v{min-width:0}
.card{
  padding:18px 20px;border:1px solid var(--line);border-radius:14px;
  background:var(--panel);box-shadow:none;align-self:start;
  border-left:3px solid var(--accent,var(--line-strong));
  display:flex;flex-direction:column;gap:10px;
  transition:border-color .15s,background .15s;
}
.card:hover{border-color:var(--line-strong);border-left-color:var(--accent,var(--brand-purple));background:#151825}
.card .title{display:flex;align-items:center;gap:12px;text-decoration:none;color:var(--text)}
.card .title>span:last-child{min-width:0;display:grid;gap:2px;flex:1}
.card .title strong{line-height:1.28;font-size:1.02rem;font-weight:680;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.svc-cat-chip{
  margin-left:auto;font-size:.66rem;font-weight:700;letter-spacing:.07em;text-transform:uppercase;
  padding:2px 8px;border-radius:999px;background:var(--canvas);border:1px solid var(--line-strong);color:var(--muted);
}
.card .badge{
  width:40px;height:40px;flex:none;border-radius:11px;display:grid;place-items:center;
  background:var(--accent,#262a3e);color:#fff;font-weight:750;font-size:1rem;
}
.card .badge.app-icon{background:var(--canvas);border:1px solid var(--line)}
.card .badge.app-icon img{width:26px;height:26px;object-fit:contain;display:block}
.card .url{display:block;line-height:1.35;font-size:.78rem;color:#c89ef0;font-family:ui-monospace,SFMono-Regular,Consolas,monospace;overflow-wrap:anywhere}
.card a.title:hover .url{text-decoration:underline}
.card .note{line-height:1.5;font-size:.83rem;color:var(--muted);margin:0}
.card .state{
  display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:2px 0 0;padding:10px 12px;
  border-radius:10px;background:var(--canvas);border:1px solid var(--line);font-size:.82rem;color:var(--muted);
}
.card .dot{width:8px;height:8px;border-radius:50%;background:#6b7280;flex:none;display:inline-block}
.card .state .label{flex:1;min-width:0;line-height:1.35;font-weight:580;color:var(--text)}
.card .state .upd{flex:1 0 100%;display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:2px 0 0}
.card .state .upd[hidden]{display:none}
.card .state .actions{
  flex:1 0 100%;margin:4px 0 0;padding-top:8px;border-top:1px solid var(--line);
  display:flex;flex-wrap:wrap;align-items:center;gap:6px;
}
.card .upd .tag{white-space:normal;overflow-wrap:anywhere;line-height:1.3;padding:3px 9px;border-radius:999px;font-size:.72rem;font-weight:650;color:#ffd093;background:var(--warn-bg);border:1px solid rgba(245,158,11,.38)}
.card details{
  margin:0;background:var(--canvas);border:1px solid var(--line);
  border-radius:10px;padding:0 12px;
}
.card summary{cursor:pointer;min-height:38px;padding:8px 0;font-size:.82rem;font-weight:600;color:var(--muted);line-height:1.4}
.card summary:hover{color:var(--text)}
.card .creds{padding:8px 0 10px;border-top:1px solid var(--line)}
.card .row{display:grid;grid-template-columns:minmax(0,1fr);gap:5px;padding:7px 0;border-bottom:1px solid rgba(255,255,255,.04)}
.card .row:last-child{border-bottom:0}
.card .k{white-space:nowrap;font-size:.72rem;font-weight:680;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}
.card .v{display:flex;flex-wrap:wrap;align-items:center;gap:6px;line-height:1.4;font-size:.84rem}
.card .secret{display:inline-block;max-width:100%;overflow-wrap:anywhere}
.card .secret .dots{white-space:nowrap}
.card :is(button.copy,button.rotate,button.act,button.logs,button.upgrade,button.install){
  flex:0 0 auto;white-space:nowrap;margin:0;min-height:32px;padding:5px 10px;
  border-radius:8px;font-size:.76rem;line-height:1.2;font-weight:600;cursor:pointer;
}
.card :is(button.copy,button.rotate,button.act,button.logs){
  text-transform:capitalize;color:var(--text);background:var(--panel);border:1px solid var(--line-strong);
}
.card :is(button.copy,button.rotate,button.act,button.logs):hover:not(:disabled){border-color:#a85fd5;background:#1a1e2e}
.card button.act.danger{color:#ff9da8;border-color:rgba(228,72,92,.32);background:rgba(228,72,92,.06)}
.card button.act.danger:hover:not(:disabled){border-color:var(--err);background:rgba(228,72,92,.16);color:#ffd2d7}
.card button.remove-svc{margin-left:auto}
.card button.upgrade{background:var(--brand-grad);color:#fff;border:0}
.card.add{border-style:solid;border-left:3px solid var(--line-strong);opacity:1}
.card.add:hover{border-color:rgba(168,95,213,.45);border-left-color:#a85fd5}
.card.add.selected{border-color:#a85fd5;border-left-color:#8b36c9;background:rgba(139,54,201,.08)}
.card.add .state{padding:8px 12px}
.card.add .state .actions{border-top:0;padding-top:0;margin-top:0;justify-content:space-between}
.card.add button.install{background:rgba(139,54,201,.18);border:1px solid rgba(168,95,213,.48);color:#f5edff;padding:6px 12px}
.card.add button.install:hover:not(:disabled){background:var(--brand-grad);border-color:transparent;color:#fff}
.svc-catalog-head{
  padding:14px 16px;border:1px solid var(--line);border-radius:13px;background:var(--panel);
  display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;
}
.svc-catalog-head p{margin:0;font-size:.84rem;color:var(--muted);flex:1 1 280px}
.svc-folders-card{
  padding:20px 22px;border:1px solid var(--line);border-radius:14px;background:var(--panel);
  display:grid;gap:14px;
}
.svc-folders-card h3{margin:0;font-size:1rem;font-weight:680;color:var(--text)}
.svc-folders-card table{border-radius:10px;background:var(--canvas);border:1px solid var(--line);width:100%}
.svc-folders-card .note{margin:0;font-size:.83rem;color:var(--muted)}
#logs-panel{padding:14px 16px;border:1px solid var(--line);border-radius:13px;background:var(--panel)}
#logs-panel .outils{margin-top:0;margin-bottom:10px;justify-content:space-between}
.dot.up{background:var(--ok);box-shadow:0 0 0 3px rgba(63,185,132,.18)}.dot.down{background:var(--err)}.dot.busy{background:var(--warn)}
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
/* Sidebar Ctrl+K trigger */
.cmd-trigger{
  display:flex;align-items:center;justify-content:space-between;gap:8px;
  margin:0 0 10px;padding:8px 11px;min-height:38px;border-radius:9px;
  border:1px solid var(--line-strong);background:var(--canvas);color:var(--muted);
  font:inherit;font-size:.82rem;font-weight:550;cursor:pointer;transition:border-color .15s,color .15s,background .15s;
}
.cmd-trigger:hover,.cmd-trigger:focus-visible{border-color:#a85fd5;color:var(--text);background:#171a28;outline:none}
.cmd-trigger kbd,.cmd-item kbd{
  font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:.72rem;
  padding:2px 6px;border-radius:6px;background:var(--panel);border:1px solid var(--line-strong);color:var(--muted);
}
/* Cockpit VPN KPI strip */
.cockpit-vpn-strip{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:0 0 18px}
.cockpit-kpi{
  background:var(--panel);border:1px solid var(--line);border-radius:13px;padding:14px 16px;
  display:grid;gap:5px;min-width:0;
}
.cockpit-kpi-head{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:.7rem;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.cockpit-kpi strong{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:1.08rem;font-weight:720;color:var(--text);overflow-wrap:anywhere}
.cockpit-kpi small{font-size:.78rem;color:var(--muted);overflow-wrap:anywhere}
.cockpit-kpi.is-ok strong{color:var(--ok)}
.cockpit-kpi.is-warn strong{color:var(--warn)}
.cockpit-kpi.is-err strong{color:var(--err)}
.kpi-pill{font-size:.68rem;font-weight:700;padding:2px 7px;border-radius:999px;border:1px solid var(--line-strong);background:var(--canvas);color:var(--muted);font-family:ui-monospace,SFMono-Regular,Consolas,monospace}
.kpi-pill.ok{color:var(--ok);background:#0f241c;border-color:#1f4f3c}
.kpi-pill.warn{color:#ffd093;background:#281e12;border-color:#5f4322}
.kpi-pill.err{color:#ff9da8;background:#2c1620;border-color:#6e2c3f}
/* Cockpit live logs */
.cockpit-logs-card{
  margin:18px 0 0;background:var(--panel);border:1px solid var(--line);border-radius:14px;overflow:hidden;
}
.cockpit-logs-head{
  padding:12px 16px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;
}
.cockpit-logs-title{display:flex;align-items:center;gap:8px;font-size:.9rem;font-weight:660;color:var(--text);margin:0}
.cockpit-logs-controls{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.cockpit-logs-controls select,.cockpit-logs-controls button{
  min-height:32px;padding:4px 10px;font-size:.78rem;border-radius:8px;
  border:1px solid var(--line-strong);background:var(--canvas);color:var(--text);cursor:pointer;
}
.cockpit-logs-controls button.active{background:rgba(139,54,201,.24);border-color:rgba(168,95,213,.55);color:#f5edff}
.cockpit-logs-out{
  padding:12px 16px;background:var(--canvas);font-family:ui-monospace,SFMono-Regular,Consolas,monospace;
  font-size:.78rem;line-height:1.55;max-height:240px;overflow:auto;display:grid;gap:4px;
}
.log-row{overflow-wrap:anywhere;color:var(--text)}
.log-svc{color:#e4638a;font-weight:650;margin-right:6px}
.log-lvl{font-weight:700;margin-right:6px}
.log-lvl-INFO{color:var(--ok)}.log-lvl-WARN{color:var(--warn)}.log-lvl-ERROR{color:var(--err)}
.log-empty{color:var(--muted)}
/* Audit Preflight in Maintenance */
.audit-card{
  margin:0 0 20px;padding:18px 20px;border:1px solid var(--line);border-radius:14px;background:var(--canvas);
}
.audit-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:14px}
.audit-head h3{margin:0;font-size:1rem;font-weight:680}
.audit-layout{display:grid;grid-template-columns:minmax(0,2.2fr) minmax(210px,1fr);gap:16px;align-items:start}
.audit-table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:10px;background:var(--panel)}
.audit-table{width:100%;border-collapse:collapse;font-size:.82rem;border:0;border-radius:0;background:transparent}
.audit-table th,.audit-table td{text-align:left;padding:9px 11px;border-bottom:1px solid var(--line);vertical-align:middle}
.audit-table tr:last-child td{border-bottom:0}
.audit-table th{font-size:.68rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);background:var(--canvas)}
.audit-table td.mono{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:.78rem}
.audit-gauge-box{
  padding:16px;border:1px solid var(--line);border-radius:12px;background:var(--panel);
  display:flex;flex-direction:column;align-items:center;text-align:center;gap:10px;
}
.audit-gauge-wrap{position:relative;width:112px;height:112px;display:grid;place-items:center}
.audit-gauge-wrap svg{width:112px;height:112px;transform:rotate(-90deg)}
.audit-gauge-num{position:absolute;font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:1.35rem;font-weight:750;color:var(--text)}
.audit-issues{margin:0;padding-left:16px;text-align:left;font-size:.78rem;color:var(--muted);display:grid;gap:4px;width:100%}
.audit-fix-box{
  margin-top:12px;padding:10px 12px;border-radius:10px;border:1px solid rgba(245,158,11,.35);
  background:var(--warn-bg);display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;
}
.audit-fix-box code{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:.78rem;color:var(--text);overflow-wrap:anywhere}
/* Command Palette (Ctrl+K) */
.pa-cmd-backdrop{
  position:fixed;inset:0;z-index:100;background:rgba(5,6,12,.72);backdrop-filter:blur(4px);
  display:flex;align-items:flex-start;justify-content:center;padding:clamp(32px,10vh,96px) 16px 16px;
}
.pa-cmd-backdrop[hidden]{display:none!important}
.pa-cmd-dialog{
  width:min(600px,100%);background:var(--panel);border:1px solid var(--line-strong);
  border-radius:15px;box-shadow:0 24px 64px rgba(0,0,0,.65);overflow:hidden;
}
.cmd-input-row{display:flex;align-items:center;gap:10px;padding:12px 16px;border-bottom:1px solid var(--line)}
.cmd-input-row input{
  flex:1;min-width:0;border:0;background:transparent;color:var(--text);font-size:.94rem;outline:none;padding:4px 0;
}
.cmd-list{max-height:300px;overflow-y:auto;display:grid}
.cmd-item{
  display:flex;align-items:center;justify-content:space-between;gap:12px;width:100%;
  padding:11px 16px;border:0;border-bottom:1px solid var(--line);background:transparent;
  color:var(--text);text-align:left;cursor:pointer;min-height:44px;transition:background .12s;
}
.cmd-item:last-child{border-bottom:0}
.cmd-item:hover,.cmd-item.selected{background:rgba(139,54,201,.16)}
.cmd-item strong{display:block;font-size:.86rem;font-family:ui-monospace,SFMono-Regular,Consolas,monospace}
.cmd-item span{display:block;font-size:.78rem;color:var(--muted);margin-top:2px}
.cmd-output{
  padding:10px 16px;background:var(--canvas);border-top:1px solid var(--line);
  font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:.78rem;color:var(--muted);overflow-wrap:anywhere;
}
/* Parametres — mise en page par onglets et cartes lisibles */
#preferences{background:transparent;border:0;padding:0;margin:0 0 28px}
.pref-header{display:flex;align-items:flex-end;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:16px}
.pref-header h2{margin:0;font-size:1.35rem;font-weight:740;letter-spacing:-.025em;color:var(--text);text-transform:none}
.pref-header p{margin:4px 0 0;color:var(--muted);font-size:.88rem}
.pref-tabs{
  display:flex;gap:6px;flex-wrap:wrap;padding:5px;margin:0 0 18px;
  background:var(--rail);border:1px solid var(--line);border-radius:12px;
}
.pref-tab{
  flex:0 1 auto;min-height:36px;padding:7px 14px;border:1px solid transparent;border-radius:8px;
  background:transparent;color:var(--muted);font-size:.84rem;font-weight:600;cursor:pointer;
  transition:background .15s,color .15s,border-color .15s;
}
.pref-tab:hover{color:var(--text);background:rgba(255,255,255,.04)}
.pref-tab.active{
  background:rgba(139,54,201,.18);color:#f5edff;border-color:rgba(168,95,213,.42);
}
.pref-pane[hidden]{display:none!important}
.pref-card{
  background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:22px 24px;
  display:grid;gap:18px;
}
.pref-card-head{display:grid;gap:4px;padding-bottom:14px;border-bottom:1px solid var(--line)}
.pref-card-head h3{margin:0;font-size:1.05rem;font-weight:680;color:var(--text)}
.pref-card-head .note{margin:0;font-size:.84rem;color:var(--muted);line-height:1.5}
.pref-section{display:grid;gap:14px;padding-top:16px;border-top:1px solid var(--line)}
.pref-section h4{margin:0;font-size:.92rem;font-weight:660;color:var(--text)}
.pref-section .note{margin:0;font-size:.83rem;color:var(--muted)}
.pref-grid-2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px 18px}
.pref-grid-3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px 18px}
.pref-field{
  display:flex!important;flex-direction:column;align-items:stretch!important;gap:6px!important;
  margin:0!important;min-width:0;font-size:.82rem;font-weight:600;color:var(--muted);
}
.pref-field input,.pref-field select{
  width:100%!important;max-width:none!important;min-height:40px;padding:8px 12px;
  background:var(--canvas);border:1px solid var(--line-strong);border-radius:9px;
  color:var(--text);font-size:.88rem;font-weight:450;
}
.pref-field input:focus,.pref-field select:focus{outline:none;border-color:#a85fd5;box-shadow:0 0 0 2px rgba(139,54,201,.22)}
.pref-toggle-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:10px}
.pref-toggle{
  display:flex!important;align-items:center!important;gap:10px!important;margin:0!important;
  padding:10px 13px;border-radius:10px;border:1px solid var(--line);background:var(--canvas);
  color:var(--text);font-size:.85rem;font-weight:550;cursor:pointer;transition:border-color .15s,background .15s;
}
.pref-toggle:hover{border-color:var(--line-strong);background:#151826}
.pref-toggle input[type=checkbox]{width:17px;height:17px;min-height:0;padding:0;margin:0;accent-color:#8b36c9;flex:none}
.pref-providers{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.pref-provider{
  padding:16px;border:1px solid var(--line);border-radius:12px;background:var(--canvas);
  display:grid;gap:12px;align-content:start;
}
.pref-provider-head{
  display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;
  padding-bottom:10px;border-bottom:1px solid var(--line);
}
.pref-provider-head label{margin:0!important;display:inline-flex!important;align-items:center;gap:9px;font-size:.92rem;font-weight:660;color:var(--text);cursor:pointer}
.pref-provider-head input[type=checkbox]{width:17px;height:17px;min-height:0;padding:0;accent-color:#8b36c9}
.pref-provider-head button{min-height:32px;padding:5px 11px;font-size:.78rem}
.pref-table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:11px;background:var(--canvas)}
#preferences .pref-table-wrap .idx-table{margin:0;border:0;border-radius:0}
#preferences .pref-table-wrap .idx-table input{min-height:34px;padding:5px 9px;font-size:.82rem;width:100%;min-width:110px}
.pref-footer{
  display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;
  padding-top:14px;border-top:1px solid var(--line);
}
.pref-footer .actions{margin:0}
.pref-footer .note{margin:0;font-size:.83rem}
.pref-primary{
  background:var(--brand-grad)!important;color:#fff!important;border:0!important;
  font-weight:640!important;padding:9px 18px!important;
}
.pref-primary:hover:not(:disabled){opacity:.93}
@media(max-width:860px){
  .pref-grid-2,.pref-grid-3,.pref-providers{grid-template-columns:1fr}
  .pref-card{padding:16px}
}
.mono,.url,.v{overflow-wrap:anywhere}
/* Responsive */
@media(max-width:1040px){
  .summary-grid,.overview-shortcuts,.cockpit-vpn-strip{grid-template-columns:repeat(2,minmax(0,1fr))}
  .maint-grid,.audit-layout{grid-template-columns:1fr}
  .grid{grid-template-columns:1fr}
}
@media(max-width:740px){
  .wrap{display:block}
  .wrap>:not(.console-nav){padding-left:16px;padding-right:16px}
  .console-nav{
    position:static;height:auto;border-right:0;border-bottom:1px solid var(--line);
    padding:14px 16px;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;
  }
  .console-nav .brand,.cmd-trigger,.console-kicker,.sidebar-vpn,.console-local{grid-column:1/-1}
  .sidebar-vpn{margin-top:6px}
  .console-nav .brand{padding-bottom:10px}
  .console-local{margin-top:6px;padding-top:10px}
  .summary-grid,.overview-shortcuts,.cockpit-vpn-strip{grid-template-columns:1fr}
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
    '<button type="button" id="btn-cmd-palette" class="cmd-trigger" aria-label="Ouvrir la palette de commandes"><span>Commande rapide…</span><kbd>Ctrl+K</kbd></button>'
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
  <div id="cockpit-vpn-strip" class="cockpit-vpn-strip" aria-label="Indicateurs VPN et pile">
    <div class="cockpit-kpi" id="kpi-vpn-ip-card">
      <div class="cockpit-kpi-head"><span>IP publique VPN</span><span class="kpi-pill" id="kpi-vpn-country">—</span></div>
      <strong id="kpi-vpn-ip">Lecture…</strong>
      <small id="kpi-vpn-provider">Tunnel Gluetun</small>
    </div>
    <div class="cockpit-kpi" id="kpi-vpn-pf-card">
      <div class="cockpit-kpi-head"><span>Port forwarding</span><span class="kpi-pill" id="kpi-vpn-pf-badge">—</span></div>
      <strong id="kpi-vpn-pf">—</strong>
      <small id="kpi-vpn-pf-sub">Redirection entrante</small>
    </div>
    <div class="cockpit-kpi" id="kpi-vpn-ks-card">
      <div class="cockpit-kpi-head"><span>Kill-Switch</span><span class="kpi-pill" id="kpi-vpn-ks-badge">—</span></div>
      <strong id="kpi-vpn-ks">—</strong>
      <small id="kpi-vpn-ks-sub">Isolation Gluetun</small>
    </div>
    <div class="cockpit-kpi" id="kpi-stack-card">
      <div class="cockpit-kpi-head"><span>Débit &amp; ressources</span><span class="kpi-pill" id="kpi-stack-count">—</span></div>
      <strong id="kpi-stack-speed">—</strong>
      <small id="kpi-stack-res">CPU / RAM en lecture</small>
    </div>
  </div>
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
  <div class="cockpit-logs-card" id="cockpit-logs-card">
    <div class="cockpit-logs-head">
      <h3 class="cockpit-logs-title">Journaux temps réel (caviardés)</h3>
      <div class="cockpit-logs-controls">
        <select id="cockpit-log-service" aria-label="Service pour les journaux">
          <option value="all">Service : Tous</option>
        </select>
        <div id="cockpit-log-levels" style="display:inline-flex;gap:4px">
          <button type="button" class="active" data-lvl="ALL">TOUT</button>
          <button type="button" data-lvl="WARN">WARN</button>
          <button type="button" data-lvl="ERROR">ERROR</button>
        </div>
        <button type="button" id="cockpit-log-auto" class="active" aria-pressed="true">Auto 4s</button>
        <button type="button" id="cockpit-log-refresh">Actualiser</button>
      </div>
    </div>
    <div id="cockpit-log-output" class="cockpit-logs-out" aria-live="polite"><span class="log-empty">Chargement des journaux…</span></div>
  </div>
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
  <div class="audit-card" id="preflight-audit-card">
    <div class="audit-head">
      <div>
        <h3>Audit &amp; Préflight (montages, hardlinks et permissions)</h3>
        <p class="note" id="audit-subtitle" style="margin:4px 0 0">Lecture des montages configurés…</p>
      </div>
      <div class="actions">
        <button type="button" id="btn-audit-refresh">Actualiser l’audit</button>
      </div>
    </div>
    <div class="audit-layout">
      <div>
        <div class="audit-table-wrap">
          <table class="audit-table">
            <thead>
              <tr><th>Montage</th><th>Hardlinks</th><th>Droits</th><th id="audit-th-owner">Propriétaire</th><th>Espace libre</th></tr>
            </thead>
            <tbody id="audit-table-body"><tr><td colspan="5" class="note">Chargement…</td></tr></tbody>
          </table>
        </div>
        <div id="audit-fix-box" class="audit-fix-box" hidden>
          <code id="audit-fix-cmd"></code>
          <button type="button" id="audit-fix-copy">Copier la commande</button>
        </div>
      </div>
      <div class="audit-gauge-box">
        <strong style="font-size:.86rem">Conformité préflight</strong>
        <div class="audit-gauge-wrap">
          <svg viewBox="0 0 100 100" aria-hidden="true">
            <circle cx="50" cy="50" r="42" fill="none" stroke="var(--line-strong)" stroke-width="9"></circle>
            <circle id="audit-gauge-ring" cx="50" cy="50" r="42" fill="none" stroke="#3fb984" stroke-width="9" stroke-dasharray="264" stroke-dashoffset="264" stroke-linecap="round"></circle>
          </svg>
          <span class="audit-gauge-num" id="audit-score-val">—</span>
        </div>
        <ul class="audit-issues" id="audit-issues"></ul>
      </div>
    </div>
  </div>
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
  <div class="pref-header">
    <div>
      <h2>Paramètres</h2>
      <p>Configurez votre stack par catégorie — chaque onglet s’enregistre indépendamment.</p>
    </div>
  </div>
  <div class="pref-tabs" id="pref-tabs" role="tablist" aria-label="Catégories de paramètres">
    <button type="button" class="pref-tab active" role="tab" aria-selected="true" data-pref-tab="general">Général &amp; GPU</button>
    <button type="button" class="pref-tab" role="tab" aria-selected="false" data-pref-tab="schedule">Sauvegardes &amp; Alertes</button>
    <button type="button" class="pref-tab" role="tab" aria-selected="false" data-pref-tab="notifications">Notifications</button>
    <button type="button" class="pref-tab" role="tab" aria-selected="false" data-pref-tab="storage">Stockage &amp; Catégories</button>
    <button type="button" class="pref-tab" role="tab" aria-selected="false" data-pref-tab="proxy">Reverse Proxy</button>
  </div>

  <div class="pref-pane" data-pref-pane="general">
    <form id="general-settings-form" class="pref-card">
      <div class="pref-card-head">
        <h3>Configuration générale, Interface &amp; GPU</h3>
        <p class="note">Ajustez les langues, l’interface qBittorrent (VueTorrent), le transcodage matériel GPU (Jellyfin / Plex) et le mot de passe de la console.</p>
      </div>
      <div class="pref-grid-2">
        <label class="pref-field">Langue de PlugArr
          <select id="gs-ui-language">
            <option value="fr">Français</option>
            <option value="en">English</option>
          </select>
        </label>
        <label class="pref-field">Langue des services
          <select id="gs-language"></select>
        </label>
      </div>
      <div class="pref-grid-2">
        <label id="gs-qbt-ui-wrap" class="pref-field">Interface qBittorrent
          <select id="gs-qbt-ui">
            <option value="">Interface d’origine</option>
            <option value="vuetorrent">VueTorrent</option>
          </select>
        </label>
        <label id="gs-gpu-wrap" class="pref-field">Transcodage matériel GPU (Jellyfin / Plex)
          <select id="gs-gpu-accel">
            <option value="">CPU uniquement</option>
            <option value="intel">Intel QuickSync (/dev/dri)</option>
            <option value="amd">AMD VAAPI (/dev/dri)</option>
            <option value="nvidia">NVIDIA (runtime GPU)</option>
          </select>
        </label>
      </div>
      <p id="gs-gpu-hint" class="note" style="margin:-6px 0 0"></p>
      <div class="pref-section">
        <h4>Sécurité &amp; application</h4>
        <label class="pref-field">Nouveau mot de passe console (laisser vide pour conserver, min. 8 caractères)
          <input id="gs-admin-password" type="password" autocomplete="new-password" minlength="8" placeholder="••••••••">
        </label>
        <label class="pref-toggle"><input id="gs-apply-live" type="checkbox" checked><span>Recréer les conteneurs concernés si qBittorrent UI ou GPU change</span></label>
      </div>
      <div class="pref-footer">
        <button type="submit" class="pref-primary">Enregistrer la configuration</button>
        <p id="gs-status" class="note" role="status"></p>
      </div>
    </form>
  </div>

  <div class="pref-pane" data-pref-pane="schedule" hidden>
    <form id="schedule-form" class="pref-card">
      <div class="pref-card-head">
        <h3>Sauvegardes planifiées</h3>
        <p class="note">La console doit rester ouverte. L’heure est celle de la machine qui exécute PlugArr. Une sauvegarde manquée attend la prochaine plage prévue.</p>
      </div>
      <label class="pref-toggle"><input id="schedule-enabled" type="checkbox"><span>Activer les sauvegardes automatiques</span></label>
      <div class="pref-grid-3">
        <label class="pref-field">Fréquence (en jours)
          <input id="schedule-days" type="number" min="1" max="30" value="1" required>
        </label>
        <label class="pref-field">Heure d’exécution (0–23 h)
          <input id="schedule-hour" type="number" min="0" max="23" value="3" required>
        </label>
        <label class="pref-field">Archives à conserver
          <input id="schedule-keep" type="number" min="1" max="90" value="7" required>
        </label>
      </div>
      <div class="pref-section">
        <h4>Alertes dans la console</h4>
        <p class="note">Les services sont contrôlés pendant l’ouverture de la page. Le VPN est contrôlé lors d’un diagnostic.</p>
        <div class="pref-toggle-grid">
          <label class="pref-toggle"><input id="notify-services" type="checkbox" checked><span>Services</span></label>
          <label class="pref-toggle"><input id="notify-backup" type="checkbox" checked><span>Sauvegardes</span></label>
          <label class="pref-toggle"><input id="notify-vpn" type="checkbox" checked><span>VPN</span></label>
          <label class="pref-toggle"><input id="notify-disk" type="checkbox" checked><span>Espace disque</span></label>
        </div>
        <div class="pref-grid-2">
          <label class="pref-field">Seuil d’alerte disque (Go libres)
            <input id="disk-threshold-gb" type="number" min="1" max="5000" value="20" required>
          </label>
          <label class="pref-field">Seuil d’alerte disque (% libre)
            <input id="disk-threshold-pct" type="number" min="1" max="50" value="10" required>
          </label>
        </div>
      </div>
      <div class="pref-footer">
        <button type="submit" class="pref-primary">Enregistrer les préférences</button>
        <p id="settings-status" class="note" role="status"></p>
      </div>
    </form>
  </div>

  <div class="pref-pane" data-pref-pane="notifications" hidden>
    <form id="notif-channels-form" class="pref-card">
      <div class="pref-card-head">
        <h3>Notifications externes</h3>
        <p class="note">Recevez les alertes sur Discord, Telegram, ntfy, Gotify ou un webhook. Les secrets déjà enregistrés restent masqués : laissez un champ secret vide pour le conserver.</p>
      </div>
      <div class="pref-providers">
        <div class="pref-provider">
          <div class="pref-provider-head">
            <label><input id="nc-discord-enabled" type="checkbox"> <strong>Discord</strong></label>
            <button type="button" class="outil" data-test-notif="discord">Tester</button>
          </div>
          <label class="pref-field">Webhook URL
            <input id="nc-discord-webhook_url" type="password" autocomplete="off" placeholder="https://discord.com/api/webhooks/…">
          </label>
        </div>
        <div class="pref-provider">
          <div class="pref-provider-head">
            <label><input id="nc-telegram-enabled" type="checkbox"> <strong>Telegram</strong></label>
            <button type="button" class="outil" data-test-notif="telegram">Tester</button>
          </div>
          <label class="pref-field">Bot Token
            <input id="nc-telegram-bot_token" type="password" autocomplete="off" placeholder="123456:ABC…">
          </label>
          <label class="pref-field">Chat ID
            <input id="nc-telegram-chat_id" type="text" autocomplete="off" placeholder="-100123456789">
          </label>
        </div>
        <div class="pref-provider">
          <div class="pref-provider-head">
            <label><input id="nc-ntfy-enabled" type="checkbox"> <strong>ntfy</strong></label>
            <button type="button" class="outil" data-test-notif="ntfy">Tester</button>
          </div>
          <label class="pref-field">URL serveur
            <input id="nc-ntfy-url" type="url" placeholder="https://ntfy.sh">
          </label>
          <label class="pref-field">Topic
            <input id="nc-ntfy-topic" type="text" placeholder="plugarr-alertes">
          </label>
          <label class="pref-field">Jeton (optionnel)
            <input id="nc-ntfy-token" type="password" autocomplete="off">
          </label>
        </div>
        <div class="pref-provider">
          <div class="pref-provider-head">
            <label><input id="nc-gotify-enabled" type="checkbox"> <strong>Gotify</strong></label>
            <button type="button" class="outil" data-test-notif="gotify">Tester</button>
          </div>
          <label class="pref-field">URL serveur
            <input id="nc-gotify-url" type="url" placeholder="https://gotify.exemple.fr">
          </label>
          <label class="pref-field">App Token
            <input id="nc-gotify-token" type="password" autocomplete="off">
          </label>
        </div>
        <div class="pref-provider" style="grid-column:1/-1">
          <div class="pref-provider-head">
            <label><input id="nc-webhook-enabled" type="checkbox"> <strong>Webhook générique</strong></label>
            <button type="button" class="outil" data-test-notif="webhook">Tester</button>
          </div>
          <div class="pref-grid-2">
            <label class="pref-field">URL
              <input id="nc-webhook-url" type="url" placeholder="https://…">
            </label>
            <label class="pref-field">En-tête secret (optionnel)
              <input id="nc-webhook-secret_header" type="password" autocomplete="off">
            </label>
          </div>
        </div>
      </div>
      <div class="pref-footer">
        <button type="submit" class="pref-primary">Enregistrer les canaux</button>
        <p id="notif-channels-status" class="note" role="status"></p>
      </div>
    </form>
  </div>

  <div class="pref-pane" data-pref-pane="storage" hidden>
    <form id="storage-form" class="pref-card">
      <div class="pref-card-head">
        <h3>Répertoires de téléchargement et catégories</h3>
        <p class="note">Tous les dossiers restent sous le même montage <code>/data</code> pour préserver les hardlinks. Aucun fichier existant n’est supprimé.</p>
      </div>
      <label class="pref-field">Racine des données (DATA_ROOT)
        <input id="storage-data-root" type="text" required>
      </label>
      <div class="pref-grid-3">
        <label class="pref-field">Dossier torrents
          <input id="storage-torrents-dir" type="text" required>
        </label>
        <label class="pref-field">Dossier usenet
          <input id="storage-usenet-dir" type="text" required>
        </label>
        <label class="pref-field">Dossier médias
          <input id="storage-media-dir" type="text" required>
        </label>
      </div>
      <div class="pref-table-wrap">
        <table class="idx-table">
          <thead><tr><th>Bibliothèque</th><th>Sous-dossier</th><th>Catégorie</th><th>Catégorie manuelle</th><th>Chemin /data</th></tr></thead>
          <tbody id="storage-libraries-body"></tbody>
        </table>
      </div>
      <label class="pref-toggle"><input id="storage-apply-live" type="checkbox" checked><span>Recréer les conteneurs si DATA_ROOT change et recâbler les services</span></label>
      <div class="pref-footer">
        <button type="submit" class="pref-primary">Appliquer les répertoires</button>
        <p id="storage-status" class="note" role="status"></p>
      </div>
    </form>
  </div>

  <div class="pref-pane" data-pref-pane="proxy" hidden>
    <form id="reverse-proxy-form" class="pref-card">
      <div class="pref-card-head">
        <h3>Export Reverse Proxy (HTTPS)</h3>
        <p class="note">Générez un fichier prêt à l’emploi pour exposer vos interfaces web derrière Caddy, Traefik, Nginx ou Tailscale Serve.</p>
      </div>
      <div class="pref-grid-2">
        <label class="pref-field">Domaine
          <input id="rp-domain" type="text" placeholder="media.exemple.fr" required>
        </label>
        <label class="pref-field">Format
          <select id="rp-format">
            <option value="caddy">Caddyfile</option>
            <option value="traefik">Traefik (YAML)</option>
            <option value="nginx">Nginx</option>
            <option value="tailscale">Tailscale Serve</option>
          </select>
        </label>
      </div>
      <div class="pref-footer">
        <div class="actions">
          <button type="submit" class="pref-primary">Générer</button>
          <button type="button" class="outil" id="rp-copy" hidden>Copier</button>
          <button type="button" class="outil" id="rp-download" hidden>Télécharger</button>
        </div>
        <p id="rp-status" class="note" role="status"></p>
      </div>
      <pre id="rp-output" class="rapport" hidden></pre>
    </form>
  </div>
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
let activeSvcTab='installed';
function showSvcTab(tab){
  activeSvcTab=tab;
  document.querySelectorAll('#svc-tabs .svc-tab').forEach(btn=>{
    const on=btn.dataset.svcTab===tab;
    btn.classList.toggle('active',on);
    btn.setAttribute('aria-selected',String(on));
  });
  document.querySelectorAll('#services-view .svc-pane').forEach(p=>{
    p.hidden=p.dataset.svcPane!==tab;
  });
}
if(servicesTitle){
  servicesTitle.parentNode.insertBefore(servicesView,servicesTitle);
  const collected=[];
  let node=servicesTitle.nextSibling;
  while(node&&!(node.nodeType===1&&(node.id==='indexers'||node.id==='connections'||node.id==='mobile'||node.id==='maintenance'||node.id==='preferences'||node.id==='plugarr-ai-root'||node.tagName==='FOOTER'))){
    const next=node.nextSibling;
    collected.push(node);
    node=next;
  }

  const headerRow=document.createElement('div');
  headerRow.className='svc-header';
  const titleWrap=document.createElement('div');
  const subP=document.createElement('p');
  subP.className='svc-sub';
  subP.textContent='Pilotez vos conteneurs, copiez vos clés API, ajoutez des services ou consultez les dossiers.';
  titleWrap.append(servicesTitle,subP);
  const batchWrap=document.createElement('div');
  batchWrap.className='actions';
  batchWrap.id='pa-batch-actions';
  batchWrap.innerHTML='<button type="button" class="outil" data-batch="start">Tout démarrer</button><button type="button" class="outil" data-batch="restart">Tout redémarrer</button><button type="button" class="outil" data-batch="stop">Tout arrêter</button><button type="button" class="upgrade js-upd-all" id="pa-btn-maj-all" hidden></button>';
  headerRow.append(titleWrap,batchWrap);

  const tabsBar=document.createElement('div');
  tabsBar.className='svc-tabs';
  tabsBar.id='svc-tabs';
  tabsBar.setAttribute('role','tablist');
  tabsBar.setAttribute('aria-label','Sections Services');
  tabsBar.innerHTML='<button type="button" class="svc-tab active" role="tab" aria-selected="true" data-svc-tab="installed">Installés <span class="svc-tab-count" id="svc-tab-installed-count">0</span></button><button type="button" class="svc-tab" role="tab" aria-selected="false" data-svc-tab="catalog">Catalogue à ajouter <span class="svc-tab-count" id="svc-tab-catalog-count">0</span></button><button type="button" class="svc-tab" role="tab" aria-selected="false" data-svc-tab="folders">Dossiers &amp; chemins</button>';

  const paneInstalled=document.createElement('div');
  paneInstalled.className='svc-pane';
  paneInstalled.dataset.svcPane='installed';
  const toolbar=document.createElement('div');
  toolbar.className='pa-toolbar';
  toolbar.innerHTML='<input id="pa-service-search" class="pa-search" type="search" placeholder="Rechercher un service installé…" aria-label="Rechercher un service"><select id="pa-service-cat" aria-label="Filtrer par catégorie"><option value="all">Toutes catégories</option><option value="vpn">VPN</option><option value="download">Téléchargement</option><option value="arr">Automatisation (*arr)</option><option value="media">Média</option><option value="ui">Interfaces</option></select><div class="pa-pills" id="pa-service-filters"><button type="button" class="pa-pill active" data-filter="all">Tous</button><button type="button" class="pa-pill" data-filter="up">En marche</button><button type="button" class="pa-pill" data-filter="down">Arrêtés</button><button type="button" class="pa-pill" data-filter="upd">MAJ dispo</button><button type="button" class="pa-pill" data-filter="add">À ajouter</button></div>';
  paneInstalled.append(toolbar);

  const paneCatalog=document.createElement('div');
  paneCatalog.className='svc-pane';
  paneCatalog.dataset.svcPane='catalog';
  paneCatalog.hidden=true;

  const paneFolders=document.createElement('div');
  paneFolders.className='svc-pane';
  paneFolders.dataset.svcPane='folders';
  paneFolders.hidden=true;
  const foldersCard=document.createElement('div');
  foldersCard.className='svc-folders-card';
  paneFolders.append(foldersCard);

  let bucket='installed';
  const catalogHead=document.createElement('div');
  catalogHead.className='svc-catalog-head';
  const catalogSearch=document.createElement('input');
  catalogSearch.id='pa-catalog-search';
  catalogSearch.className='pa-search';
  catalogSearch.type='search';
  catalogSearch.placeholder='Filtrer le catalogue (ex: lidarr, bazarr, plex)…';
  catalogSearch.setAttribute('aria-label','Filtrer le catalogue');

  let hasCatalog=false;
  collected.forEach(item=>{
    if(item.nodeType===1&&item.tagName==='H2'){
      const txt=(item.textContent||'').toLowerCase();
      if(txt.includes('ajouter')||txt.includes('add')){bucket='catalog';hasCatalog=true;item.remove();return;}
      if(txt.includes('dossier')||txt.includes('folder')){
        bucket='folders';
        const h3=document.createElement('h3');h3.textContent=item.textContent;foldersCard.append(h3);
        item.remove();
        return;
      }
    }
    if(bucket==='catalog'){
      if(item.nodeType===1&&item.tagName==='P'&&item.classList.contains('note')&&!catalogHead.children.length){
        catalogHead.append(item,catalogSearch);
        paneCatalog.append(catalogHead);
      }else{
        paneCatalog.append(item);
      }
    }else if(bucket==='folders'){
      foldersCard.append(item);
    }else{
      paneInstalled.append(item);
    }
  });

  // Ajout des badges de categorie sur les cartes installees
  const catLabels={vpn:'VPN',download:'Téléchargement',arr:'*arr',media:'Média',ui:'Interface'};
  paneInstalled.querySelectorAll('.card:not(.add)').forEach(card=>{
    const strong=card.querySelector('.title strong');
    const lbl=catLabels[card.dataset.category||''];
    if(strong&&lbl){
      const chip=document.createElement('span');chip.className='svc-cat-chip';chip.textContent=lbl;
      strong.append(chip);
    }
  });

  const installedCount=paneInstalled.querySelectorAll('.card:not(.add)').length;
  const catalogCount=paneCatalog.querySelectorAll('.card.add').length;
  servicesView.append(headerRow,tabsBar,paneInstalled,paneCatalog,paneFolders);
  const ic=$('svc-tab-installed-count');if(ic)ic.textContent=String(installedCount);
  const cc=$('svc-tab-catalog-count');if(cc)cc.textContent=String(catalogCount);
  if(!hasCatalog||!catalogCount){
    const catBtn=tabsBar.querySelector('[data-svc-tab="catalog"]');
    if(catBtn)catBtn.hidden=true;
  }
  tabsBar.querySelectorAll('.svc-tab').forEach(btn=>{
    btn.addEventListener('click',()=>showSvcTab(btn.dataset.svcTab||'installed'));
  });
  catalogSearch.addEventListener('input',()=>{
    const q=(catalogSearch.value||'').trim().toLowerCase();
    paneCatalog.querySelectorAll('.card.add').forEach(c=>{
      c.classList.toggle('pa-hidden',Boolean(q&&!(c.textContent||'').toLowerCase().includes(q)));
    });
  });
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
  if(target==='maintenance'&&!auditLoaded){loadPreflightAudit();}
  if(target==='overview'){loadCockpitLogs();}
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
  servicesView.querySelectorAll('.card:not(.add)').forEach(card=>{
    const dot=card.querySelector('.dot');
    const isUp=dot&&dot.classList.contains('up');
    const hasUpd=!!card.querySelector('button.upgrade');
    const cat=card.dataset.category||'';
    const text=(card.textContent||'').toLowerCase();
    const matchQuery=!svcQuery||text.includes(svcQuery);
    const matchCat=svcCat==='all'||cat===svcCat;
    let matchFilter=true;
    if(svcFilter==='up')matchFilter=isUp;
    else if(svcFilter==='down')matchFilter=!isUp;
    else if(svcFilter==='upd')matchFilter=hasUpd;
    card.classList.toggle('pa-hidden',!(matchQuery&&matchCat&&matchFilter));
  });
}
const searchInput=$('pa-service-search');
if(searchInput)searchInput.addEventListener('input',e=>{svcQuery=(e.target.value||'').trim().toLowerCase();applyServiceFilters();});
const catSelect=$('pa-service-cat');
if(catSelect)catSelect.addEventListener('change',e=>{svcCat=e.target.value||'all';applyServiceFilters();});
document.querySelectorAll('#pa-service-filters .pa-pill').forEach(btn=>{
  btn.addEventListener('click',()=>{
    const f=btn.dataset.filter||'all';
    if(f==='add'){showSvcTab('catalog');return;}
    showSvcTab('installed');
    document.querySelectorAll('#pa-service-filters .pa-pill').forEach(b=>b.classList.toggle('active',b===btn));
    svcFilter=f;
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
    const kpiCount=$('kpi-stack-count');if(kpiCount)kpiCount.textContent=d.engine_available===false?'ERR':up+'/'+total;
    syncCockpitServices(d.services||[]);
    window.PlugArrMap.updateStatus(d);
    setTimeout(applyServiceFilters,20);
  }).catch(()=>window.PlugArrMap.updateStatus({engine_available:false}));
  if(input==='/api/status'&&!r.ok)window.PlugArrMap.updateStatus({engine_available:false});
  if(input==='/api/doctor'&&r.ok)r.clone().json().then(d=>{renderFindings(d);loadPreflightAudit();}).catch(()=>{});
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
    const totalUp=d.debits.reduce((s,c)=>s+(c.ok&&typeof c.up==='number'?c.up:0),0);
    const bw=$('metric-bandwidth');if(bw)bw.textContent='↓ '+debit(totalDown);
    renderVpn(d.vpn);
    renderCockpitKpis(d,totalDown,totalUp);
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

// -------------------- Onglets internes Parametres --------------------
function showPrefTab(tab){
  document.querySelectorAll('#pref-tabs .pref-tab').forEach(btn=>{
    const on=btn.dataset.prefTab===tab;
    btn.classList.toggle('active',on);
    btn.setAttribute('aria-selected',String(on));
  });
  document.querySelectorAll('#preferences .pref-pane').forEach(pane=>{
    pane.hidden=pane.dataset.prefPane!==tab;
  });
}
document.querySelectorAll('#pref-tabs .pref-tab').forEach(btn=>{
  btn.addEventListener('click',()=>showPrefTab(btn.dataset.prefTab||'general'));
});

// -------------------- Cockpit KPIs & Live Logs (#1) --------------------
let knownServices=[];
let hasVpnConfigured=false;
let cockpitLogLevel='ALL';
let cockpitLogAuto=true;
let cockpitLogsBusy=false;

function setKpiState(cardId,pillId,state,pillText){
  const card=$(cardId),pill=$(pillId);
  if(card){
    card.classList.toggle('is-ok',state==='ok');
    card.classList.toggle('is-warn',state==='warn');
    card.classList.toggle('is-err',state==='err');
  }
  if(pill){
    pill.textContent=pillText;
    pill.className='kpi-pill'+(state?' '+state:'');
  }
}

function renderCockpitKpis(d,totalDown,totalUp){
  const v=d.vpn,vc=d.vpn_config||{},pf=d.port_forward;
  hasVpnConfigured=Boolean(vc.enabled||v!=null);
  const ipEl=$('kpi-vpn-ip'),provEl=$('kpi-vpn-provider');
  if(!hasVpnConfigured){
    if(ipEl)ipEl.textContent='Sans VPN';
    if(provEl)provEl.textContent='Trafic direct sans Gluetun';
    setKpiState('kpi-vpn-ip-card','kpi-vpn-country','warn','OFF');
  }else if(v&&v.ok){
    if(ipEl)ipEl.textContent=v.ip||'Active';
    if(provEl)provEl.textContent=[v.ville,v.pays,v.operateur].filter(Boolean).join(' · ')||'Tunnel WireGuard / VPN';
    setKpiState('kpi-vpn-ip-card','kpi-vpn-country','ok',(v.pays||'VPN').slice(0,12));
  }else{
    if(ipEl)ipEl.textContent='Injoignable';
    if(provEl)provEl.textContent=(v&&v.detail)||'Tunnel Gluetun hors ligne';
    setKpiState('kpi-vpn-ip-card','kpi-vpn-country','err','ERR');
  }

  const pfEl=$('kpi-vpn-pf'),pfSub=$('kpi-vpn-pf-sub');
  if(!hasVpnConfigured||pf==null){
    if(pfEl)pfEl.textContent='—';
    if(pfSub)pfSub.textContent='VPN désactivé';
    setKpiState('kpi-vpn-pf-card','kpi-vpn-pf-badge','','N/A');
  }else if(!pf.supported){
    if(pfEl)pfEl.textContent='Non géré';
    if(pfSub)pfSub.textContent='Fournisseur sans port forwarding';
    setKpiState('kpi-vpn-pf-card','kpi-vpn-pf-badge','','—');
  }else if(pf.port){
    if(pfEl)pfEl.textContent=String(pf.port);
    if(pfSub)pfSub.textContent='Annoncé par Gluetun';
    setKpiState('kpi-vpn-pf-card','kpi-vpn-pf-badge','ok','Actif');
  }else{
    if(pfEl)pfEl.textContent='En attente';
    if(pfSub)pfSub.textContent='Aucun port entrant détecté';
    setKpiState('kpi-vpn-pf-card','kpi-vpn-pf-badge','warn','Attente');
  }

  const ksEl=$('kpi-vpn-ks'),ksSub=$('kpi-vpn-ks-sub');
  if(!hasVpnConfigured){
    if(ksEl)ksEl.textContent='Inactif';
    if(ksSub)ksSub.textContent='Aucun tunnel Gluetun';
    setKpiState('kpi-vpn-ks-card','kpi-vpn-ks-badge','warn','OFF');
  }else if(v&&v.ok){
    if(ksEl)ksEl.textContent='ARMÉ';
    if(ksSub)ksSub.textContent=(vc.protected_count||0)+' client(s) isolé(s) via Gluetun';
    setKpiState('kpi-vpn-ks-card','kpi-vpn-ks-badge','ok','STRICT');
  }else{
    if(ksEl)ksEl.textContent='BLOQUÉ';
    if(ksSub)ksSub.textContent='Pare-feu actif · tunnel à vérifier';
    setKpiState('kpi-vpn-ks-card','kpi-vpn-ks-badge','err','ALERTE');
  }

  const spd=$('kpi-stack-speed'),res=$('kpi-stack-res');
  if(spd)spd.textContent='↓ '+debit(totalDown)+(totalUp?' · ↑ '+debit(totalUp):'');
  const cs=d.conteneurs||[];
  if(res){
    if(cs.length){
      const cpuSum=cs.reduce((s,c)=>s+(typeof c.cpu_pct==='number'?c.cpu_pct:0),0);
      const memSum=cs.reduce((s,c)=>s+(typeof c.memoire==='number'?c.memoire:0),0);
      res.textContent='CPU '+nb(cpuSum,1)+' % · RAM '+octets(memSum);
    }else if(d.disques&&d.disques[0]){
      res.textContent=taille(d.disques[0].libre)+' libres ('+nb(100-d.disques[0].utilise_pct,0)+' %)';
    }
  }
}

function syncCockpitServices(list){
  const ids=(list||[]).map(s=>typeof s==='string'?s:s.id).filter(Boolean);
  if(!ids.length)return;
  knownServices=ids;
  const sel=$('cockpit-log-service');
  if(!sel)return;
  const prev=sel.value||'all';
  sel.replaceChildren();
  const optAll=document.createElement('option');optAll.value='all';optAll.textContent='Service : Tous';sel.append(optAll);
  ids.forEach(id=>{
    const o=document.createElement('option');o.value=id;o.textContent=id;sel.append(o);
  });
  sel.value=ids.includes(prev)?prev:'all';
}

async function loadCockpitLogs(){
  const box=$('cockpit-log-output');
  if(!box||cockpitLogsBusy)return;
  cockpitLogsBusy=true;
  const sel=$('cockpit-log-service');
  const svc=(sel&&sel.value)||'all';
  try{
    const d=await api('logs?service='+encodeURIComponent(svc)+'&tail=60&level='+encodeURIComponent(cockpitLogLevel));
    if(Array.isArray(d.services)&&d.services.length&&!knownServices.length)syncCockpitServices(d.services);
    const rows=d.lines||[];
    box.replaceChildren();
    if(!rows.length){
      const empty=el('span','Aucun journal pour ce filtre.');empty.className='log-empty';box.append(empty);
    }else{
      rows.forEach(r=>{
        const line=document.createElement('div');line.className='log-row';
        const lvl=el('span',r.level||'INFO');lvl.className='log-lvl log-lvl-'+(r.level||'INFO');
        const tag=el('span','['+(r.service||svc)+']');tag.className='log-svc';
        line.append(lvl,tag,document.createTextNode(r.text||''));
        box.append(line);
      });
      box.scrollTop=box.scrollHeight;
    }
  }catch(err){
    box.replaceChildren();
    const e=el('span','Journaux indisponibles : '+(err.message||'erreur'));e.className='log-empty';box.append(e);
  }finally{cockpitLogsBusy=false;}
}

const logSvcSel=$('cockpit-log-service');
if(logSvcSel)logSvcSel.onchange=()=>loadCockpitLogs();
document.querySelectorAll('#cockpit-log-levels button').forEach(btn=>{
  btn.onclick=()=>{
    cockpitLogLevel=btn.dataset.lvl||'ALL';
    document.querySelectorAll('#cockpit-log-levels button').forEach(b=>b.classList.toggle('active',b===btn));
    loadCockpitLogs();
  };
});
const logAutoBtn=$('cockpit-log-auto');
if(logAutoBtn)logAutoBtn.onclick=()=>{
  cockpitLogAuto=!cockpitLogAuto;
  logAutoBtn.classList.toggle('active',cockpitLogAuto);
  logAutoBtn.setAttribute('aria-pressed',String(cockpitLogAuto));
  logAutoBtn.textContent=cockpitLogAuto?'Auto 4s':'En pause';
};
const logRefBtn=$('cockpit-log-refresh');
if(logRefBtn)logRefBtn.onclick=()=>loadCockpitLogs();
setInterval(()=>{if(!document.hidden&&cockpitLogAuto&&activeView==='overview')loadCockpitLogs();},4000);

// -------------------- Audit & Preflight (#3) --------------------
let auditLoaded=false;
async function loadPreflightAudit(){
  auditLoaded=true;
  const tbody=$('audit-table-body'),sub=$('audit-subtitle'),thOwner=$('audit-th-owner');
  const fixBox=$('audit-fix-box'),fixCmd=$('audit-fix-cmd');
  const ring=$('audit-gauge-ring'),scoreEl=$('audit-score-val'),issuesEl=$('audit-issues');
  if(!tbody)return;
  try{
    const d=await api('preflight-audit');
    const isWin=d.platform==='windows';
    if(sub)sub.textContent=isWin
      ?'Hôte Windows — vérification des chemins hôte, droits d’accès et espace disque'
      :'Hôte POSIX — UID/GID cible : '+d.target_uid+':'+d.target_gid+(d.ids_certain?'':' (à vérifier)');
    if(thOwner)thOwner.textContent=isWin?'Chemin hôte':'Propriétaire';
    tbody.replaceChildren();
    (d.mounts||[]).forEach(m=>{
      const tr=document.createElement('tr');
      const tdPath=el('td',m.container_path);tdPath.className='mono';
      const tdHl=document.createElement('td');
      if(m.hardlinks==='ok'){const p=el('span','OK');p.className='kpi-pill ok';tdHl.append(p);}
      else if(m.hardlinks==='warn'){const p=el('span','Volumes séparés');p.className='kpi-pill err';tdHl.append(p);}
      else{tdHl.textContent='—';}
      const tdRw=document.createElement('td');
      const rwPill=el('span',m.writable==='ok'?'RW OK':m.writable==='missing'?'Absent':'Erreur RW');
      rwPill.className='kpi-pill '+(m.writable==='ok'?'ok':m.writable==='missing'?'warn':'err');
      tdRw.append(rwPill);
      const tdOwn=el('td',m.owner||'—');tdOwn.className='mono';
      if(!m.owner_ok&&m.exists)tdOwn.style.color='var(--warn)';
      const freeTxt=(m.free_bytes!=null&&m.total_bytes!=null)?taille(m.free_bytes)+' / '+taille(m.total_bytes):'—';
      const tdFree=el('td',freeTxt);tdFree.className='mono';
      tr.append(tdPath,tdHl,tdRw,tdOwn,tdFree);
      tbody.append(tr);
    });
    if(fixBox&&fixCmd){
      if(d.fix_command){fixCmd.textContent=d.fix_command;fixBox.hidden=false;}
      else{fixBox.hidden=true;}
    }
    const sc=typeof d.score==='number'?d.score:0;
    if(scoreEl)scoreEl.textContent=sc+' %';
    if(ring){
      const offset=Math.round(264*(1-sc/100));
      ring.setAttribute('stroke-dashoffset',String(offset));
      ring.setAttribute('stroke',sc>=90?'#3fb984':sc>=70?'#f59e0b':'#e4485c');
    }
    if(issuesEl){
      issuesEl.replaceChildren();
      const list=d.issues||[];
      if(!list.length){issuesEl.append(el('li','Tous les contrôles préflight sont conformes.'));}
      else{list.forEach(msg=>issuesEl.append(el('li',msg)));}
    }
  }catch(err){
    tbody.replaceChildren();
    const tr=document.createElement('tr');const td=el('td','Audit indisponible : '+(err.message||'erreur'));td.colSpan=5;tr.append(td);tbody.append(tr);
  }
}
const btnAuditRefresh=$('btn-audit-refresh');
if(btnAuditRefresh)btnAuditRefresh.onclick=()=>loadPreflightAudit();
const btnFixCopy=$('audit-fix-copy');
if(btnFixCopy)btnFixCopy.onclick=()=>{
  const txt=($('audit-fix-cmd')&&$('audit-fix-cmd').textContent)||'';
  if(txt&&navigator.clipboard)navigator.clipboard.writeText(txt).then(()=>{btnFixCopy.textContent='Copié ✓';setTimeout(()=>{btnFixCopy.textContent='Copier la commande';},1400);});
};

// -------------------- Palette de commandes Ctrl+K (#2) --------------------
let cmdSelectedIndex=0;
let cmdFiltered=[];

function buildPaletteCommands(){
  const items=[
    {id:'nav-overview',cmd:'aller → vue d’ensemble',desc:'Afficher le cockpit KPI VPN et les journaux temps réel',kbd:'G O',run:()=>{location.hash='#overview';showView('overview');closePalette();return 'Vue d’ensemble ouverte.';}},
    {id:'nav-services',cmd:'aller → services',desc:'Gérer les conteneurs, clés API et actions groupées',kbd:'G S',run:()=>{location.hash='#services';showView('services');closePalette();return 'Vue Services ouverte.';}},
    {id:'nav-connections',cmd:'aller → connexions',desc:'Ouvrir la topologie et l’inspecteur de nœuds',kbd:'G C',run:()=>{location.hash='#connections';showView('connections');closePalette();return 'Vue Connexions ouverte.';}},
    {id:'nav-maintenance',cmd:'aller → maintenance',desc:'Ouvrir l’audit préflight, les sauvegardes et le diagnostic',kbd:'G M',run:()=>{location.hash='#maintenance';showView('maintenance');closePalette();return 'Vue Maintenance ouverte.';}},
    {id:'nav-indexers',cmd:'aller → indexeurs',desc:'Gérer les indexeurs Prowlarr',kbd:'G I',run:()=>{location.hash='#indexers';showView('indexers');closePalette();return 'Vue Indexeurs ouverte.';}},
    {id:'nav-veille',cmd:'aller → veille',desc:'Ouvrir les débits, disques et métriques conteneurs',kbd:'G V',run:()=>{location.hash='#veille';showView('veille');closePalette();return 'Vue Veille ouverte.';}},
    {id:'act-doctor',cmd:'doctor / diagnostic',desc:'Lancer plugarr doctor et rafraîchir l’audit préflight',kbd:'D R',run:async()=>{location.hash='#maintenance';showView('maintenance');closePalette();const b=$('btn-doctor');if(b)b.click();return 'Diagnostic lancé.';}},
    {id:'act-audit',cmd:'audit préflight',desc:'Recalculer hardlinks, droits et espace disque',kbd:'A P',run:async()=>{location.hash='#maintenance';showView('maintenance');await loadPreflightAudit();closePalette();return 'Audit préflight actualisé.';}},
    {id:'act-test-links',cmd:'tester toutes les connexions',desc:'Exécuter les tests API sur toutes les liaisons *arr',kbd:'T C',run:async()=>{location.hash='#connections';showView('connections');const b=$('btn-test-all-connections');if(b)b.click();closePalette();return 'Tests des connexions lancés.';}},
    {id:'act-backup',cmd:'backup config',desc:'Créer une sauvegarde .zip de la configuration PlugArr',kbd:'B C',run:async()=>{const d=await api('backup',{});refresh();return 'Sauvegarde créée : '+(d.archive||'OK');}},
    {id:'act-logs',cmd:'actualiser les journaux',desc:'Recharger les journaux caviardés du cockpit',kbd:'L R',run:async()=>{location.hash='#overview';showView('overview');await loadCockpitLogs();closePalette();return 'Journaux actualisés.';}},
    {id:'act-rewire',cmd:'recâbler la pile',desc:'Réappliquer le câblage PlugArr entre les services',kbd:'R W',run:async()=>{if(!window.confirm('Recâbler la pile maintenant ?'))return 'Annulé.';const d=await api('rewire',{});return d.message||'Recâblage terminé.';}}
  ];
  if(hasVpnConfigured){
    items.splice(6,0,
      {id:'act-vpn-rec',cmd:'reconnecter vpn (gluetun)',desc:'Relancer le tunnel WireGuard sans couper les conteneurs',kbd:'V R',run:async()=>{if(!window.confirm('Reconnecter le tunnel VPN Gluetun ?'))return 'Annulé.';const d=await api('vpn/reconnect',{});veille();return d.message||'Tunnel VPN reconnecté.';}},
      {id:'act-gluetun-rst',cmd:'restart gluetun',desc:'Redémarrer le conteneur Gluetun',kbd:'G R',run:async()=>{if(!window.confirm('Redémarrer le conteneur Gluetun ?'))return 'Annulé.';await api('action',{service:'gluetun',action:'restart'});return 'gluetun redémarré.';}}
    );
  }
  knownServices.forEach(sid=>{
    items.push({id:'log-'+sid,cmd:'logs '+sid,desc:'Afficher les journaux caviardés de '+sid,kbd:'LOG',run:()=>{openLogs(sid);closePalette();return 'Journaux filtrés sur '+sid+'.';}});
  });
  return items;
}

function renderPalette(){
  const inp=$('pa-cmd-input'),list=$('pa-cmd-list');
  if(!inp||!list)return;
  const q=(inp.value||'').trim().toLowerCase();
  const all=buildPaletteCommands();
  cmdFiltered=all.filter(c=>c.cmd.toLowerCase().includes(q)||c.desc.toLowerCase().includes(q));
  if(cmdSelectedIndex>=cmdFiltered.length)cmdSelectedIndex=0;
  list.replaceChildren();
  if(!cmdFiltered.length){
    const empty=el('div','Aucune commande trouvée.');empty.className='cmd-output';list.append(empty);return;
  }
  cmdFiltered.forEach((item,idx)=>{
    const btn=document.createElement('button');btn.type='button';
    btn.className='cmd-item'+(idx===cmdSelectedIndex?' selected':'');
    const left=document.createElement('div');
    left.append(el('strong',item.cmd),el('span',item.desc));
    const k=el('kbd',item.kbd);
    btn.append(left,k);
    btn.onclick=()=>runPaletteItem(idx);
    list.append(btn);
  });
}

async function runPaletteItem(idx){
  const item=cmdFiltered[idx];
  const out=$('pa-cmd-output');
  if(!item)return;
  if(out)out.textContent='$ plugarr '+item.cmd+' …';
  try{
    const msg=await item.run();
    if(out)out.textContent='$ plugarr '+item.cmd+' → '+(msg||'OK');
  }catch(err){
    if(out)out.textContent='$ erreur : '+(err.message||'opération impossible');
  }
}

function openPalette(){
  const bd=$('pa-cmd-backdrop'),inp=$('pa-cmd-input');
  if(!bd)return;
  bd.hidden=false;cmdSelectedIndex=0;
  if(inp){inp.value='';setTimeout(()=>inp.focus(),15);}
  renderPalette();
}
function closePalette(){
  const bd=$('pa-cmd-backdrop');
  if(bd)bd.hidden=true;
}
function openLogs(service){
  location.hash='#overview';showView('overview');
  const sel=$('cockpit-log-service');
  if(sel&&service){
    if(![...sel.options].some(o=>o.value===service)){
      const o=document.createElement('option');o.value=service;o.textContent=service;sel.append(o);
    }
    sel.value=service;
  }
  loadCockpitLogs();
  const card=$('cockpit-logs-card');
  if(card)card.scrollIntoView({behavior:'smooth',block:'nearest'});
}

const cmdBtn=$('btn-cmd-palette');
if(cmdBtn)cmdBtn.onclick=()=>openPalette();
const cmdBackdrop=$('pa-cmd-backdrop');
if(cmdBackdrop)cmdBackdrop.addEventListener('click',e=>{if(e.target===cmdBackdrop)closePalette();});
const cmdInput=$('pa-cmd-input');
if(cmdInput){
  cmdInput.addEventListener('input',()=>{cmdSelectedIndex=0;renderPalette();});
  cmdInput.addEventListener('keydown',e=>{
    if(e.key==='ArrowDown'){e.preventDefault();if(cmdFiltered.length){cmdSelectedIndex=(cmdSelectedIndex+1)%cmdFiltered.length;renderPalette();}}
    else if(e.key==='ArrowUp'){e.preventDefault();if(cmdFiltered.length){cmdSelectedIndex=(cmdSelectedIndex-1+cmdFiltered.length)%cmdFiltered.length;renderPalette();}}
    else if(e.key==='Enter'){e.preventDefault();runPaletteItem(cmdSelectedIndex);}
  });
}
document.addEventListener('keydown',e=>{
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){
    e.preventDefault();
    const bd=$('pa-cmd-backdrop');
    if(bd&&bd.hidden)openPalette();else closePalette();
  }else if(e.key==='Escape'){
    closePalette();
  }
});
window.PlugArrConsole={showView,openLogs,openPalette};

showView((location.hash||'#overview').slice(1));
refresh();graph();veille();loadCockpitLogs();setInterval(refresh,15000);setInterval(veille,5000);document.addEventListener('visibilitychange',veille);api('status').catch(()=>{});
})();
</script>'''

CMD_PALETTE = '''<div id="pa-cmd-backdrop" class="pa-cmd-backdrop" hidden role="dialog" aria-modal="true" aria-label="Palette de commandes PlugArr">
  <div class="pa-cmd-dialog">
    <div class="cmd-input-row">
      <input id="pa-cmd-input" type="search" placeholder="Exécuter une action ou ouvrir une vue… (ex: vpn, doctor, logs, backup)" aria-label="Rechercher une commande">
      <kbd>ESC</kbd>
    </div>
    <div id="pa-cmd-list" class="cmd-list"></div>
    <div id="pa-cmd-output" class="cmd-output">$ Prêt — Ctrl+K pour ouvrir/fermer · Entrée pour exécuter</div>
  </div>
</div>'''


def enhance(page):
    page = page.replace('<html ', '<html data-theme="brand" ', 1)
    page = page.replace('</head>', STYLE + ADMIN_REDESIGN + connection_map.STYLE + '</head>')
    page = page.replace('<div class="wrap">', '<div class="wrap">' + MARKUP, 1)
    page = page.replace('</header>', '</header>' + OVERVIEW + VEILLE, 1)
    page = page.replace('  <h2>Services</h2>', '  <h2 id="services">Services</h2>')
    page = page.replace('  <footer>', PANELS + '  <footer>')
    return page.replace('</body>', CMD_PALETTE + connection_map.script() + SCRIPT + '</body>')
