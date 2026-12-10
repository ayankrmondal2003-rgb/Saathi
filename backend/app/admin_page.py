"""The /admin page (HTML, CSS, JS), styled like the Maitri Android app.

Presentation only: the routes, claims, audit logging and polling all live in admin.py and admin_incidents.py, and this
page calls them exactly as before. Colours are the app's (ui/theme/Theme.kt and MaitriPalette in ui/MaitriHome.kt),
the font is the app's Inter (served by admin.py: font), and the artwork is converted from the app's drawables
(admin_look.py). Extra icons not in the app are drawn here in the same style (24 px grid, 1.7 stroke, round caps).
"""
from app import admin_look as art

FIREBASE = "https://www.gstatic.com/firebasejs/13.4.0/"
MAPS_LOADER = "https://maps.googleapis.com"  # the Maps JavaScript API, loaded by the page on first use (no SRI possible)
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
 --sos:#C91F59;--sos-pin:#B82055;--teal:#0E9F8E;--teal-ink:#0B7468;--shadow:0 1px 2px rgba(64,48,58,.05),0 6px 18px rgba(184,32,85,.07);
 --neutral:rgba(0,0,0,.07)}
:root[data-scheme=dark]{color-scheme:dark;--bg:#19151B;--surface:#28212A;--card:#36232F;--subtle:#241B25;--ink:#FAEFF5;--muted:#C3ADBA;
 --accent:#FF9CBE;--on-accent:#19151B;--divider:#48323F;--verified:#6EE7A8;--on-verified:#19151B;--approve-bg:color-mix(in srgb,#6EE7A8 20%,#28212A);--approve-ink:#6EE7A8;--pending:#FCD34D;
 --sos:#C91F59;--sos-pin:#FF9CBE;--teal:#0E9F8E;--teal-ink:#5ED6C5;--shadow:none;--neutral:rgba(255,255,255,.12)}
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
#map{height:460px;background:var(--card)}
@media (max-width:899.98px){#map{height:55vh;min-height:300px}}
@keyframes ring{0%{transform:scale(.6);opacity:.45}100%{transform:scale(2.1);opacity:0}}
.detail-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap}
.events .line{padding:10px 16px}
.events .line+.line::before{left:16px}
.evdot{width:8px;height:8px;border-radius:50%;background:var(--accent);opacity:.6;flex:none}
.sumgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px 18px;margin:6px 0 0}
.sumgrid .k{display:block;color:var(--muted);font-size:12px}
.sumgrid .v{display:block;font-weight:600;overflow-wrap:anywhere}
.police{background:var(--card);border-radius:20px;padding:16px 18px;margin:14px 0}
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
#stationMap{height:300px}
.gm-pin{position:relative;transform:translateY(50%);line-height:0}
.gm-pin svg{position:relative;display:block}
.gm-pulse::before{content:"";position:absolute;inset:0;border-radius:50%;background:var(--c);opacity:.35;animation:ring 1.8s ease-out infinite}
.gm-police{display:flex;align-items:center;gap:4px;transform:translate(calc(50% - 11px),50%)}
.gm-police span{background:#fff;color:#1A57B5;font:600 11px Inter,system-ui,sans-serif;padding:2px 7px;border-radius:8px;
 box-shadow:0 1px 3px rgba(0,0,0,.25);white-space:nowrap;line-height:1.4}
.gm-info{display:flex;flex-direction:column;gap:2px;font:13px Inter,system-ui,sans-serif;color:#40303A;max-width:240px;padding:0 10px 4px 0}
.gm-info a{color:#B82055;font-weight:600;margin-top:4px}
#mapNote,#stMapNote{margin:14px 0}
/* SOS list and detail: two panes that each scroll, under a fixed header */
.opsgrid{display:grid;grid-template-columns:380px minmax(0,1fr);gap:20px;align-items:start}
.opscol{display:flex;flex-direction:column;min-width:0}
.filters{display:flex;flex-direction:column;gap:8px;padding:0 2px 10px}
.filters input{border:1px solid var(--divider);border-radius:12px;padding:9px 12px;background:var(--surface);color:var(--ink);font-size:14px;min-width:0}
.filters input:focus{border-color:var(--accent);outline:none}
.filters .chips{margin:0;padding:0;flex-wrap:wrap;overflow:visible}
.filters .fchip{padding:6px 11px;font-size:12.5px}
.dates{display:flex;gap:6px;align-items:center}
.dayhead{position:sticky;top:0;z-index:1;margin:0;padding:10px 4px 6px;background:var(--bg);color:var(--muted);font-size:12px;font-weight:600}
.row{display:block;width:100%;text-align:left;border:0;cursor:pointer;background:var(--surface);border-radius:16px;padding:10px 12px;margin:0 0 6px;
 box-shadow:var(--shadow);transition:box-shadow .2s ease,transform .15s ease}
.row:active{transform:scale(.99)}
.row.on{box-shadow:inset 0 0 0 1.5px var(--accent),var(--shadow)}
.row .l1{display:flex;justify-content:space-between;align-items:center;gap:8px}
.row .name{display:flex;align-items:center;gap:6px;min-width:0;font-weight:600;font-size:14px}
.row .nm{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.row .l2{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:3px;color:var(--muted);font-size:12px}
.chip.mini{padding:1px 7px;font-size:10.5px}
.police .row2{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
#loadMore{margin:6px 0 10px}
.back{display:none;margin-bottom:12px}
@media (min-width:900px){
 body.view-ops .main{height:100vh;display:flex;flex-direction:column;padding-bottom:12px}
 body.view-ops #ops{flex:1;min-height:0;display:flex;flex-direction:column}
 body.view-ops .opsgrid{flex:1;min-height:0;align-items:stretch}
 body.view-ops .opscol{min-height:0}
 #incScroll,.opsdetail{overflow:auto;min-height:0;overscroll-behavior:contain}
 #incScroll{flex:1;padding:0 2px}
}
@media (max-width:899.98px){
 .opsgrid{grid-template-columns:1fr}
 body.ops-detail #ops .opscol{display:none}
 body:not(.ops-detail) #ops .opsdetail{display:none}
 body.ops-detail .back{display:inline-flex}
}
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
  <div class=opsgrid>
   <div class=opscol>
    <div class=filters role=search>
     <input type=search id=fq placeholder="Search name, email or phone" aria-label="Search SOSes by name, email or phone" autocomplete=off>
     <div id=fRange class=chips role=group aria-label="Date range"><button type=button class=fchip data-r=today aria-pressed=false>Today</button><button type=button class=fchip data-r=7d aria-pressed=false>Last 7 days</button><button type=button class=fchip data-r=month aria-pressed=true>This month</button><button type=button class=fchip data-r=pick aria-pressed=false>Pick a month</button><button type=button class=fchip data-r=custom aria-pressed=false>Custom</button></div>
     <div id=fMonthBox hidden><input type=month id=fMonth aria-label="Month"></div>
     <div id=fCustomBox class=dates hidden><input type=date id=fFrom aria-label="From"><span class=muted>–</span><input type=date id=fTo aria-label="To"></div>
     <div id=fStatus class=chips role=group aria-label="Status"><button type=button class=fchip data-s=ALL aria-pressed=true>All</button><button type=button class=fchip data-s=ACTIVE aria-pressed=false>Active</button><button type=button class=fchip data-s=ESCALATED aria-pressed=false>Escalated</button><button type=button class=fchip data-s=ENDED aria-pressed=false>Ended</button></div>
     <div id=fType class=chips role=group aria-label="Type"><button type=button class=fchip data-t=real aria-pressed=true>Real</button><button type=button class=fchip data-t=test aria-pressed=true>Practice/test</button></div>
     <p id=fSummary class="muted small" style="margin:0" aria-live=polite></p>
    </div>
    <div id=incScroll><div id=incList role=listbox aria-label="SOS list"></div>
     <button type=button class="btn surface block" id=loadMore hidden>Load more</button></div>
   </div>
   <div id=incDetail class="card opsdetail"><button type=button class="btn small back" id=backToList>← Back to list</button><div id=incHead></div>
    <p id=mapCaption class="eyebrow caption" hidden>Last known locations at end of SOS</p>
    <div class=mapcard id=mapWrap hidden><div id=map></div></div><div id=mapNote hidden></div><div id=incActions class=actions style="margin-top:0"></div>
    <div id=incPolice></div><div id=incResponders></div><div id=incSummary></div><div id=incPeople></div><div id=incEvents></div></div>
  </div>
 </section>
 <section id=police hidden>
  <div class=toolbar><button type=button class="btn primary small" id=stAdd>+ Add station</button>
   <label class=toggle><input type=checkbox id=stInactive><span class=sw></span>Show inactive</label><span id=stCount class="muted small"></span></div>
  <div class=grid><div id=stList class=stack></div><div class=card id=stEdit><div id=stForm></div>
   <div id=stExtra hidden><div class=mapcard id=stMapWrap hidden><div id=stationMap></div></div><div id=stMapNote hidden></div>
    <div class=kv id=stPoint></div><div class=actions id=stActions></div></div></div></div>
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
/*TIME*/
// Times on the SOS list and details: "just now / 12 min ago / 3 h ago" within a day, otherwise "Dec 3, 6:39 PM".
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
function clock(d, seconds) {
  let h = d.getHours(); const ap = h < 12 ? "AM" : "PM"; h = h % 12 || 12;
  return h + ":" + String(d.getMinutes()).padStart(2, "0") + (seconds ? ":" + String(d.getSeconds()).padStart(2, "0") : "") + " " + ap;
}
function fullDate(ts, seconds, now) {
  if (!ts) return "–";
  const t = new Date(ts), n = new Date(now == null ? Date.now() : now);
  return MONTHS[t.getMonth()] + " " + t.getDate() + (t.getFullYear() !== n.getFullYear() ? " " + t.getFullYear() : "") + ", " + clock(t, seconds);
}
function relTime(ts, now) {
  now = now == null ? Date.now() : now;
  const s = Math.max(0, (now - new Date(ts).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return Math.floor(s / 60) + " min ago";
  if (s < 86400) return Math.floor(s / 3600) + " h ago";
  return fullDate(ts, false, now);
}
function dayLabel(ts, now) {
  const t = new Date(ts), n = new Date(now == null ? Date.now() : now);
  const day = d => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const diff = Math.round((day(n) - day(t)) / 864e5);
  if (diff === 0) return "Today";
  if (diff === 1) return "Yesterday";
  return DAYS[t.getDay()] + ", " + t.getDate() + " " + MONTHS[t.getMonth()] + (t.getFullYear() !== n.getFullYear() ? " " + t.getFullYear() : "");
}
function lasted(sec) {
  sec = Math.max(0, Math.round(sec || 0));
  if (sec < 60) return sec + " s";
  const m = Math.round(sec / 60);
  if (m < 60) return m + " min";
  const h = Math.floor(m / 60), r = m % 60;
  return h + " h" + (r ? " " + r + " min" : "");
}
/*END TIME*/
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
    document.body.classList.toggle("view-ops", v === "ops"); if (v !== "ops") document.body.classList.remove("ops-detail");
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

  // ---- Google Maps: the loader runs once, on first use; each view reuses one map across selections ----
  const MAPS = %MAPS%;
  let mapsPromise = null;
  function loadMaps() {
    if (!MAPS.key) return Promise.reject(new Error("Map unavailable – Google Maps key not set"));
    if (!mapsPromise) mapsPromise = new Promise((resolve, reject) => {
      window.__maitriMapsReady = () => resolve(window.google.maps);
      const s = document.createElement("script");
      s.src = "https://maps.googleapis.com/maps/api/js?key=" + encodeURIComponent(MAPS.key) +
        "&v=weekly&libraries=marker&loading=async&callback=__maitriMapsReady";
      s.async = true;
      s.onerror = () => { mapsPromise = null; reject(new Error("Google Maps couldn't load. Check the connection and the key's allowed websites.")); };
      document.head.appendChild(s);
    });
    return mapsPromise;
  }
  const advanced = () => !!(MAPS.mapId && window.google && google.maps.marker && google.maps.marker.AdvancedMarkerElement);
  class MapView {
    constructor(box) { this.box = box; this.map = null; this.info = null; this.items = []; this.fitted = false; this.onBuild = null; }
    scheme() {
      const C = google.maps.ColorScheme;
      return C && (themePref === "dark" ? C.DARK : themePref === "light" ? C.LIGHT : C.FOLLOW_SYSTEM);
    }
    async ensure() { await loadMaps(); if (!this.map) this.build(); return this.map; }
    build(center, zoom) {
      const options = {center: center || {lat: 22.5, lng: 79}, zoom: zoom || 4, gestureHandling: "cooperative",
        streetViewControl: false, zoomControl: true, fullscreenControl: true, clickableIcons: false,
        mapTypeControl: true, mapTypeControlOptions: {mapTypeIds: ["roadmap", "satellite"]}};
      const scheme = this.scheme(); if (scheme) options.colorScheme = scheme;
      if (MAPS.mapId) options.mapId = MAPS.mapId;
      this.items = []; this.box.replaceChildren();
      this.map = new google.maps.Map(this.box, options);
      this.info = new google.maps.InfoWindow(); this.openKey = null;
      this.info.addListener("closeclick", () => { this.openKey = null; });
      if (this.onBuild) this.onBuild(this.map);
    }
    // The colour scheme can only be set when a map is created: a theme change rebuilds it where it was.
    rebuildForTheme() {
      if (!this.map) return false;
      const center = this.map.getCenter(), zoom = this.map.getZoom();
      this.build(center, zoom); return true;
    }
    // A refresh (closeInfo false) redraws the pins; the open info window is reopened on the redrawn pin (marker()).
    clear(closeInfo) {
      this.items.forEach(remove => remove()); this.items = [];
      if (closeInfo && this.info) { this.info.close(); this.openKey = null; }
    }
    add(o) { this.items.push(o.setMap ? () => o.setMap(null) : () => { o.map = null; }); return o; }
    circle(center, radius, color, fill, stroke, weight) {
      return this.add(new google.maps.Circle({map: this.map, center, radius, strokeColor: color, strokeOpacity: stroke,
        strokeWeight: weight || 1, fillColor: color, fillOpacity: fill, clickable: false}));
    }
    line(path, color, dashed, opacity) {
      const style = dashed ? {strokeOpacity: 0, icons: [{icon: {path: "M 0,-1 0,1", strokeOpacity: opacity, strokeColor: color, strokeWeight: 3, scale: 2},
                                                         offset: "0", repeat: "11px"}]}
                           : {strokeColor: color, strokeOpacity: opacity, strokeWeight: 4};
      return this.add(new google.maps.Polyline({map: this.map, path, clickable: false, ...style}));
    }
    marker(position, pin, title, info, z, draggable) {
      let m;
      if (advanced()) {
        const holder = document.createElement("div"); holder.innerHTML = pin.html;
        m = new google.maps.marker.AdvancedMarkerElement({map: this.map, position, content: holder.firstElementChild, title,
          zIndex: z || 1, gmpClickable: !!info, gmpDraggable: !!draggable});
      } else {
        m = new google.maps.Marker({map: this.map, position, title, zIndex: z || 1, draggable: !!draggable,
          icon: {url: "data:image/svg+xml;charset=UTF-8," + encodeURIComponent(pin.svg),
                 scaledSize: new google.maps.Size(pin.size, pin.size), anchor: new google.maps.Point(pin.size / 2, pin.size / 2)}});
      }
      if (info) {
        const key = title + "|" + (z || 1);
        const open = () => { this.openKey = key; this.info.setContent(info); this.info.open({map: this.map, anchor: m, shouldFocus: false}); };
        if (advanced()) m.addEventListener("gmp-click", open); else m.addListener("click", open);
        if (this.openKey === key) open();
      }
      return this.add(m);
    }
    fitOnce(points, ring) {
      if (this.fitted || !points.length) return;
      const bounds = new google.maps.LatLngBounds(); points.forEach(p => bounds.extend(p)); if (ring) bounds.union(ring.getBounds());
      this.map.fitBounds(bounds, 40);
      google.maps.event.addListenerOnce(this.map, "idle", () => { if (this.map.getZoom() > 17) this.map.setZoom(17); });
      this.fitted = true;
    }
  }
  // Runs draw() on a ready map, or says why there is no map (no key, couldn't load).
  async function paint(view, wrap, note, draw) {
    if (!MAPS.key) { wrap.hidden = true; showNote(note, ICON.pin, "Map unavailable – Google Maps key not set"); return; }
    wrap.hidden = false; note.hidden = true;
    try { await view.ensure(); view.clear(false); draw(); }
    catch (e) { wrap.hidden = true; showNote(note, ICON.alert, e.message); }
  }
  function showNote(note, icon, text) { note.innerHTML = `<div class="note info">${icon}<span>${esc(text)}</span></div>`; note.hidden = false; }
  const pinSvg = (c, size, inner) => `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">${inner}</svg>`;
  function sosPin(pulse) {
    const c = css("--sos-pin");
    const svg = pinSvg(c, 40, `<circle cx="20" cy="20" r="19" fill="${c}" fill-opacity=".22"/><circle cx="20" cy="20" r="11" fill="${c}" stroke="#fff" stroke-width="3"/><circle cx="20" cy="20" r="4" fill="#fff"/>`);
    return {svg, size: 40, html: `<div class="gm-pin${pulse ? " gm-pulse" : ""}" style="--c:${c}">${svg}</div>`};
  }
  function personPin(name) {
    const initial = esc((name || "?").trim().charAt(0).toUpperCase());
    const svg = pinSvg("", 30, `<circle cx="15" cy="15" r="13" fill="#0E9F8E" stroke="#fff" stroke-width="3"/><text x="15" y="19.5" text-anchor="middle" font-family="Inter,Arial,sans-serif" font-size="13" font-weight="700" fill="#fff">${initial}</text>`);
    return {svg, size: 30, html: `<div class=gm-pin>${svg}</div>`};
  }
  function policePin(name) {
    const svg = pinSvg("", 22, `<circle cx="11" cy="11" r="9" fill="#1A73E8" stroke="#fff" stroke-width="3"/>`);
    return {svg, size: 22, html: `<div class="gm-pin gm-police">${svg}<span>${esc(name)}</span></div>`};
  }
  const mapsLink = (lat, lng) => `https://www.google.com/maps/search/?api=1&query=${lat},${lng}`;
  const infoHtml = (name, role, at, accuracy, lat, lng) => `<div class=gm-info><b>${esc(name)}</b><span>${esc(role)}</span>
    ${at ? `<span>Updated ${esc(at)}</span>` : ""}${accuracy != null ? `<span>Accuracy ±${Math.round(accuracy)} m</span>` : ""}
    <a href="${mapsLink(lat, lng)}" target=_blank rel="noopener noreferrer">Open in Google Maps</a></div>`;

  // ---- Live incidents and SOS history (claim ops) ----
  const opsMap = new MapView($("map"));
  let selected = null, live = null, timers = [], detail = null, detailFor = null, listSeq = 0;
  let filters = {status: "ALL", q: "", range: "month", month: "", from: "", to: "", real: true, test: true};
  let cursor = null, pages = 0, rows = [], pinned = [], summary = null;
  const ago = s => s == null ? "never" : s < 90 ? Math.round(s) + " s ago" : Math.round(s / 60) + " min ago";
  const metres = m => m == null ? "–" : m < 1000 ? m + " m" : (m / 1000).toFixed(1) + " km";
  const walk = m => Math.max(1, Math.ceil(m * 1.3 / 80));  // the app's walkingMinutes(): streets ×1.3, 80 m a minute
  const words = s => String(s || "").toLowerCase().replace(/_/g, " ");
  const cap = s => { const w = words(s); return w.charAt(0).toUpperCase() + w.slice(1); };
  const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const statusChip = s => s === "ACTIVE" ? `<span class="chip sos"><span class="dot pulse"></span>SOS active</span>`
    : s === "CLOSED" ? `<span class="chip plain">SOS ended</span>` : `<span class="chip bad">${esc(cap(s))}</span>`;
  const visible = () => view === "ops" && document.visibilityState === "visible" && auth.currentUser;
  const wide = () => matchMedia("(min-width: 900px)").matches;

  function startOps() {
    stopOps();
    if (!selected && !detailFor) $("incHead").innerHTML = emptyState(ICON.pin, "Choose an SOS", "Its map, people and timeline appear here.");
    loadList(true).then(() => { const id = hashId(); if (id && id !== detailFor) show(id); });
    timers = [setInterval(() => { if (visible()) { refreshList(); if (selected) loadDetail(selected); } }, 15000),
              setInterval(() => visible() && selected && refreshLive(), 5000)];
  }
  function stopOps() { timers.forEach(clearInterval); timers = []; }
  document.addEventListener("visibilitychange", () => { if (visible()) { refreshList(); if (selected) refreshLive(); } });
  document.addEventListener("maitri-theme", () => {
    if (opsMap.rebuildForTheme()) { if (live) drawLiveMap(); else if (detail && detail.closed) drawEndedMap(detail); }
    if (stView.rebuildForTheme() && stEditing !== undefined) placeStation(stEditing ? {lat: stEditing.lat, lng: stEditing.lng} : null);
  });

  // ---- The list: filters, pages, day groups ----
  function rangeBounds() {
    const now = new Date(), day = d => new Date(d.getFullYear(), d.getMonth(), d.getDate());
    switch (filters.range) {
      case "today": return [day(now), null];
      case "7d": return [new Date(day(now).getTime() - 6 * 864e5), null];
      case "month": return [new Date(now.getFullYear(), now.getMonth(), 1), null];
      case "pick": {
        if (!filters.month) return [null, null];
        const [y, m] = filters.month.split("-").map(Number);
        return [new Date(y, m - 1, 1), new Date(y, m, 1)];
      }
      default: return [filters.from ? new Date(filters.from + "T00:00") : null,
                       filters.to ? new Date(new Date(filters.to + "T00:00").getTime() + 864e5) : null];
    }
  }
  function rangeLabel() {
    const [f, t] = rangeBounds(), now = new Date();
    if (filters.range === "today") return "today";
    if (filters.range === "7d") return "in the last 7 days";
    if (filters.range === "month" || (filters.range === "pick" && f)) return "in " + MONTHS[f.getMonth()] + " " + f.getFullYear();
    if (filters.range === "custom" && (f || t)) return (f ? "from " + f.getDate() + " " + MONTHS[f.getMonth()] : "") +
      (t ? " to " + new Date(t.getTime() - 864e5).getDate() + " " + MONTHS[new Date(t.getTime() - 864e5).getMonth()] : "");
    return "in total";
  }
  function listQuery(withCursor) {
    const [f, t] = rangeBounds();
    const qs = new URLSearchParams({status: filters.status, limit: "25",
      type: filters.real && filters.test ? "all" : filters.real ? "real" : "test"});
    if (filters.q) qs.set("q", filters.q);
    if (f) qs.set("from", f.toISOString());
    if (t) qs.set("to", t.toISOString());
    if (withCursor && cursor) qs.set("cursor", cursor);
    return "/api/admin/incidents?" + qs;
  }
  async function loadList(reset) {
    const seq = ++listSeq;
    if (reset && !$("incList").children.length) $("incList").innerHTML = loadingState("Loading SOSes…");
    try {
      const page = await api(listQuery(!reset));
      if (seq !== listSeq) return;
      if (reset) { rows = page.items; pinned = page.pinned; summary = page.summary; pages = 1; }
      else { rows = rows.concat(page.items.filter(r => !rows.some(x => x.id === r.id))); pages++; }
      cursor = page.next_cursor;
      renderList();
    } catch (e) { if (seq === listSeq) { $("incList").innerHTML = ""; msg(e.message); } }
  }
  async function refreshList() {
    if (pages <= 1) return loadList(true);
    // Pages beyond the first stay as they are; the pinned active SOSes and the counts refresh.
    try { const page = await api(listQuery(false)); pinned = page.pinned; summary = page.summary; renderList(); } catch (e) { msg(e.message); }
  }
  function renderList() {
    const badge = $("opsBadge"); badge.hidden = !pinned.length; badge.textContent = pinned.length > 9 ? "9+" : String(pinned.length);
    const s = summary;
    $("fSummary").textContent = s ? `${s.total} SOS ${rangeLabel()} · ${s.real} real · ${s.practice} practice · ${s.escalated} escalated` : "";
    const now = Date.now();
    let html = pinned.length ? `<p class=dayhead>Active now</p>` + pinned.map(r => rowHtml(r, true, now)).join("") : "";
    let last = null;
    for (const r of rows) {
      const label = dayLabel(r.started_at, now);
      if (label !== last) { html += `<p class=dayhead>${esc(label)}</p>`; last = label; }
      html += rowHtml(r, false, now);
    }
    $("incList").innerHTML = html || emptyState(ICON.shield, "No SOS matches", "Try another date range, or clear the search.");
    $("loadMore").hidden = !cursor;
    document.querySelectorAll("#incList .row").forEach(el => el.onclick = () => openIncident(el.dataset.id, el.dataset.open === "1"));
  }
  function rowHtml(r, active, now) {
    const on = r.id === detailFor;
    const when = active ? "started " + relTime(r.started_at, now) : relTime(r.started_at, now) + " · lasted " + lasted(r.duration_seconds);
    return `<button type=button role=option class="row${on ? " on" : ""}" aria-selected="${on}" data-id="${esc(r.id)}" data-open="${active ? 1 : 0}">
      <span class=l1><span class=name>${active ? "<span class='dot pulse' style='color:var(--sos)'></span>" : ""}<span class=nm>${esc(r.display_name)}</span></span>${statusChip(r.status)}</span>
      <span class=l2><span>${esc(when)} · ${esc(r.accepted)}/${esc(r.invited)} accepted</span>${r.is_test ? "<span class='chip tag'>Practice</span>" : ""}${r.escalated ? "<span class='chip bad mini'>Escalated</span>" : ""}</span></button>`;
  }
  // Filters
  let searchTimer = null;
  $("fq").oninput = () => { clearTimeout(searchTimer); searchTimer = setTimeout(() => { filters.q = $("fq").value.trim(); loadList(true); }, 300); };
  const pressGroup = (id, value, attr) => document.querySelectorAll(`#${id} button`).forEach(b => b.setAttribute("aria-pressed", String(b.dataset[attr] === value)));
  document.querySelectorAll("#fRange button").forEach(b => b.onclick = () => {
    filters.range = b.dataset.r; pressGroup("fRange", filters.range, "r");
    $("fMonthBox").hidden = filters.range !== "pick"; $("fCustomBox").hidden = filters.range !== "custom";
    if (filters.range === "pick" && !$("fMonth").value) { const d = new Date(); $("fMonth").value = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0"); filters.month = $("fMonth").value; }
    loadList(true);
  });
  $("fMonth").onchange = () => { filters.month = $("fMonth").value; loadList(true); };
  $("fFrom").onchange = $("fTo").onchange = () => { filters.from = $("fFrom").value; filters.to = $("fTo").value; loadList(true); };
  document.querySelectorAll("#fStatus button").forEach(b => b.onclick = () => { filters.status = b.dataset.s; pressGroup("fStatus", filters.status, "s"); loadList(true); });
  document.querySelectorAll("#fType button").forEach(b => b.onclick = () => {
    const key = b.dataset.t, next = !filters[key];
    if (!next && !filters[key === "real" ? "test" : "real"]) return;  // at least one type stays on
    filters[key] = next; b.setAttribute("aria-pressed", String(next)); loadList(true);
  });
  $("loadMore").onclick = () => loadList(false);
  // ↑/↓ move between rows; Enter (a button) opens one.
  $("incList").addEventListener("keydown", e => {
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    const all = [...document.querySelectorAll("#incList .row")], i = all.indexOf(document.activeElement);
    const next = all[Math.max(0, Math.min(all.length - 1, i < 0 ? 0 : i + (e.key === "ArrowDown" ? 1 : -1)))];
    if (next) { next.focus(); next.scrollIntoView({block: "nearest"}); e.preventDefault(); }
  });

  // ---- Selection: kept in the URL (#incident=<id>) so refresh and back/forward keep the same SOS open ----
  const hashId = () => (location.hash.match(/^#incident=([A-Za-z0-9-]{1,64})$/) || [])[1];
  function openIncident(id, isOpen) {
    if (hashId() !== id) location.hash = "incident=" + id;
    show(id, isOpen);
  }
  window.addEventListener("hashchange", () => {
    if (view !== "ops") return;
    const id = hashId();
    if (id && id !== detailFor) show(id);
    if (!id) document.body.classList.remove("ops-detail");
  });
  async function show(id, isOpen) {
    if (isOpen === undefined) {
      if (pinned.some(r => r.id === id)) isOpen = true;
      else if (rows.some(r => r.id === id)) isOpen = false;
      else { try { isOpen = !(await api(`/api/admin/incidents/${id}/detail`)).closed; } catch (e) { return msg(e.message); } }
    }
    document.body.classList.add("ops-detail");
    if (isOpen) select(id); else selectEnded(id);
  }
  $("backToList").onclick = () => { document.body.classList.remove("ops-detail"); history.pushState(null, "", location.pathname + location.search); };
  function markRows() { document.querySelectorAll("#incList .row").forEach(el => { const on = el.dataset.id === detailFor; el.classList.toggle("on", on); el.setAttribute("aria-selected", String(on)); }); }
  function scrollDetail() { if (!wide()) window.scrollTo({top: 0, behavior: smooth()}); else $("incDetail").scrollTop = 0; }

  function select(id) {
    if (id !== selected) {
      selected = id; live = null; clearDetail(); detailFor = id; opsMap.fitted = false; opsMap.clear(true);
      $("incHead").innerHTML = loadingState("Loading the live map…"); scrollDetail();
    }
    markRows(); $("mapCaption").hidden = true; refreshLive(); loadDetail(id);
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
    const was = detailFor; selected = null; live = null; opsMap.clear(true); $("mapWrap").hidden = true; $("mapNote").hidden = true; clearDetail();
    $("incHead").innerHTML = `<div class="note ended">${ICON.check}<span>This SOS has ended – location hidden.</span></div>
      ${was ? `<div class=actions><button type=button class=btn id=seeEnded>${ICON.document}View the ended SOS</button></div>` : ""}`;
    if (was) $("seeEnded").onclick = () => selectEnded(was);
    $("incActions").innerHTML = $("incResponders").innerHTML = "";
    refreshList();
  }
  function draw(d) {
    const v = d.victim;
    $("incHead").innerHTML = `<div class=detail-head><div><p class=eyebrow style="margin-bottom:4px">SOS · started ${esc(clock(new Date(d.started_at)))}</p><h2>${esc(d.display_name)}</h2></div>
      <div class=flags style="display:flex;gap:6px;flex-wrap:wrap">${d.is_test ? "<span class='chip tag'>Practice</span>" : ""}${statusChip(d.status)}${d.escalated ? "<span class='chip bad'>Escalated</span>" : ""}</div></div>
      <div class=kv><span>${v ? `Location updated <b style="color:var(--ink)">${ago(v.age_seconds)}</b> · ±${Math.round(v.accuracy_m)} m` : "No location yet"}</span></div>
      <div class=kv>${v && v.stale ? `<span class='chip wait'>${ICON.alert}Stale location</span>` : ""}${v && v.is_mock ? `<span class='chip wait'>Mock location</span>` : ""}
      ${d.responders.length ? "" : `<span class='chip bad'>${ICON.alert}No responder yet</span>`}</div>`;
    drawLiveMap();
    const maps = v ? mapsLink(v.lat, v.lng) : null;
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
      `<div class=line><span class=evdot></span><span class=body><span class=t style="font-size:13.5px;font-weight:500">${esc(cap(e.type))}</span></span><span class="muted small">${esc(relTime(e.at))}</span></div>`).join("") + "</div>";
  }
  function stationMarker(points) {
    const ps = detail && detail.police_station;
    if (!ps || ps.lat == null) return;
    opsMap.marker({lat: ps.lat, lng: ps.lng}, policePin(ps.name), ps.name,
      infoHtml(ps.name, "Police station" + (ps.verified ? " · verified" : " · " + (ps.label || "unverified")), null, null, ps.lat, ps.lng), 1);
  }
  function drawLiveMap() {
    const d = live; if (!d) return;
    const v = d.victim, people = d.responders.filter(r => r.location);
    if (!v && !people.length) { $("mapWrap").hidden = true; showNote($("mapNote"), ICON.pin, "No location yet. The map appears with her first fix."); return; }
    paint(opsMap, $("mapWrap"), $("mapNote"), () => {
      const accent = css("--accent"), teal = css("--teal"), points = [];
      let ring = null;
      if (v) {
        const at = {lat: v.lat, lng: v.lng}; points.push(at);
        ring = opsMap.circle(at, d.search_radius_m, accent, .04, .4, 1.5);
        opsMap.circle(at, Math.max(v.accuracy_m || 0, 5), accent, .14, .5, 1);
        people.forEach(r => opsMap.line([{lat: r.location.lat, lng: r.location.lng}, at], teal, true, .9));
        opsMap.marker(at, sosPin(true), d.display_name, infoHtml(d.display_name, "Person in need (SOS)", ago(v.age_seconds), v.accuracy_m, v.lat, v.lng), 3);
      }
      people.forEach(r => {
        const at = {lat: r.location.lat, lng: r.location.lng}; points.push(at);
        opsMap.marker(at, personPin(r.name), r.name, infoHtml(r.name, "Responder · " + words(r.assistance_status) + " · " + metres(r.distance_m) + " away",
          ago(r.age_seconds), r.location.accuracy_m, r.location.lat, r.location.lng), 2);
      });
      stationMarker(points);
      opsMap.fitOnce(points, ring);  // once per SOS; after that the map stays where it was panned
    });
  }

  // ---- SOS details (open, or ended in the last 12 months): summary, police, timeline, responders' verification ----
  const EVENT = {TEST_INCIDENT_CREATED: "Practice SOS started", INCIDENT_CREATED: "SOS started", INVITATIONS_CREATED: "Volunteers asked",
    TRUSTED_CONTACTS_ALERTED: "Circle notified", ACCEPTED: "Volunteer accepted", DECLINED: "Volunteer declined",
    RESPONDER_STATUS_CHANGED: "Responder status changed", OPS_VIEWED: "Safety team viewed", OPS_ESCALATED: "Escalated by the safety team",
    POLICE_REPORT_SKIPPED: "Police report skipped", POLICE_REPORT_SENT: "Police report sent",
    INCIDENT_RESOLVED_WITH_SAFETY_PIN: "Ended with Safety PIN", INCIDENT_AUTO_EXPIRED: "Auto-closed after inactivity",
    DURESS_SIMULATION_TRIGGERED: "Duress PIN entered", ACCESS_REVOKED: "Responder removed", RESPONDER_REPORT: "Responder reported a problem"};
  const evName = e => (EVENT[e.type] || cap(e.type)) + (e.reason ? ": " + e.reason : "");
  const telHref = p => "tel:" + String(p || "").replace(/[^+0-9]/g, "");
  function clearDetail() {
    detail = null; detailFor = null;
    ["incPolice", "incSummary", "incPeople", "incEvents"].forEach(id => $(id).innerHTML = "");
  }
  function selectEnded(id) {
    selected = null; live = null; opsMap.fitted = false; opsMap.clear(true); clearDetail(); detailFor = id; markRows();
    $("incHead").innerHTML = loadingState("Loading the ended SOS…"); $("incActions").innerHTML = $("incResponders").innerHTML = "";
    $("mapWrap").hidden = true; $("mapNote").hidden = true; $("mapCaption").hidden = true; loadDetail(id); scrollDetail();
  }
  async function loadDetail(id) {
    try { const d = await api(`/api/admin/incidents/${id}/detail`); if (id === detailFor) { detail = d; renderDetail(d); } }
    catch (e) {
      if (id !== detailFor) return;
      if (e.status === 410 || e.status === 404) { clearDetail(); $("incHead").innerHTML = emptyState(ICON.clock, "This SOS is no longer kept", e.message); }
      else msg(e.message);
    }
  }
  function sosText(d) {
    const v = live && live.victim, k = d.last_known && d.last_known.victim, at = v || k;
    const people = (live ? live.responders.map(r => `${r.name} (${words(r.assistance_status)}${r.distance_m != null ? ", " + metres(r.distance_m) : ""})`)
      : d.responders.map(r => `${r.name} (${words(r.assistance_status)})`)).join("; ") || "none yet";
    const ps = d.police_station;
    return [`Maitri SOS: ${d.victim.name}${d.victim.phone ? " · " + d.victim.phone : ""}`,
      `Started ${fullDate(d.started_at)}${d.ended_at ? " · ended " + fullDate(d.ended_at) : ""}`,
      `Location: ${at ? mapsLink(at.lat, at.lng) : "no location"}${v ? " (live, updated " + ago(v.age_seconds) + ")" : k ? " (last known at end of SOS)" : ""}`,
      `Responders: ${people}`,
      ps ? `Nearest police station: ${ps.name}${ps.phone ? " · " + ps.phone : ""}${ps.label ? " (" + ps.label + ")" : ""}` : ""].filter(Boolean).join("\n");
  }
  function renderDetail(d) {
    if (d.closed) {
      $("incHead").innerHTML = `<div class=detail-head><div><p class=eyebrow style="margin-bottom:4px">Ended SOS · ${esc(fullDate(d.ended_at))}</p><h2>${esc(d.victim.name)}</h2></div>
        <div style="display:flex;gap:6px;flex-wrap:wrap">${d.is_test ? "<span class='chip tag'>Practice</span>" : ""}<span class="chip ok">${ICON.check}${esc(d.how_ended || "Ended")}</span>${d.escalated ? "<span class='chip bad'>Escalated</span>" : ""}</div></div>`;
      drawEndedMap(d);
      const k = !d.locations_deleted && d.last_known && d.last_known.victim;
      $("incActions").innerHTML = k ? `<button type=button class=btn id=openMaps>${ICON.external}Open last known location</button>` : "";
      if (k) $("openMaps").onclick = () => window.open(mapsLink(k.lat, k.lng), "_blank", "noopener,noreferrer");
      $("incResponders").innerHTML = "";
    } else if (live) drawLiveMap();  // the police station marker needs the details
    const ps = d.police_station, rep = d.police_report;
    $("incPolice").innerHTML = `<div class=police><p class=eyebrow style="margin:0 0 6px">Nearest police station</p>
      ${ps ? `<div class=row2><div><b style="font-size:16px">${esc(ps.name)}</b> ${ps.verified ? `<span class="chip ok">${ICON.check}Verified</span>` : `<span class="chip wait">${esc(ps.label || "Unverified")}</span>`}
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
         ["Started", fullDate(d.started_at)], ["Ended", d.ended_at ? fullDate(d.ended_at) : "Still open"], ["Duration", lasted(d.duration_seconds)],
         ["How it ended", d.closed ? (d.how_ended || "Ended") + (d.escalated ? " · escalated" : "") : d.escalated ? "Open · escalated" : "Open"],
         ["Type", d.is_test ? "Practice / test" : "Real SOS"], ["Search radius", metres(d.radius_m)],
         ["Volunteers", `${c.invited} invited · ${c.accepted} accepted · ${c.declined} declined`],
         ["First accept", d.seconds_to_first_accept == null ? "No one accepted" : "after " + lasted(d.seconds_to_first_accept)],
         ["App build", d.client_build || "not reported"]].map(([k, v]) => `<div><span class=k>${esc(k)}</span><span class=v>${esc(v)}</span></div>`).join("")}
      </div></div>`;
    $("incPeople").innerHTML = `<h3>Responders' verification</h3>` + (d.responders.length ? d.responders.map(r => {
      const a = r.application;
      return `<div class=person><div class=phead><div class=who2>
          <span id="ph-${esc(r.user_id)}"><span class=avatar aria-hidden=true>${esc((r.name || "?").trim().charAt(0).toUpperCase())}</span></span>
          <div><b style="font-size:15px">${esc(r.name)}</b><div class=kv style="margin-top:2px"><span>${esc(cap(r.assistance_status))}</span><span>accepted ${esc(fullDate(r.accepted_at))}</span></div></div></div>
          ${a ? appChip(a.status) : ""}</div>
        <div class=kv><span>${esc(r.phone || "no phone")}</span><span>${esc(r.email || "no email")}</span><span>${esc(r.city || "no city")}</span></div>
        ${a ? `<div class=kv><span>Applied ${esc(fullDate(a.submitted_at))}</span><span>Approved ${esc(fullDate(a.reviewed_at))}${a.approved_by ? " by " + esc(a.approved_by) : ""}</span></div>` : ""}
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
      `<div class=line><span class=evdot></span><span class=body><span class=t style="font-size:13.5px;font-weight:500">${esc(evName(e))}</span></span><span class="muted small">${esc(fullDate(e.at, true))}</span></div>`).join("") + "</div>";
  }
  function drawEndedMap(d) {
    const k = d.last_known || {victim: null, responders: []};
    $("mapCaption").hidden = true;
    if (d.locations_deleted) { $("mapWrap").hidden = true; showNote($("mapNote"), ICON.lock, `Locations deleted after ${d.location_retention_days || 30} days (privacy policy).`); return; }
    if (!k.victim && !k.responders.length && !d.trail.length) { $("mapWrap").hidden = true; showNote($("mapNote"), ICON.pin, "No locations were kept for this SOS."); return; }
    $("mapCaption").hidden = !MAPS.key;
    paint(opsMap, $("mapWrap"), $("mapNote"), () => {
      const accent = css("--accent"), points = [];
      if (d.trail.length > 1) opsMap.line(d.trail.map(t => ({lat: t.lat, lng: t.lng})), accent, false, .35);
      if (k.victim) {
        const at = {lat: k.victim.lat, lng: k.victim.lng}; points.push(at);
        opsMap.marker(at, sosPin(false), d.victim.name, infoHtml(d.victim.name, "Person in need · last known", fullDate(k.victim.recorded_at), k.victim.accuracy_m, at.lat, at.lng), 3);
      }
      k.responders.forEach(r => {
        const at = {lat: r.lat, lng: r.lng}; points.push(at);
        opsMap.marker(at, personPin(r.name), r.name, infoHtml(r.name, r.reason === "CLOSE" ? "Responder · at end of SOS" : "Responder · when accepting",
          fullDate(r.recorded_at), r.accuracy_m, at.lat, at.lng), 2);
      });
      d.trail.forEach(t => points.push({lat: t.lat, lng: t.lng}));
      stationMarker(points);
      opsMap.fitOnce(points, null);
    });
  }

  // ---- Police stations (admin or ops): the directory, with one reused map to set the point ----
  let stations = [], stEditing = undefined, stPoint = null, stMarker = null;
  const stView = new MapView($("stationMap"));
  stView.onBuild = map => map.addListener("click", e => { if (stEditing !== undefined) placeStation(e.latLng.toJSON()); });
  const stChip = s => (s.verified ? `<span class="chip ok">${ICON.check}Verified</span>` : `<span class="chip wait">${s.source === "OSM" ? "Unverified (OSM)" : "Unverified"}</span>`)
    + (s.active ? "" : `<span class="chip plain">Inactive</span>`);
  $("stInactive").onchange = () => loadStations();
  $("stAdd").onclick = () => editStation(null);
  async function loadStations() {
    if (!$("stList").children.length) $("stList").innerHTML = loadingState("Loading police stations…");
    if (stEditing === undefined) $("stForm").innerHTML = emptyState(ICON.police, "Choose a station", "Or add one. Confirm the phone number with the station before marking it verified.");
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
  function placeStation(point) {
    stPoint = point;
    $("stPoint").innerHTML = point ? `<span>${point.lat.toFixed(5)}, ${point.lng.toFixed(5)}</span>` : "<span>No location set yet</span>";
    if (!stView.map) return;
    stView.clear(false); stMarker = null;
    if (!point) return;
    stMarker = stView.marker(point, policePin(stEditing ? stEditing.name : "New station"), "Station location", null, 2, true);
    stMarker.addListener("dragend", () => {
      const p = stMarker.position, ll = typeof p.lat === "function" ? p.toJSON() : (stMarker.getPosition ? stMarker.getPosition().toJSON() : p);
      placeStation({lat: +(+ll.lat).toFixed(6), lng: +(+ll.lng).toFixed(6)});
    });
  }
  function editStation(s) {
    stEditing = s;
    document.querySelectorAll("#stList [data-st]").forEach(el => el.setAttribute("aria-current", String(!!s && el.dataset.st === s.id)));
    const f = (id, label, value, type = "text") => `<label class=field>${esc(label)}<input id=${id} type=${type} value="${esc(value ?? "")}"></label>`;
    $("stForm").innerHTML = `<div class=detail-head><h2>${s ? esc(s.name) : "New police station"}</h2><div style="display:flex;gap:6px;flex-wrap:wrap">${s ? stChip(s) : ""}</div></div>
      <div class=fields style="margin-top:14px">${f("stName", "Name", s?.name)}${f("stPhone", "Phone", s?.phone, "tel")}${f("stAlt", "Other phone", s?.alt_phone, "tel")}
        ${f("stDistrict", "District", s?.district)}${f("stAddress", "Address", s?.address)}</div>
      <p class="muted small" style="margin:12px 0 0">Click the map or drag the pin to set the station's location.</p>`;
    $("stActions").innerHTML = `<button type=button class="btn primary" id=stSave>${ICON.check}${s ? "Save changes" : "Add station"}</button>
        ${s && !s.verified ? `<button type=button class="btn green" id=stVerify>${ICON.shield}Mark verified</button>` : ""}
        ${s ? `<button type=button class="btn outline" id=stActive>${s.active ? "Deactivate" : "Reactivate"}</button>` : ""}`;
    $("stExtra").hidden = false;
    const point = s ? {lat: s.lat, lng: s.lng} : null;
    paint(stView, $("stMapWrap"), $("stMapNote"), () => {
      stView.map.setCenter(point || {lat: 22.06, lng: 87.95});  // Purba Medinipur
      stView.map.setZoom(point ? 15 : 10);
      placeStation(point);
    });
    placeStation(point);
    const val = id => $(id).value.trim();
    $("stSave").onclick = async () => {
      if (!val("stName")) return msg("Give the station a name.");
      if (!stPoint) return msg(MAPS.key ? "Set the station's location on the map." : "Set the location on the map (needs the Google Maps key).");
      const body = {name: val("stName"), phone: val("stPhone") || null, alt_phone: val("stAlt") || null,
                    district: val("stDistrict") || null, address: val("stAddress") || null, lat: stPoint.lat, lng: stPoint.lng};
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
         "copy": COPY, "external": EXTERNAL, "phone": PHONE, "police": POLICE, "clock": art.MAITRI_CLOCK, "lock": art.MAITRI_LOCK,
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
<style>""" + CSS.replace("%FONT%", FONT_PATH) + """</style></head><body>
""" + BODY + """
<script src=\"""" + FIREBASE + """firebase-app-compat.js" integrity="sha384-vUeQRrZnYEGSJG28QTRheyEPzsOvJZ7eZtcwAXRYwqdXxbds3zzelpA5IkfJst4T" crossorigin="anonymous"></script>
<script src=\"""" + FIREBASE + """firebase-auth-compat.js" integrity="sha384-8vGoPNF0eSBQDVwYPTtpMBKGLPlwt3i4Fcm0S2n/yBS9Hm/K73f8BEbq5QVm8LGu" crossorigin="anonymous"></script>
<script>""" + JS.replace("%ICONS%", _js_object(ICONS)) + """</script></body></html>""")
