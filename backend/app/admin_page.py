"""The /admin page (HTML, CSS, JS), styled like the Maitri Android app.

Presentation only: the routes, claims, audit logging and polling all live in admin.py and admin_incidents.py, and this
page calls them exactly as before. Colours are the app's (ui/theme/Theme.kt and MaitriPalette in ui/MaitriHome.kt),
the font is the app's Inter (served by admin.py: font), and the artwork is converted from the app's drawables
(admin_look.py). Extra icons not in the app are drawn here in the same style (24 px grid, 1.7 stroke, round caps).
"""
from app import admin_look as art

FIREBASE = "https://www.gstatic.com/firebasejs/13.4.0/"
LEAFLET_HOST = "https://unpkg.com"
LEAFLET = LEAFLET_HOST + "/leaflet@1.9.4/dist/"
OSM_TILES = "https://tile.openstreetmap.org"
FONT_PATH = "/admin/assets/inter.ttf"


def _outline(paths: str) -> str:
    return ('<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{paths}</svg>')


def _logo(prefix: str) -> str:
    """The logo uses gradient ids; each copy gets its own so a hidden copy never breaks a visible one."""
    return art.MAITRI_LOGO.replace("glogo_", prefix)


SUN = _outline('<circle cx="12" cy="12" r="4"/><path d="M12 2.75v1.5M12 19.75v1.5M4.75 12h-1.5M20.75 12h-1.5M6.87 6.87 5.81 5.81M18.19 18.19l-1.06-1.06M6.87 17.13l-1.06 1.06M18.19 5.81l-1.06 1.06"/>')
MOON = _outline('<path d="M20.25 14.6A8.25 8.25 0 0 1 9.4 3.75a8.25 8.25 0 1 0 10.85 10.85Z"/>')
SYSTEM = _outline('<rect x="3.25" y="4.25" width="17.5" height="12" rx="2.5"/><path d="M9 20.25h6M12 16.25v4"/>')
LOGOUT = _outline('<path d="M14.25 4.25h-6.5a2.5 2.5 0 0 0-2.5 2.5v10.5a2.5 2.5 0 0 0 2.5 2.5h6.5"/><path d="M15.75 8.25 19.5 12l-3.75 3.75M19.25 12H10"/>')
COPY = _outline('<rect x="8.25" y="8.25" width="11.5" height="11.5" rx="2.5"/><path d="M15.75 8.25v-1.5a2.5 2.5 0 0 0-2.5-2.5h-6.5a2.5 2.5 0 0 0-2.5 2.5v6.5a2.5 2.5 0 0 0 2.5 2.5h1.5"/>')
EXTERNAL = _outline('<path d="M13.75 4.25h6v6M19.5 4.5 11 13"/><path d="M17.75 13.75v3.5a2.5 2.5 0 0 1-2.5 2.5h-8.5a2.5 2.5 0 0 1-2.5-2.5v-8.5a2.5 2.5 0 0 1 2.5-2.5h3.5"/>')
ALERT = _outline('<path d="M10.3 4.6 3.4 16.6a2 2 0 0 0 1.7 3h13.8a2 2 0 0 0 1.7-3L13.7 4.6a2 2 0 0 0-3.4 0Z"/><path d="M12 9.5v4M12 16.75v.01"/>')
PHONE = _outline('<path d="M8.6 4.25H6.1a1.85 1.85 0 0 0-1.85 2c.6 7 6.5 12.9 13.5 13.5a1.85 1.85 0 0 0 2-1.85v-2.5l-3.6-1.5-1.9 1.9a10.5 10.5 0 0 1-4.6-4.6l1.9-1.9Z"/>')
POLICE = _outline('<path d="M3.75 9.25 12 4.5l8.25 4.75"/><path d="M5.25 10v8.25M9.75 10v8.25M14.25 10v8.25M18.75 10v8.25M3.75 19.5h16.5"/>')
GOOGLE = ('<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path fill="#4285F4" d="M21.6 12.23c0-.68-.06-1.36-.18-2.02H12v3.82h5.4a4.62 4.62 0 0 1-2 3.03v2.5h3.24c1.9-1.75 2.96-4.33 2.96-7.33Z"/>'
          '<path fill="#34A853" d="M12 22c2.7 0 4.97-.9 6.63-2.43l-3.24-2.51c-.9.6-2.05.96-3.39.96-2.6 0-4.81-1.76-5.6-4.12H3.06v2.59A10 10 0 0 0 12 22Z"/>'
          '<path fill="#FBBC05" d="M6.4 13.9a6 6 0 0 1 0-3.8V7.51H3.06a10 10 0 0 0 0 8.98L6.4 13.9Z"/>'
          '<path fill="#EA4335" d="M12 5.98c1.47 0 2.79.5 3.83 1.5l2.87-2.87A9.6 9.6 0 0 0 12 2a10 10 0 0 0-8.94 5.51L6.4 10.1C7.19 7.74 9.4 5.98 12 5.98Z"/></svg>')

CSS = """
@font-face{font-family:Inter;src:url(%FONT%) format("truetype");font-weight:100 900;font-style:normal;font-display:swap}
:root{color-scheme:light;--bg:#FFF9FA;--surface:#FFFFFF;--card:#F9DCE6;--subtle:#FBE7EE;--ink:#40303A;--muted:#725C66;
 --accent:#B82055;--on-accent:#FFFFFF;--divider:#F2DCE3;--verified:#0F7A4D;--on-verified:#FFFFFF;--approve-bg:#0F7A4D;--approve-ink:#FFFFFF;--pending:#B45309;
 --sos:#C91F59;--teal:#0E9F8E;--teal-ink:#0B7468;--shadow:0 1px 2px rgba(64,48,58,.05),0 6px 18px rgba(184,32,85,.07);
 --neutral:rgba(0,0,0,.07)}
:root[data-scheme=dark]{color-scheme:dark;--bg:#19151B;--surface:#28212A;--card:#36232F;--subtle:#241B25;--ink:#FAEFF5;--muted:#C3ADBA;
 --accent:#FF9CBE;--on-accent:#19151B;--divider:#48323F;--verified:#6EE7A8;--on-verified:#19151B;--approve-bg:color-mix(in srgb,#6EE7A8 20%,#28212A);--approve-ink:#6EE7A8;--pending:#FCD34D;
 --sos:#C91F59;--teal:#0E9F8E;--teal-ink:#5ED6C5;--shadow:none;--neutral:rgba(255,255,255,.12)}
*{box-sizing:border-box}
html,body{margin:0;background:var(--bg);color:var(--ink)}
body{font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;font-size:14px;line-height:1.45;-webkit-font-smoothing:antialiased}
svg{display:block}
button,input,textarea{font:inherit;color:inherit}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
[hidden]{display:none!important}
.muted{color:var(--muted)} .small{font-size:12px}
/* Layout: rail on wide screens, bottom bar like the app on phones */
.shell{display:flex;min-height:100vh}
.main{flex:1;min-width:0;max-width:1240px;margin:0 auto;padding:20px 24px 40px}
.nav{display:flex;gap:4px}
.nav button{border:0;background:none;cursor:pointer;display:flex;flex-direction:column;align-items:center;gap:3px;color:var(--muted);
 font-size:11px;font-weight:500;padding:8px 4px 6px;border-radius:14px;transition:color .2s ease}
.nav .pill{position:relative;width:52px;height:30px;border-radius:15px;display:grid;place-items:center;transition:background-color .2s ease,transform .15s ease}
.nav .pill svg{width:22px;height:22px}
.nav button[aria-current=page]{color:var(--accent);font-weight:600}
.nav button[aria-current=page] .pill{background:var(--card)}
.nav button:active .pill{transform:scale(.94)}
.nav .badge{position:absolute;top:-3px;right:2px;min-width:17px;height:17px;padding:0 4px;border-radius:9px;background:var(--sos);color:#fff;
 font-size:10px;font-weight:700;line-height:17px;text-align:center;box-shadow:0 0 0 2px var(--bg)}
@media (min-width:900px){
 /* A floating rounded card, like the app's bottom bar turned sideways; spacing, no line, separates it. */
 .nav{position:sticky;top:12px;align-self:flex-start;height:calc(100vh - 24px);margin:12px 0 12px 12px;flex-direction:column;
  width:96px;flex:none;padding:84px 8px 16px;background:var(--surface);border-radius:24px;box-shadow:var(--shadow)}
 .nav button{padding:10px 2px}
 .nav .badge{box-shadow:0 0 0 2px var(--surface)}
}
@media (max-width:899.98px){
 .nav{position:fixed;left:0;right:0;bottom:0;z-index:1000;justify-content:space-around;background:var(--bg);border-top:1px solid var(--divider);
  padding:4px 24px calc(6px + env(safe-area-inset-bottom))}
 .nav button{flex:1;max-width:160px}
 body.has-nav .main{padding-bottom:110px}
 .main{padding:16px 16px 32px}
}
/* Header like the app's Home: logo tile + wordmark, eyebrow, big title */
.top{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:10px;text-decoration:none}
.logo-tile{width:46px;height:46px;flex:none}
.logo-tile svg{width:100%;height:100%}
.wordmark{height:24px;width:auto}
.wordmark svg{height:24px;width:auto}
.wm-dark{display:none} :root[data-scheme=dark] .wm-light{display:none} :root[data-scheme=dark] .wm-dark{display:inline}
.tools{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.email{max-width:240px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;background:var(--surface);color:var(--muted);
 border-radius:999px;padding:7px 12px;font-size:12px;box-shadow:var(--shadow)}
.seg{display:inline-flex;background:var(--surface);border-radius:999px;padding:3px;gap:2px;box-shadow:var(--shadow)}
.seg button{border:0;background:none;cursor:pointer;width:34px;height:30px;border-radius:999px;display:grid;place-items:center;color:var(--muted);
 transition:background-color .2s ease,color .2s ease}
.seg button svg{width:18px;height:18px}
.seg button[aria-pressed=true]{background:var(--card);color:var(--accent)}
.head{margin:22px 0 18px}
.eyebrow{margin:0;color:var(--accent);font-size:11px;font-weight:600;letter-spacing:.13em;text-transform:uppercase}
h1{margin:6px 0 0;font-size:30px;line-height:1.15;font-weight:600;letter-spacing:-.01em}
h2{margin:0;font-size:20px;line-height:1.25;font-weight:600}
h3{margin:22px 0 10px;font-size:17px;font-weight:600}
@media (max-width:899.98px){h1{font-size:26px}}
.who{display:none;margin:6px 0 0;color:var(--muted);font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
@media (max-width:599.98px){
 .top{flex-wrap:nowrap}.wordmark,.wordmark svg{height:20px}.logo-tile{width:40px;height:40px}
 .email{display:none}.who{display:block}
 #out{width:40px;height:40px;padding:0}#out .lbl{display:none}
 .seg button{width:30px}
 .line .btn.small{width:44px;height:44px;padding:0;flex:none}.line .btn.small .lbl{display:none}.line .btn.small svg{width:20px;height:20px}
 .line{gap:12px;padding:14px}.line+.line::before{left:66px}
}
/* Buttons: pills with press feedback */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;border:0;cursor:pointer;border-radius:999px;padding:11px 18px;
 font-weight:600;font-size:14px;background:var(--card);color:var(--accent);text-decoration:none;
 transition:transform .15s ease,background-color .2s ease,box-shadow .2s ease,opacity .2s ease}
.btn svg{width:18px;height:18px;flex:none}
.btn:hover{filter:brightness(.98)} .btn:active{transform:scale(.97)}
.btn:disabled{opacity:.5;cursor:default;transform:none}
.btn.primary{background:var(--accent);color:var(--on-accent)}
.btn.green{background:var(--approve-bg);color:var(--approve-ink)}
.btn.outline{background:transparent;color:var(--accent);box-shadow:inset 0 0 0 1.5px var(--accent)}
.btn.sos{background:var(--sos);color:#fff}
.btn.small{padding:7px 14px;font-size:13px}
.btn.block{width:100%;padding:14px 18px;font-size:15px}
.btn.surface{background:var(--surface);box-shadow:var(--shadow)}
/* Chips */
.chips{display:flex;gap:8px;overflow-x:auto;padding:2px 2px 6px;margin:0 0 14px;scrollbar-width:none}
.fchip{border:0;cursor:pointer;white-space:nowrap;border-radius:10px;padding:8px 14px;font-size:13px;font-weight:500;background:var(--surface);
 color:var(--ink);box-shadow:inset 0 0 0 1px var(--divider);transition:background-color .2s ease,color .2s ease,box-shadow .2s ease,transform .15s ease}
.fchip:active{transform:scale(.97)}
.fchip[aria-pressed=true]{background:var(--card);color:var(--accent);box-shadow:inset 0 0 0 1px var(--accent)}
.chip{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:4px 10px;font-size:11.5px;font-weight:600;line-height:1.3;white-space:nowrap;
 background:var(--card);color:var(--accent)}
.chip svg{width:14px;height:14px}
.chip.ok{background:color-mix(in srgb,var(--verified) 13%,transparent);color:var(--verified)}
.chip.wait{background:color-mix(in srgb,var(--pending) 14%,transparent);color:var(--pending)}
.chip.bad{background:color-mix(in srgb,var(--accent) 13%,transparent);color:var(--accent)}
.chip.sos{background:var(--sos);color:#fff}
.chip.plain{background:var(--neutral);color:var(--muted)}
.chip.tag{border-radius:6px;padding:2px 7px;font-size:10.5px;background:var(--subtle);color:var(--muted)}
.dot{width:7px;height:7px;border-radius:50%;background:currentColor;flex:none}
.dot.pulse{animation:pulse 1.6s ease-out infinite}
@keyframes pulse{0%{box-shadow:0 0 0 0 color-mix(in srgb,currentColor 55%,transparent)}100%{box-shadow:0 0 0 7px transparent}}
/* Cards */
.grid{display:grid;grid-template-columns:minmax(280px,380px) minmax(0,1fr);gap:20px;align-items:start}
@media (max-width:1099.98px){.grid{grid-template-columns:1fr}}
.card{background:var(--surface);border-radius:24px;padding:20px;box-shadow:var(--shadow);min-width:0;scroll-margin-top:12px}
.hero{background:var(--card);border-radius:24px;padding:20px}
.stack{display:flex;flex-direction:column;gap:12px}
.req{display:block;width:100%;text-align:left;border:0;cursor:pointer;background:var(--surface);border-radius:20px;padding:16px;box-shadow:var(--shadow);
 transition:transform .15s ease,box-shadow .2s ease}
.req:active{transform:scale(.985)}
.req[aria-current=true]{box-shadow:inset 0 0 0 1.5px var(--accent),var(--shadow)}
.req.ended{cursor:default;opacity:.75}
.req .row1{display:flex;align-items:flex-start;justify-content:space-between;gap:10px}
.req .name{font-size:15px;font-weight:600;overflow:hidden;text-overflow:ellipsis}
.req .sub{margin-top:4px;color:var(--muted);font-size:12.5px}
.req .flags{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.group{background:var(--surface);border-radius:24px;box-shadow:var(--shadow);overflow:hidden}
.line{display:flex;align-items:center;gap:14px;padding:14px 16px;position:relative}
.line+.line::before{content:"";position:absolute;top:0;left:66px;right:16px;border-top:1px solid var(--divider)}
.tile{width:40px;height:40px;border-radius:14px;display:grid;place-items:center;flex:none;background:var(--subtle);color:var(--accent)}
.tile svg{width:22px;height:22px}
.line .body{flex:1;min-width:0}
.line .t{font-size:15px;font-weight:600;overflow-wrap:anywhere}
.line .s{color:var(--muted);font-size:12.5px;margin-top:2px}
.avatar{width:40px;height:40px;border-radius:50%;display:grid;place-items:center;flex:none;font-weight:700;font-size:15px;
 background:color-mix(in srgb,var(--teal) 16%,transparent);color:var(--teal-ink)}
.eta{color:var(--accent);font-size:16px;font-weight:600;white-space:nowrap}
textarea{width:100%;min-height:96px;border-radius:16px;border:1px solid var(--divider);padding:12px 14px;background:var(--bg);resize:vertical;
 transition:border-color .2s ease}
textarea:focus{border-color:var(--accent);outline:none}
.actions{display:flex;flex-direction:column;gap:10px;margin-top:14px}
@media (min-width:1100px){.actions{flex-direction:row}.actions .btn{flex:1}}
.kv{display:flex;flex-wrap:wrap;gap:6px 14px;color:var(--muted);font-size:13px;margin:8px 0 0}
/* Status line, empty, loading */
.status{margin:0 0 14px}
.note{display:flex;gap:12px;align-items:flex-start;border-radius:18px;padding:12px 16px;font-size:13.5px}
.note svg{width:20px;height:20px;flex:none;margin-top:1px}
.note.err{background:color-mix(in srgb,var(--accent) 11%,var(--bg));color:var(--accent)}
.note.ok{background:color-mix(in srgb,var(--verified) 12%,var(--bg));color:var(--verified)}
.note.info{background:var(--card);color:var(--muted)}
.note.info svg{color:var(--accent)}
.note.ended{background:color-mix(in srgb,var(--verified) 12%,var(--bg));color:var(--verified);font-weight:600;align-items:center}
.empty{display:flex;flex-direction:column;align-items:center;text-align:center;gap:10px;padding:36px 16px;color:var(--muted)}
.empty .circle{width:64px;height:64px;border-radius:50%;display:grid;place-items:center;background:var(--card);color:var(--accent)}
.empty .circle svg{width:30px;height:30px}
.empty b{color:var(--ink);font-size:15px}
.loading{display:flex;flex-direction:column;align-items:center;gap:12px;padding:40px 16px;color:var(--muted)}
.loading .logo-tile{width:64px;height:64px;animation:breathe 1.6s ease-in-out infinite}
@keyframes breathe{0%,100%{transform:scale(1);opacity:1}50%{transform:scale(.92);opacity:.75}}
/* Sign-in */
.signin{max-width:420px;margin:48px auto;text-align:center;display:flex;flex-direction:column;align-items:center;gap:14px}
.signin .logo-tile{width:72px;height:72px}
.signin .btn{background:var(--surface);color:var(--ink);box-shadow:inset 0 0 0 1px var(--divider),var(--shadow)}
/* Live incidents */
.toolbar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:0 0 14px}
.toggle{position:relative;display:inline-flex;align-items:center;gap:8px;cursor:pointer;border-radius:10px;padding:8px 12px;font-size:13px;font-weight:500;
 background:var(--surface);box-shadow:inset 0 0 0 1px var(--divider);transition:background-color .2s ease,box-shadow .2s ease}
.toggle input{position:absolute;opacity:0;width:1px;height:1px}
.toggle .sw{width:30px;height:18px;border-radius:9px;background:var(--divider);position:relative;transition:background-color .2s ease;flex:none}
.toggle .sw::after{content:"";position:absolute;top:2px;left:2px;width:14px;height:14px;border-radius:50%;background:#fff;transition:transform .2s ease;
 box-shadow:0 1px 2px rgba(0,0,0,.2)}
.toggle input:checked~.sw{background:var(--accent)}
.toggle input:checked~.sw::after{transform:translateX(12px)}
.toggle:has(input:checked){background:var(--card);box-shadow:inset 0 0 0 1px var(--accent);color:var(--accent)}
.toggle:has(input:focus-visible){outline:2px solid var(--accent);outline-offset:2px}
.mapcard{border-radius:24px;overflow:hidden;margin:14px 0;box-shadow:var(--shadow);background:var(--card)}
#map{height:460px;z-index:0;background:var(--card)}
@media (max-width:899.98px){#map{height:55vh;min-height:300px}}
:root[data-scheme=dark] .leaflet-tile-pane{filter:invert(1) hue-rotate(180deg) brightness(.82) contrast(.92) saturate(.55)}
.leaflet-container{font-family:inherit}
.leaflet-control-attribution{background:color-mix(in srgb,var(--surface) 88%,transparent)!important;color:var(--muted)!important;border-radius:10px 0 0 0;font-size:11px}
.leaflet-control-attribution a{color:var(--accent)!important}
.leaflet-bar{border:0!important;border-radius:14px!important;overflow:hidden;box-shadow:var(--shadow),0 1px 3px rgba(0,0,0,.15)!important}
.leaflet-bar a{background:var(--surface)!important;color:var(--ink)!important;border-color:var(--divider)!important}
.leaflet-tooltip{background:var(--surface);color:var(--ink);border:0;border-radius:12px;box-shadow:0 4px 14px rgba(0,0,0,.18);font-size:12.5px;padding:6px 10px}
.leaflet-tooltip-top:before{border-top-color:var(--surface)}
.mk{position:relative}
.mk svg{width:100%;height:100%;position:relative}
.mk-sos::before{content:"";position:absolute;inset:0;border-radius:50%;background:var(--sos);opacity:.35;animation:ring 1.8s ease-out infinite}
@keyframes ring{0%{transform:scale(.6);opacity:.45}100%{transform:scale(2.1);opacity:0}}
.mk-resp{border-radius:50%;background:var(--teal);box-shadow:0 0 0 3px #fff,0 1px 4px rgba(0,0,0,.3)}
.detail-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap}
.events .line{padding:10px 16px}
.events .line+.line::before{left:16px}
.evdot{width:8px;height:8px;border-radius:50%;background:var(--accent);opacity:.6;flex:none}
.sumgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px 18px;margin:6px 0 0}
.sumgrid .k{display:block;color:var(--muted);font-size:12px}
.sumgrid .v{display:block;font-weight:600;overflow-wrap:anywhere}
.police{background:var(--card);border-radius:20px;padding:16px 18px;margin:14px 0}
.police .row{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.police .actions{margin-top:12px}
.caption{margin:14px 0 -6px}
.person{background:var(--surface);border-radius:24px;box-shadow:var(--shadow);padding:16px;margin-bottom:12px}
.person .phead{display:flex;justify-content:space-between;gap:10px;align-items:flex-start}
.person .who2{display:flex;gap:12px;align-items:center;min-width:0}
.photo{width:56px;height:56px;border-radius:50%;object-fit:cover;flex:none}
.person .group{box-shadow:none;background:var(--bg);margin-top:12px}
.fields{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}
.field{display:flex;flex-direction:column;gap:5px;font-size:12.5px;color:var(--muted);font-weight:500}
.field input{border:1px solid var(--divider);border-radius:12px;padding:10px 12px;background:var(--bg);color:var(--ink);font-size:14px}
.field input:focus{border-color:var(--accent);outline:none}
#stationMap{height:300px;border-radius:20px;margin:14px 0;z-index:0}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
"""

BODY = """<div class=shell>
<nav class=nav id=views aria-label="Admin sections" hidden>
 <button type=button data-v=review hidden><span class=pill>""" + art.MAITRI_SHIELD_CHECK + """</span>Volunteer review</button>
 <button type=button data-v=ops hidden><span class=pill>""" + art.MAITRI_PIN + """<span class=badge id=opsBadge hidden></span></span>Live incidents</button>
 <button type=button data-v=police hidden><span class=pill>""" + POLICE + """</span>Police stations</button>
</nav>
<main class=main>
 <header class=top>
  <span class=brand><span class=logo-tile>""" + _logo("hdr_") + """</span>
   <span class="wordmark wm-light" aria-label=maitri>""" + art.MAITRI_WORDMARK_LIGHT + """</span>
   <span class="wordmark wm-dark" aria-hidden=true>""" + art.MAITRI_WORDMARK_DARK + """</span></span>
  <div class=tools>
   <span id=auth class=tools></span>
   <div class=seg role=group aria-label="Theme">
    <button type=button data-theme=system aria-label="System theme" title="System">""" + SYSTEM + """</button>
    <button type=button data-theme=light aria-label="Light theme" title="Light">""" + SUN + """</button>
    <button type=button data-theme=dark aria-label="Dark theme" title="Dark">""" + MOON + """</button>
   </div>
  </div>
 </header>
 <div class=head><p class=eyebrow>Admin portal</p><h1 id=title>Welcome</h1><p class=who id=who></p></div>
 <div id=msg class=status role=status aria-live=polite></div>
 <section id=signin class=signin hidden>
  <span class=logo-tile>""" + _logo("sgn_") + """</span>
  <h2>Sign in to continue</h2>
  <p class=muted style="margin:0">For Maitri reviewers and the safety team. Your account needs the matching access.</p>
  <span id=signinBox></span>
 </section>
 <div id=app hidden>
  <div id=statusTabs class=chips role=group aria-label="Filter applications">
   <button type=button class=fchip data-s=PENDING aria-pressed=true>Pending</button><button type=button class=fchip data-s=APPROVED aria-pressed=false>Approved</button><button type=button class=fchip data-s=REJECTED aria-pressed=false>Rejected</button><button type=button class=fchip data-s=ALL aria-pressed=false>All</button>
  </div>
  <div class=grid><div id=list class=stack></div><div class=card id=detail></div></div>
 </div>
 <section id=ops hidden>
  <div class="note info" style="margin-bottom:14px">""" + art.MAITRI_LOCK + """<span>Location is shown only during an active SOS. Every view is logged.</span></div>
  <div class=toolbar>
   <label class=toggle><input type=checkbox id=incTest><span class=sw></span>Show practice/test SOSes</label>
   <label class=toggle><input type=checkbox id=incRecent><span class=sw></span>Include ended</label>
   <span id=incRange class=chips role=group aria-label="Ended within" hidden style="margin:0;padding:0"><button type=button class=fchip data-r=24h aria-pressed=true>24 h</button><button type=button class=fchip data-r=7d aria-pressed=false>7 days</button><button type=button class=fchip data-r=30d aria-pressed=false>30 days</button></span>
   <span id=incUpdated class="muted small"></span>
  </div>
  <div class=grid><div id=incList class=stack></div>
   <div id=incDetail class=card><div id=incHead></div>
    <p id=mapCaption class="eyebrow caption" hidden>Last known locations at end of SOS</p>
    <div class=mapcard id=mapWrap hidden><div id=map></div></div><div id=incActions class=actions style="margin-top:0"></div>
    <div id=incPolice></div><div id=incResponders></div><div id=incSummary></div><div id=incPeople></div><div id=incEvents></div></div></div>
 </section>
 <section id=police hidden>
  <div class=toolbar><button type=button class="btn primary small" id=stAdd>+ Add station</button>
   <label class=toggle><input type=checkbox id=stInactive><span class=sw></span>Show inactive</label><span id=stCount class="muted small"></span></div>
  <div class=grid><div id=stList class=stack></div><div class=card id=stEdit></div></div>
 </section>
</main>
</div>"""

JS = r"""
const READY = %READY%;
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const ICON = %ICONS%;
// Status line: errors in a soft raspberry card, confirmations in green; cleared with msg("").
function msg(t, kind) {
  const box = $("msg");
  if (!t) { box.innerHTML = ""; return; }
  const ok = kind === "ok";
  box.innerHTML = `<div class="note ${ok ? "ok" : "err"}">${ok ? ICON.check : ICON.alert}<span>${esc(t)}</span></div>`;
  if (ok) setTimeout(() => { if (box.textContent === t) box.innerHTML = ""; }, 4000);
}
const narrow = () => matchMedia("(max-width: 1099.98px)").matches;
const smooth = () => matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
const emptyState = (icon, title, line) => `<div class=empty><span class=circle>${icon}</span><b>${esc(title)}</b>${line ? `<span>${esc(line)}</span>` : ""}</div>`;
const loadingState = line => `<div class=loading><span class=logo-tile>${ICON.logo}</span><span>${esc(line)}</span></div>`;

// ---- Theme: System / Light / Dark, like the app's Themes setting (UI only) ----
const media = matchMedia("(prefers-color-scheme: dark)");
let themePref = "system";
try { themePref = localStorage.getItem("maitri-admin-theme") || "system"; } catch (e) {}
function applyTheme() {
  const dark = themePref === "dark" || (themePref === "system" && media.matches);
  document.documentElement.dataset.scheme = dark ? "dark" : "light";
  document.querySelectorAll(".seg button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.theme === themePref)));
  document.dispatchEvent(new Event("maitri-theme"));
}
document.querySelectorAll(".seg button").forEach(b => b.onclick = () => {
  themePref = b.dataset.theme;
  try { localStorage.setItem("maitri-admin-theme", themePref); } catch (e) {}
  applyTheme();
});
media.addEventListener("change", applyTheme);
applyTheme();

let current = null, status = "PENDING", view = null;
if (!READY) { $("title").textContent = "Admin"; msg("FIREBASE_WEB_API_KEY isn't set on the server, so sign-in can't start."); }
else {
  firebase.initializeApp(%CONFIG%);
  const auth = firebase.auth(), box = $("auth");
  auth.onAuthStateChanged(async user => {
    box.innerHTML = user ? `<span class=email title="${esc(user.email)}">${esc(user.email)}</span> <button type=button class="btn small" id=out aria-label="Sign out">${ICON.logout}<span class=lbl>Sign out</span></button>` : "";
    $("who").textContent = user ? "Signed in as " + user.email : "";
    $("signinBox").innerHTML = user ? "" : `<button type=button class=btn id=in>${ICON.google}Sign in with Google</button>`;
    $("signin").hidden = !!user;
    if (user) {
      $("out").onclick = () => auth.signOut();
      // The page only decides which tabs to show; every API call checks the claim again on the server.
      // Force a fresh ID token so a claim granted since the last sign-in shows after a reload.
      const claims = (await user.getIdTokenResult(true)).claims || {};
      const roles = {review: claims.admin === true, ops: claims.ops === true};
      roles.police = roles.review || roles.ops;  // the station directory: reviewers and the safety team
      document.querySelectorAll("#views button").forEach(b => b.hidden = !roles[b.dataset.v]);
      const several = ["review", "ops", "police"].filter(v => roles[v]).length > 1;
      $("views").hidden = !several;
      document.body.classList.toggle("has-nav", several);
      if (!roles.review && !roles.ops) { $("title").textContent = "No access yet"; msg("This account has no admin or safety-team access. Ask for the claim, then sign in again."); return; }
      setView(roles.review ? "review" : "ops");
    } else {
      $("in").onclick = () => auth.signInWithPopup(new firebase.auth.GoogleAuthProvider()).catch(e => msg(e.message));
      stopOps(); view = null; $("app").hidden = $("ops").hidden = $("police").hidden = $("views").hidden = true; $("title").textContent = "Welcome";
      document.body.classList.remove("has-nav");
    }
  });
  async function api(path, opts = {}) {
    const token = await auth.currentUser.getIdToken();
    const r = await fetch(path, {...opts, headers: {"Authorization": "Bearer " + token, "Content-Type": "application/json"}});
    const body = r.status === 204 ? null : await r.json().catch(() => null);
    if (!r.ok) { const e = new Error(body?.detail?.message || body?.detail || ("Error " + r.status)); e.status = r.status; e.code = body?.detail?.code; throw e; }
    return body;
  }
  function setView(v) {
    view = v; msg("");
    document.querySelectorAll("#views button").forEach(b => { if (b.dataset.v === v) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current"); });
    $("title").textContent = {ops: "Live incidents", police: "Police stations"}[v] || "Volunteer review";
    $("app").hidden = v !== "review"; $("ops").hidden = v !== "ops"; $("police").hidden = v !== "police";
    if (v === "ops") startOps(); else { stopOps(); if (v === "police") loadStations(); else load(); }
  }
  document.querySelectorAll("#views button").forEach(b => b.onclick = () => setView(b.dataset.v));

  // ---- Volunteer review (claim admin) ----
  const APP_STATUS = {SUBMITTED: ["wait", "Pending"], UNDER_REVIEW: ["wait", "Pending"], APPROVED: ["ok", "Approved"],
    REJECTED: ["bad", "Rejected"], REQUIRES_CORRECTION: ["wait", "Needs correction"]};
  const appChip = s => { const [k, label] = APP_STATUS[s] || ["plain", String(s || "").toLowerCase().replace(/_/g, " ")];
    return `<span class="chip ${k}">${k === "ok" ? ICON.check : ""}${esc(label)}</span>`; };
  const DOC_ICON = {GOVT_ID: "idcard", ADDRESS_PROOF: "house", POLICE_CERT: "shield", PHOTO: "image", DECLARATION: "document"};
  const when = t => t ? new Date(t).toLocaleString([], {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"}) : "";
  async function load() {
    if (!$("list").children.length) $("list").innerHTML = loadingState("Loading applications…");
    if (!current) $("detail").innerHTML = emptyState(ICON.document, "Choose an application", "Its documents and the decision appear here.");
    try {
      const rows = await api("/api/admin/applications?status=" + status);
      $("app").hidden = false; msg("");
      $("list").innerHTML = rows.length ? rows.map(r =>
        `<button type=button class=req data-id="${esc(r.id)}"${current && current.id === r.id ? " aria-current=true" : ""}>
          <span class=row1><span class=name>${esc(r.display_name || "No name")}</span>${appChip(r.status)}</span>
          <span class=sub style="display:block">${r.submitted_at ? "Submitted " + esc(when(r.submitted_at)) : "Not submitted"}${r.city ? " · " + esc(r.city) : ""}</span></button>`).join("")
        : emptyState(ICON.check, status === "PENDING" ? "All caught up – no pending applications" : "Nothing here yet", "");
      document.querySelectorAll("#list .req").forEach(el => el.onclick = () => open(el.dataset.id));
    } catch (e) { $("list").innerHTML = ""; msg(e.message); }
  }
  async function open(id) {
    try {
      const a = current = await api("/api/admin/applications/" + id);
      document.querySelectorAll("#list .req").forEach(el => el.setAttribute("aria-current", String(el.dataset.id === String(a.id))));
      $("detail").innerHTML = `<div class=detail-head><div><h2>${esc(a.name)}</h2>
        <div class=kv><span>${esc(a.email)}</span><span>${esc(a.phone || "no phone")}</span><span>${esc(a.city || "no city")}</span></div></div>${appChip(a.status)}</div>
        <div class=kv>${a.consent_declared ? `<span class="chip ok">${ICON.check}Consent given</span>` : `<span class="chip bad">Consent missing</span>`}</div>
        <h3>Documents <span class="muted small" style="font-weight:500">${a.documents.length} of 5</span></h3>
        ${a.documents.length ? `<div class=group>${a.documents.map(d => `<div class=line><span class=tile>${ICON[DOC_ICON[d.doc_type]] || ICON.document}</span>
          <span class=body><span class=t style="display:block">${esc(d.label)}</span><span class=s style="display:block">Opens a 5-minute link</span></span>
          <button type=button class="btn small" data-f="${esc(d.id)}" aria-label="View ${esc(d.label)}">${ICON.eye}<span class=lbl>View</span></button></div>`).join("")}</div>`
          : emptyState(ICON.document, "No uploaded documents", "")}
        <h3>Decision</h3><textarea id=note placeholder="Note to the applicant (required to reject or ask for changes)">${esc(a.reviewer_notes || "")}</textarea>
        <div class=actions><button type=button class="btn block green" data-d=APPROVED>${ICON.check}Approve</button><button type=button class="btn block" data-d=REQUIRES_CORRECTION>Needs correction</button><button type=button class="btn block outline" data-d=REJECTED>Reject</button></div>`;
      if (narrow()) $("detail").scrollIntoView({behavior: smooth(), block: "start"});
      document.querySelectorAll("#detail [data-f]").forEach(b => b.onclick = async () => {
        try { const u = await api(`/api/admin/applications/${a.id}/documents/${b.dataset.f}/url`, {method: "POST"});
              window.open(u.url, "_blank", "noopener,noreferrer"); } catch (e) { msg(e.message); } });
      document.querySelectorAll("#detail [data-d]").forEach(b => b.onclick = async () => {
        if (!confirm("Record this decision? The applicant is notified.")) return;
        try { await api(`/api/admin/applications/${a.id}/decision`, {method: "POST",
                body: JSON.stringify({decision: b.dataset.d, note: $("note").value})});
              msg("Decision saved.", "ok"); await load(); await open(a.id); } catch (e) { msg(e.message); } });
    } catch (e) { msg(e.message); }
  }
  document.querySelectorAll("#statusTabs button").forEach(b => b.onclick = () => {
    status = b.dataset.s; document.querySelectorAll("#statusTabs button").forEach(x => x.setAttribute("aria-pressed", String(x === b))); load(); });

  // ---- Live incidents (claim ops) ----
  let map = null, layer = null, fitted = false, selected = null, live = null, timers = [];
  let range = "24h", detail = null, detailFor = null;  // the /detail view of the selected SOS (open or ended)
  const ago = s => s == null ? "never" : s < 90 ? Math.round(s) + " s ago" : Math.round(s / 60) + " min ago";
  const metres = m => m == null ? "–" : m < 1000 ? m + " m" : (m / 1000).toFixed(1) + " km";
  const walk = m => Math.max(1, Math.ceil(m * 1.3 / 80));  // the app's walkingMinutes(): streets ×1.3, 80 m a minute
  const words = s => String(s || "").toLowerCase().replace(/_/g, " ");
  const cap = s => { const w = words(s); return w.charAt(0).toUpperCase() + w.slice(1); };
  const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const statusChip = s => s === "ACTIVE" ? `<span class="chip sos"><span class="dot pulse"></span>SOS active</span>`
    : s === "CLOSED" ? `<span class="chip plain">SOS ended</span>` : `<span class="chip bad">${esc(cap(s))}</span>`;
  const visible = () => view === "ops" && document.visibilityState === "visible" && auth.currentUser;
  function startOps() {
    stopOps();
    if (!map) {
      $("mapWrap").hidden = false;
      map = L.map("map", {zoomControl: true}).setView([22.5, 79], 4);
      // OSM's tile policy asks for a Referer; send only this site's origin (the page itself sends none).
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {maxZoom: 19, referrerPolicy: "strict-origin-when-cross-origin",
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors'}).addTo(map);
      layer = L.layerGroup().addTo(map);
      $("mapWrap").hidden = !selected;
    }
    if (!selected && !live) $("incHead").innerHTML = emptyState(ICON.pin, "Choose an SOS", "Its live map and responders appear here.");
    setTimeout(() => map.invalidateSize(), 0);
    refreshList(); if (selected) refreshLive();
    timers = [setInterval(() => { if (visible()) { refreshList(); if (selected) loadDetail(selected); } }, 15000),
              setInterval(() => visible() && selected && refreshLive(), 5000)];
  }
  function stopOps() { timers.forEach(clearInterval); timers = []; }
  document.addEventListener("visibilitychange", () => { if (visible()) { refreshList(); if (selected) refreshLive(); } });
  document.addEventListener("maitri-theme", () => { if (live && layer) draw(live); else if (detail && detail.closed && layer) drawLastKnown(detail); });
  $("incTest").onchange = () => refreshList();
  $("incRecent").onchange = () => { $("incRange").hidden = !$("incRecent").checked; refreshList(); };
  document.querySelectorAll("#incRange button").forEach(b => b.onclick = () => {
    range = b.dataset.r; document.querySelectorAll("#incRange button").forEach(x => x.setAttribute("aria-pressed", String(x === b))); refreshList(); });

  async function refreshList() {
    if (!$("incList").children.length) $("incList").innerHTML = loadingState("Loading open SOSes…");
    try {
      const rows = await api(`/api/admin/incidents?status=${$("incRecent").checked ? "ALL_RECENT" : "OPEN"}&include_test=${$("incTest").checked}&ended_within=${range}`);
      $("incUpdated").textContent = "Updated " + new Date().toLocaleTimeString();
      const open = rows.filter(r => r.status !== "CLOSED").length, badge = $("opsBadge");
      badge.hidden = !open; badge.textContent = open > 9 ? "9+" : String(open);
      $("incList").innerHTML = rows.length ? rows.map(r => {
        const ended = r.status === "CLOSED";
        const flags = [r.is_test ? "<span class='chip tag'>Practice</span>" : "",
          r.escalated ? "<span class='chip bad'>Escalated</span>" : "",
          r.stale ? `<span class='chip wait'>${ICON.alert}Stale location</span>` : "",
          r.no_responder ? `<span class='chip bad'>${ICON.alert}No responder yet (&gt;3 min)</span>` : ""].join("");
        const accepted = `${esc(r.accepted)} responder${r.accepted === 1 ? "" : "s"} accepted`;
        return `<button type=button class=req data-id="${esc(r.id)}" data-open="${ended ? 0 : 1}"${r.id === selected || r.id === detailFor ? " aria-current=true" : ""}>
          <span class=row1><span class=name>${esc(r.display_name)}</span>${statusChip(r.status)}</span>
          <span class=sub style="display:block">${ended ? "Ended " + new Date(r.ended_at).toLocaleTimeString() + " · " : ""}Started ${esc(r.minutes_since_start)} min ago</span>
          <span class=sub style="display:block">${accepted} · ${esc(r.invited)} invited${ended ? "" : " · nearest " + metres(r.nearest_responder_m)}</span>
          ${flags ? `<span class=flags>${flags}</span>` : ""}</button>`;
      }).join("") : emptyState(ICON.shield, "No active SOS right now", "Open SOSes appear here within 15 seconds.");
      document.querySelectorAll("#incList .req[data-open='1']").forEach(el => el.onclick = () => select(el.dataset.id));
      document.querySelectorAll("#incList .req[data-open='0']").forEach(el => el.onclick = () => selectEnded(el.dataset.id));
    } catch (e) { $("incList").innerHTML = ""; msg(e.message); }
  }
  function select(id) {
    if (id !== selected) { selected = id; fitted = false; live = null; layer.clearLayers(); clearDetail(); $("incHead").innerHTML = loadingState("Loading the live map…"); }
    detailFor = id; $("mapCaption").hidden = true;
    document.querySelectorAll("#incList .req").forEach(el => el.setAttribute("aria-current", String(el.dataset.id === id)));
    $("mapWrap").hidden = false; map.invalidateSize(); refreshLive(); loadDetail(id);
    if (narrow()) $("incDetail").scrollIntoView({behavior: smooth(), block: "start"});
  }
  async function refreshLive() {
    const id = selected;
    try { const d = await api(`/api/admin/incidents/${id}/live`); if (id === selected) { live = d; draw(d); } }
    catch (e) {
      if (id !== selected) return;
      if (e.status === 410 || e.status === 404) ended(); else msg(e.message);
    }
  }
  function ended() {
    // Stop polling this SOS and drop everything that showed where anyone was.
    selected = null; live = null; layer.clearLayers(); $("mapWrap").hidden = true;
    const was = detailFor; clearDetail();
    $("incHead").innerHTML = `<div class="note ended">${ICON.check}<span>This SOS has ended – location hidden.</span></div>
      ${was ? `<div class=actions><button type=button class=btn id=seeEnded>${ICON.document}View the ended SOS</button></div>` : ""}`;
    if (was) $("seeEnded").onclick = () => { $("incRecent").checked = true; $("incRange").hidden = false; selectEnded(was); };
    $("incActions").innerHTML = $("incResponders").innerHTML = "";
    refreshList();
  }
  function draw(d) {
    layer.clearLayers();
    const v = d.victim, points = [], accent = css("--accent"), teal = css("--teal");
    const dark = document.documentElement.dataset.scheme === "dark";
    $("incHead").innerHTML = `<div class=detail-head><div><p class=eyebrow style="margin-bottom:4px">SOS · started ${new Date(d.started_at).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"})}</p><h2>${esc(d.display_name)}</h2></div>
      <div class=flags style="display:flex;gap:6px;flex-wrap:wrap">${d.is_test ? "<span class='chip tag'>Practice</span>" : ""}${statusChip(d.status)}${d.escalated ? "<span class='chip bad'>Escalated</span>" : ""}</div></div>
      <div class=kv><span>${v ? `Location updated <b style="color:var(--ink)">${ago(v.age_seconds)}</b> · ±${Math.round(v.accuracy_m)} m` : "No location yet"}</span></div>
      <div class=kv>${v && v.stale ? `<span class='chip wait'>${ICON.alert}Stale location</span>` : ""}${v && v.is_mock ? `<span class='chip wait'>Mock location</span>` : ""}
      ${d.responders.length ? "" : `<span class='chip bad'>${ICON.alert}No responder yet</span>`}</div>`;
    if (v) {
      const at = [v.lat, v.lng]; points.push(at);
      L.circle(at, {radius: d.search_radius_m, color: accent, weight: 1.5, opacity: .45, fillColor: accent, fillOpacity: .05, dashArray: "6 6", interactive: false}).addTo(layer);
      L.circle(at, {radius: Math.max(v.accuracy_m || 0, 5), color: accent, weight: 1, opacity: .5, fillColor: accent, fillOpacity: .14, interactive: false}).addTo(layer);
      for (const r of d.responders) if (r.location) L.polyline([[r.location.lat, r.location.lng], at], {color: teal, weight: 3, dashArray: "2 8", lineCap: "round", opacity: .9}).addTo(layer);
      L.marker(at, {icon: L.divIcon({className: "mk mk-sos", html: dark ? ICON.pinDark : ICON.pinLight, iconSize: [40, 40], iconAnchor: [20, 20]}), keyboard: false})
        .bindTooltip(`<b>${esc(d.display_name)}</b> (SOS)<br>Last updated ${ago(v.age_seconds)}`, {direction: "top", offset: [0, -18]}).addTo(layer);
    }
    for (const r of d.responders) if (r.location) {
      const at = [r.location.lat, r.location.lng]; points.push(at);
      L.marker(at, {icon: L.divIcon({className: "mk mk-resp", html: "", iconSize: [16, 16], iconAnchor: [8, 8]}), keyboard: false})
        .bindTooltip(`<b>${esc(r.name)}</b><br>${esc(words(r.assistance_status))} · ${metres(r.distance_m)} away<br>Last updated ${ago(r.age_seconds)}`, {direction: "top", offset: [0, -8]}).addTo(layer);
    }
    // Fit once per selected SOS; after that the map stays where the admin panned it.
    if (!fitted && points.length) {
      const bounds = L.latLngBounds(points); if (v) bounds.extend(L.latLng(v.lat, v.lng).toBounds(2 * d.search_radius_m));
      map.fitBounds(bounds, {padding: [24, 24], maxZoom: 17}); fitted = true;
    }
    const maps = v ? `https://www.google.com/maps/search/?api=1&query=${v.lat},${v.lng}` : null;
    $("incActions").innerHTML = (v ? `<button type=button class=btn id=copyLoc>${ICON.copy}Copy location</button><button type=button class=btn id=openMaps>${ICON.external}Open in Google Maps</button>` : "") +
      (d.escalated ? "" : `<button type=button class="btn sos" id=escalate>${ICON.phone}Escalate</button>`);
    if (v) {
      $("copyLoc").onclick = () => navigator.clipboard.writeText(`${v.lat},${v.lng}\n${maps}`)
        .then(() => msg("Location copied.", "ok"), () => msg(`${v.lat},${v.lng}  ${maps}`, "ok"));
      $("openMaps").onclick = () => window.open(maps, "_blank", "noopener,noreferrer");
    }
    if (!d.escalated) $("escalate").onclick = async () => {
      const note = prompt("Escalate this SOS? Note what you did (for example \"Called 112, ref 4521\"). This is logged; the SOS stays open until she ends it with her Safety PIN.");
      if (note === null) return;
      try { await api(`/api/admin/incidents/${d.id}/escalate`, {method: "POST", body: JSON.stringify({note})}); msg("Marked as escalated.", "ok"); refreshLive(); refreshList(); }
      catch (e) { if (e.status === 410) ended(); else msg(e.message); }
    };
    const n = d.responders.length;
    $("incResponders").innerHTML = `<h3>${n} responder${n === 1 ? "" : "s"} accepted</h3>` + (n ? "<div class=group>" + d.responders.map(r =>
      `<div class=line><span class=avatar aria-hidden=true>${esc((r.name || "?").trim().charAt(0).toUpperCase())}</span>
        <span class=body><span class=t style="display:block">${esc(r.name)}</span>
        <span class=s style="display:block">${esc(cap(r.assistance_status))} · ${r.location ? metres(r.distance_m) + " away · updated " + ago(r.age_seconds) : "no recent location"}</span>
        ${r.stale ? `<span class='chip wait' style="margin-top:6px">${ICON.alert}Stale location</span>` : ""}</span>
        ${r.location && r.distance_m != null ? `<span class=eta>${walk(r.distance_m)} min</span>` : ""}</div>`).join("") + "</div>"
      : emptyState(ICON.people, "Nobody has accepted yet", "Volunteers within 1 km have been asked."));
    if (!detail) $("incEvents").innerHTML = "<h3>Recent events</h3><div class='group events'>" + d.events.map(e =>
      `<div class=line><span class=evdot></span><span class=body><span class=t style="font-size:13.5px;font-weight:500">${esc(cap(e.type))}</span></span><span class="muted small">${new Date(e.at).toLocaleTimeString()}</span></div>`).join("") + "</div>";
  }

  // ---- SOS details (open, or ended in the last 30 days): summary, police, timeline, responders' verification ----
  const EVENT = {TEST_INCIDENT_CREATED: "Practice SOS started", INCIDENT_CREATED: "SOS started", INVITATIONS_CREATED: "Volunteers asked",
    TRUSTED_CONTACTS_ALERTED: "Circle notified", ACCEPTED: "Volunteer accepted", DECLINED: "Volunteer declined",
    RESPONDER_STATUS_CHANGED: "Responder status changed", OPS_VIEWED: "Safety team viewed", OPS_ESCALATED: "Escalated by the safety team",
    POLICE_REPORT_SKIPPED: "Police report skipped", POLICE_REPORT_SENT: "Police report sent",
    INCIDENT_RESOLVED_WITH_SAFETY_PIN: "Ended with Safety PIN", INCIDENT_AUTO_EXPIRED: "Auto-closed after inactivity",
    DURESS_SIMULATION_TRIGGERED: "Duress PIN entered", ACCESS_REVOKED: "Responder removed", RESPONDER_REPORT: "Responder reported a problem"};
  const evName = e => (EVENT[e.type] || cap(e.type)) + (e.reason ? ": " + e.reason : "");
  const span = s => s == null ? "–" : s < 90 ? s + " s" : s < 5400 ? Math.round(s / 60) + " min" : (s / 3600).toFixed(1) + " h";
  const telHref = p => "tel:" + String(p || "").replace(/[^+0-9]/g, "");
  function clearDetail() {
    detail = null; detailFor = null;
    ["incPolice", "incSummary", "incPeople", "incEvents"].forEach(id => $(id).innerHTML = "");
  }
  function selectEnded(id) {
    selected = null; live = null; fitted = false; layer.clearLayers(); clearDetail(); detailFor = id;
    document.querySelectorAll("#incList .req").forEach(el => el.setAttribute("aria-current", String(el.dataset.id === id)));
    $("incHead").innerHTML = loadingState("Loading the ended SOS…"); $("incActions").innerHTML = $("incResponders").innerHTML = "";
    $("mapWrap").hidden = false; $("mapCaption").hidden = false; map.invalidateSize(); loadDetail(id);
    if (narrow()) $("incDetail").scrollIntoView({behavior: smooth(), block: "start"});
  }
  async function loadDetail(id) {
    try { const d = await api(`/api/admin/incidents/${id}/detail`); if (id === detailFor) { detail = d; renderDetail(d); } }
    catch (e) {
      if (id !== detailFor) return;
      if (e.status === 410) { clearDetail(); $("incHead").innerHTML = emptyState(ICON.clock, "Details no longer kept", e.message); }
      else msg(e.message);
    }
  }
  function sosText(d) {
    const v = live && live.victim, k = d.last_known && d.last_known.victim, at = v || k;
    const where = at ? `https://www.google.com/maps/search/?api=1&query=${at.lat},${at.lng}` : "no location";
    const people = (live ? live.responders.map(r => `${r.name} (${words(r.assistance_status)}${r.distance_m != null ? ", " + metres(r.distance_m) : ""})`)
      : d.responders.map(r => `${r.name} (${words(r.assistance_status)})`)).join("; ") || "none yet";
    const ps = d.police_station;
    return [`Maitri SOS: ${d.victim.name}${d.victim.phone ? " · " + d.victim.phone : ""}`,
      `Started ${new Date(d.started_at).toLocaleString()}${d.ended_at ? " · ended " + new Date(d.ended_at).toLocaleString() : ""}`,
      `Location: ${where}${v ? " (live, updated " + ago(v.age_seconds) + ")" : k ? " (last known at end of SOS)" : ""}`,
      `Responders: ${people}`,
      ps ? `Nearest police station: ${ps.name}${ps.phone ? " · " + ps.phone : ""}${ps.label ? " (" + ps.label + ")" : ""}` : ""].filter(Boolean).join("\n");
  }
  function renderDetail(d) {
    if (d.closed) {
      $("incHead").innerHTML = `<div class=detail-head><div><p class=eyebrow style="margin-bottom:4px">Ended SOS · ${esc(when(d.ended_at))}</p><h2>${esc(d.victim.name)}</h2></div>
        <div style="display:flex;gap:6px;flex-wrap:wrap">${d.is_test ? "<span class='chip tag'>Practice</span>" : ""}<span class="chip ok">${ICON.check}${esc(d.how_ended || "Ended")}</span>${d.escalated ? "<span class='chip bad'>Escalated</span>" : ""}</div></div>`;
      drawLastKnown(d);
      const k = d.last_known && d.last_known.victim;
      $("incActions").innerHTML = k ? `<button type=button class=btn id=openMaps>${ICON.external}Open last known location</button>` : "";
      if (k) $("openMaps").onclick = () => window.open(`https://www.google.com/maps/search/?api=1&query=${k.lat},${k.lng}`, "_blank", "noopener,noreferrer");
      $("incResponders").innerHTML = "";
    }
    const ps = d.police_station, rep = d.police_report;
    $("incPolice").innerHTML = `<div class=police><p class=eyebrow style="margin:0 0 6px">Nearest police station</p>
      ${ps ? `<div class=row><div><b style="font-size:16px">${esc(ps.name)}</b> ${ps.verified ? `<span class="chip ok">${ICON.check}Verified</span>` : `<span class="chip wait">${esc(ps.label || "Unverified")}</span>`}
        <div class=kv><span>${metres(ps.distance_m)} away</span><span>${esc(ps.phone || "no phone on file")}</span>${ps.district ? `<span>${esc(ps.district)}</span>` : ""}</div></div></div>`
        : `<p class=muted style="margin:0">No police station on file near her. Add one under Police stations.</p>`}
      <div class=kv>${rep ? `<span class="chip ${rep.status === "SENT" ? "ok" : "plain"}">Police report ${esc(words(rep.status))}${rep.reason ? ": " + esc(rep.reason) : ""}</span>` : `<span class="chip plain">Police report: not decided yet</span>`}
        <span class="chip plain">Her police report setting at start: ${d.police_report_opt_in == null ? "unknown" : d.police_report_opt_in ? "ON" : "OFF"}</span></div>
      <div class=actions>${ps && ps.phone ? `<a class="btn primary" href="${esc(telHref(ps.phone))}">${ICON.phone}Call ${esc(ps.phone)}</a>` : ""}
        <button type=button class="btn surface" id=copySos>${ICON.copy}Copy SOS details</button></div></div>`;
    $("copySos").onclick = () => { const t = sosText(d); navigator.clipboard.writeText(t).then(() => msg("SOS details copied.", "ok"), () => msg(t, "ok")); };
    const c = d.counts;
    $("incSummary").innerHTML = `<h3>Summary</h3><div class=card style="padding:18px"><div class=sumgrid>
      ${[["Person in need", d.victim.name], ["Phone", d.victim.phone || "–"], ["Email", d.victim.email || "–"],
         ["Started", when(d.started_at)], ["Ended", d.ended_at ? when(d.ended_at) : "Still open"], ["Duration", span(d.duration_seconds)],
         ["How it ended", d.closed ? (d.how_ended || "Ended") + (d.escalated ? " · escalated" : "") : d.escalated ? "Open · escalated" : "Open"],
         ["Type", d.is_test ? "Practice / test" : "Real SOS"], ["Search radius", metres(d.radius_m)],
         ["Volunteers", `${c.invited} invited · ${c.accepted} accepted · ${c.declined} declined`],
         ["First accept", d.seconds_to_first_accept == null ? "No one accepted" : "after " + span(d.seconds_to_first_accept)],
         ["App build", d.client_build || "not reported"]].map(([k, v]) => `<div><span class=k>${esc(k)}</span><span class=v>${esc(v)}</span></div>`).join("")}
      </div></div>`;
    $("incPeople").innerHTML = `<h3>Responders' verification</h3>` + (d.responders.length ? d.responders.map(r => {
      const a = r.application;
      return `<div class=person><div class=phead><div class=who2>
          <span id="ph-${esc(r.user_id)}"><span class=avatar aria-hidden=true>${esc((r.name || "?").trim().charAt(0).toUpperCase())}</span></span>
          <div><b style="font-size:15px">${esc(r.name)}</b><div class=kv style="margin-top:2px"><span>${esc(cap(r.assistance_status))}</span><span>accepted ${esc(when(r.accepted_at))}</span></div></div></div>
          ${a ? appChip(a.status) : ""}</div>
        <div class=kv><span>${esc(r.phone || "no phone")}</span><span>${esc(r.email || "no email")}</span><span>${esc(r.city || "no city")}</span></div>
        ${a ? `<div class=kv><span>Applied ${esc(when(a.submitted_at) || "–")}</span><span>Approved ${esc(when(a.reviewed_at) || "–")}${a.approved_by ? " by " + esc(a.approved_by) : ""}</span></div>` : ""}
        ${r.has_photo ? `<div class=actions style="flex-direction:row;flex-wrap:wrap"><button type=button class="btn small" data-photo="${esc(r.user_id)}">${ICON.image}Show profile photo</button></div>` : ""}
        ${a && a.documents.length ? `<div class=group>${a.documents.map(doc => `<div class=line><span class=tile>${ICON[DOC_ICON[doc.doc_type]] || ICON.document}</span>
          <span class=body><span class=t style="display:block">${esc(doc.label)}</span><span class=s style="display:block">Opens a 5-minute link · logged</span></span>
          <button type=button class="btn small" data-app="${esc(a.id)}" data-doc="${esc(doc.id)}" aria-label="View ${esc(doc.label)}">${ICON.eye}<span class=lbl>View</span></button></div>`).join("")}</div>` : `<p class="muted small">No uploaded documents.</p>`}
      </div>`; }).join("") : emptyState(ICON.people, "Nobody accepted this SOS", ""));
    document.querySelectorAll("#incPeople [data-doc]").forEach(b => b.onclick = async () => {
      try { const u = await api(`/api/admin/incidents/${d.id}/responders/${b.dataset.app}/documents/${b.dataset.doc}/url`, {method: "POST"});
            window.open(u.url, "_blank", "noopener,noreferrer"); } catch (e) { msg(e.message); } });
    document.querySelectorAll("#incPeople [data-photo]").forEach(b => b.onclick = async () => {
      try { const r = await api(`/api/admin/incidents/${d.id}/responders/${b.dataset.photo}/photo`, {method: "POST"});
            const img = document.createElement("img"); img.className = "photo"; img.alt = "Profile photo"; img.src = r.data_url;
            $("ph-" + b.dataset.photo).replaceChildren(img); b.remove(); } catch (e) { msg(e.message); } });
    $("incEvents").innerHTML = "<h3>Timeline</h3><div class='group events'>" + d.timeline.map(e =>
      `<div class=line><span class=evdot></span><span class=body><span class=t style="font-size:13.5px;font-weight:500">${esc(evName(e))}</span></span><span class="muted small">${esc(new Date(e.at).toLocaleString([], {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit"}))}</span></div>`).join("") + "</div>";
  }
  function drawLastKnown(d) {
    layer.clearLayers();
    const accent = css("--accent"), dark = document.documentElement.dataset.scheme === "dark", points = [];
    const k = d.last_known || {victim: null, responders: []};
    // The 60 s trail, faint, under the markers.
    if (d.trail.length > 1) L.polyline(d.trail.map(t => [t.lat, t.lng]), {color: accent, weight: 3, opacity: .35, interactive: false}).addTo(layer);
    if (k.victim) {
      const at = [k.victim.lat, k.victim.lng]; points.push(at);
      L.marker(at, {icon: L.divIcon({className: "mk", html: dark ? ICON.pinDark : ICON.pinLight, iconSize: [40, 40], iconAnchor: [20, 20]}), keyboard: false})
        .bindTooltip(`<b>${esc(d.victim.name)}</b> · last known<br>${esc(when(k.victim.recorded_at))}`, {direction: "top", offset: [0, -18]}).addTo(layer);
    }
    for (const r of k.responders) {
      const at = [r.lat, r.lng]; points.push(at);
      L.marker(at, {icon: L.divIcon({className: "mk mk-resp", html: "", iconSize: [16, 16], iconAnchor: [8, 8]}), keyboard: false})
        .bindTooltip(`<b>${esc(r.name)}</b> · ${r.reason === "CLOSE" ? "at end of SOS" : "when accepting"}<br>${esc(when(r.recorded_at))}`, {direction: "top", offset: [0, -8]}).addTo(layer);
    }
    d.trail.forEach(t => points.push([t.lat, t.lng]));
    if (!fitted && points.length) { map.fitBounds(L.latLngBounds(points), {padding: [28, 28], maxZoom: 17}); fitted = true; }
    if (!points.length) $("incHead").insertAdjacentHTML("beforeend", `<p class=muted>No locations were kept for this SOS.</p>`);
  }

  // ---- Police stations (admin or ops): the directory, with a small map to set the point ----
  let stations = [], stMap = null;
  const stChip = s => (s.verified ? `<span class="chip ok">${ICON.check}Verified</span>` : `<span class="chip wait">${s.source === "OSM" ? "Unverified (OSM)" : "Unverified"}</span>`)
    + (s.active ? "" : `<span class="chip plain">Inactive</span>`);
  $("stInactive").onchange = () => loadStations();
  $("stAdd").onclick = () => editStation(null);
  async function loadStations() {
    if (!$("stList").children.length) $("stList").innerHTML = loadingState("Loading police stations…");
    if (!$("stEdit").children.length) $("stEdit").innerHTML = emptyState(ICON.police, "Choose a station", "Or add one. Confirm the phone number with the station before marking it verified.");
    try {
      stations = await api(`/api/admin/police-stations?include_inactive=${$("stInactive").checked}`);
      $("stCount").textContent = `${stations.length} station${stations.length === 1 ? "" : "s"}`;
      $("stList").innerHTML = stations.length ? stations.map(s => `<button type=button class=req data-st="${esc(s.id)}">
          <span class=row1><span class=name>${esc(s.name)}</span><span style="display:flex;gap:4px;flex-wrap:wrap;justify-content:flex-end">${stChip(s)}</span></span>
          <span class=sub style="display:block">${esc(s.phone || "no phone")}${s.district ? " · " + esc(s.district) : ""}</span></button>`).join("")
        : emptyState(ICON.police, "No police stations yet", "Add one, or import OpenStreetMap data with scripts/import_police_osm.py.");
      document.querySelectorAll("#stList [data-st]").forEach(el => el.onclick = () => editStation(stations.find(s => s.id === el.dataset.st)));
    } catch (e) { $("stList").innerHTML = ""; msg(e.message); }
  }
  function editStation(s) {
    document.querySelectorAll("#stList [data-st]").forEach(el => el.setAttribute("aria-current", String(!!s && el.dataset.st === s.id)));
    const f = (id, label, value, type = "text") => `<label class=field>${esc(label)}<input id=${id} type=${type} value="${esc(value ?? "")}"></label>`;
    $("stEdit").innerHTML = `<div class=detail-head><h2>${s ? esc(s.name) : "New police station"}</h2><div style="display:flex;gap:6px;flex-wrap:wrap">${s ? stChip(s) : ""}</div></div>
      <div class=fields style="margin-top:14px">${f("stName", "Name", s?.name)}${f("stPhone", "Phone", s?.phone, "tel")}${f("stAlt", "Other phone", s?.alt_phone, "tel")}
        ${f("stDistrict", "District", s?.district)}${f("stAddress", "Address", s?.address)}</div>
      <p class="muted small" style="margin:12px 0 0">Click the map or drag the pin to set the station's location.</p>
      <div id=stationMap></div><div class=kv id=stPoint></div>
      <div class=actions><button type=button class="btn primary" id=stSave>${ICON.check}${s ? "Save changes" : "Add station"}</button>
        ${s && !s.verified ? `<button type=button class="btn green" id=stVerify>${ICON.shield}Mark verified</button>` : ""}
        ${s ? `<button type=button class="btn outline" id=stActive>${s.active ? "Deactivate" : "Reactivate"}</button>` : ""}</div>`;
    if (stMap) stMap.remove();
    const start = s ? [s.lat, s.lng] : [22.06, 87.95];  // Purba Medinipur
    stMap = L.map("stationMap").setView(start, s ? 15 : 10);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {maxZoom: 19, referrerPolicy: "strict-origin-when-cross-origin",
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors'}).addTo(stMap);
    let point = s ? {lat: s.lat, lng: s.lng} : null, marker = null;
    const showPoint = () => $("stPoint").innerHTML = point ? `<span>${point.lat.toFixed(5)}, ${point.lng.toFixed(5)}</span>` : "<span>No location set yet</span>";
    const place = ll => {
      point = {lat: +ll.lat.toFixed(6), lng: +ll.lng.toFixed(6)};
      if (!marker) { marker = L.marker(ll, {draggable: true, icon: L.divIcon({className: "mk", html: ICON.pinLight, iconSize: [36, 36], iconAnchor: [18, 18]})}).addTo(stMap);
                     marker.on("dragend", () => place(marker.getLatLng())); }
      else marker.setLatLng(ll);
      showPoint();
    };
    if (point) place(L.latLng(point.lat, point.lng)); else showPoint();
    stMap.on("click", e => place(e.latlng));
    setTimeout(() => stMap.invalidateSize(), 0);
    const val = id => $(id).value.trim();
    $("stSave").onclick = async () => {
      if (!val("stName")) return msg("Give the station a name.");
      if (!point) return msg("Set the station's location on the map.");
      const body = {name: val("stName"), phone: val("stPhone") || null, alt_phone: val("stAlt") || null,
                    district: val("stDistrict") || null, address: val("stAddress") || null, lat: point.lat, lng: point.lng};
      try { const saved = s ? await api(`/api/admin/police-stations/${s.id}`, {method: "PATCH", body: JSON.stringify(body)})
                            : await api("/api/admin/police-stations", {method: "POST", body: JSON.stringify(body)});
            msg(s ? "Station saved." : "Station added.", "ok"); await loadStations(); editStation(saved); } catch (e) { msg(e.message); }
    };
    if (s && !s.verified) $("stVerify").onclick = async () => {
      if (!confirm("Mark verified? Only do this after confirming the phone number with the station.")) return;
      try { const saved = await api(`/api/admin/police-stations/${s.id}`, {method: "PATCH", body: JSON.stringify({verified: true})});
            msg("Marked verified.", "ok"); await loadStations(); editStation(saved); } catch (e) { msg(e.message); } };
    if (s) $("stActive").onclick = async () => {
      if (s.active && !confirm("Deactivate this station? It stops being suggested as the nearest station.")) return;
      try { const saved = await api(`/api/admin/police-stations/${s.id}`, {method: "PATCH", body: JSON.stringify({active: !s.active})});
            msg(s.active ? "Station deactivated." : "Station reactivated.", "ok"); await loadStations(); editStation(saved); } catch (e) { msg(e.message); } };
    if (narrow()) $("stEdit").scrollIntoView({behavior: smooth(), block: "start"});
  }
}
"""

ICONS = {"check": art.MAITRI_CHECK, "alert": ALERT, "logout": LOGOUT, "google": GOOGLE, "logo": _logo("ld_"),
         "document": art.MAITRI_DOCUMENT, "eye": art.MAITRI_EYE, "idcard": art.MAITRI_ID_CARD, "house": art.MAITRI_HOUSE,
         "shield": art.MAITRI_SHIELD_CHECK, "image": art.MAITRI_IMAGE, "pin": art.MAITRI_PIN, "people": art.MAITRI_PEOPLE,
         "copy": COPY, "external": EXTERNAL, "phone": PHONE, "police": POLICE, "clock": art.MAITRI_CLOCK,
         "pinLight": art.MAITRI_MAP_PIN_LIGHT, "pinDark": art.MAITRI_MAP_PIN_DARK}


def _js_object(values: dict) -> str:
    import json
    return json.dumps(values)


# Set the colour scheme before first paint so the page never flashes the wrong theme.
EARLY_THEME = """<script>try{var t=localStorage.getItem("maitri-admin-theme")||"system";document.documentElement.dataset.scheme=
(t==="dark"||(t==="system"&&matchMedia("(prefers-color-scheme: dark)").matches))?"dark":"light"}catch(e){}</script>"""

PAGE = ("""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex,nofollow"><title>Maitri · Admin</title>""" + EARLY_THEME + """
<link rel="preload" href=\"""" + FONT_PATH + """" as="font" type="font/ttf" crossorigin>
<link rel="stylesheet" href=\"""" + LEAFLET + """leaflet.css" integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="anonymous">
<style>""" + CSS.replace("%FONT%", FONT_PATH) + """</style></head><body>
""" + BODY + """
<script src=\"""" + FIREBASE + """firebase-app-compat.js" integrity="sha384-vUeQRrZnYEGSJG28QTRheyEPzsOvJZ7eZtcwAXRYwqdXxbds3zzelpA5IkfJst4T" crossorigin="anonymous"></script>
<script src=\"""" + FIREBASE + """firebase-auth-compat.js" integrity="sha384-8vGoPNF0eSBQDVwYPTtpMBKGLPlwt3i4Fcm0S2n/yBS9Hm/K73f8BEbq5QVm8LGu" crossorigin="anonymous"></script>
<script src=\"""" + LEAFLET + """leaflet.js" integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin="anonymous"></script>
<script>""" + JS.replace("%ICONS%", _js_object(ICONS)) + """</script></body></html>""")
