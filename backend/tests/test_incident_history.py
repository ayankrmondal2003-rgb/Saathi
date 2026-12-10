"""Ended-SOS details for the safety team: location snapshots (accept, every 60 s capped, every close path), retention
(locations after INCIDENT_LOCATION_RETENTION_DAYS, the summary after INCIDENT_SUMMARY_RETENTION_DAYS, never earlier), the ops detail view, responders' documents and audit."""
import os
from dataclasses import replace
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

import tests.test_moving_geofence as geo
from app.core import Identity
from app.maintenance import cleanup
from app.services.incidents import expire_orphaned
from tests.test_admin_review import configure_storage, stored
from tests.test_moving_geofence import create, enable, fix, world  # noqa: F401  (world is a fixture)

pytestmark = pytest.mark.asyncio
DOCS = ["GOVT_ID", "ADDRESS_PROOF", "POLICE_CERT", "PHOTO", "DECLARATION"]


@pytest.fixture(autouse=True)
def roles_by_name(monkeypatch):
    def make(uid, email, name, verified, *rest, **kw):
        return replace(Identity(uid, email, name, verified, *rest, **kw),
                       admin=uid.startswith(("admin", "both")), ops=uid.startswith(("ops", "both")))
    monkeypatch.setattr(geo, "Identity", make)


async def snapshots(sessions, incident):
    async with sessions.begin() as db:
        return [tuple(r) for r in (await db.execute(text("""SELECT s.subject, u.display_name, s.reason
            FROM incident_location_snapshots s JOIN users u ON u.id = s.user_id WHERE s.incident_id = :id
            ORDER BY s.captured_at, s.subject, u.display_name"""), {"id": incident})).all()]


async def answer(call, name, decision):
    items = (await call(name, "GET", "/responders/invitations")).json()
    assert (await call(name, "POST", f"/responders/invitations/{items[0]['id']}/response", json={"decision": decision})).is_success


async def sos(call):
    """An SOS at (0, 0) accepted by r-help (500 m) and declined by r-no (300 m)."""
    await enable(call, "r-help", 500)
    await enable(call, "r-no", 300)
    incident = (await create(call, str(uuid4()), {"is_test": True, "location": fix(0)})).json()["id"]
    await answer(call, "r-help", "ACCEPTED")
    await answer(call, "r-no", "DECLINED")
    return incident


async def pin(call):
    assert (await call("owner", "POST", "/security/safety-pin/setup", json={"pin": "839162", "confirm_pin": "839162"})).is_success


async def test_accept_periodic_cap_and_pin_close(world):
    call, sessions, _ = world
    await pin(call)
    incident = await sos(call)
    # The first fix starts the trail; the accept is snapshotted; the declined volunteer never is.
    assert await snapshots(sessions, incident) == [("VICTIM", "owner", "PERIODIC"), ("RESPONDER", "r-help", "ACCEPT")]
    # A second fix within 60 s adds nothing; once the last point is older than 60 s, one more.
    assert (await call("owner", "POST", f"/incidents/{incident}/location", json=fix(10, offset=1))).is_success
    assert len(await snapshots(sessions, incident)) == 2
    async with sessions.begin() as db:
        await db.execute(text("UPDATE incident_location_snapshots SET captured_at = captured_at - interval '61 seconds'"))
    assert (await call("owner", "POST", f"/incidents/{incident}/location", json=fix(20, offset=2))).is_success
    assert [s[2] for s in await snapshots(sessions, incident)].count("PERIODIC") == 2
    # Capped at 120 periodic points.
    async with sessions.begin() as db:
        await db.execute(text("""INSERT INTO incident_location_snapshots(incident_id, subject, user_id, location, reason, captured_at)
            SELECT incident_id, subject, user_id, location, 'PERIODIC', now() - interval '1 hour' FROM incident_location_snapshots
            WHERE incident_id = :id AND reason = 'PERIODIC' LIMIT 1"""), {"id": incident})
        await db.execute(text("""INSERT INTO incident_location_snapshots(incident_id, subject, user_id, location, reason, captured_at)
            SELECT incident_id, subject, user_id, location, 'PERIODIC', now() - interval '1 hour' FROM incident_location_snapshots,
            generate_series(1, 117) WHERE incident_id = :id AND reason = 'PERIODIC' LIMIT 117"""), {"id": incident})
        assert await db.scalar(text("SELECT count(*) FROM incident_location_snapshots WHERE reason = 'PERIODIC'")) == 120
    assert (await call("owner", "POST", f"/incidents/{incident}/location", json=fix(30, offset=3))).is_success
    async with sessions.begin() as db:
        assert await db.scalar(text("SELECT count(*) FROM incident_location_snapshots WHERE reason = 'PERIODIC'")) == 120
    # Safety PIN close: her last point and the helping responder's.
    assert (await call("owner", "POST", f"/incidents/{incident}/resolve", json={"pin": "839162"})).is_success
    close = [s for s in await snapshots(sessions, incident) if s[2] == "CLOSE"]
    assert sorted(close) == [("RESPONDER", "r-help", "CLOSE"), ("VICTIM", "owner", "CLOSE")]


async def test_auto_close_and_duress_also_snapshot(world):
    call, sessions, settings = world
    incident = await sos(call)
    async with sessions.begin() as db:
        await db.execute(text("""UPDATE incidents SET started_at = now() - interval '13 hours', location_received_at = now() - interval '13 hours'"""))
        await db.execute(text("UPDATE incident_responders SET accepted_at = now() - interval '13 hours', assistance_updated_at = NULL"))
        await db.execute(text("UPDATE incident_invitations SET invited_at = now() - interval '13 hours', responded_at = now() - interval '13 hours'"))
        assert await expire_orphaned(db, settings) != []
    assert sorted(s for s in await snapshots(sessions, incident) if s[2] == "CLOSE") == [
        ("RESPONDER", "r-help", "CLOSE"), ("VICTIM", "owner", "CLOSE")]
    # Duress escalation (the "escalation" close path).
    for body in ({"pin": "839162", "confirm_pin": "839162"},
                 {"pin": "502718", "confirm_pin": "502718", "credential_type": "DURESS_PIN"}):
        assert (await call("owner", "POST", "/security/safety-pin/setup", json=body)).is_success
    second = (await create(call, str(uuid4()), {"is_test": True, "location": fix(0)})).json()["id"]
    assert (await call("owner", "POST", f"/incidents/{second}/resolve", json={"pin": "502718"})).is_success
    assert ("VICTIM", "owner", "CLOSE") in await snapshots(sessions, second)


async def test_retention_locations_30_days_summary_12_months(world):
    call, sessions, settings = world
    await pin(call)
    incident = await sos(call)
    assert (await call("owner", "POST", f"/incidents/{incident}/resolve", json={"pin": "839162"})).is_success
    assert settings.incident_location_retention_days == 30 and settings.incident_summary_retention_days == 365

    async def counts():
        async with sessions.begin() as db:
            found = {t: await db.scalar(text(f"SELECT count(*) FROM {t} WHERE incident_id = :id"), {"id": incident})
                     for t in ("incident_location_snapshots", "police_reports", "incident_events", "incident_invitations")}
            found["incidents"] = await db.scalar(text("SELECT count(*) FROM incidents WHERE id = :id"), {"id": incident})
            return found

    async def ended_ago(days):
        async with sessions.begin() as db:
            await db.execute(text("UPDATE incidents SET ended_at = now() - make_interval(days => :d) WHERE id = :id"),
                             {"id": incident, "d": days})
            await db.execute(text("UPDATE incident_events SET created_at = now() - make_interval(days => :d + 1) WHERE incident_id = :id"),
                             {"id": incident, "d": days})
            await db.execute(text("UPDATE incident_invitations SET invited_at = now() - make_interval(days => :d + 1) WHERE incident_id = :id"),
                             {"id": incident, "d": days})
            await db.execute(text("UPDATE police_reports SET message_preview = 'preview with a map link' WHERE incident_id = :id"), {"id": incident})
            await cleanup(db, settings)

    before = await counts()
    assert all(before.values())
    # 29 days: everything kept, locations included.
    await ended_ago(29)
    assert await counts() == before
    assert (await call("ops-1", "GET", f"/admin/incidents/{incident}/detail")).json()["locations_deleted"] is False
    # 31 days: locations gone (snapshots, the police message preview); the summary stays.
    await ended_ago(31)
    after = await counts()
    assert after["incident_location_snapshots"] == 0
    assert {k: v for k, v in after.items() if k != "incident_location_snapshots"} == {k: v for k, v in before.items() if k != "incident_location_snapshots"}
    async with sessions.begin() as db:
        assert await db.scalar(text("SELECT message_preview FROM police_reports WHERE incident_id = :id"), {"id": incident}) is None
    detail = (await call("ops-1", "GET", f"/admin/incidents/{incident}/detail")).json()
    assert detail["locations_deleted"] is True and detail["last_known"] == {"victim": None, "responders": []}
    assert detail["trail"] == [] and len(detail["timeline"]) > 3 and detail["counts"]["accepted"] == 1
    # 364 days: still there; 366 days: the whole SOS record is deleted.
    await ended_ago(364)
    assert (await counts())["incidents"] == 1
    await ended_ago(366)
    assert await counts() == {k: 0 for k in before}
    assert (await call("ops-1", "GET", f"/admin/incidents/{incident}/detail")).status_code == 404


async def test_old_sos_with_media_left_waits_for_the_media_purge(world):
    call, sessions, settings = world
    await pin(call)
    incident = await sos(call)
    assert (await call("owner", "POST", f"/incidents/{incident}/resolve", json={"pin": "839162"})).is_success
    async with sessions.begin() as db:
        owner = await db.scalar(text("SELECT victim_user_id FROM incidents WHERE id = :id"), {"id": incident})
        await db.execute(text("""INSERT INTO stored_files(owner_user_id, incident_id, kind, object_key, mime_type, size_bytes, status)
            VALUES (:owner, :id, 'SOS_PHOTO', 'sos/x.jpg', 'image/jpeg', 10, 'UPLOADED')"""), {"owner": owner, "id": incident})
        await db.execute(text("UPDATE incidents SET ended_at = now() - interval '400 days' WHERE id = :id"), {"id": incident})
        await cleanup(db, settings)
        assert await db.scalar(text("SELECT count(*) FROM incidents WHERE id = :id"), {"id": incident}) == 1


async def test_ended_incident_detail_for_ops_only(world):
    call, sessions, settings = world
    configure_storage(settings)
    await pin(call)
    incident = await sos(call)
    async with sessions.begin() as db:
        uid = await db.scalar(text("SELECT id FROM users WHERE display_name = 'r-help'"))
        app_id = str(await db.scalar(text("SELECT id FROM volunteer_applications WHERE user_id = :id"), {"id": uid}))
    files = [await stored(sessions, "r-help", "VOLUNTEER_DOC", doc) for doc in DOCS]
    assert (await call("owner", "POST", f"/incidents/{incident}/resolve", json={"pin": "839162"})).is_success
    for actor in ("someone", "admin-1", "r-help"):
        assert (await call(actor, "GET", f"/admin/incidents/{incident}/detail")).status_code == 403
    assert (await call("ops-1", "GET", f"/admin/incidents/{incident}/live")).status_code == 410  # live stays closed
    detail = (await call("ops-1", "GET", f"/admin/incidents/{incident}/detail")).json()
    assert detail["closed"] and detail["how_ended"] == "Safety PIN" and detail["is_test"]
    assert detail["victim"]["name"] == "owner" and detail["counts"] == {"invited": 2, "accepted": 1, "declined": 1}
    assert detail["seconds_to_first_accept"] is not None and detail["radius_m"] == 1000
    assert [r["name"] for r in detail["responders"]] == ["r-help"]  # never the volunteer who declined
    responder = detail["responders"][0]
    assert responder["application"]["status"] == "APPROVED" and len(responder["application"]["documents"]) == 5
    assert detail["last_known"]["victim"]["lat"] == 0 and detail["last_known"]["victim"]["reason"] == "CLOSE"
    assert [r["name"] for r in detail["last_known"]["responders"]] == ["r-help"]
    assert len(detail["trail"]) >= 2
    types = [e["type"] for e in detail["timeline"]]
    assert types[0] == "TEST_INCIDENT_CREATED" and "ACCEPTED" in types and "POLICE_REPORT_SKIPPED" in types
    assert "INCIDENT_RESOLVED_WITH_SAFETY_PIN" in types
    # Documents only on request, 5-minute links, every opening audited; never another volunteer's application.
    link = await call("ops-1", "POST", f"/admin/incidents/{incident}/responders/{app_id}/documents/{files[0]}/url")
    assert link.status_code == 200 and "X-Amz-Expires=300" in link.json()["url"] and link.json()["expires_in"] == 300
    await call("ops-1", "POST", f"/admin/incidents/{incident}/responders/{app_id}/documents/{files[1]}/url")
    async with sessions.begin() as db:
        other = str(await db.scalar(text("""SELECT a.id FROM volunteer_applications a JOIN users u ON u.id = a.user_id
            WHERE u.display_name = 'r-no'""")))
    assert (await call("ops-1", "POST", f"/admin/incidents/{incident}/responders/{other}/documents/{files[0]}/url")).status_code == 404
    assert (await call("admin-1", "POST", f"/admin/incidents/{incident}/responders/{app_id}/documents/{files[0]}/url")).status_code == 403
    await call("ops-1", "GET", f"/admin/incidents/{incident}/detail")  # throttled: no second history row
    async with sessions.begin() as db:
        audit = [tuple(r) for r in (await db.execute(text("""SELECT action, incident_id::text, file_id::text FROM admin_audit_log
            WHERE action IN ('INCIDENT_HISTORY_VIEWED', 'RESPONDER_DOCUMENT_VIEWED') ORDER BY created_at, file_id"""))).all()]
    assert audit[0] == ("INCIDENT_HISTORY_VIEWED", incident, None)
    assert sorted(a[2] for a in audit[1:]) == sorted(files[:2]) and all(a[:2] == ("RESPONDER_DOCUMENT_VIEWED", incident) for a in audit[1:])
    assert len(audit) == 3


async def test_open_incident_detail_and_list_ranges(world):
    call, sessions, _ = world
    incident = await sos(call)
    open_detail = (await call("ops-1", "GET", f"/admin/incidents/{incident}/detail")).json()
    assert open_detail["closed"] is False and open_detail["last_known"] is None and open_detail["trail"] == []
    async with sessions.begin() as db:
        assert await db.scalar(text("SELECT count(*) FROM admin_audit_log WHERE action = 'INCIDENT_DETAIL_VIEWED'")) == 1
        await db.execute(text("UPDATE incidents SET status = 'CLOSED', ended_at = now() - interval '3 days'"))
    ids = lambda r: [i["id"] for i in r.json()]
    base = "/admin/incidents?status=ALL_RECENT&include_test=true"
    assert ids(await call("ops-1", "GET", base)) == []
    assert ids(await call("ops-1", "GET", base + "&ended_within=7d")) == [incident]
    assert ids(await call("ops-1", "GET", base + "&ended_within=30d")) == [incident]


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="Isolated PostGIS database required")
async def test_migration_0021_downgrades_and_upgrades():
    url = os.environ["TEST_DATABASE_URL"]
    schema = "mig_" + uuid4().hex
    root = create_async_engine(url)
    async with root.begin() as db:
        await db.execute(text(f"CREATE SCHEMA {schema}"))
    engine = create_async_engine(url, connect_args={"server_settings": {"search_path": schema + ",public"}})

    def run(conn, action, target):
        cfg = Config("alembic.ini")
        cfg.attributes["connection"] = conn
        getattr(command, action)(cfg, target)

    async def tables():
        async with engine.begin() as db:
            return set((await db.execute(text("""SELECT table_name FROM information_schema.tables WHERE table_schema = :s
                AND table_name IN ('police_stations', 'police_reports', 'incident_location_snapshots')"""), {"s": schema})).scalars())

    try:
        async with engine.begin() as db:
            await db.execute(text("CREATE TABLE alembic_version(version_num varchar(32) PRIMARY KEY)"))
            await db.run_sync(run, "upgrade", "head")
        assert await tables() == {"police_stations", "police_reports", "incident_location_snapshots"}
        async with engine.begin() as db:
            await db.execute(text("INSERT INTO admin_audit_log(admin_uid, action) VALUES ('ops-1', 'INCIDENT_HISTORY_VIEWED')"))
            await db.run_sync(run, "downgrade", "0020")
        assert await tables() == set()
        async with engine.begin() as db:
            assert await db.scalar(text("SELECT count(*) FROM admin_audit_log")) == 0
            await db.run_sync(run, "upgrade", "head")
        assert len(await tables()) == 3
    finally:
        await engine.dispose()
        async with root.begin() as db:
            await db.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        await root.dispose()
