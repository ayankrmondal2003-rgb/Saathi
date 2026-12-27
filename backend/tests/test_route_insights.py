"""Plan my route, Phase 0: the openrouteservice adapter (mocked HTTP), de-duplication, limits and caps, bbox checks,
safe places along routes and in a box, the feature flag (off = 404), and that no coordinates reach logs or storage."""
import json
import logging

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text

from app import telemetry
from app.maintenance import cleanup
from app.route_insights import api as ri, usage
from app.route_insights.providers import (FakeProvider, LatLng, Mode, NoRoute, ProviderBusy, ProviderError,
                                          ProviderResult, ProviderRoute, ProviderTimeout)
from app.route_insights.providers.ors import OrsProvider, parse
from tests.test_moving_geofence import world  # noqa: F401  (fixture)

# Contai, Purba Medinipur, to a point ~2.4 km south-east: inside India, short enough for every mode.
A = {"lat": 21.77812, "lng": 87.75191}
B = {"lat": 21.76201, "lng": 87.76844}
SECRET_DIGITS = ("21.778", "87.751", "21.762", "87.768")


def feature(coords, distance=2400.0, duration=1800.0):
    return {"type": "Feature", "geometry": {"type": "LineString", "coordinates": coords},
            "properties": {"summary": {"distance": distance, "duration": duration}}}


LINE = [[87.75191, 21.77812], [87.7600, 21.7700], [87.76844, 21.76201]]
ALT = [[87.75191, 21.77812], [87.7550, 21.7650], [87.76844, 21.76201]]


def ors(handler):
    calls = []

    def wrapped(request: httpx.Request):
        calls.append(request)
        return handler(request)
    client = httpx.AsyncClient(transport=httpx.MockTransport(wrapped))
    return OrsProvider("test-key", "https://ors.example/openrouteservice", 8, client), calls


# ---- openrouteservice adapter ----------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_ors_one_route_request_shape_and_profile():
    provider, calls = ors(lambda r: httpx.Response(200, json={"features": [feature(LINE)]}))
    result = await provider.routes(LatLng(**A), LatLng(**B), Mode.WALK)
    assert [r.distance_m for r in result.routes] == [2400.0] and result.profile == "foot-walking"
    assert result.notices == []
    request = calls[0]
    assert request.url.path == "/openrouteservice/v2/directions/foot-walking/geojson"
    assert request.headers["Authorization"] == "test-key"
    body = json.loads(request.content)
    # Only the two points and options: nothing about who asked.
    assert set(body) == {"coordinates", "instructions", "units", "alternative_routes"}
    assert body["coordinates"] == [[A["lng"], A["lat"]], [B["lng"], B["lat"]]]
    assert body["alternative_routes"] == {"target_count": 3, "weight_factor": 1.4, "share_factor": 0.6}


@pytest.mark.asyncio
async def test_ors_two_wheeler_uses_car_roads_with_a_notice_and_never_google():
    provider, calls = ors(lambda r: httpx.Response(200, json={"features": [feature(LINE), feature(ALT, 2600, 1900)]}))
    result = await provider.routes(LatLng(**A), LatLng(**B), Mode.TWO_WHEELER)
    assert result.profile == "driving-car" and result.notices == ["Two-wheeler uses car roads for now."]
    assert len(result.routes) == 2 and all(c.url.host == "ors.example" for c in calls)


@pytest.mark.asyncio
async def test_ors_long_trips_ask_for_one_route_only():
    provider, calls = ors(lambda r: httpx.Response(200, json={"features": [feature(LINE)]}))
    await provider.routes(LatLng(22.57, 88.36), LatLng(21.78, 87.75), Mode.CAR)  # Kolkata to Contai, ~110 km
    assert "alternative_routes" not in json.loads(calls[0].content)


@pytest.mark.asyncio
async def test_ors_retries_without_alternatives_when_over_its_limits():
    def handler(request):
        if "alternative_routes" in json.loads(request.content):
            return httpx.Response(400, json={"error": {"code": 2004, "message": "limits"}})
        return httpx.Response(200, json={"features": [feature(LINE)]})
    provider, calls = ors(handler)
    result = await provider.routes(LatLng(**A), LatLng(**B), Mode.CAR)
    assert len(calls) == 2 and len(result.routes) == 1 and provider.calls == 2


@pytest.mark.parametrize("status, payload, error", [
    (404, {"error": {"code": 2009, "message": "Route could not be found"}}, NoRoute),
    (404, {"error": {"code": 2010, "message": "Could not find routable point"}}, NoRoute),
    (200, {"features": []}, NoRoute),
    (429, {"error": "Rate limit exceeded"}, ProviderBusy),
    (403, {"error": "Access to this API has been disallowed"}, ProviderError),
    (500, {"error": {"code": 2099}}, ProviderError),
    (200, {"features": [{"geometry": {"type": "Point", "coordinates": [1, 2]}}]}, ProviderError),
    (200, {"features": [{"geometry": {"type": "LineString", "coordinates": [[999, 1], [2, 3]]},
                         "properties": {"summary": {"distance": 5, "duration": 5}}}]}, ProviderError),
    (200, {"type": "FeatureCollection"}, ProviderError),
])
@pytest.mark.asyncio
async def test_ors_failures_are_typed(status, payload, error):
    provider, _ = ors(lambda r: httpx.Response(status, json=payload))
    with pytest.raises(error):
        await provider.routes(LatLng(**A), LatLng(**B), Mode.WALK)


@pytest.mark.asyncio
async def test_ors_timeout_and_malformed_json():
    def slow(request):
        raise httpx.ReadTimeout("slow", request=request)
    provider, _ = ors(slow)
    with pytest.raises(ProviderTimeout):
        await provider.routes(LatLng(**A), LatLng(**B), Mode.WALK)
    provider, _ = ors(lambda r: httpx.Response(200, content=b"<html>not json"))
    with pytest.raises(ProviderError):
        await provider.routes(LatLng(**A), LatLng(**B), Mode.WALK)


@pytest.mark.asyncio
async def test_ors_errors_never_log_the_request(caplog):
    caplog.set_level(logging.DEBUG)
    provider, _ = ors(lambda r: httpx.Response(500, json={"error": {"code": 2099, "message": f"bad {A}"}}))
    with pytest.raises(ProviderError):
        await provider.routes(LatLng(**A), LatLng(**B), Mode.WALK)
    assert not any(d in caplog.text for d in SECRET_DIGITS)


def test_parse_skips_empty_routes_but_keeps_good_ones():
    routes = parse({"features": [feature([[1, 1], [1, 1]], 0, 0), feature(LINE)]})
    assert len(routes) == 1


# ---- Pure helpers ----------------------------------------------------------------------------------------------

def route(coords, duration):
    return ProviderRoute([tuple(c) for c in coords], 1000, duration)


def test_distinct_routes_drops_near_duplicates_and_sorts_fastest_first():
    base = [[87.75 + i / 1000, 21.77] for i in range(20)]
    copy = base[:19] + [[87.9, 21.9]]  # 95% the same vertices
    other = [[87.75 + i / 1000, 21.78] for i in range(20)]
    kept = ri.distinct_routes([route(copy, 700), route(base, 600), route(other, 800), route(other, 900)])
    assert [r.duration_s for r in kept] == [600, 800]


def test_distinct_routes_keeps_at_most_three():
    lines = [[[87.75 + i / 1000, 21.77 + k / 100] for i in range(5)] for k in range(5)]
    assert len(ri.distinct_routes([route(line, 100 + k) for k, line in enumerate(lines)])) == 3


@pytest.mark.parametrize("bbox, code", [
    ("22.0,88.0,22.1", "INVALID_BBOX"), ("a,b,c,d", "INVALID_BBOX"), ("22.1,88.0,22.0,88.1", "INVALID_BBOX"),
    ("22.0,88.1,22.1,88.0", "INVALID_BBOX"), ("nan,88.0,22.1,88.1", "INVALID_BBOX"),
    ("51.4,-0.2,51.5,-0.1", "INVALID_BBOX"), ("22.0,88.0,22.5,88.1", "BBOX_TOO_LARGE"),
    ("22.0,88.0,22.1,88.4", "BBOX_TOO_LARGE"),
])
def test_bbox_validation(bbox, code):
    with pytest.raises(Exception) as caught:
        ri.parse_bbox(bbox)
    assert caught.value.status_code == 400 and caught.value.detail["code"] == code


def test_bbox_accepts_a_small_box_in_india():
    assert ri.parse_bbox("22.0,88.0,22.2,88.2") == (22.0, 88.0, 22.2, 88.2)


def test_provider_gate_per_minute_and_back_off():
    now = [1000.0]
    gate = usage.ProviderGate(2, clock=lambda: now[0])
    gate.check(); gate.record()
    gate.check(); gate.record()
    with pytest.raises(Exception) as caught:
        gate.check()
    assert caught.value.status_code == 429 and caught.value.detail["code"] == "ROUTE_BUSY"
    now[0] += 61
    gate.check()
    gate.back_off()
    with pytest.raises(Exception):
        gate.check()
    now[0] += usage.BACKOFF_SECONDS + 1
    gate.check()


def test_sentry_drops_bodies_and_query_strings_of_route_requests():
    event = {"request": {"method": "GET", "url": "https://api.example/api/route-insights/safe-places?bbox=21.7,87.7,21.8,87.8",
                         "data": {"origin": A, "destination": B}, "query_string": "bbox=21.7,87.7,21.8,87.8"},
             "message": f"failed at {A['lat']}, {A['lng']}"}
    scrubbed = telemetry.scrub(event)
    assert scrubbed["request"] == {"method": "GET", "url": "https://api.example/api/route-insights/safe-places"}
    assert not any(d in json.dumps(scrubbed) for d in SECRET_DIGITS)


# ---- API (isolated PostGIS) ------------------------------------------------------------------------------------

class Stub:
    """A provider that returns what the test says, or raises it."""
    name = "stub"
    attribution = "stub"

    def __init__(self, outcome):
        self.outcome = outcome
        self.calls = 0

    async def routes(self, origin, destination, mode):
        self.calls += 1
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


@pytest_asyncio.fixture
async def on(world, monkeypatch):
    call, sessions, settings = world
    settings.route_insights_enabled = True
    settings.route_insights_min_gap_seconds = 0
    chosen = {"provider": FakeProvider()}
    monkeypatch.setattr(ri, "provider_for", lambda s: chosen["provider"])
    return call, sessions, settings, chosen


async def user(call, name="owner"):
    assert (await call(name, "GET", "/users/me")).status_code == 200


async def add_place(sessions, table, lat, lng, name="Place", kind="HOSPITAL", active=True):
    async with sessions.begin() as db:
        if table == "police_stations":
            await db.execute(text("""INSERT INTO police_stations(name, phone, location, source, active)
                VALUES (:name, '100', ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, 'OSM', :active)"""),
                {"name": name, "lat": lat, "lng": lng, "active": active})
        else:
            await db.execute(text("""INSERT INTO safe_places(type, name, location, open_24h)
                VALUES (:kind, :name, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, :open)"""),
                {"name": name, "lat": lat, "lng": lng, "kind": kind, "open": kind == "PHARMACY"})



@pytest.mark.asyncio
async def test_flag_off_every_endpoint_is_404(world):
    call, _, settings = world
    assert settings.route_insights_enabled is False
    for method, path, kwargs in [("GET", "/route-insights/status", {}),
                                 ("POST", "/route-insights/routes", {"json": {"origin": A, "destination": B, "mode": "WALK"}}),
                                 ("GET", "/route-insights/safe-places?bbox=21.7,87.7,21.8,87.8", {}),
                                 ("POST", "/route-insights/routes", {"json": {"bad": 1}})]:
        response = await call("owner", method, path, **kwargs)
        assert response.status_code == 404 and response.json() == {"detail": "Not Found"}


@pytest.mark.asyncio
async def test_status(on):
    call, _, _, _ = on
    status = (await call("owner", "GET", "/route-insights/status")).json()
    assert status["enabled"] and status["provider"] == "fake"
    assert {m["mode"] for m in status["modes"]} == {"WALK", "TWO_WHEELER", "CAR"}


@pytest.mark.asyncio
async def test_without_a_key_routes_say_not_set_up(world, monkeypatch):
    call, _, settings = world
    settings.route_insights_enabled = True
    settings.route_provider = "ors"
    settings.ors_api_key = None
    response = await call("owner", "POST", "/route-insights/routes", json={"origin": A, "destination": B, "mode": "WALK"})
    assert response.status_code == 503 and response.json()["detail"]["code"] == "ROUTE_NOT_CONFIGURED"


@pytest.mark.asyncio
async def test_routes_with_safe_places_along_each(on, caplog):
    caplog.set_level(logging.DEBUG)
    call, sessions, settings, chosen = on
    await user(call)
    # The fake's first route bends a little; put places beside it, one far away, one inactive police station.
    await add_place(sessions, "police_stations", 21.7700, 87.7605, "Contai PS")
    await add_place(sessions, "police_stations", 21.7701, 87.7606, "Closed PS", active=False)
    await add_place(sessions, "safe_places", 21.7745, 87.7560, "District Hospital")
    await add_place(sessions, "safe_places", 21.9000, 87.9000, "Far Hospital")
    response = await call("owner", "POST", "/route-insights/routes", json={"origin": A, "destination": B, "mode": "TWO_WHEELER"})
    assert response.status_code == 200, response.text
    assert response.headers["Cache-Control"] == "no-store"
    body = response.json()
    assert body["provider"] == "fake" and body["profile"] == "driving-car" and body["region"] == {"status": "NONE"}
    assert "Two-wheeler uses car roads for now." in body["notices"]
    assert len(body["routes"]) == 3 and body["routes"][0]["labels"] == ["FASTEST"]
    durations = [r["duration_s"] for r in body["routes"]]
    assert durations == sorted(durations)
    first = body["routes"][0]
    assert first["geometry"]["type"] == "LineString" and first["geometry"]["coordinates"][0] == [A["lng"], A["lat"]]
    names = [p["name"] for p in first["safe_places"]]
    assert "Contai PS" in names and "District Hospital" in names
    assert "Closed PS" not in names and "Far Hospital" not in names
    assert all(p["distance_m"] <= settings.route_insights_safe_place_radius_m for p in first["safe_places"])
    assert first["safe_place_counts"]["POLICE"] >= 1 and first["safe_place_counts"]["HOSPITAL"] >= 1
    assert "© OpenStreetMap contributors" in " ".join(body["attribution"])
    # Nothing about the trip is stored: the only new row is a count, and no log line holds the coordinates.
    async with sessions.begin() as db:
        columns = set((await db.execute(text("SELECT * FROM route_insights_usage LIMIT 0"))).keys())
        rows = (await db.execute(text("SELECT count, user_id IS NULL AS server FROM route_insights_usage ORDER BY 2"))).all()
    assert columns == {"day", "user_id", "count", "last_at"}
    assert rows == [(1, False), (1, True)]
    assert not any(d in caplog.text for d in SECRET_DIGITS)


@pytest.mark.asyncio
async def test_invalid_points(on):
    call, _, _, chosen = on
    await user(call)
    cases = [({"lat": 51.5, "lng": -0.12}, B, "WALK"), (A, A, "WALK"),
             (A, {"lat": 22.57, "lng": 88.36}, "WALK")]  # Contai to Kolkata on foot: too far
    for origin, destination, mode in cases:
        response = await call("owner", "POST", "/route-insights/routes", json={"origin": origin, "destination": destination, "mode": mode})
        assert response.status_code == 400 and response.json()["detail"]["code"] == "INVALID_POINTS"
    assert (await call("owner", "POST", "/route-insights/routes", json={"origin": A, "destination": B, "mode": "BUS"})).status_code == 422
    assert (await call("owner", "POST", "/route-insights/routes", json={"origin": A, "destination": B, "mode": "WALK", "user": "x"})).status_code == 422
    assert chosen["provider"].calls == 0


@pytest.mark.asyncio
async def test_per_user_gap_and_daily_limit(on):
    call, sessions, settings, _ = on
    await user(call)
    settings.route_insights_min_gap_seconds = 30
    trip = {"origin": A, "destination": B, "mode": "WALK"}
    assert (await call("owner", "POST", "/route-insights/routes", json=trip)).status_code == 200
    wait = await call("owner", "POST", "/route-insights/routes", json=trip)
    assert wait.status_code == 429 and wait.json()["detail"]["code"] == "ROUTE_WAIT" and "Retry-After" in wait.headers
    settings.route_insights_min_gap_seconds = 0
    settings.route_insights_user_daily = 2
    assert (await call("owner", "POST", "/route-insights/routes", json=trip)).status_code == 200
    limit = await call("owner", "POST", "/route-insights/routes", json=trip)
    assert limit.status_code == 429 and limit.json()["detail"]["code"] == "ROUTE_LIMIT"
    # Someone else still can.
    await user(call, "friend")
    assert (await call("friend", "POST", "/route-insights/routes", json=trip)).status_code == 200


@pytest.mark.asyncio
async def test_server_daily_cap_is_friendly_and_counts_nothing_extra(on):
    call, sessions, settings, chosen = on
    settings.route_insights_daily_cap = 1
    await user(call)
    await user(call, "friend")
    trip = {"origin": A, "destination": B, "mode": "CAR"}
    assert (await call("owner", "POST", "/route-insights/routes", json=trip)).status_code == 200
    busy = await call("friend", "POST", "/route-insights/routes", json=trip)
    assert busy.status_code == 429
    assert busy.json()["detail"] == {"code": "ROUTE_BUSY", "message": "Route planning is busy, try again later."}
    assert chosen["provider"].calls == 1
    async with sessions.begin() as db:
        friend = await db.scalar(text("""SELECT count(*) FROM route_insights_usage u JOIN users s ON s.id = u.user_id
            WHERE s.firebase_uid = 'friend'"""))
    assert friend == 0  # the friend's count was rolled back with the refused request


@pytest.mark.asyncio
async def test_per_minute_window_and_provider_back_off(on):
    call, _, settings, chosen = on
    settings.route_insights_per_minute = 1
    await user(call)
    trip = {"origin": A, "destination": B, "mode": "WALK"}
    assert (await call("owner", "POST", "/route-insights/routes", json=trip)).status_code == 200
    second = await call("owner", "POST", "/route-insights/routes", json=trip)
    assert second.status_code == 429 and second.json()["detail"]["code"] == "ROUTE_BUSY"
    assert chosen["provider"].calls == 1


@pytest.mark.parametrize("outcome, status, code", [
    (ProviderBusy("x"), 429, "ROUTE_BUSY"),
    (ProviderTimeout("x"), 504, "PROVIDER_TIMEOUT"),
    (ProviderError("x"), 502, "PROVIDER_ERROR"),
])
@pytest.mark.asyncio
async def test_provider_failures(on, outcome, status, code):
    call, _, _, chosen = on
    chosen["provider"] = Stub(outcome)
    await user(call)
    response = await call("owner", "POST", "/route-insights/routes", json={"origin": A, "destination": B, "mode": "WALK"})
    assert response.status_code == status and response.json()["detail"]["code"] == code
    if code == "ROUTE_BUSY":  # backed off: the next request doesn't reach the provider
        again = await call("owner", "POST", "/route-insights/routes", json={"origin": A, "destination": B, "mode": "WALK"})
        assert again.status_code == 429 and chosen["provider"].calls == 1


@pytest.mark.asyncio
async def test_no_route_is_an_empty_answer(on):
    call, _, _, chosen = on
    chosen["provider"] = Stub(NoRoute("x"))
    await user(call)
    body = (await call("owner", "POST", "/route-insights/routes", json={"origin": A, "destination": B, "mode": "WALK"})).json()
    assert body["routes"] == [] and body["notices"] == ["No route found between these places."]


@pytest.mark.asyncio
async def test_duplicate_alternatives_are_removed(on):
    call, _, _, chosen = on
    chosen["provider"] = Stub(ProviderResult([route(LINE, 900), route(LINE, 950), route(ALT, 1000)], "foot-walking"))
    await user(call)
    body = (await call("owner", "POST", "/route-insights/routes", json={"origin": A, "destination": B, "mode": "WALK"})).json()
    assert [r["duration_s"] for r in body["routes"]] == [900, 1000]


@pytest.mark.asyncio
async def test_safe_places_in_a_box(on):
    call, sessions, _, _ = on
    await add_place(sessions, "police_stations", 21.775, 87.755, "Inside PS")
    await add_place(sessions, "safe_places", 21.776, 87.756, "Inside pharmacy", kind="PHARMACY")
    await add_place(sessions, "safe_places", 21.95, 87.95, "Outside hospital")
    response = await call("owner", "GET", "/route-insights/safe-places?bbox=21.7,87.7,21.8,87.8")
    assert response.status_code == 200 and response.headers["Cache-Control"] == "private, max-age=3600"
    body = response.json()
    assert {p["name"] for p in body["places"]} == {"Inside PS", "Inside pharmacy"}
    assert body["truncated"] is False
    pharmacy = next(p for p in body["places"] if p["type"] == "PHARMACY")
    assert pharmacy["open_24h"] is True and pharmacy["lat"] == 21.776
    bad = await call("owner", "GET", "/route-insights/safe-places?bbox=21.0,87.0,22.0,88.0")
    assert bad.status_code == 400 and bad.json()["detail"]["code"] == "BBOX_TOO_LARGE"


@pytest.mark.asyncio
async def test_safe_places_are_capped(on):
    call, sessions, _, _ = on
    async with sessions.begin() as db:
        await db.execute(text("""INSERT INTO safe_places(type, name, location)
            SELECT 'HOSPITAL', 'H' || i, ST_SetSRID(ST_MakePoint(87.75 + i * 0.0001, 21.75), 4326)::geography
              FROM generate_series(1, 205) i"""))
    body = (await call("owner", "GET", "/route-insights/safe-places?bbox=21.7,87.7,21.8,87.8")).json()
    assert len(body["places"]) == 200 and body["truncated"] is True


@pytest.mark.asyncio
async def test_usage_rows_are_deleted_after_a_week(on):
    call, sessions, settings, _ = on
    await user(call)
    async with sessions.begin() as db:
        uid = await db.scalar(text("SELECT id FROM users WHERE firebase_uid = 'owner'"))
        await db.execute(text("""INSERT INTO route_insights_usage(day, user_id, count) VALUES
            ((now() AT TIME ZONE 'UTC')::date - 8, :u, 3), ((now() AT TIME ZONE 'UTC')::date - 8, NULL, 9),
            ((now() AT TIME ZONE 'UTC')::date - 1, :u, 2)"""), {"u": uid})
    async with sessions.begin() as db:
        await cleanup(db, settings)
    async with sessions.begin() as db:
        left = (await db.execute(text("SELECT count FROM route_insights_usage"))).scalars().all()
    assert left == [2]


@pytest.mark.asyncio
async def test_account_deletion_removes_usage_rows(on):
    call, sessions, _, _ = on
    await user(call)
    assert (await call("owner", "POST", "/route-insights/routes", json={"origin": A, "destination": B, "mode": "WALK"})).status_code == 200
    async with sessions.begin() as db:
        await db.execute(text("DELETE FROM users WHERE firebase_uid = 'owner'"))
        left = (await db.execute(text("SELECT user_id IS NULL FROM route_insights_usage"))).scalars().all()
    assert left == [True]  # only the server-wide count remains
