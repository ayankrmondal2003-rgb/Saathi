"""Live incidents for the safety-ops team (Firebase custom claim {"ops": true}), shown on the /admin page.

During an open SOS an ops person sees the SOS user's latest location and the locations of the volunteers who
accepted and are still authorised, so they can escalate (call 112 or local police) if help isn't reaching her.

Privacy rules this module keeps:
- Live coordinates only for open incidents (ACTIVE, RESOLUTION_REQUESTED, ESCALATION_REQUIRED): /live answers 410
  INCIDENT_CLOSED once an SOS ends, and the list never carries coordinates. For INCIDENT_LOCATION_RETENTION_DAYS (30) after an
  SOS ends, /detail shows the last known points kept at close and the 60 s trail (incident_location_snapshots), the
  timeline and the accepted responders' volunteer applications; after that it answers 410 INCIDENT_EXPIRED.
- Responders only with an AUTHORIZED, unrevoked, unexpired incident_responders row who haven't left or said they
  can't help; never invited, declined or idle volunteers. A responder fix older than 10 minutes is withheld, the
  same rule as the SOS user's own snapshot (services/incidents.py: build_snapshot).
- Only the latest point exists (incidents.latest_location, responder_locations); there is no trail to show.
- Every view is audited (admin_audit_log), throttled to one row per person, action and incident per 5 minutes, and
  the first look at an incident by each ops person adds an OPS_VIEWED incident event.

Ops can't close, resolve or change the status of an SOS: only the user's Safety PIN ends it. "Escalate" records
that ops escalated outside Maitri (OPS_ESCALATED event + audit row) without changing incidents.status, because
every live path (her location updates, responders reading her location, the circle's live link, new volunteers
joining) requires status ACTIVE; moving it to ESCALATION_REQUIRED would cut that help off.
"""
import base64
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import Field
from sqlalchemy import text

from app.admin import application_documents, audit, signed_document, throttle
from app.files import bucket_for
from app.core import Identity, database, identity
from app.schemas import Input

router = APIRouter()
OPEN = "('ACTIVE','RESOLUTION_REQUESTED','ESCALATION_REQUIRED')"
PAGE, MAX_PAGE = 25, 50          # the paged SOS history: rows per page, and the most a client may ask for
STALE_SECONDS = 120          # a location older than this is flagged "Stale location"
NO_RESPONDER_SECONDS = 180   # no accepted responder after this: "No responder yet (>3 min)"
VIEW_LOG_MINUTES = 5         # one audit row per person, action and incident in this window
RESPONDER_FIX_MINUTES = 10   # older responder fixes are withheld, as in the SOS user's own snapshot
# Accepted and still able to help: the responders an ops person may locate.
HELPING = """r.authorization_status = 'AUTHORIZED' AND r.revoked_at IS NULL AND r.access_expires_at > clock_timestamp()
    AND r.assistance_status NOT IN ('LEFT_INCIDENT', 'UNABLE_TO_HELP')"""


async def ops(request: Request, who: Identity = Depends(identity)) -> Identity:
    if not who.ops:
        raise HTTPException(403, {"code": "OPS_REQUIRED", "message": "This account isn't on the Maitri safety team"})
    throttle(request, who)
    return who


async def audit_throttled(db, who: Identity, action: str, incident_id=None):
    """Writes the audit row unless the same person logged the same action on the same incident in the window."""
    await db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
                     {"key": f"admin-audit:{who.uid}:{action}:{incident_id}"})
    recent = await db.scalar(text(f"""SELECT 1 FROM admin_audit_log WHERE admin_uid = :uid AND action = :action
        AND incident_id IS NOT DISTINCT FROM CAST(:incident AS uuid)
        AND created_at > clock_timestamp() - interval '{VIEW_LOG_MINUTES} minutes' LIMIT 1"""),
        {"uid": who.uid, "action": action, "incident": incident_id})
    if not recent:
        await audit(db, who, action, incident_id=incident_id)


async def ops_event(db, who: Identity, incident_id, event_type: str):
    """incident_events row for an ops action. Actor = the person's users row if they ever used the app, otherwise
    NULL; the Firebase uid is always in metadata so the event stays traceable."""
    await db.execute(text("""INSERT INTO incident_events(incident_id, actor_user_id, event_type, metadata)
        VALUES (:incident, (SELECT id FROM users WHERE firebase_uid = :uid), :type, jsonb_build_object('admin_uid', CAST(:uid AS text)))"""),
        {"incident": incident_id, "uid": who.uid, "type": event_type})


async def escalated(db, incident_id) -> bool:
    return bool(await db.scalar(text("""SELECT 1 FROM incident_events WHERE incident_id = :id
        AND event_type = 'OPS_ESCALATED' LIMIT 1"""), {"id": incident_id}))


def closed():
    return HTTPException(410, {"code": "INCIDENT_CLOSED", "message": "This SOS has ended; its location is hidden"})


@router.get("/api/admin/incidents")
async def incident_list(status: Literal["OPEN", "ALL_RECENT", "ALL", "ACTIVE", "ESCALATED", "ENDED"] = "OPEN",
                        include_test: bool = False, ended_within: Literal["24h", "7d", "30d"] = "24h",
                        q: str | None = Query(default=None, max_length=100),
                        from_: datetime | None = Query(default=None, alias="from"), to: datetime | None = None,
                        type: Literal["all", "real", "test"] = "all", cursor: str | None = Query(default=None, max_length=200),
                        limit: int = Query(default=PAGE, ge=1, le=MAX_PAGE),
                        who=Depends(ops), db=Depends(database)):
    """OPEN / ALL_RECENT: the live list (open SOSes, plus ended ones in the last 24 h / 7 / 30 days with
    include_test), as a plain array. ALL / ACTIVE / ESCALATED / ENDED: the paged history, filtered by q (name, email,
    phone), from/to (start time, to exclusive) and type; ended SOSes newest first, cursor-paged (limit <= 50), every
    open SOS pinned on the first page whatever the filters, and counts for the whole filtered range."""
    if status in ("ALL", "ACTIVE", "ESCALATED", "ENDED"):
        return await incident_page(db, who, status, q, from_, to, type, cursor, limit)
    rows = (await db.execute(text(f"""
        SELECT i.id, i.status, i.is_test, i.started_at, i.ended_at, u.display_name, i.location_recorded_at,
               floor(extract(epoch FROM clock_timestamp() - i.started_at) / 60)::int AS minutes_since_start,
               extract(epoch FROM clock_timestamp() - i.started_at) AS seconds_since_start,
               extract(epoch FROM clock_timestamp() - i.location_recorded_at) AS location_age,
               (SELECT count(*) FROM incident_invitations v WHERE v.incident_id = i.id) AS invited,
               (SELECT count(*) FROM incident_responders r WHERE r.incident_id = i.id AND {HELPING}) AS accepted,
               (SELECT round(min(ST_Distance(l.location, i.latest_location)))::int
                  FROM incident_responders r JOIN responder_locations l ON l.user_id = r.responder_user_id
                  WHERE r.incident_id = i.id AND {HELPING}
                    AND l.recorded_at > clock_timestamp() - interval '{RESPONDER_FIX_MINUTES} minutes') AS nearest,
               EXISTS (SELECT 1 FROM incident_events e WHERE e.incident_id = i.id
                       AND e.event_type = 'OPS_ESCALATED') AS escalated
        FROM incidents i JOIN users u ON u.id = i.victim_user_id
        WHERE (i.status IN {OPEN} OR (:recent AND i.status = 'CLOSED' AND i.ended_at > now() - make_interval(hours => :hours)))
          AND (:include_test OR NOT i.is_test)
        ORDER BY i.started_at DESC LIMIT 200"""),
        {"recent": status == "ALL_RECENT", "include_test": include_test,
         "hours": {"24h": 24, "7d": 168, "30d": 720}[ended_within]})).mappings().all()
    await audit_throttled(db, who, "INCIDENT_LIST_VIEWED")
    items = []
    for r in rows:
        is_open = r["status"] != "CLOSED"
        item = {"id": r["id"], "status": r["status"], "is_test": r["is_test"], "started_at": r["started_at"],
                "ended_at": r["ended_at"], "minutes_since_start": r["minutes_since_start"],
                "display_name": r["display_name"] or "No name", "invited": r["invited"],
                "accepted": r["accepted"] if is_open else 0, "escalated": r["escalated"],
                # Closed SOSes are a summary only: nothing derived from where anyone was.
                "nearest_responder_m": r["nearest"] if is_open else None,
                "location_recorded_at": r["location_recorded_at"] if is_open else None,
                "stale": is_open and (r["location_age"] is None or r["location_age"] > STALE_SECONDS),
                "no_responder": is_open and r["accepted"] == 0 and r["seconds_since_start"] > NO_RESPONDER_SECONDS}
        items.append(item)
    return items


LIST_COLUMNS = f"""i.id, i.status, i.is_test, i.started_at, i.ended_at, u.display_name,
    extract(epoch FROM COALESCE(i.ended_at, clock_timestamp()) - i.started_at) AS duration,
    (SELECT count(*) FROM incident_invitations v WHERE v.incident_id = i.id) AS invited,
    (SELECT count(*) FROM incident_invitations v WHERE v.incident_id = i.id AND v.status = 'ACCEPTED') AS accepted,
    i.status = 'ESCALATION_REQUIRED' OR EXISTS (SELECT 1 FROM incident_events e WHERE e.incident_id = i.id
        AND e.event_type IN ('OPS_ESCALATED', 'DURESS_SIMULATION_TRIGGERED')) AS escalated"""
ESCALATED = """(i.status = 'ESCALATION_REQUIRED' OR EXISTS (SELECT 1 FROM incident_events e WHERE e.incident_id = i.id
    AND e.event_type IN ('OPS_ESCALATED', 'DURESS_SIMULATION_TRIGGERED')))"""


def page_item(r):
    return {"id": r["id"], "status": r["status"], "is_test": r["is_test"], "started_at": r["started_at"],
            "ended_at": r["ended_at"], "duration_seconds": round(float(r["duration"])),
            "display_name": r["display_name"] or "No name", "invited": r["invited"], "accepted": r["accepted"],
            "escalated": r["escalated"]}


def encode_cursor(started_at, incident_id):
    return base64.urlsafe_b64encode(f"{started_at.isoformat()}|{incident_id}".encode()).decode().rstrip("=")


def decode_cursor(cursor):
    try:
        started, incident = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode().split("|")
        return datetime.fromisoformat(started), UUID(incident)
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(400, {"code": "BAD_CURSOR", "message": "Invalid cursor"}) from None


async def incident_page(db, who, status, q, start, end, kind, cursor, limit):
    if start and end and end <= start:
        raise HTTPException(422, {"code": "BAD_RANGE", "message": "'to' must be after 'from'"})
    if start and end and (end - start).days > 400:
        raise HTTPException(422, {"code": "BAD_RANGE", "message": "Pick at most about a year"})
    for value in (start, end):
        if value is not None and value.tzinfo is None:
            raise HTTPException(422, {"code": "BAD_RANGE", "message": "Send from/to with a time zone offset"})
    needle = (q or "").strip()
    pattern = "%" + needle.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    digits = "".join(c for c in needle if c.isdigit())
    filters = """(CAST(:q AS text) = '' OR lower(u.display_name) LIKE :pattern ESCAPE '\\' OR lower(u.email) LIKE :pattern ESCAPE '\\'
            OR (length(:digits) >= 4 AND regexp_replace(COALESCE(u.phone_number, ''), '[^0-9]', '', 'g') LIKE '%' || :digits || '%'))
        AND (CAST(:start AS timestamptz) IS NULL OR i.started_at >= :start)
        AND (CAST(:end AS timestamptz) IS NULL OR i.started_at < :end)
        AND (:kind = 'all' OR (:kind = 'test') = i.is_test)"""
    by_status = {"ALL": "true", "ACTIVE": "i.status <> 'CLOSED'", "ENDED": "i.status = 'CLOSED'", "ESCALATED": ESCALATED}[status]
    params = {"q": needle, "pattern": pattern, "digits": digits, "start": start, "end": end, "kind": kind}
    after = decode_cursor(cursor) if cursor else None
    rows = (await db.execute(text(f"""SELECT {LIST_COLUMNS} FROM incidents i JOIN users u ON u.id = i.victim_user_id
        WHERE i.status = 'CLOSED' AND {filters} AND {by_status}
          AND (CAST(:after_at AS timestamptz) IS NULL OR (i.started_at, i.id) < (CAST(:after_at AS timestamptz), CAST(:after_id AS uuid)))
        ORDER BY i.started_at DESC, i.id DESC LIMIT :limit"""),
        {**params, "after_at": after[0] if after else None, "after_id": after[1] if after else None,
         "limit": limit + 1})).mappings().all()
    more = len(rows) > limit
    rows = rows[:limit]
    pinned = [] if cursor else (await db.execute(text(f"""SELECT {LIST_COLUMNS} FROM incidents i
        JOIN users u ON u.id = i.victim_user_id WHERE i.status <> 'CLOSED' ORDER BY i.started_at DESC LIMIT 50"""))).mappings().all()
    counts = (await db.execute(text(f"""SELECT count(*) AS total, count(*) FILTER (WHERE NOT i.is_test) AS real,
            count(*) FILTER (WHERE i.is_test) AS practice, count(*) FILTER (WHERE {ESCALATED}) AS escalated,
            count(*) FILTER (WHERE i.status <> 'CLOSED') AS active
        FROM incidents i JOIN users u ON u.id = i.victim_user_id WHERE {filters} AND {by_status}"""), params)).mappings().one()
    await audit_throttled(db, who, "INCIDENT_LIST_VIEWED")
    return {"items": [page_item(r) for r in rows],
            "next_cursor": encode_cursor(rows[-1]["started_at"], rows[-1]["id"]) if more else None,
            "pinned": [page_item(r) for r in pinned], "summary": dict(counts)}


def coordinates(lat, lng):
    return {"lat": float(lat), "lng": float(lng)} if lat is not None and lng is not None else None


@router.get("/api/admin/incidents/{incident_id}/live")
async def incident_live(incident_id: UUID, who=Depends(ops), db=Depends(database)):
    row = (await db.execute(text("""
        SELECT i.id, i.status, i.is_test, i.started_at, u.display_name,
               round(ST_Y(i.latest_location::geometry)::numeric, 5) AS lat,
               round(ST_X(i.latest_location::geometry)::numeric, 5) AS lng,
               i.location_accuracy_meters, i.location_recorded_at, i.location_is_mock,
               extract(epoch FROM clock_timestamp() - i.location_recorded_at) AS age
        FROM incidents i JOIN users u ON u.id = i.victim_user_id WHERE i.id = :id"""),
        {"id": incident_id})).mappings().first()
    if row is None:
        raise HTTPException(404, {"code": "INCIDENT_NOT_FOUND", "message": "No such SOS"})
    if row["status"] == "CLOSED":
        raise closed()
    responders = (await db.execute(text(f"""
        WITH fixes AS (
            SELECT r.accepted_at, r.assistance_status, r.assistance_updated_at, u.display_name, l.recorded_at,
                   l.location, l.accuracy_meters, i.latest_location,
                   l.recorded_at > clock_timestamp() - interval '{RESPONDER_FIX_MINUTES} minutes' AS fresh,
                   extract(epoch FROM clock_timestamp() - l.recorded_at) AS age
            FROM incident_responders r JOIN users u ON u.id = r.responder_user_id
            JOIN incidents i ON i.id = r.incident_id
            LEFT JOIN responder_locations l ON l.user_id = r.responder_user_id
            WHERE r.incident_id = :id AND {HELPING})
        SELECT display_name, assistance_status, assistance_updated_at, accepted_at,
               CASE WHEN fresh THEN round(ST_Y(location::geometry)::numeric, 5) END AS lat,
               CASE WHEN fresh THEN round(ST_X(location::geometry)::numeric, 5) END AS lng,
               CASE WHEN fresh THEN accuracy_meters END AS accuracy_m,
               CASE WHEN fresh THEN recorded_at END AS recorded_at,
               CASE WHEN fresh THEN age END AS age,
               CASE WHEN fresh AND latest_location IS NOT NULL
                    THEN round(ST_Distance(location, latest_location))::int END AS distance_m
        FROM fixes ORDER BY accepted_at"""), {"id": incident_id})).mappings().all()
    events = (await db.execute(text("""SELECT event_type, created_at FROM incident_events WHERE incident_id = :id
        ORDER BY created_at DESC LIMIT 20"""), {"id": incident_id})).mappings().all()
    await audit_throttled(db, who, "INCIDENT_LOCATION_VIEWED", incident_id)
    await db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
                     {"key": f"ops-viewed:{who.uid}:{incident_id}"})
    if not await db.scalar(text("""SELECT 1 FROM incident_events WHERE incident_id = :id AND event_type = 'OPS_VIEWED'
            AND metadata->>'admin_uid' = :uid LIMIT 1"""), {"id": incident_id, "uid": who.uid}):
        await ops_event(db, who, incident_id, "OPS_VIEWED")
    victim = None
    if row["lat"] is not None:
        victim = {**coordinates(row["lat"], row["lng"]), "accuracy_m": row["location_accuracy_meters"],
                  "recorded_at": row["location_recorded_at"], "is_mock": bool(row["location_is_mock"]),
                  "age_seconds": round(row["age"]) if row["age"] is not None else None,
                  "stale": row["age"] is None or row["age"] > STALE_SECONDS}
    return {
        "id": row["id"], "status": row["status"], "is_test": row["is_test"], "started_at": row["started_at"],
        "display_name": row["display_name"] or "No name", "search_radius_m": 1000, "victim": victim,
        "escalated": await escalated(db, incident_id),
        "responders": [{
            "name": r["display_name"] or "Responder", "assistance_status": r["assistance_status"],
            "accepted_at": r["accepted_at"], "location": None if r["lat"] is None else {
                **coordinates(r["lat"], r["lng"]), "accuracy_m": r["accuracy_m"], "recorded_at": r["recorded_at"]},
            "distance_m": r["distance_m"], "age_seconds": round(r["age"]) if r["age"] is not None else None,
            "stale": r["age"] is None or r["age"] > STALE_SECONDS} for r in responders],
        "events": [{"type": e["event_type"], "at": e["created_at"]} for e in events],
    }


class Escalation(Input):
    note: str = Field(default="", max_length=500)


@router.post("/api/admin/incidents/{incident_id}/escalate")
async def escalate(incident_id: UUID, body: Escalation, who=Depends(ops), db=Depends(database)):
    """Records, once per open SOS, that ops escalated it outside Maitri (112, local police); the note goes to the audit log. The SOS stays as it is: ops can't change, close or resolve it.

    incidents.status is deliberately left alone (see the module docstring)."""
    status = await db.scalar(text("SELECT status FROM incidents WHERE id = :id FOR UPDATE"), {"id": incident_id})
    if status is None:
        raise HTTPException(404, {"code": "INCIDENT_NOT_FOUND", "message": "No such SOS"})
    if status == "CLOSED":
        raise closed()
    if await escalated(db, incident_id):
        raise HTTPException(409, {"code": "ALREADY_ESCALATED", "message": "This SOS is already marked escalated"})
    await ops_event(db, who, incident_id, "OPS_ESCALATED")
    await audit(db, who, "INCIDENT_ESCALATED", incident_id=incident_id, note=body.note.strip() or None)
    return {"id": incident_id, "status": status, "escalated": True}


# ---- Incident details, during and for INCIDENT_SUMMARY_RETENTION_DAYS after an SOS (ops only) ----------------------------

HOW_ENDED = {"RESOLVED": "Safety PIN", "ORPHANED": "Auto-closed after inactivity", "OTHER": "Other"}


async def accepted_responder(db, incident_id, user_id=None, application_id=None):
    """The accepted responder of this incident matching the user or application id, or 404. Volunteer documents are
    shown to ops only for volunteers who accepted this SOS (incident_invitations ACCEPTED, kept for 30 days)."""
    row = (await db.execute(text("""SELECT v.recipient_user_id AS user_id, a.id AS application_id, u.photo_file_id
        FROM incident_invitations v JOIN users u ON u.id = v.recipient_user_id
        LEFT JOIN volunteer_applications a ON a.user_id = v.recipient_user_id
        WHERE v.incident_id = :incident AND v.status = 'ACCEPTED'
          AND (CAST(:user AS uuid) IS NULL OR v.recipient_user_id = :user)
          AND (CAST(:app AS uuid) IS NULL OR a.id = :app) LIMIT 1"""),
        {"incident": incident_id, "user": user_id, "app": application_id})).mappings().first()
    if row is None:
        raise HTTPException(404, {"code": "NOT_A_RESPONDER", "message": "Not an accepted responder of this SOS"})
    return row


async def incident_for_detail(db, incident_id, settings):
    row = (await db.execute(text("""SELECT i.*, u.display_name, u.email, u.phone_number,
            ST_Y(i.latest_location::geometry) AS lat, ST_X(i.latest_location::geometry) AS lng,
            i.ended_at < now() - make_interval(days => :days) AS expired,
            i.ended_at < now() - make_interval(days => :location_days) AS locations_deleted
        FROM incidents i JOIN users u ON u.id = i.victim_user_id WHERE i.id = :id"""),
        {"id": incident_id, "days": settings.incident_summary_retention_days,
         "location_days": settings.incident_location_retention_days})).mappings().first()
    if row is None:
        raise HTTPException(404, {"code": "INCIDENT_NOT_FOUND", "message": "No such SOS"})
    if row["status"] == "CLOSED" and row["expired"]:
        raise HTTPException(410, {"code": "INCIDENT_EXPIRED",
                                  "message": f"SOS records are kept for {settings.incident_summary_retention_days} days after an SOS ends"})
    return row


def point(r, prefix=""):
    return None if r[prefix + "lat"] is None else {"lat": round(float(r[prefix + "lat"]), 5), "lng": round(float(r[prefix + "lng"]), 5)}


@router.get("/api/admin/incidents/{incident_id}/detail")
async def incident_detail(incident_id: UUID, request: Request, who=Depends(ops), db=Depends(database)):
    """Summary, nearest police station, police report, timeline and accepted responders' volunteer applications, for
    an open SOS or one that ended in the last INCIDENT_SUMMARY_RETENTION_DAYS; for an ended one also the last known points and
    the 60 s trail. Audited (INCIDENT_DETAIL_VIEWED / INCIDENT_HISTORY_VIEWED, once per 5 min per person)."""
    settings = request.app.state.settings
    row = await incident_for_detail(db, incident_id, settings)
    closed = row["status"] == "CLOSED"
    counts = (await db.execute(text("""SELECT count(*) AS invited,
            count(*) FILTER (WHERE status = 'ACCEPTED') AS accepted, count(*) FILTER (WHERE status = 'DECLINED') AS declined,
            extract(epoch FROM min(responded_at) FILTER (WHERE status = 'ACCEPTED') - :started) AS first_accept
        FROM incident_invitations WHERE incident_id = :id"""), {"id": incident_id, "started": row["started_at"]})).mappings().one()
    station = (await db.execute(text("""SELECT s.id, s.name, s.address, s.phone, s.alt_phone, s.district, s.source, s.verified,
            s.active, round(ST_Y(s.location::geometry)::numeric, 5)::float AS lat, round(ST_X(s.location::geometry)::numeric, 5)::float AS lng,
            CASE WHEN i.latest_location IS NOT NULL THEN round(ST_Distance(s.location, i.latest_location))::int END AS live_distance_m
        FROM incidents i JOIN police_stations s ON s.id = i.nearest_police_station_id WHERE i.id = :id"""),
        {"id": incident_id})).mappings().first()
    report = (await db.execute(text("""SELECT status, reason, message_preview, created_at, updated_at FROM police_reports
        WHERE incident_id = :id"""), {"id": incident_id})).mappings().first()
    events = (await db.execute(text("""SELECT event_type, created_at, metadata->>'reason' AS reason FROM incident_events
        WHERE incident_id = :id
        ORDER BY created_at, CASE WHEN event_type LIKE '%INCIDENT_CREATED' THEN 0 ELSE 1 END, id"""),
        {"id": incident_id})).mappings().all()
    responders = (await db.execute(text("""SELECT v.recipient_user_id AS user_id, v.responded_at AS accepted_at, v.outcome,
            v.invite_distance_m, u.display_name, u.email, u.phone_number, u.city, u.photo_file_id IS NOT NULL AS has_photo,
            r.assistance_status, a.id AS application_id, a.status AS application_status, a.submitted_at, a.reviewed_at,
            a.consent_declared,
            (SELECT l.admin_uid FROM admin_audit_log l WHERE l.application_id = a.id AND l.action = 'APPLICATION_DECIDED'
             AND l.decision = 'APPROVED' ORDER BY l.created_at DESC LIMIT 1) AS approved_by
        FROM incident_invitations v JOIN users u ON u.id = v.recipient_user_id
        LEFT JOIN incident_responders r ON r.incident_id = v.incident_id AND r.responder_user_id = v.recipient_user_id
        LEFT JOIN volunteer_applications a ON a.user_id = v.recipient_user_id
        WHERE v.incident_id = :id AND v.status = 'ACCEPTED' ORDER BY v.responded_at"""), {"id": incident_id})).mappings().all()
    escalated = any(e["event_type"] in ("OPS_ESCALATED", "DURESS_SIMULATION_TRIGGERED") for e in events) or row["status"] == "ESCALATION_REQUIRED"
    body = {
        "id": row["id"], "status": row["status"], "is_test": row["is_test"], "closed": closed,
        "victim": {"name": row["display_name"] or "No name", "phone": row["phone_number"], "email": row["email"] or None},
        "started_at": row["started_at"], "ended_at": row["ended_at"],
        "duration_seconds": round(((row["ended_at"] or datetime.now(timezone.utc)) - row["started_at"]).total_seconds()),
        "how_ended": HOW_ENDED.get(row["close_reason"]) if closed else None, "escalated": escalated,
        "radius_m": row["radius_meters"], "client_build": row["client_build"],
        "police_report_opt_in": row["police_report_opt_in"],
        "counts": {"invited": counts["invited"], "accepted": counts["accepted"], "declined": counts["declined"]},
        "seconds_to_first_accept": None if counts["first_accept"] is None else round(float(counts["first_accept"])),
        "police_station": None if station is None else {
            **{k: station[k] for k in ("id", "name", "address", "phone", "alt_phone", "district", "source", "verified", "active", "lat", "lng")},
            "distance_m": row["nearest_police_distance_m"] if station["live_distance_m"] is None or closed else station["live_distance_m"],
            "label": None if station["verified"] else "Unverified (OSM)" if station["source"] == "OSM" else "Unverified"},
        "police_report": None if report is None else dict(report),
        "timeline": [{"type": e["event_type"], "at": e["created_at"], "reason": e["reason"]} for e in events],
        "responders": [{
            "user_id": r["user_id"], "name": r["display_name"] or "Responder", "phone": r["phone_number"], "email": r["email"] or None,
            "city": r["city"], "accepted_at": r["accepted_at"],
            "assistance_status": r["assistance_status"] or {"LEFT": "LEFT_INCIDENT", "CANT_HELP": "UNABLE_TO_HELP"}.get(r["outcome"], "ACCEPTED"),
            "has_photo": r["has_photo"],
            "application": None if r["application_id"] is None else {
                "id": r["application_id"], "status": r["application_status"], "submitted_at": r["submitted_at"],
                "reviewed_at": r["reviewed_at"], "approved_by": r["approved_by"], "consent_declared": r["consent_declared"],
                "documents": await application_documents(db, r["user_id"])}} for r in responders],
        "last_known": None, "trail": [],
        # Older than INCIDENT_LOCATION_RETENTION_DAYS: the summary stays, the locations are gone.
        "locations_deleted": bool(closed and row["locations_deleted"]),
        "location_retention_days": settings.incident_location_retention_days,
    }
    if closed:
        snaps = (await db.execute(text("""SELECT DISTINCT ON (subject, user_id) subject, user_id, reason, accuracy_m, recorded_at,
                captured_at, ST_Y(location::geometry) AS lat, ST_X(location::geometry) AS lng
            FROM incident_location_snapshots WHERE incident_id = :id
            ORDER BY subject, user_id, (reason = 'CLOSE') DESC, captured_at DESC"""), {"id": incident_id})).mappings().all()
        names = {r["user_id"]: r["display_name"] or "Responder" for r in responders}
        accepted = set(names)
        body["last_known"] = {
            "victim": next(({**point(s), "accuracy_m": s["accuracy_m"], "recorded_at": s["recorded_at"], "reason": s["reason"]}
                            for s in snaps if s["subject"] == "VICTIM"), None),
            "responders": [{"user_id": s["user_id"], "name": names[s["user_id"]], **point(s), "accuracy_m": s["accuracy_m"],
                            "recorded_at": s["recorded_at"], "reason": s["reason"]}
                           for s in snaps if s["subject"] == "RESPONDER" and s["user_id"] in accepted]}
        trail = (await db.execute(text("""SELECT ST_Y(location::geometry) AS lat, ST_X(location::geometry) AS lng, captured_at
            FROM incident_location_snapshots WHERE incident_id = :id AND subject = 'VICTIM' ORDER BY captured_at"""),
            {"id": incident_id})).mappings().all()
        body["trail"] = [{**point(t), "at": t["captured_at"]} for t in trail]
    await audit_throttled(db, who, "INCIDENT_HISTORY_VIEWED" if closed else "INCIDENT_DETAIL_VIEWED", incident_id)
    return body


@router.post("/api/admin/incidents/{incident_id}/responders/{application_id}/documents/{file_id}/url")
async def responder_document(incident_id: UUID, application_id: UUID, file_id: UUID, request: Request,
                             who=Depends(ops), db=Depends(database)):
    """A 5-minute link to one verification document of a volunteer who accepted this SOS. Every opening is audited
    (RESPONDER_DOCUMENT_VIEWED with the incident and file); the page only asks on a click."""
    await incident_for_detail(db, incident_id, request.app.state.settings)
    await accepted_responder(db, incident_id, application_id=application_id)
    link = await signed_document(db, request, application_id, file_id)
    await audit(db, who, "RESPONDER_DOCUMENT_VIEWED", application_id, file_id, incident_id=incident_id)
    return link


@router.post("/api/admin/incidents/{incident_id}/responders/{user_id}/photo")
async def responder_photo(incident_id: UUID, user_id: UUID, request: Request, who=Depends(ops), db=Depends(database)):
    """The profile photo of a volunteer who accepted this SOS, as a data: URL (so the page needs no storage host in its
    CSP). Only on a click; audited as RESPONDER_DOCUMENT_VIEWED with the photo's file id."""
    await incident_for_detail(db, incident_id, request.app.state.settings)
    responder = await accepted_responder(db, incident_id, user_id=user_id)
    key = await db.scalar(text("""SELECT object_key FROM stored_files WHERE id = :id AND kind = 'PROFILE_PHOTO'
        AND status = 'UPLOADED'"""), {"id": responder["photo_file_id"]}) if responder["photo_file_id"] else None
    if key is None:
        raise HTTPException(404, {"code": "NO_PHOTO", "message": "This volunteer has no profile photo"})
    try:
        found = await bucket_for(request).get(key)
    except (ValueError, OSError):
        found = None
    if found is None:
        raise HTTPException(404, {"code": "NO_PHOTO", "message": "The photo couldn't be loaded"})
    data, mime = found
    if mime not in ("image/jpeg", "image/png", "image/webp"):
        mime = "image/jpeg"
    await audit(db, who, "RESPONDER_DOCUMENT_VIEWED", responder["application_id"], responder["photo_file_id"], incident_id=incident_id)
    return {"data_url": f"data:{mime};base64," + base64.b64encode(data).decode()}
