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
from pathlib import Path
from collections import defaultdict, deque
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import Field
from sqlalchemy import text

from app.admin_page import FONT_PATH, PAGE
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


async def staff(request: Request, who: Identity = Depends(identity)) -> Identity:
    """Admin or ops: the police-station directory, which both reviewers and the safety team keep up to date."""
    if not (who.admin or who.ops):
        raise HTTPException(403, {"code": "STAFF_REQUIRED", "message": "This account isn't a Maitri reviewer or on the safety team"})
    throttle(request, who)
    return who


async def admin(request: Request, who: Identity = Depends(identity)) -> Identity:
    if not who.admin:
        raise HTTPException(403, {"code": "ADMIN_REQUIRED", "message": "This account isn't a Maitri reviewer"})
    throttle(request, who)
    return who


async def audit(db, who: Identity, action: str, application_id=None, file_id=None, decision=None, note=None,
                incident_id=None, police_station_id=None):
    await db.execute(text("""INSERT INTO admin_audit_log(admin_uid, action, application_id, file_id, decision, note,
        incident_id, police_station_id) VALUES (:uid, :action, :app, :file, :decision, :note, :incident, :station)"""),
        {"uid": who.uid, "action": action, "app": application_id, "file": file_id, "decision": decision, "note": note,
         "incident": incident_id, "station": police_station_id})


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
    docs = await application_documents(db, row["user_id"])
    return {"id": row["id"], "status": "UNDER_REVIEW" if row["status"] == "SUBMITTED" else row["status"],
            "name": row["display_name"], "email": row["email"], "phone": row["phone_number"], "city": row["city"],
            "submitted_at": row["submitted_at"], "reviewer_notes": row["reviewer_notes"],
            "consent_declared": row["consent_declared"],
            "documents": docs}


@router.post("/api/admin/applications/{application_id}/documents/{file_id}/url")
async def document_url(application_id: UUID, file_id: UUID, request: Request, who=Depends(admin), db=Depends(database)):
    link = await signed_document(db, request, application_id, file_id)
    await audit(db, who, "DOCUMENT_VIEWED", application_id, file_id)
    return link


async def signed_document(db, request: Request, application_id, file_id):
    """A 5-minute download link for one uploaded document of this application (404 for any other file). Shared by
    volunteer review and the safety team's responders panel (admin_incidents.py), which each check their own
    access and write their own audit row."""
    bucket = bucket_for(request)
    row = (await db.execute(text("""SELECT f.object_key, f.mime_type FROM stored_files f
        JOIN volunteer_applications a ON a.user_id = f.owner_user_id
        WHERE f.id = :file AND a.id = :app AND f.kind = 'VOLUNTEER_DOC' AND f.status = 'UPLOADED'"""),
        {"file": file_id, "app": application_id})).mappings().first()
    if row is None:
        raise HTTPException(404, "Document not found")
    return {"url": bucket.url("GET", row["object_key"], REVIEW_URL_SECONDS), "mime_type": row["mime_type"],
            "expires_in": REVIEW_URL_SECONDS}


async def application_documents(db, user_id):
    """The uploaded volunteer documents of one account (metadata only), as volunteer review lists them."""
    docs = (await db.execute(text("""SELECT id, doc_type, mime_type, size_bytes, uploaded_at FROM stored_files
        WHERE owner_user_id = :uid AND kind = 'VOLUNTEER_DOC' AND status = 'UPLOADED' ORDER BY doc_type, uploaded_at DESC"""),
        {"uid": user_id})).mappings().all()
    return [{**dict(d), "label": DOC_NAMES[d["doc_type"]]} for d in docs]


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
    # Google Maps JavaScript API (loaded by the page on first use; Google's loader can't carry SRI), its tiles, fonts
    # and vector-map workers. The app's Inter font comes from this server. Firebase keeps its SRI-pinned scripts.
    # The vector map (Map ID) compiles WebAssembly ('wasm-unsafe-eval' allows only that, never JS eval) and fetches its
    # map styles from www.gstatic.com; without both the map draws no roads (checked with a real key).
    csp = ("default-src 'none'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' https://www.gstatic.com "
           "https://apis.google.com https://maps.googleapis.com; style-src 'unsafe-inline' https://fonts.googleapis.com; "
           "img-src data: blob: https://*.googleapis.com https://*.gstatic.com https://*.google.com https://*.ggpht.com; "
           "font-src 'self' https://fonts.gstatic.com; "
           "connect-src 'self' https://*.googleapis.com https://*.google.com https://www.gstatic.com; "
           "worker-src blob:; "
           f"frame-src https://{html.escape(config['authDomain'])} https://accounts.google.com; base-uri 'none'; form-action 'none'")
    # The browser key is public by design (restricted to this site in Google Cloud); never the Android key.
    maps = {"key": settings.google_maps_browser_key or "", "mapId": settings.google_maps_map_id or ""}
    page = (PAGE.replace("%CONFIG%", json.dumps(config)).replace("%READY%", "true" if config["apiKey"] else "false")
            .replace("%MAPS%", json.dumps(maps).replace("<", "\\u003c")))
    # strict-origin: Google checks a Maps browser key against the Referer, so the site's origin (never the path) goes
    # with Maps requests over HTTPS; other sites get nothing more than that.
    return HTMLResponse(page, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow",
                                       "Referrer-Policy": "strict-origin", "X-Frame-Options": "DENY",
                                       "Content-Security-Policy": csp})


FONT_FILE = Path(__file__).resolve().parent / "static" / "inter.ttf"


@router.get(FONT_PATH, include_in_schema=False)
async def font():
    """The app's Inter font for the /admin page. Public and long-cached: it's the same file the app ships."""
    return FileResponse(FONT_FILE, media_type="font/ttf",
                        headers={"Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"})
