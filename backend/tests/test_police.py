"""Nearest police station and the police-report gate (reporting OFF): the user's switch, the nearest-station search,
unverified labels, one test per skip reason, the no-op sender, and the station directory on /admin."""
from dataclasses import replace
from uuid import uuid4

import pytest
from sqlalchemy import text

import tests.test_moving_geofence as geo
from app import police
from app.core import Identity
from tests.test_moving_geofence import create, enable, fix, world  # noqa: F401  (world is a fixture)

pytestmark = pytest.mark.asyncio
M = 111319.49079327357  # metres per degree of longitude on the equator


@pytest.fixture(autouse=True)
def roles_by_name(monkeypatch):
    def make(uid, email, name, verified, *rest, **kw):
        return replace(Identity(uid, email, name, verified, *rest, **kw),
                       admin=uid.startswith(("admin", "both")), ops=uid.startswith(("ops", "both")))
    monkeypatch.setattr(geo, "Identity", make)


async def station(sessions, name, metres, verified=False, phone="+91 3228 266 222", source="ADMIN", active=True):
    async with sessions.begin() as db:
        return str(await db.scalar(text("""INSERT INTO police_stations(name, phone, location, source, verified, active)
            VALUES (:name, :phone, ST_SetSRID(ST_MakePoint(:lng, 0), 4326)::geography, :source, :verified, :active) RETURNING id"""),
            {"name": name, "phone": phone, "lng": metres / M, "source": source, "verified": verified, "active": active}))


async def incident_police(sessions, incident):
    async with sessions.begin() as db:
        return (await db.execute(text("""SELECT i.nearest_police_station_id::text AS station, i.nearest_police_distance_m AS distance,
            i.police_report_opt_in, i.client_build, p.status, p.reason FROM incidents i
            LEFT JOIN police_reports p ON p.incident_id = i.id WHERE i.id = :id"""), {"id": incident})).mappings().one()


async def test_switch_defaults_off_and_is_per_user(world):
    call, _, _ = world
    me = (await call("owner", "GET", "/users/me")).json()
    assert me["police_report_opt_in"] is False
    on = await call("owner", "PATCH", "/users/me", json={"police_report_opt_in": True})
    assert on.status_code == 200 and on.json()["police_report_opt_in"] is True
    assert (await call("owner", "GET", "/users/me")).json()["police_report_opt_in"] is True
    assert (await call("someone-else", "GET", "/users/me")).json()["police_report_opt_in"] is False
    # An explicit null changes nothing; other profile edits keep the switch.
    assert (await call("owner", "PATCH", "/users/me", json={"police_report_opt_in": None})).json()["police_report_opt_in"] is True
    assert (await call("owner", "PATCH", "/users/me", json={"city": "Haldia"})).json()["police_report_opt_in"] is True
    off = await call("owner", "PATCH", "/users/me", json={"police_report_opt_in": False})
    assert off.json()["police_report_opt_in"] is False


async def test_nearest_station_prefers_verified_and_follows_her(world):
    call, sessions, _ = world
    near_osm = await station(sessions, "Near OSM", 300, source="OSM")
    verified = await station(sessions, "Verified PS", 800, verified=True)
    await station(sessions, "Inactive", 100, verified=True, active=False)
    await station(sessions, "Far", 5000, verified=True)
    incident = (await create(call, str(uuid4()), {"is_test": True, "location": fix(0)})).json()["id"]
    row = await incident_police(sessions, incident)
    assert row["station"] == verified and abs(row["distance"] - 800) <= 5
    async with sessions.begin() as db:
        candidates = await police.nearest_stations(db, 0, 0)
    assert [c["name"] for c in candidates] == ["Near OSM", "Verified PS", "Far"]  # inactive never listed
    assert police.preferred([c for c in candidates if not c["verified"]])["id"] == candidates[0]["id"]
    # Under 500 m of movement: no recomputation. Past it: the new nearest.
    later = await station(sessions, "Later PS", 2100, verified=True)
    assert (await call("owner", "POST", f"/incidents/{incident}/location", json=fix(400, offset=1))).is_success
    assert (await incident_police(sessions, incident))["station"] == verified
    assert (await call("owner", "POST", f"/incidents/{incident}/location", json=fix(2000, offset=2))).is_success
    row = await incident_police(sessions, incident)
    assert row["station"] == later and abs(row["distance"] - 100) <= 5
    assert near_osm  # used above


async def test_unverified_station_is_labelled_in_the_ops_view(world):
    call, sessions, _ = world
    await station(sessions, "OSM only", 300, source="OSM", phone=None)
    incident = (await create(call, str(uuid4()), {"is_test": True, "location": fix(0)})).json()["id"]
    detail = (await call("ops-1", "GET", f"/admin/incidents/{incident}/detail")).json()
    assert detail["police_station"]["name"] == "OSM only" and detail["police_station"]["label"] == "Unverified (OSM)"
    assert detail["police_report"]["status"] == "SKIPPED" and detail["police_report"]["reason"] == "TEST_SOS"
    assert detail["police_report_opt_in"] is False


async def test_practice_sos_is_skipped_at_start_with_a_reason(world):
    call, sessions, _ = world
    incident = (await create(call, str(uuid4()), {"is_test": True, "location": fix(0), "client_build": "beta"})).json()["id"]
    row = await incident_police(sessions, incident)
    assert (row["status"], row["reason"], row["client_build"]) == ("SKIPPED", "TEST_SOS", "beta")
    async with sessions.begin() as db:
        event = await db.scalar(text("""SELECT metadata->>'reason' FROM incident_events WHERE incident_id = :id
            AND event_type = 'POLICE_REPORT_SKIPPED'"""), {"id": incident})
    assert event == "TEST_SOS"


class Recording:
    name = "recording"

    def __init__(self, sent=False):
        self.calls, self.sent = [], sent

    async def send(self, phone, message):
        self.calls.append((phone, message))
        return police.SendResult(self.sent, "OK" if self.sent else "NO_PROVIDER")


PASSING = dict(is_test=False, client_build="release", opt_in=True, flag=True, verified=True, phone="+91 3228 266 222", status="ACTIVE")


async def gate(world, **override):
    """An SOS where every condition passes except the overridden ones; returns (report row, sender)."""
    call, sessions, settings = world
    c = {**PASSING, **override}
    async with sessions.begin() as db:  # one open SOS per owner: close an earlier one from this test
        await db.execute(text("UPDATE incidents SET status = 'CLOSED', ended_at = now() WHERE status <> 'CLOSED'"))
    sid = await station(sessions, "Haldia PS", 600, verified=c["verified"], phone=c["phone"])
    incident = (await create(call, str(uuid4()), {"is_test": True, "location": fix(0)})).json()["id"]
    async with sessions.begin() as db:
        await db.execute(text("DELETE FROM police_reports"))
        await db.execute(text("DELETE FROM incident_events WHERE event_type LIKE 'POLICE_REPORT%'"))
        await db.execute(text("""UPDATE incidents SET is_test = :test, client_build = :build, police_report_opt_in = :opt_in,
            status = CAST(:status AS varchar), ended_at = CASE WHEN CAST(:status AS varchar) = 'CLOSED' THEN now() END, nearest_police_station_id = :sid,
            started_at = now() - interval '2 minutes' WHERE id = :id"""),
            {"id": incident, "test": c["is_test"], "build": c["client_build"], "opt_in": c["opt_in"], "status": c["status"], "sid": sid})
    settings.police_reporting_enabled = c["flag"]
    sender = Recording(override.get("sent", False))
    async with sessions.begin() as db:
        await police.evaluate_due(db, settings, sender)
    async with sessions.begin() as db:
        report = (await db.execute(text("SELECT status, reason, message_preview FROM police_reports WHERE incident_id = :id"),
                                   {"id": incident})).mappings().one()
        event = await db.scalar(text("""SELECT metadata->>'reason' FROM incident_events WHERE incident_id = :id
            AND event_type LIKE 'POLICE_REPORT%'"""), {"id": incident})
    return report, event, sender


@pytest.mark.parametrize("override, reason", [
    ({"is_test": True}, "TEST_SOS"),
    ({"client_build": "beta"}, "BETA"),
    ({"client_build": "debug"}, "BETA"),
    ({"client_build": None}, "BETA"),
    ({"opt_in": False}, "USER_OFF"),
    ({"flag": False}, "FLAG_OFF"),
    ({"verified": False}, "NO_VERIFIED_STATION"),
    ({"phone": None}, "NO_VERIFIED_STATION"),
    ({"status": "CLOSED"}, "SOS_ENDED"),
])
async def test_each_failed_condition_skips_with_its_reason(world, override, reason):
    report, event, sender = await gate(world, **override)
    assert (report["status"], report["reason"], event) == ("SKIPPED", reason, reason)
    assert sender.calls == [] and report["message_preview"] is None


async def test_user_off_wins_even_with_the_global_flag_on(world):
    report, _, sender = await gate(world, opt_in=False, flag=True)
    assert report["reason"] == "USER_OFF" and sender.calls == []


async def test_all_conditions_met_uses_the_sender_once(world):
    report, event, sender = await gate(world)
    assert len(sender.calls) == 1 and sender.calls[0][0] == "+91 3228 266 222"
    assert (report["status"], report["reason"], event) == ("SKIPPED", "NO_PROVIDER", "NO_PROVIDER")
    assert "MAITRI SOS" in report["message_preview"] and "maps.google.com" in report["message_preview"]
    sent, _, _ = await gate(world, sent=True)
    assert sent["status"] == "SENT"


async def test_only_the_noop_sender_exists(world):
    _, _, settings = world
    app = type("App", (), {"state": type("State", (), {})()})()
    for channel in ("none", "sms"):
        settings.police_report_channel = channel
        sender = police.sender_for(app, settings)
        assert isinstance(sender, police.NoopSender) and (await sender.send("100", "x")).sent is False


async def test_grace_period_and_old_incidents_are_respected(world):
    call, sessions, settings = world
    incident = (await create(call, str(uuid4()), {"is_test": True, "location": fix(0)})).json()["id"]
    async with sessions.begin() as db:
        await db.execute(text("DELETE FROM police_reports"))
        result = await police.evaluate_due(db, settings, Recording())
    assert result == {}  # started seconds ago: still in the grace period
    async with sessions.begin() as db:
        await db.execute(text("UPDATE incidents SET started_at = now() - interval '2 minutes', police_report_opt_in = NULL"))
        assert await police.evaluate_due(db, settings, Recording()) == {}  # created before this feature: never evaluated
    assert incident


async def test_station_directory_is_staff_only_and_audited(world):
    call, sessions, _ = world
    body = {"name": "Haldia Police Station", "phone": "03224 252 100", "lat": 22.06, "lng": 88.07, "district": "Purba Medinipur"}
    assert (await call("someone", "POST", "/admin/police-stations", json=body)).status_code == 403
    added = await call("admin-1", "POST", "/admin/police-stations", json=body)
    assert added.status_code == 201 and added.json()["source"] == "ADMIN" and added.json()["verified"] is False
    sid = added.json()["id"]
    assert (await call("ops-1", "PATCH", f"/admin/police-stations/{sid}", json={"verified": True, "phone": "100"})).json()["verified"]
    assert (await call("ops-1", "PATCH", f"/admin/police-stations/{sid}", json={"lat": 1.0})).status_code == 422
    assert (await call("ops-1", "PATCH", f"/admin/police-stations/{sid}", json={"phone": "call me"})).status_code == 422
    assert (await call("ops-1", "PATCH", f"/admin/police-stations/{sid}", json={"active": False})).json()["active"] is False
    assert [s["id"] for s in (await call("ops-1", "GET", "/admin/police-stations")).json()] == []
    assert [s["id"] for s in (await call("ops-1", "GET", "/admin/police-stations?include_inactive=true")).json()] == [sid]
    async with sessions.begin() as db:
        actions = (await db.execute(text("""SELECT action FROM admin_audit_log WHERE police_station_id = :id
            ORDER BY created_at, action"""), {"id": sid})).scalars().all()
    assert actions == ["POLICE_STATION_ADDED", "POLICE_STATION_UPDATED", "POLICE_STATION_VERIFIED", "POLICE_STATION_DEACTIVATED"]
