"""Run one bounded retention batch with python -m app.maintenance."""
import asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker
from app.database.engine import make_engine
from app.config import load_settings


async def cleanup(db, settings, batch=250):
    params = dict(batch=batch, hours=settings.closed_location_hours, history=settings.responder_history_days,
                  grants=settings.expired_grant_days, audits=settings.audit_days,
                  summary=settings.incident_summary_retention_days, locations=settings.incident_location_retention_days)
    queries = [
        """UPDATE incidents SET latest_location=NULL,evaluated_center=NULL,location_recorded_at=NULL,
           location_received_at=NULL,location_accuracy_meters=NULL,location_is_mock=NULL,nearest_police_from=NULL
           WHERE id IN (SELECT id FROM incidents WHERE status='CLOSED' AND latest_location IS NOT NULL
           AND ended_at < now()-make_interval(hours => :hours) ORDER BY ended_at LIMIT :batch FOR UPDATE SKIP LOCKED)""",
        """UPDATE incident_invitations SET status='EXPIRED' WHERE id IN (SELECT id FROM incident_invitations
           WHERE status='PENDING' AND expires_at<=clock_timestamp() ORDER BY expires_at LIMIT :batch FOR UPDATE SKIP LOCKED)""",
        """UPDATE notification_outbox SET delivery_status='CANCELLED' WHERE id IN (
           SELECT o.id FROM notification_outbox o JOIN incident_invitations v ON v.id=o.invitation_id
           WHERE o.delivery_status='PENDING' AND v.expires_at<=clock_timestamp()
           LIMIT :batch FOR UPDATE OF o SKIP LOCKED)""",
        """DELETE FROM incident_responders WHERE id IN (SELECT id FROM incident_responders
           WHERE least(access_expires_at,revoked_at)<now()-make_interval(days => :grants)
           ORDER BY access_expires_at LIMIT :batch FOR UPDATE SKIP LOCKED)""",
        """DELETE FROM trusted_contact_grants WHERE id IN (SELECT id FROM trusted_contact_grants
           WHERE LEAST(access_expires_at, COALESCE(revoked_at, access_expires_at)) < now() - make_interval(days => :grants)
           ORDER BY access_expires_at LIMIT :batch FOR UPDATE SKIP LOCKED)""",
        # Volunteer requests of closed SOSes, whatever the answer, once they leave the responder history and the SOS
        # summary (who responded) has passed INCIDENT_SUMMARY_RETENTION_DAYS.
        """DELETE FROM incident_invitations WHERE id IN (SELECT v.id FROM incident_invitations v JOIN incidents i
           ON i.id=v.incident_id WHERE i.status='CLOSED'
           AND v.invited_at<now()-make_interval(days => :history)
           AND i.ended_at<now()-make_interval(days => :summary)
           ORDER BY v.invited_at LIMIT :batch FOR UPDATE OF v SKIP LOCKED)""",
        """DELETE FROM incident_resolution_attempts WHERE id IN (
           SELECT a.id FROM incident_resolution_attempts a JOIN incidents i ON i.id=a.incident_id
           WHERE i.status='CLOSED' AND a.created_at<now()-make_interval(days => :audits)
           ORDER BY a.created_at LIMIT :batch FOR UPDATE OF a SKIP LOCKED)""",
        """DELETE FROM incident_resolution_requests WHERE id IN (
           SELECT r.id FROM incident_resolution_requests r JOIN incidents i ON i.id=r.incident_id
           WHERE i.status='CLOSED' AND r.requested_at<now()-make_interval(days => :audits)
           ORDER BY r.requested_at LIMIT :batch FOR UPDATE OF r SKIP LOCKED)""",
        # An SOS's timeline stays while it is open and for INCIDENT_SUMMARY_RETENTION_DAYS after it ends.
        """DELETE FROM incident_events WHERE id IN (SELECT e.id FROM incident_events e WHERE
           e.created_at<now()-make_interval(days => :audits)
           AND NOT EXISTS (SELECT 1 FROM incidents i WHERE i.id=e.incident_id
               AND (i.status<>'CLOSED' OR i.ended_at>=now()-make_interval(days => :summary)))
           ORDER BY e.created_at LIMIT :batch FOR UPDATE OF e SKIP LOCKED)""",
        # Locations of an ended SOS, INCIDENT_LOCATION_RETENTION_DAYS (30) after it closed: the snapshots and trail,
        # and the police message preview (it carries a map link). Nothing else deletes them earlier
        # (incidents.latest_location goes after CLOSED_LOCATION_HOURS, 7 days).
        """DELETE FROM incident_location_snapshots WHERE id IN (SELECT s.id FROM incident_location_snapshots s
           JOIN incidents i ON i.id=s.incident_id WHERE i.status='CLOSED'
           AND i.ended_at<now()-make_interval(days => :locations) LIMIT :batch FOR UPDATE OF s SKIP LOCKED)""",
        """UPDATE police_reports SET message_preview=NULL WHERE id IN (SELECT p.id FROM police_reports p
           JOIN incidents i ON i.id=p.incident_id WHERE i.status='CLOSED' AND p.message_preview IS NOT NULL
           AND i.ended_at<now()-make_interval(days => :locations) LIMIT :batch FOR UPDATE OF p SKIP LOCKED)""",
        # Plan my route usage counters (counts only, no places): kept 7 days.
        """DELETE FROM route_insights_usage WHERE day < (now() AT TIME ZONE 'UTC')::date - 7"""]
    for query in queries:
        await db.execute(text(query), params)
    await delete_old_incidents(db, params)


# Rows referencing incidents without ON DELETE CASCADE, children first (the same list account deletion uses).
INCIDENT_CHILDREN = ["incident_events", "notification_outbox", "incident_resolution_attempts",
                     "incident_resolution_requests", "trusted_contact_grants", "incident_responders",
                     "incident_invitations"]


async def delete_old_incidents(db, params):
    """Whole SOS records INCIDENT_SUMMARY_RETENTION_DAYS (12 months) after they ended. Snapshots, police reports,
    circle alerts and inbox rows cascade. An SOS whose photos or voice notes still exist is left for the media purge
    (privacy.py: purge_sos_media) first, so no stored object is ever orphaned."""
    ids = (await db.execute(text("""SELECT i.id FROM incidents i WHERE i.status='CLOSED'
        AND i.ended_at<now()-make_interval(days => :summary)
        AND NOT EXISTS (SELECT 1 FROM stored_files f WHERE f.incident_id=i.id)
        ORDER BY i.ended_at LIMIT :batch FOR UPDATE SKIP LOCKED"""), params)).scalars().all()
    if not ids:
        return
    for table in INCIDENT_CHILDREN:
        await db.execute(text(f"DELETE FROM {table} WHERE incident_id = ANY(:ids)"), {"ids": ids})
    await db.execute(text("DELETE FROM incidents WHERE id = ANY(:ids)"), {"ids": ids})


async def main():
    settings = load_settings()
    engine = make_engine(settings.database_url.get_secret_value())
    try:
        async with async_sessionmaker(engine).begin() as db:
            await cleanup(db, settings)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
