"""The /admin page: Volunteer review for the claim {"admin": true}, Live incidents for {"ops": true}
(routes in admin_incidents.py). The page shows each tab only to the matching claim; the server checks it again.

The page is a small static shell: the reviewer signs in with Google (Firebase JS SDK, pinned with SRI), and the
page calls the JSON API below with that ID token. Every API call checks the token and the admin claim on the
server, so the page itself holds nothing secret. Documents open through presigned R2 links valid for 5 minutes,
and every opening and decision is written to admin_audit_log.

Grant the claim once with backend/scripts/set_admin_claim.py.
"""
import html
import json
import time
from collections import defaultdict, deque
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import Field
from sqlalchemy import text

from app.core import Identity, database, identity
from app.files import bucket_for
from app.inbox import add_item
from app.schemas import Input

router = APIRouter()
DOC_NAMES = {"GOVT_ID": "Government issued identity proof", "ADDRESS_PROOF": "Address proof",
             "POLICE_CERT": "Police character certificate", "PHOTO": "Recent photograph",
             "DECLARATION": "Signed volunteer declaration"}
REVIEW_URL_SECONDS = 300


class RateWindow:
    """Sliding one-minute window per account, in this process (the API runs one worker). Generous enough for the
    live-incident polling (about 16 requests a minute), tight enough to stop a runaway script."""

    def __init__(self, limit: int = 120, seconds: float = 60.0):
        self.limit, self.seconds, self.hits = limit, seconds, defaultdict(deque)

    def allow(self, uid: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        hits = self.hits[uid]
        while hits and hits[0] <= now - self.seconds:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        return True


def throttle(request: Request, who: Identity):
    window = getattr(request.app.state, "admin_rate", None)
    if window is None:
        window = request.app.state.admin_rate = RateWindow()
    if not window.allow(who.uid):
        raise HTTPException(429, {"code": "ADMIN_RATE_LIMITED", "message": "Too many requests; wait a moment"},
                            headers={"Retry-After": "10"})


async def admin(request: Request, who: Identity = Depends(identity)) -> Identity:
    if not who.admin:
        raise HTTPException(403, {"code": "ADMIN_REQUIRED", "message": "This account isn't a Maitri reviewer"})
    throttle(request, who)
    return who


async def audit(db, who: Identity, action: str, application_id=None, file_id=None, decision=None, note=None,
                incident_id=None):
    await db.execute(text("""INSERT INTO admin_audit_log(admin_uid, action, application_id, file_id, decision, note,
        incident_id) VALUES (:uid, :action, :app, :file, :decision, :note, :incident)"""),
        {"uid": who.uid, "action": action, "app": application_id, "file": file_id, "decision": decision, "note": note,
         "incident": incident_id})


class Decision(Input):
    decision: Literal["APPROVED", "REJECTED", "REQUIRES_CORRECTION"]
    note: str = Field(default="", max_length=1000)


@router.get("/api/admin/applications")
async def applications(status: Literal["PENDING", "APPROVED", "REJECTED", "ALL"] = "PENDING",
                       who=Depends(admin), db=Depends(database)):
    where = {"PENDING": "a.status IN ('SUBMITTED','UNDER_REVIEW')", "APPROVED": "a.status = 'APPROVED'",
             "REJECTED": "a.status IN ('REJECTED','REQUIRES_CORRECTION')", "ALL": "a.status <> 'NOT_STARTED'"}[status]
    rows = (await db.execute(text(f"""SELECT a.id, a.status, a.submitted_at, a.reviewed_at, u.display_name, u.city
        FROM volunteer_applications a JOIN users u ON u.id = a.user_id WHERE {where}
        ORDER BY a.submitted_at NULLS LAST, a.created_at LIMIT 200"""))).mappings().all()
    return [dict(r) for r in rows]


@router.get("/api/admin/applications/{application_id}")
async def application(application_id: UUID, who=Depends(admin), db=Depends(database)):
    row = (await db.execute(text("""SELECT a.*, u.display_name, u.email, u.phone_number, u.city
        FROM volunteer_applications a JOIN users u ON u.id = a.user_id WHERE a.id = :id"""),
        {"id": application_id})).mappings().first()
    if row is None:
        raise HTTPException(404, "Application not found")
    if row["status"] == "SUBMITTED":
        await db.execute(text("UPDATE volunteer_applications SET status='UNDER_REVIEW', updated_at=now() WHERE id=:id"),
                         {"id": application_id})
    await audit(db, who, "APPLICATION_OPENED", application_id)
    docs = (await db.execute(text("""SELECT id, doc_type, mime_type, size_bytes, uploaded_at FROM stored_files
        WHERE owner_user_id = :uid AND kind = 'VOLUNTEER_DOC' AND status = 'UPLOADED' ORDER BY doc_type, uploaded_at DESC"""),
        {"uid": row["user_id"]})).mappings().all()
    return {"id": row["id"], "status": "UNDER_REVIEW" if row["status"] == "SUBMITTED" else row["status"],
            "name": row["display_name"], "email": row["email"], "phone": row["phone_number"], "city": row["city"],
            "submitted_at": row["submitted_at"], "reviewer_notes": row["reviewer_notes"],
            "consent_declared": row["consent_declared"],
            "documents": [{**dict(d), "label": DOC_NAMES[d["doc_type"]]} for d in docs]}


@router.post("/api/admin/applications/{application_id}/documents/{file_id}/url")
async def document_url(application_id: UUID, file_id: UUID, request: Request, who=Depends(admin), db=Depends(database)):
    bucket = bucket_for(request)
    row = (await db.execute(text("""SELECT f.object_key, f.mime_type FROM stored_files f
        JOIN volunteer_applications a ON a.user_id = f.owner_user_id
        WHERE f.id = :file AND a.id = :app AND f.kind = 'VOLUNTEER_DOC' AND f.status = 'UPLOADED'"""),
        {"file": file_id, "app": application_id})).mappings().first()
    if row is None:
        raise HTTPException(404, "Document not found")
    await audit(db, who, "DOCUMENT_VIEWED", application_id, file_id)
    return {"url": bucket.url("GET", row["object_key"], REVIEW_URL_SECONDS), "mime_type": row["mime_type"],
            "expires_in": REVIEW_URL_SECONDS}


@router.post("/api/admin/applications/{application_id}/decision")
async def decide(application_id: UUID, body: Decision, who=Depends(admin), db=Depends(database)):
    if body.decision != "APPROVED" and not body.note.strip():
        raise HTTPException(422, {"code": "NOTE_REQUIRED", "message": "Tell the applicant why, so they can fix it"})
    row = (await db.execute(text("""UPDATE volunteer_applications SET status=:status, reviewer_notes=:note,
        reviewed_at=now(), updated_at=now() WHERE id=:id AND status IN ('SUBMITTED','UNDER_REVIEW','APPROVED')
        RETURNING user_id"""), {"status": body.decision, "note": body.note.strip() or None, "id": application_id})).first()
    if row is None:
        raise HTTPException(409, {"code": "NOT_REVIEWABLE", "message": "Only submitted applications can be decided"})
    if body.decision != "APPROVED":
        # A volunteer who is no longer approved stops receiving requests at once.
        await db.execute(text("UPDATE users SET responder_available=false WHERE id=:id"), {"id": row[0]})
    await audit(db, who, "APPLICATION_DECIDED", application_id, decision=body.decision, note=body.note.strip() or None)
    title, message = {
        "APPROVED": ("You're approved as a Maitri volunteer", "Turn on \"Available for nearby requests\" on the Responder tab when you can help."),
        "REJECTED": ("Your volunteer application wasn't approved", body.note.strip()),
        "REQUIRES_CORRECTION": ("Your volunteer application needs changes", body.note.strip()),
    }[body.decision]
    await add_item(db, row[0], "VOLUNTEER_DECISION", title, message, data={"decision": body.decision})
    return {"status": body.decision}


@router.get("/admin", response_class=HTMLResponse)
async def admin_page(request: Request):
    settings = request.app.state.settings
    config = {"apiKey": settings.firebase_web_api_key or "",
              "authDomain": settings.firebase_auth_domain or f"{settings.firebase_project_id}.firebaseapp.com",
              "projectId": settings.firebase_project_id}
    # Leaflet (unpkg, pinned with SRI) and OpenStreetMap tiles for the Live incidents map; no image host beyond OSM.
    csp = ("default-src 'none'; script-src 'self' 'unsafe-inline' https://www.gstatic.com https://apis.google.com "
           f"{LEAFLET_HOST}; style-src 'unsafe-inline' {LEAFLET_HOST}; img-src data: {OSM_TILES}; "
           "connect-src 'self' https://*.googleapis.com; "
           f"frame-src https://{html.escape(config['authDomain'])} https://accounts.google.com; base-uri 'none'; form-action 'none'")
    page = PAGE.replace("%CONFIG%", json.dumps(config)).replace("%READY%", "true" if config["apiKey"] else "false")
    return HTMLResponse(page, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow",
                                       "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
                                       "Content-Security-Policy": csp})


FIREBASE = "https://www.gstatic.com/firebasejs/13.4.0/"
LEAFLET_HOST = "https://unpkg.com"
LEAFLET = LEAFLET_HOST + "/leaflet@1.9.4/dist/"
OSM_TILES = "https://tile.openstreetmap.org"
PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>Maitri · Admin</title>
<link rel="stylesheet" href=\"""" + LEAFLET + """leaflet.css" integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="anonymous">
<style>
:root{color-scheme:light dark;--bg:#FFF7F9;--ink:#40303A;--muted:#7D6771;--accent:#B82055;--card:#FCE8ED;--surface:#fff;--teal:#00796B;--danger:#C62828;--dangerbg:#FDECEA}
@media (prefers-color-scheme:dark){:root{--bg:#1E171E;--ink:#FAEFF5;--muted:#C3ADBA;--accent:#FF9CBE;--card:#36232F;--surface:#28212A;--teal:#4DB6AC;--danger:#FF8A80;--dangerbg:#4A1F22}}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--ink)}
main{max-width:1200px;margin:0 auto;padding:24px 16px}
.eyebrow{color:var(--accent);font-size:11px;letter-spacing:.12em;font-weight:600;margin:0} h1{margin:4px 0 16px}
button{font:inherit;border:0;border-radius:999px;padding:10px 16px;cursor:pointer;background:var(--card);color:var(--accent);font-weight:600}
button.primary{background:var(--accent);color:#fff} button:disabled{opacity:.5;cursor:default}
button.danger{background:var(--danger);color:#fff}
.grid{display:grid;grid-template-columns:minmax(240px,1fr) 2fr;gap:16px} @media (max-width:720px){.grid{grid-template-columns:1fr}}
.card{background:var(--surface);border-radius:18px;padding:16px;min-width:0} .muted{color:var(--muted)}
.item{padding:10px;border-radius:12px;cursor:pointer} .item:hover,.item.on{background:var(--card)} .item.ended{cursor:default;opacity:.7}
textarea{width:100%;min-height:80px;border-radius:12px;border:1px solid var(--card);padding:10px;font:inherit;background:var(--bg);color:var(--ink);box-sizing:border-box}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center} .tabs button{padding:6px 12px}
.views{margin-bottom:16px} .views button.on,.tabs button.on{background:var(--accent);color:#fff}
.chip{display:inline-block;font-size:11px;font-weight:600;padding:2px 8px;border-radius:999px;background:var(--card);color:var(--accent);margin:2px 4px 2px 0}
.chip.bad{background:var(--danger);color:#fff} .chip.teal{background:var(--teal);color:#fff}
.notice{background:var(--card);border-radius:12px;padding:10px 12px;font-size:13px;margin:0 0 12px}
.ended-note{background:var(--dangerbg);color:var(--danger);border-radius:12px;padding:12px;font-weight:600}
#map{height:460px;border-radius:14px;margin:12px 0;z-index:0} @media (max-width:720px){#map{height:55vh}}
#incList{max-height:72vh;overflow:auto} .small{font-size:12px} ul.plain{list-style:none;padding:0;margin:6px 0}
ul.plain li{padding:6px 0;border-bottom:1px solid var(--card)} label{cursor:pointer}
</style></head><body><main>
<p class=eyebrow>MAITRI</p><h1 id=title>Admin</h1>
<div id=auth class=row></div><p id=msg class=muted role=status></p>
<nav id=views class="row views" hidden><button data-v=review hidden>Volunteer review</button><button data-v=ops hidden>Live incidents</button></nav>
<div id=app hidden>
 <div id=statusTabs class="row tabs" style="margin-bottom:12px"><button data-s=PENDING class=on>Pending</button><button data-s=APPROVED>Approved</button><button data-s=REJECTED>Rejected</button><button data-s=ALL>All</button></div>
 <div class=grid><div class=card id=list></div><div class=card id=detail><p class=muted>Choose an application.</p></div></div>
</div>
<section id=ops hidden>
 <p class=notice>Location is shown only during an active SOS. Every view is logged.</p>
 <div class=row style="margin-bottom:12px"><label><input type=checkbox id=incTest> Show practice/test SOSes</label>
  <label><input type=checkbox id=incRecent> Include ended (last 24 h)</label><span id=incUpdated class="muted small"></span></div>
 <div class=grid><div class=card id=incList><p class=muted>Loading…</p></div>
  <div class=card id=incDetail><div id=incHead><p class=muted>Choose an SOS to see it on the map.</p></div>
   <div id=map hidden></div><div id=incActions class=row></div><div id=incResponders></div><div id=incEvents></div></div></div>
</section>
<script src=\"""" + FIREBASE + """firebase-app-compat.js" integrity="sha384-vUeQRrZnYEGSJG28QTRheyEPzsOvJZ7eZtcwAXRYwqdXxbds3zzelpA5IkfJst4T" crossorigin="anonymous"></script>
<script src=\"""" + FIREBASE + """firebase-auth-compat.js" integrity="sha384-8vGoPNF0eSBQDVwYPTtpMBKGLPlwt3i4Fcm0S2n/yBS9Hm/K73f8BEbq5QVm8LGu" crossorigin="anonymous"></script>
<script src=\"""" + LEAFLET + """leaflet.js" integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin="anonymous"></script>
<script>
const READY = %READY%, msg = t => document.getElementById("msg").textContent = t || "";
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const PINK = "#D81B60", TEAL = "#00897B";
let current = null, status = "PENDING", view = null;
if (!READY) msg("FIREBASE_WEB_API_KEY isn't set on the server, so sign-in can't start.");
else {
  firebase.initializeApp(%CONFIG%);
  const auth = firebase.auth(), box = $("auth");
  auth.onAuthStateChanged(async user => {
    box.innerHTML = user ? `<span class=muted>${esc(user.email)}</span> <button id=out>Sign out</button>` : `<button class=primary id=in>Sign in with Google</button>`;
    if (user) {
      $("out").onclick = () => auth.signOut();
      // The page only decides which tabs to show; every API call checks the claim again on the server.
      // Force a fresh ID token so a claim granted since the last sign-in shows after a reload.
      const claims = (await user.getIdTokenResult(true)).claims || {};
      const roles = {review: claims.admin === true, ops: claims.ops === true};
      document.querySelectorAll("#views button").forEach(b => b.hidden = !roles[b.dataset.v]);
      $("views").hidden = !(roles.review && roles.ops);
      if (!roles.review && !roles.ops) { msg("This account has no admin or safety-team access. Ask for the claim, then sign in again."); return; }
      setView(roles.review ? "review" : "ops");
    } else {
      $("in").onclick = () => auth.signInWithPopup(new firebase.auth.GoogleAuthProvider()).catch(e => msg(e.message));
      stopOps(); view = null; $("app").hidden = $("ops").hidden = $("views").hidden = true; $("title").textContent = "Admin";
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
    document.querySelectorAll("#views button").forEach(b => b.classList.toggle("on", b.dataset.v === v));
    $("title").textContent = v === "ops" ? "Live incidents" : "Volunteer review";
    $("app").hidden = v !== "review"; $("ops").hidden = v !== "ops";
    if (v === "ops") startOps(); else { stopOps(); load(); }
  }
  document.querySelectorAll("#views button").forEach(b => b.onclick = () => setView(b.dataset.v));

  // ---- Volunteer review (claim admin) ----
  async function load() {
    try {
      const rows = await api("/api/admin/applications?status=" + status);
      $("list").innerHTML = rows.length ? rows.map(r =>
        `<div class=item data-id="${esc(r.id)}"><b>${esc(r.display_name || "No name")}</b><br><span class=muted>${esc(r.status)} · ${esc(r.city || "")} ${r.submitted_at ? "· " + new Date(r.submitted_at).toLocaleString() : ""}</span></div>`).join("")
        : "<p class=muted>Nothing here.</p>";
      document.querySelectorAll("#list .item").forEach(el => el.onclick = () => open(el.dataset.id));
    } catch (e) { msg(e.message); }
  }
  async function open(id) {
    try {
      const a = current = await api("/api/admin/applications/" + id);
      $("detail").innerHTML = `<h2 style="margin-top:0">${esc(a.name)}</h2>
        <p class=muted>${esc(a.email)} · ${esc(a.phone || "no phone")} · ${esc(a.city || "no city")}<br>Status: <b>${esc(a.status)}</b> · consent ${a.consent_declared ? "given" : "missing"}</p>
        <h3>Documents (${a.documents.length} of 5)</h3>${a.documents.map(d => `<div class=row style="margin:6px 0"><span>${esc(d.label)}</span>
          <button data-f="${esc(d.id)}">Open (5 min link)</button></div>`).join("") || "<p class=muted>No uploaded documents.</p>"}
        <h3>Decision</h3><textarea id=note placeholder="Note to the applicant (required to reject or ask for changes)">${esc(a.reviewer_notes || "")}</textarea>
        <div class=row style="margin-top:8px"><button class=primary data-d=APPROVED>Approve</button><button data-d=REQUIRES_CORRECTION>Ask for changes</button><button data-d=REJECTED>Reject</button></div>`;
      document.querySelectorAll("#detail [data-f]").forEach(b => b.onclick = async () => {
        try { const u = await api(`/api/admin/applications/${a.id}/documents/${b.dataset.f}/url`, {method: "POST"});
              window.open(u.url, "_blank", "noopener,noreferrer"); } catch (e) { msg(e.message); } });
      document.querySelectorAll("#detail [data-d]").forEach(b => b.onclick = async () => {
        if (!confirm("Record this decision? The applicant is notified.")) return;
        try { await api(`/api/admin/applications/${a.id}/decision`, {method: "POST",
                body: JSON.stringify({decision: b.dataset.d, note: $("note").value})});
              msg("Decision saved."); await load(); await open(a.id); } catch (e) { msg(e.message); } });
    } catch (e) { msg(e.message); }
  }
  document.querySelectorAll("#statusTabs button").forEach(b => b.onclick = () => {
    status = b.dataset.s; document.querySelectorAll("#statusTabs button").forEach(x => x.classList.toggle("on", x === b)); load(); });

  // ---- Live incidents (claim ops) ----
  let map = null, layer = null, fitted = false, selected = null, live = null, timers = [];
  const ago = s => s == null ? "never" : s < 90 ? Math.round(s) + " s ago" : Math.round(s / 60) + " min ago";
  const metres = m => m == null ? "–" : m < 1000 ? m + " m" : (m / 1000).toFixed(1) + " km";
  const words = s => String(s || "").toLowerCase().replace(/_/g, " ");
  const visible = () => view === "ops" && document.visibilityState === "visible" && auth.currentUser;
  function startOps() {
    stopOps();
    if (!map) {
      $("map").hidden = false;
      map = L.map("map", {zoomControl: true}).setView([22.5, 79], 4);
      // OSM's tile policy asks for a Referer; send only this site's origin (the page itself sends none).
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {maxZoom: 19, referrerPolicy: "strict-origin-when-cross-origin",
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors'}).addTo(map);
      layer = L.layerGroup().addTo(map);
      $("map").hidden = !selected;
    }
    setTimeout(() => map.invalidateSize(), 0);
    refreshList(); if (selected) refreshLive();
    timers = [setInterval(() => visible() && refreshList(), 15000), setInterval(() => visible() && selected && refreshLive(), 5000)];
  }
  function stopOps() { timers.forEach(clearInterval); timers = []; }
  document.addEventListener("visibilitychange", () => { if (visible()) { refreshList(); if (selected) refreshLive(); } });
  $("incTest").onchange = $("incRecent").onchange = () => refreshList();

  async function refreshList() {
    try {
      const rows = await api(`/api/admin/incidents?status=${$("incRecent").checked ? "ALL_RECENT" : "OPEN"}&include_test=${$("incTest").checked}`);
      $("incUpdated").textContent = "Updated " + new Date().toLocaleTimeString();
      $("incList").innerHTML = rows.length ? rows.map(r => {
        const ended = r.status === "CLOSED";
        const badges = [r.is_test ? "<span class=chip>Practice</span>" : "",
          r.escalated ? "<span class='chip bad'>Escalated</span>" : "",
          r.stale ? "<span class='chip bad'>Stale location</span>" : "",
          r.no_responder ? "<span class='chip bad'>No responder yet (&gt;3 min)</span>" : ""].join("");
        return `<div class="item${ended ? " ended" : ""}${r.id === selected ? " on" : ""}" data-id="${esc(r.id)}" data-open="${ended ? 0 : 1}">
          <b>${esc(r.display_name)}</b> <span class="chip${ended ? "" : " teal"}">${esc(words(r.status))}</span><br>
          <span class="muted small">${ended ? "Ended " + new Date(r.ended_at).toLocaleTimeString() + " · " : ""}Started ${esc(r.minutes_since_start)} min ago ·
          ${esc(r.accepted)} accepted / ${esc(r.invited)} invited${ended ? "" : " · nearest " + metres(r.nearest_responder_m)}</span><br>${badges}</div>`;
      }).join("") : "<p class=muted>No open SOS right now.</p>";
      document.querySelectorAll("#incList .item[data-open='1']").forEach(el => el.onclick = () => select(el.dataset.id));
    } catch (e) { msg(e.message); }
  }
  function select(id) {
    if (id !== selected) { selected = id; fitted = false; live = null; layer.clearLayers(); }
    document.querySelectorAll("#incList .item").forEach(el => el.classList.toggle("on", el.dataset.id === id));
    $("map").hidden = false; map.invalidateSize(); refreshLive();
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
    selected = null; live = null; layer.clearLayers(); $("map").hidden = true;
    $("incHead").innerHTML = "<p class=ended-note>This SOS has ended – location hidden.</p>";
    $("incActions").innerHTML = $("incResponders").innerHTML = $("incEvents").innerHTML = "";
    refreshList();
  }
  function draw(d) {
    layer.clearLayers();
    const v = d.victim, points = [];
    $("incHead").innerHTML = `<h2 style="margin:0">${esc(d.display_name)}</h2>
      <p class=muted style="margin:4px 0">${d.is_test ? "<span class=chip>Practice</span>" : ""}<span class="chip teal">${esc(words(d.status))}</span>
      ${d.escalated ? "<span class='chip bad'>Escalated</span>" : ""}
      Started ${new Date(d.started_at).toLocaleTimeString()} · ${v ? `location updated <b>${ago(v.age_seconds)}</b> (±${Math.round(v.accuracy_m)} m)` : "no location yet"}
      ${v && v.stale ? "<span class='chip bad'>Stale location</span>" : ""}${v && v.is_mock ? "<span class='chip bad'>Mock location</span>" : ""}
      ${d.responders.length ? "" : "<span class='chip bad'>No responder yet</span>"}</p>`;
    if (v) {
      const at = [v.lat, v.lng]; points.push(at);
      L.circle(at, {radius: d.search_radius_m, color: PINK, weight: 1, opacity: .35, fillOpacity: .03, dashArray: "4 6", interactive: false}).addTo(layer);
      L.circle(at, {radius: Math.max(v.accuracy_m || 0, 5), color: PINK, weight: 1, fillOpacity: .15, interactive: false}).addTo(layer);
      for (const r of d.responders) if (r.location) L.polyline([[r.location.lat, r.location.lng], at], {color: TEAL, weight: 2, dashArray: "6 6", opacity: .8}).addTo(layer);
      L.circleMarker(at, {radius: 10, color: "#fff", weight: 3, fillColor: PINK, fillOpacity: 1})
        .bindTooltip(`<b>${esc(d.display_name)}</b> (SOS)<br>Last updated ${ago(v.age_seconds)}`, {direction: "top"}).addTo(layer);
    }
    for (const r of d.responders) if (r.location) {
      const at = [r.location.lat, r.location.lng]; points.push(at);
      L.circleMarker(at, {radius: 8, color: "#fff", weight: 3, fillColor: TEAL, fillOpacity: 1})
        .bindTooltip(`<b>${esc(r.name)}</b><br>${esc(words(r.assistance_status))} · ${metres(r.distance_m)} away<br>Last updated ${ago(r.age_seconds)}`, {direction: "top"}).addTo(layer);
    }
    // Fit once per selected SOS; after that the map stays where the admin panned it.
    if (!fitted && points.length) {
      const bounds = L.latLngBounds(points); if (v) bounds.extend(L.latLng(v.lat, v.lng).toBounds(2 * d.search_radius_m));
      map.fitBounds(bounds, {padding: [24, 24], maxZoom: 17}); fitted = true;
    }
    const maps = v ? `https://www.google.com/maps/search/?api=1&query=${v.lat},${v.lng}` : null;
    $("incActions").innerHTML = (v ? `<button id=copyLoc>Copy location</button><button id=openMaps>Open in Google Maps</button>` : "") +
      (d.escalated ? "" : `<button class=danger id=escalate>Escalate</button>`);
    if (v) {
      $("copyLoc").onclick = () => navigator.clipboard.writeText(`${v.lat},${v.lng}\\n${maps}`)
        .then(() => msg("Location copied."), () => msg(`${v.lat},${v.lng}  ${maps}`));
      $("openMaps").onclick = () => window.open(maps, "_blank", "noopener,noreferrer");
    }
    if (!d.escalated) $("escalate").onclick = async () => {
      const note = prompt("Escalate this SOS? Note what you did (for example \\"Called 112, ref 4521\\"). This is logged; the SOS stays open until she ends it with her Safety PIN.");
      if (note === null) return;
      try { await api(`/api/admin/incidents/${d.id}/escalate`, {method: "POST", body: JSON.stringify({note})}); msg("Marked as escalated."); refreshLive(); refreshList(); }
      catch (e) { if (e.status === 410) ended(); else msg(e.message); }
    };
    $("incResponders").innerHTML = `<h3>Responders who accepted (${d.responders.length})</h3>` + (d.responders.length ? "<ul class=plain>" + d.responders.map(r =>
      `<li><b>${esc(r.name)}</b> <span class="chip teal">${esc(words(r.assistance_status))}</span><br><span class="muted small">${r.location ? metres(r.distance_m) + " away · updated " + ago(r.age_seconds) : "no recent location"}</span>
       ${r.stale ? "<span class='chip bad'>Stale location</span>" : ""}</li>`).join("") + "</ul>" : "<p class=muted>Nobody has accepted yet.</p>");
    $("incEvents").innerHTML = "<h3>Recent events</h3><ul class='plain small'>" + d.events.map(e =>
      `<li>${new Date(e.at).toLocaleTimeString()} · ${esc(words(e.type))}</li>`).join("") + "</ul>";
  }
}
</script></main></body></html>"""
