"""Nearest police station for every SOS (display only), the police-report gate (reporting OFF), and the station
directory the safety team maintains on /admin.

Nearest station: when an SOS gets its first fix and again after she moves more than RECOMPUTE_METERS, the three
nearest active stations are found with the GIST index (ORDER BY location <-> point LIMIT 3); the nearest verified one
of those wins, otherwise the nearest. Stored on the incident (nearest_police_station_id, nearest_police_distance_m).

Police report: a report may be sent only when ALL of these hold, checked in this order; the first that fails is the
reason recorded (police_reports SKIPPED + incident event POLICE_REPORT_SKIPPED), and nothing is sent:
  TEST_SOS             the SOS is a practice/test SOS
  BETA                 the app build is beta or debug, or the app didn't say (older apps)
  USER_OFF             the user's own switch (users.police_report_opt_in, read at SOS start) was off
  FLAG_OFF             POLICE_REPORTING_ENABLED is false (the default)
  NO_VERIFIED_STATION  the nearest station isn't verified or has no phone number
  SOS_ENDED            the SOS was no longer active after the grace period (POLICE_REPORT_GRACE_SECONDS, 60)
The first four are known at SOS start and recorded at once; the last two are checked by the background loop once the
grace period is over (evaluate_due). The global flag can never override the user's own off. Even when everything
passes, only a no-op sender exists: the report is recorded SKIPPED / NO_PROVIDER. A real SMS provider is added only
after police approval and DLT registration.
"""
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field, field_validator
from sqlalchemy import text

from app.admin import audit, staff
from app.core import database
from app.schemas import PHONE_PATTERN, Input

router = APIRouter()
RECOMPUTE_METERS = 500
CANDIDATES = 3
STATIC_REASONS = ("TEST_SOS", "BETA", "USER_OFF", "FLAG_OFF")


# ---- Nearest station -------------------------------------------------------------------------------------------

async def nearest_stations(db, lat: float, lng: float, limit: int = CANDIDATES):
    rows = (await db.execute(text("""SELECT id, name, phone, verified, source,
            round(ST_Distance(location, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography))::int AS distance_m
        FROM police_stations WHERE active
        ORDER BY location <-> ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography LIMIT :limit"""),
        {"lat": lat, "lng": lng, "limit": limit})).mappings().all()
    return [dict(r) for r in rows]


def preferred(candidates):
    """The nearest verified station among the candidates, otherwise the nearest one."""
    return next((c for c in candidates if c["verified"]), candidates[0] if candidates else None)


async def refresh_nearest(db, incident_id, force: bool = False):
    """Recomputes the incident's nearest station from its latest point when there is none yet or she has moved more
    than RECOMPUTE_METERS since the last computation."""
    row = (await db.execute(text(f"""SELECT ST_Y(latest_location::geometry) AS lat, ST_X(latest_location::geometry) AS lng,
            nearest_police_from IS NULL OR ST_Distance(latest_location, nearest_police_from) > {RECOMPUTE_METERS} AS due
        FROM incidents WHERE id = :id AND latest_location IS NOT NULL"""), {"id": incident_id})).mappings().first()
    if row is None or not (row["due"] or force):
        return
    best = preferred(await nearest_stations(db, row["lat"], row["lng"]))
    await db.execute(text("""UPDATE incidents SET nearest_police_station_id = :station, nearest_police_distance_m = :distance,
        nearest_police_from = latest_location WHERE id = :id"""),
        {"id": incident_id, "station": best["id"] if best else None, "distance": best["distance_m"] if best else None})


# ---- Police report gate ----------------------------------------------------------------------------------------

@dataclass
class SendResult:
    sent: bool
    detail: str


class PoliceReportSender(Protocol):
    name: str

    async def send(self, phone: str, message: str) -> SendResult: ...


class NoopSender:
    """The only sender until police approval and DLT registration: it never contacts anyone."""
    name = "noop"

    async def send(self, phone: str, message: str) -> SendResult:
        return SendResult(False, "NO_PROVIDER")


def sender_for(request_or_app, settings) -> PoliceReportSender:
    """POLICE_REPORT_CHANNEL=sms has no provider yet, so every channel maps to the no-op sender."""
    app = getattr(request_or_app, "app", request_or_app)
    return getattr(app.state, "police_sender", None) or NoopSender()


def static_reason(incident, settings) -> str | None:
    """The first failing condition known at SOS start (TEST_SOS, BETA, USER_OFF, FLAG_OFF), or None."""
    if incident["is_test"]:
        return "TEST_SOS"
    if incident["client_build"] != "release":
        return "BETA"
    if not incident["police_report_opt_in"]:
        return "USER_OFF"
    if not settings.police_reporting_enabled:
        return "FLAG_OFF"
    return None


async def record_skip(db, incident_id, reason: str, station_id=None):
    inserted = await db.scalar(text("""INSERT INTO police_reports(incident_id, station_id, status, reason)
        VALUES (:id, :station, 'SKIPPED', :reason) ON CONFLICT (incident_id) DO NOTHING RETURNING id"""),
        {"id": incident_id, "station": station_id, "reason": reason})
    if inserted:
        await db.execute(text("""INSERT INTO incident_events(incident_id, actor_user_id, event_type, metadata)
            VALUES (:id, NULL, 'POLICE_REPORT_SKIPPED', jsonb_build_object('reason', CAST(:reason AS text), 'actor', 'system'))"""),
            {"id": incident_id, "reason": reason})


INCIDENT = """SELECT i.id, i.status, i.is_test, i.client_build, i.police_report_opt_in, i.started_at,
    i.nearest_police_station_id, s.verified AS station_verified, s.phone AS station_phone, s.active AS station_active,
    u.display_name, ST_Y(i.latest_location::geometry) AS lat, ST_X(i.latest_location::geometry) AS lng,
    (SELECT count(*) FROM incident_responders r WHERE r.incident_id = i.id AND r.revoked_at IS NULL) AS responders
    FROM incidents i JOIN users u ON u.id = i.victim_user_id
    LEFT JOIN police_stations s ON s.id = i.nearest_police_station_id"""


async def on_sos_start(db, incident_id, settings):
    """At SOS creation: records the user's switch and the nearest station; skips at once when a start-time condition
    already fails, so the safety team sees why straight away."""
    await refresh_nearest(db, incident_id, force=True)
    row = (await db.execute(text(INCIDENT + " WHERE i.id = :id"), {"id": incident_id})).mappings().one()
    reason = static_reason(row, settings)
    if reason:
        await record_skip(db, incident_id, reason, row["nearest_police_station_id"])


def message(row) -> str:
    where = f"https://maps.google.com/?q={row['lat']:.5f},{row['lng']:.5f}" if row["lat"] is not None else "location unavailable"
    return (f"MAITRI SOS: {(row['display_name'] or 'A Maitri user').strip()[:60]} needs help. Live location: {where}. "
            f"SOS started {row['started_at']:%d %b %H:%M} UTC. {row['responders']} volunteer(s) responding.")


async def evaluate(db, incident_id, settings, sender: PoliceReportSender):
    """The full check for one SOS whose grace period is over. Returns the police_reports status written."""
    row = (await db.execute(text(INCIDENT + " WHERE i.id = :id FOR UPDATE OF i"), {"id": incident_id})).mappings().one()
    station = row["nearest_police_station_id"]
    reason = static_reason(row, settings)
    if reason is None and not (row["station_verified"] and row["station_active"] and row["station_phone"]):
        reason = "NO_VERIFIED_STATION"
    if reason is None and row["status"] == "CLOSED":
        reason = "SOS_ENDED"
    if reason:
        await record_skip(db, incident_id, reason, station)
        return "SKIPPED"
    preview = message(row)
    created = await db.scalar(text("""INSERT INTO police_reports(incident_id, station_id, status, message_preview)
        VALUES (:id, :station, 'QUEUED', :preview) ON CONFLICT (incident_id) DO NOTHING RETURNING id"""),
        {"id": incident_id, "station": station, "preview": preview})
    if not created:
        return None
    result = await sender.send(row["station_phone"], preview)
    status, reason = ("SENT", None) if result.sent else ("SKIPPED", result.detail)
    await db.execute(text("UPDATE police_reports SET status = :status, reason = :reason, updated_at = now() WHERE id = :id"),
                     {"id": created, "status": status, "reason": reason})
    await db.execute(text("""INSERT INTO incident_events(incident_id, actor_user_id, event_type, metadata)
        VALUES (:id, NULL, :type, jsonb_build_object('reason', CAST(:reason AS text), 'sender', CAST(:sender AS text), 'actor', 'system'))"""),
        {"id": incident_id, "type": "POLICE_REPORT_SENT" if result.sent else "POLICE_REPORT_SKIPPED",
         "reason": reason, "sender": sender.name})
    return status


async def evaluate_due(db, settings, sender: PoliceReportSender, batch: int = 20):
    """SOSes started since this feature (police_report_opt_in recorded) whose grace period is over and that have no
    report row yet. Runs in the background loop; never calls out to anything but the sender."""
    ids = (await db.execute(text("""SELECT i.id FROM incidents i
        WHERE i.police_report_opt_in IS NOT NULL
          AND i.started_at <= now() - make_interval(secs => :grace)
          AND i.started_at > now() - interval '1 day'
          AND NOT EXISTS (SELECT 1 FROM police_reports p WHERE p.incident_id = i.id)
        ORDER BY i.started_at LIMIT :batch FOR UPDATE OF i SKIP LOCKED"""),
        {"grace": settings.police_report_grace_seconds, "batch": batch})).scalars().all()
    return {incident_id: await evaluate(db, incident_id, settings, sender) for incident_id in ids}


# ---- Station directory (/admin "Police stations"; admin or ops) -------------------------------------------------

def _phone(value):
    value = (value or "").strip()
    if not value:
        return None
    digits = sum(c.isdigit() for c in value)
    short = value.isdigit() and 3 <= len(value) <= 5  # police short codes such as 100 or 112
    if not short and (not PHONE_PATTERN.fullmatch(value) or not 7 <= digits <= 15):
        raise ValueError("Enter a valid phone number")
    return value


class StationIn(Input):
    name: str = Field(min_length=1, max_length=200)
    address: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=32)
    alt_phone: str | None = Field(default=None, max_length=32)
    district: str | None = Field(default=None, max_length=120)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    verified: bool = False

    @field_validator("phone", "alt_phone")
    @classmethod
    def phones(cls, value):
        return _phone(value)

    @field_validator("name")
    @classmethod
    def named(cls, value):
        if not value.strip():
            raise ValueError("Name is required")
        return value.strip()


class StationPatch(Input):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    address: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=32)
    alt_phone: str | None = Field(default=None, max_length=32)
    district: str | None = Field(default=None, max_length=120)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    verified: bool | None = None
    active: bool | None = None

    @field_validator("phone", "alt_phone")
    @classmethod
    def phones(cls, value):
        return _phone(value)


STATION = """SELECT id, name, address, phone, alt_phone, district, source, verified, active, updated_at,
    round(ST_Y(location::geometry)::numeric, 6)::float AS lat, round(ST_X(location::geometry)::numeric, 6)::float AS lng
    FROM police_stations"""


async def station_audit(db, who, action, station_id, note=None):
    await audit(db, who, action, note=note, police_station_id=station_id)


@router.get("/api/admin/police-stations")
async def stations(include_inactive: bool = False, who=Depends(staff), db=Depends(database)):
    """Police stations for the safety team's directory, verified first, then by name. Inactive ones only on request."""
    rows = (await db.execute(text(STATION + " WHERE active OR :all ORDER BY verified DESC, name LIMIT 1000"),
                             {"all": include_inactive})).mappings().all()
    return [dict(r) for r in rows]


@router.post("/api/admin/police-stations", status_code=201)
async def add_station(body: StationIn, who=Depends(staff), db=Depends(database)):
    """Add a police station by hand (source ADMIN). Audited."""
    station_id = await db.scalar(text("""INSERT INTO police_stations(name, address, phone, alt_phone, district, location,
            source, verified) VALUES (:name, :address, :phone, :alt_phone, :district,
            ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, 'ADMIN', :verified) RETURNING id"""),
        body.model_dump())
    await station_audit(db, who, "POLICE_STATION_ADDED", station_id, note=body.name)
    if body.verified:
        await station_audit(db, who, "POLICE_STATION_VERIFIED", station_id)
    return dict((await db.execute(text(STATION + " WHERE id = :id"), {"id": station_id})).mappings().one())


@router.patch("/api/admin/police-stations/{station_id}")
async def edit_station(station_id: UUID, body: StationPatch, who=Depends(staff), db=Depends(database)):
    """Edit, verify or deactivate a station. Each kind of change is audited separately."""
    before = (await db.execute(text(STATION + " WHERE id = :id FOR UPDATE"), {"id": station_id})).mappings().first()
    if before is None:
        raise HTTPException(404, {"code": "STATION_NOT_FOUND", "message": "No such police station"})
    changes = {k: v for k, v in body.model_dump(exclude_unset=True).items() if not (k in ("verified", "active", "name") and v is None)}
    if ("lat" in changes) != ("lng" in changes):
        raise HTTPException(422, {"code": "POINT_INCOMPLETE", "message": "Send both lat and lng"})
    fields = {k: v for k, v in changes.items() if k not in ("lat", "lng")}
    sets = [f"{k} = :{k}" for k in fields]
    if "lat" in changes:
        sets.append("location = ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography")
    if sets:
        await db.execute(text(f"UPDATE police_stations SET {', '.join(sets)}, updated_at = now() WHERE id = :id"),
                         {**changes, "id": station_id})
    edited = sorted(k for k in changes if k not in ("verified", "active") and changes[k] != before.get(k))
    if edited:
        await station_audit(db, who, "POLICE_STATION_UPDATED", station_id, note="changed: " + ", ".join(edited))
    if changes.get("verified") is True and not before["verified"]:
        await station_audit(db, who, "POLICE_STATION_VERIFIED", station_id)
    if changes.get("verified") is False and before["verified"]:
        await station_audit(db, who, "POLICE_STATION_UPDATED", station_id, note="verification removed")
    if changes.get("active") is False and before["active"]:
        await station_audit(db, who, "POLICE_STATION_DEACTIVATED", station_id)
    if changes.get("active") is True and not before["active"]:
        await station_audit(db, who, "POLICE_STATION_UPDATED", station_id, note="reactivated")
    return dict((await db.execute(text(STATION + " WHERE id = :id"), {"id": station_id})).mappings().one())
