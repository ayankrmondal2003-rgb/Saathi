"""Live incidents for the safety-ops claim: access, privacy of coordinates, audit throttling, escalation, CSP,
and migration 0020 up/down."""
import os
import re
from dataclasses import replace
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

import tests.test_moving_geofence as geo
from app.admin import RateWindow
from app.core import Identity
from tests.test_moving_geofence import create, enable, fix, world  # noqa: F401  (world is a fixture)

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def roles_by_name(monkeypatch):
    """admin* carry {"admin": true}, ops* carry {"ops": true}, both* carry both; everyone else neither."""
    def make(uid, email, name, verified, *rest, **kw):
        return replace(Identity(uid, email, name, verified, *rest, **kw),
                       admin=uid.startswith(("admin", "both")), ops=uid.startswith(("ops", "both")))
    monkeypatch.setattr(geo, "Identity", make)


async def invitation(call, name):
    items = (await call(name, "GET", "/responders/invitations")).json()
    return items[0]["id"] if items else None


async def answer(call, name, decision):
    invite = await invitation(call, name)
    assert (await call(name, "POST", f"/responders/invitations/{invite}/response", json={"decision": decision})).is_success
    return invite


async def sos_with_responders(call):
    """An SOS at (0, 0) with one helping responder 500 m east and four volunteers who must never be located:
    declined, still only invited, accepted-then-revoked, and an idle volunteer 5 km away (never invited)."""
    for name, metres in [("r-help", 500), ("r-decline", 300), ("r-invited", 700), ("r-revoked", 400), ("r-idle", 5000)]:
        await enable(call, name, metres)
    incident = (await create(call, str(uuid4()), {"is_test": True, "location": fix(0)})).json()["id"]
    await answer(call, "r-help", "ACCEPTED")
    await answer(call, "r-decline", "DECLINED")
    revoked = await answer(call, "r-revoked", "ACCEPTED")
    assert (await call("owner", "POST", f"/incidents/{incident}/invitations/{revoked}/revoke")).status_code == 204
    assert await invitation(call, "r-idle") is None
    return incident


async def test_ops_and_admin_claims_are_separate(world):
    call, _, _ = world
    for actor in ("someone", "admin-1"):
        refused = await call(actor, "GET", "/admin/incidents")
        assert refused.status_code == 403 and refused.json()["detail"]["code"] == "OPS_REQUIRED"
    refused = await call("ops-1", "GET", "/admin/applications")
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "ADMIN_REQUIRED"
    for actor in ("ops-1", "both-1"):
        listed = await call(actor, "GET", "/admin/incidents")
        assert listed.status_code == 200 and listed.headers["Cache-Control"] == "no-store"
    assert (await call("both-1", "GET", "/admin/applications")).status_code == 200
    assert (await call("admin-1", "GET", f"/admin/incidents/{uuid4()}/live")).status_code == 403
    assert (await call("admin-1", "POST", f"/admin/incidents/{uuid4()}/escalate", json={})).status_code == 403


async def test_list_is_open_only_without_coordinates_and_hides_tests(world):
    call, sessions, _ = world
    incident = await sos_with_responders(call)
    # A second, real (non-test) SOS from someone else, and a third that ended an hour ago.
    other = (await call("owner-2", "POST", "/incidents", headers={"Idempotency-Key": str(uuid4())},
                        json={"is_test": True, "location": fix(100)})).json()["id"]
    ended = (await call("owner-3", "POST", "/incidents", headers={"Idempotency-Key": str(uuid4())},
                        json={"is_test": True, "location": fix(200)})).json()["id"]
    async with sessions.begin() as db:
        await db.execute(text("UPDATE incidents SET is_test=false WHERE id IN (:a, :b)"), {"a": other, "b": ended})
        await db.execute(text("UPDATE incidents SET status='CLOSED', ended_at=now()-interval '1 hour', "
                              "close_reason='RESOLVED' WHERE id=:id"), {"id": ended})
    real = (await call("ops-1", "GET", "/admin/incidents")).json()
    assert [r["id"] for r in real] == [other]
    everything = (await call("ops-1", "GET", "/admin/incidents?include_test=true")).json()
    assert {r["id"] for r in everything} == {incident, other}
    mine = next(r for r in everything if r["id"] == incident)
    assert mine["status"] == "ACTIVE" and mine["is_test"] and mine["display_name"] == "owner"
    assert mine["invited"] == 4 and mine["accepted"] == 1 and abs(mine["nearest_responder_m"] - 500) <= 5
    assert mine["stale"] is False and mine["no_responder"] is False and mine["minutes_since_start"] == 0
    recent = (await call("ops-1", "GET", "/admin/incidents?status=ALL_RECENT&include_test=true")).json()
    closed = next(r for r in recent if r["id"] == ended)
    assert closed["status"] == "CLOSED" and closed["nearest_responder_m"] is None and closed["location_recorded_at"] is None
    for body in (real, everything, recent):
        for item in body:
            assert not set(item) & {"lat", "lng", "latitude", "longitude", "location", "victim", "responders"}


async def test_live_shows_victim_and_only_helping_responders(world):
    call, sessions, _ = world
    incident = await sos_with_responders(call)
    live = await call("ops-1", "GET", f"/admin/incidents/{incident}/live")
    assert live.status_code == 200 and live.headers["Cache-Control"] == "no-store"
    body = live.json()
    victim = body["victim"]
    assert (victim["lat"], victim["lng"]) == (0, 0) and victim["accuracy_m"] == 5 and victim["is_mock"] is True
    assert victim["stale"] is False and victim["age_seconds"] < 60
    assert [r["name"] for r in body["responders"]] == ["r-help"]
    helper = body["responders"][0]
    assert helper["assistance_status"] == "ACCEPTED" and abs(helper["distance_m"] - 500) <= 5
    assert helper["location"]["lat"] == 0 and helper["location"]["lng"] == pytest.approx(round(500 / 111319.49079327357, 5))
    assert all(set(e) == {"type", "at"} for e in body["events"]) and len(body["events"]) <= 20
    # A responder who says they can't help drops off the map too.
    async with sessions.begin() as db:
        await db.execute(text("UPDATE incident_responders SET assistance_status='UNABLE_TO_HELP'"))
    assert (await call("ops-1", "GET", f"/admin/incidents/{incident}/live")).json()["responders"] == []


async def test_closed_incident_is_gone_with_no_location(world):
    call, sessions, _ = world
    incident = await sos_with_responders(call)
    async with sessions.begin() as db:
        await db.execute(text("UPDATE incidents SET status='CLOSED', ended_at=now(), close_reason='RESOLVED' WHERE id=:id"),
                         {"id": incident})
    gone = await call("ops-1", "GET", f"/admin/incidents/{incident}/live")
    assert gone.status_code == 410 and gone.json()["detail"]["code"] == "INCIDENT_CLOSED"
    assert set(gone.json()) == {"detail"} and set(gone.json()["detail"]) == {"code", "message"}
    assert (await call("ops-1", "POST", f"/admin/incidents/{incident}/escalate", json={})).status_code == 410
    assert (await call("ops-1", "GET", f"/admin/incidents/{uuid4()}/live")).status_code == 404


async def test_views_are_audited_once_per_five_minutes(world):
    call, sessions, _ = world
    incident = await sos_with_responders(call)
    for _ in range(3):
        assert (await call("ops-1", "GET", f"/admin/incidents/{incident}/live")).is_success
        assert (await call("ops-1", "GET", "/admin/incidents")).is_success
    assert (await call("ops-2", "GET", f"/admin/incidents/{incident}/live")).is_success

    async def rows():
        async with sessions.begin() as db:
            audit = (await db.execute(text("""SELECT admin_uid, action, incident_id::text FROM admin_audit_log
                ORDER BY admin_uid, action"""))).all()
            viewed = (await db.execute(text("""SELECT actor_user_id, metadata->>'admin_uid' FROM incident_events
                WHERE event_type='OPS_VIEWED' ORDER BY metadata->>'admin_uid'"""))).all()
        return [tuple(r) for r in audit], [tuple(r) for r in viewed]

    audit, viewed = await rows()
    assert audit == [("ops-1", "INCIDENT_LIST_VIEWED", None), ("ops-1", "INCIDENT_LOCATION_VIEWED", incident),
                     ("ops-2", "INCIDENT_LOCATION_VIEWED", incident)]
    # Neither ops account has ever used the app, so no users row: the uid is in metadata.
    assert viewed == [(None, "ops-1"), (None, "ops-2")]
    async with sessions.begin() as db:
        await db.execute(text("UPDATE admin_audit_log SET created_at = created_at - interval '6 minutes'"))
    await call("ops-1", "GET", f"/admin/incidents/{incident}/live")
    audit, viewed = await rows()
    assert audit.count(("ops-1", "INCIDENT_LOCATION_VIEWED", incident)) == 2 and len(viewed) == 2
    # An ops person who also uses the app is the event's actor.
    await call("ops-3", "GET", "/users/me")
    await call("ops-3", "GET", f"/admin/incidents/{incident}/live")
    async with sessions.begin() as db:
        actor = await db.scalar(text("""SELECT u.display_name FROM incident_events e JOIN users u ON u.id = e.actor_user_id
            WHERE e.event_type='OPS_VIEWED' AND e.metadata->>'admin_uid'='ops-3'"""))
    assert actor == "ops-3"


async def test_escalate_is_recorded_without_changing_the_sos(world):
    call, sessions, _ = world
    incident = await sos_with_responders(call)
    done = await call("ops-1", "POST", f"/admin/incidents/{incident}/escalate", json={"note": "Called 112, ref 4521"})
    assert done.status_code == 200 and done.json() == {"id": incident, "status": "ACTIVE", "escalated": True}
    again = await call("ops-1", "POST", f"/admin/incidents/{incident}/escalate", json={})
    assert again.status_code == 409 and again.json()["detail"]["code"] == "ALREADY_ESCALATED"
    assert (await call("ops-1", "POST", f"/admin/incidents/{incident}/escalate", json={"status": "CLOSED"})).status_code == 422
    # Still live for everyone helping: her location updates and the responder can read it.
    assert (await call("owner", "POST", f"/incidents/{incident}/location", json=fix(10, offset=1))).is_success
    assert (await call("r-help", "GET", f"/incidents/{incident}/location")).is_success
    live = (await call("ops-1", "GET", f"/admin/incidents/{incident}/live")).json()
    assert live["status"] == "ACTIVE" and live["escalated"] is True and "OPS_ESCALATED" in [e["type"] for e in live["events"]]
    assert (await call("ops-1", "GET", "/admin/incidents?include_test=true")).json()[0]["escalated"] is True
    async with sessions.begin() as db:
        note = await db.scalar(text("SELECT note FROM admin_audit_log WHERE action='INCIDENT_ESCALATED' AND incident_id=:id"),
                               {"id": incident})
    assert note == "Called 112, ref 4521"


async def test_admin_page_csp_allows_leaflet_and_osm_only(world):
    call, _, _ = world
    page = await call("anyone", "GET", "/../admin")
    csp = dict(part.strip().split(" ", 1) for part in page.headers["Content-Security-Policy"].split(";"))
    assert csp["img-src"] == "data: https://tile.openstreetmap.org"
    assert csp["script-src"] == "'self' 'unsafe-inline' https://www.gstatic.com https://apis.google.com https://unpkg.com"
    assert csp["style-src"] == "'unsafe-inline' https://unpkg.com"
    assert csp["connect-src"] == "'self' https://*.googleapis.com" and csp["default-src"] == "'none'"
    assert csp["font-src"] == "'self'"
    assert page.headers["X-Frame-Options"] == "DENY" and "noindex" in page.headers["X-Robots-Tag"]
    for asset in re.findall(r'(?:src|href)="(https://unpkg\.com/[^"]+)"', page.text):
        assert asset.startswith("https://unpkg.com/leaflet@1.9.4/")
    assert page.text.count('integrity="sha256-') == 2 and "OpenStreetMap</a> contributors" in page.text
    assert "Every view is logged" in page.text
    # Tabs come from a fresh token, so a claim granted since the last sign-in shows after a reload.
    assert "getIdTokenResult(true)" in page.text and "getIdTokenResult()" not in page.text


async def test_rate_window():
    window = RateWindow(limit=3, seconds=60)
    assert [window.allow("a", now=t) for t in (0, 1, 2, 3)] == [True, True, True, False]
    assert window.allow("b", now=3) and window.allow("a", now=61)


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="Isolated PostGIS database required")
async def test_migration_0020_downgrades_and_upgrades():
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

    async def state():
        async with engine.begin() as db:
            column = await db.scalar(text("""SELECT count(*) FROM information_schema.columns WHERE table_schema=:s
                AND table_name='admin_audit_log' AND column_name='incident_id'"""), {"s": schema})
            nullable = await db.scalar(text("""SELECT is_nullable FROM information_schema.columns WHERE table_schema=:s
                AND table_name='incident_events' AND column_name='actor_user_id'"""), {"s": schema})
            check = await db.scalar(text("""SELECT pg_get_constraintdef(c.oid) FROM pg_constraint c
                JOIN pg_namespace n ON n.oid=c.connamespace WHERE n.nspname=:s AND c.conname='admin_audit_log_action_check'"""),
                {"s": schema})
        return column, nullable, "INCIDENT_LOCATION_VIEWED" in check

    try:
        async with engine.begin() as db:
            await db.execute(text("CREATE TABLE alembic_version(version_num varchar(32) PRIMARY KEY)"))
            await db.run_sync(run, "upgrade", "head")
        assert await state() == (1, "YES", True)
        async with engine.begin() as db:
            await db.execute(text("""INSERT INTO admin_audit_log(admin_uid, action) VALUES ('ops-1', 'INCIDENT_LIST_VIEWED')"""))
            await db.run_sync(run, "downgrade", "0019")
        assert await state() == (0, "NO", False)
        async with engine.begin() as db:
            await db.run_sync(run, "upgrade", "head")
        assert await state() == (1, "YES", True)
    finally:
        await engine.dispose()
        async with root.begin() as db:
            await db.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        await root.dispose()
