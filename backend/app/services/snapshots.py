"""Last known locations kept after an SOS, for the safety-ops team (incident_location_snapshots, migration 0021).

The live tables keep only the latest point and are overwritten or erased (incidents.latest_location 7 days after
closing, responder_locations on every update), so these rows are what the ended-incident view shows:

- VICTIM / PERIODIC: the SOS user's point at most once every PERIODIC_SECONDS while the SOS is open, capped at
  PERIODIC_CAP rows, taken when her phone sends a fix (services/incidents.py: update_fix).
- RESPONDER / ACCEPT: a volunteer's point when they accept (routes.py: respond).
- VICTIM and RESPONDER / CLOSE: the last points when the SOS closes or escalates (every close path goes through
  services/incidents.py: revoke_incident_access; duress escalation calls capture_close itself). Only responders still
  helping at that moment: never invited, declined, revoked or left volunteers.

Deleted INCIDENT_LOCATION_RETENTION_DAYS (30) after the SOS closes (maintenance.py: cleanup).
"""
from sqlalchemy import text

PERIODIC_SECONDS = 60
PERIODIC_CAP = 120

VICTIM = """INSERT INTO incident_location_snapshots(incident_id, subject, user_id, location, accuracy_m, recorded_at, reason)
    SELECT id, 'VICTIM', victim_user_id, latest_location, location_accuracy_meters, location_recorded_at, :reason
    FROM incidents WHERE id = :id AND latest_location IS NOT NULL"""


async def victim(db, incident_id, reason: str):
    await db.execute(text(VICTIM), {"id": incident_id, "reason": reason})


async def periodic(db, incident_id):
    """Adds a trail point unless one was taken in the last minute or the cap is reached. The caller holds the
    incident row lock (update_fix), so two fixes can't both add one."""
    due = await db.scalar(text(f"""SELECT count(*) < {PERIODIC_CAP} AND COALESCE(max(captured_at)
            < clock_timestamp() - interval '{PERIODIC_SECONDS} seconds', true)
        FROM incident_location_snapshots WHERE incident_id = :id AND reason = 'PERIODIC'"""), {"id": incident_id})
    if due:
        await victim(db, incident_id, "PERIODIC")


async def responder_accept(db, incident_id, user_id):
    await db.execute(text("""INSERT INTO incident_location_snapshots(incident_id, subject, user_id, location, accuracy_m,
            recorded_at, reason)
        SELECT :id, 'RESPONDER', l.user_id, l.location, l.accuracy_meters, l.recorded_at, 'ACCEPT'
        FROM responder_locations l WHERE l.user_id = :user"""), {"id": incident_id, "user": user_id})


async def capture_close(db, incident_id):
    """The victim's last point and every still-helping responder's last point. Call before access is revoked."""
    await victim(db, incident_id, "CLOSE")
    await db.execute(text("""INSERT INTO incident_location_snapshots(incident_id, subject, user_id, location, accuracy_m,
            recorded_at, reason)
        SELECT r.incident_id, 'RESPONDER', r.responder_user_id, l.location, l.accuracy_meters, l.recorded_at, 'CLOSE'
        FROM incident_responders r JOIN responder_locations l ON l.user_id = r.responder_user_id
        WHERE r.incident_id = :id AND r.authorization_status = 'AUTHORIZED' AND r.revoked_at IS NULL
          AND r.assistance_status NOT IN ('LEFT_INCIDENT', 'UNABLE_TO_HELP')"""), {"id": incident_id})
