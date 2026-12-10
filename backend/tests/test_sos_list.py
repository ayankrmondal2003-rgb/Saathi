"""The paged SOS history on /admin: ops only, filters (q, from/to, status, type), cursor pages without duplicates or
gaps, limit validation, open SOSes pinned, and the counts line. Plus the page's time formatting, run in node."""
import json
import os
import shutil
import subprocess
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import text

import tests.test_moving_geofence as geo
from app.admin_page import PAGE
from app.core import Identity
from tests.test_moving_geofence import create, fix, world  # noqa: F401  (world is a fixture)

pytestmark = pytest.mark.asyncio
NOW = datetime.now(timezone.utc)


@pytest.fixture(autouse=True)
def roles_by_name(monkeypatch):
    def make(uid, email, name, verified, *rest, **kw):
        return replace(Identity(uid, email, name, verified, *rest, **kw),
                       admin=uid.startswith(("admin", "both")), ops=uid.startswith(("ops", "both")))
    monkeypatch.setattr(geo, "Identity", make)


async def person(call, sessions, name, phone=None):
    await call(name, "GET", "/users/me")
    if phone:
        assert (await call(name, "PATCH", "/users/me", json={"phone_number": phone})).is_success
    async with sessions.begin() as db:
        return await db.scalar(text("SELECT id FROM users WHERE display_name = :n"), {"n": name})


async def ended(sessions, owner, started, minutes=4, test=True, escalated=False):
    async with sessions.begin() as db:
        incident = await db.scalar(text("""INSERT INTO incidents(victim_user_id, idempotency_key, request_hash, is_test,
                status, started_at, ended_at, close_reason)
            VALUES (:owner, :key, 'x', :test, 'CLOSED', CAST(:started AS timestamptz), CAST(:started AS timestamptz) + make_interval(mins => :minutes), 'RESOLVED')
            RETURNING id"""), {"owner": owner, "key": uuid4(), "test": test, "started": started, "minutes": minutes})
        if escalated:
            await db.execute(text("""INSERT INTO incident_events(incident_id, actor_user_id, event_type)
                VALUES (:id, NULL, 'OPS_ESCALATED')"""), {"id": incident})
        return str(incident)


def page(call, **params):
    query = "&".join(f"{k}={v}" for k, v in {"status": "ALL", **params}.items())
    return call("ops-1", "GET", "/admin/incidents?" + query)


def stamp(dt):
    return dt.isoformat().replace("+00:00", "Z")


async def test_paged_list_is_ops_only_and_validated(world):
    call, _, _ = world
    assert (await call("admin-1", "GET", "/admin/incidents?status=ALL")).status_code == 403
    assert (await page(call, limit=51)).status_code == 422
    assert (await page(call, limit=0)).status_code == 422
    assert (await page(call, cursor="not-a-cursor")).status_code == 400
    late, early = stamp(NOW), stamp(NOW - timedelta(days=2))
    assert (await page(call, **{"from": late, "to": early})).status_code == 422
    body = (await page(call)).json()
    assert body == {"items": [], "next_cursor": None, "pinned": [],
                    "summary": {"total": 0, "real": 0, "practice": 0, "escalated": 0, "active": 0}}


async def test_filters_search_range_status_type(world):
    call, sessions, _ = world
    asha = await person(call, sessions, "Asha Roy", "+91 98300 12345")
    ravi = await person(call, sessions, "Ravi Das")
    a1 = await ended(sessions, asha, NOW - timedelta(hours=3), test=False, escalated=True)
    a2 = await ended(sessions, asha, NOW - timedelta(days=40), test=True)
    r1 = await ended(sessions, ravi, NOW - timedelta(days=1), test=True)
    ids = lambda r: [i["id"] for i in r.json()["items"]]
    assert ids(await page(call)) == [a1, r1, a2]                       # newest first
    assert ids(await page(call, q="asha")) == [a1, a2]                 # name
    assert ids(await page(call, q="ASHA%20ROY@")) == [a1, a2]           # email (fixture: name@example.invalid)
    assert ids(await page(call, q="12345")) == [a1, a2]                # phone digits
    assert ids(await page(call, q="%25")) == []                        # a literal %, not a wildcard
    week = stamp(NOW - timedelta(days=7))
    assert ids(await page(call, **{"from": week})) == [a1, r1]
    assert ids(await page(call, **{"from": stamp(NOW - timedelta(days=45)), "to": stamp(NOW - timedelta(days=30))})) == [a2]
    assert ids(await page(call, status="ESCALATED")) == [a1]
    assert ids(await page(call, status="ENDED")) == [a1, r1, a2]
    assert ids(await page(call, type="real")) == [a1]
    assert ids(await page(call, type="test")) == [r1, a2]
    first = (await page(call, **{"from": week})).json()
    assert first["summary"] == {"total": 2, "real": 1, "practice": 1, "escalated": 1, "active": 0}
    row = next(i for i in first["items"] if i["id"] == a1)
    assert row["duration_seconds"] == 240 and row["display_name"] == "Asha Roy" and row["escalated"] is True


async def test_open_sos_is_pinned_on_the_first_page_only(world):
    call, sessions, _ = world
    owner = await person(call, sessions, "owner")
    old = await ended(sessions, owner, NOW - timedelta(days=3))
    live = (await create(call, str(uuid4()), {"is_test": True, "location": fix(0)})).json()["id"]
    body = (await page(call, q="nobody-matches", type="real")).json()
    assert [p["id"] for p in body["pinned"]] == [live] and body["items"] == []   # pinned whatever the filters
    body = (await page(call)).json()
    assert [i["id"] for i in body["items"]] == [old] and body["summary"]["active"] == 1
    assert body["summary"]["total"] == 2


async def test_cursor_pages_have_no_duplicates_or_gaps(world):
    call, sessions, _ = world
    owner = await person(call, sessions, "owner")
    made = [await ended(sessions, owner, NOW - timedelta(minutes=10 * i)) for i in range(60)]
    # Two SOSes at the very same moment still page correctly (ties broken by id).
    same = NOW - timedelta(days=5)
    made += [await ended(sessions, owner, same), await ended(sessions, owner, same)]
    seen, cursor, pages = [], None, 0
    while True:
        body = (await page(call, limit=25, **({"cursor": cursor} if cursor else {}))).json()
        assert len(body["items"]) <= 25
        seen += [i["id"] for i in body["items"]]
        pages += 1
        if cursor:
            assert body["pinned"] == []
        cursor = body["next_cursor"]
        if not cursor:
            break
    assert pages == 3 and len(seen) == len(set(seen)) == 62 and set(seen) == set(made)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's time formatting")
async def test_time_formatting_in_the_page():
    source = PAGE.split("/*TIME*/", 1)[1].split("/*END TIME*/", 1)[0]
    now = "new Date(2026, 11, 10, 18, 39, 0).getTime()"  # Thu 10 Dec 2026, 6:39 PM local
    script = source + f"""
const now = {now}, min = 60e3, hour = 36e5, day = 864e5;
console.log(JSON.stringify([
  relTime(now - 20e3, now), relTime(now - 12 * min, now), relTime(now - 3 * hour - 5 * min, now),
  relTime(now - 7 * day, now), relTime(now + 30e3, now), relTime(now - 10 * 24 * hour, now),
  dayLabel(now - 2 * hour, now), dayLabel(now - day, now), dayLabel(now - 2 * day, now), dayLabel(now - 400 * day, now),
  lasted(45), lasted(240), lasted(3900), lasted(7200), fullDate(now - 7 * day, true, now)]));"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30,
                         env={**os.environ, "TZ": "Asia/Kolkata"})
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [
        "just now", "12 min ago", "3 h ago", "Dec 3, 6:39 PM", "just now", "Nov 30, 6:39 PM",
        "Today", "Yesterday", "Tue, 8 Dec", "Wed, 5 Nov 2025",
        "45 s", "4 min", "1 h 5 min", "2 h", "Dec 3, 6:39:00 PM"]
