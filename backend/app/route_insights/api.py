"""Plan my route, Phase 0 (no incident data, nothing scored): up to three routes from the routing provider, each
with the safe places along it, and safe places in a map box. Behind ROUTE_INSIGHTS_ENABLED (off: every endpoint 404).

Privacy: the origin, destination and routes are used to answer one request and then dropped. They are never written
to the database or a log; the provider gets only the two points and the mode, from this server, with no identity.
No database connection is held while the provider is called.
"""
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.exc import SQLAlchemyError

from app.core import identity
from app.route_insights import places, usage
from app.route_insights.providers import (LatLng, Mode, NoRoute, ProviderBusy, ProviderError, ProviderTimeout,
                                          provider_for, straight_line_m)
from app.route_insights.schemas import RouteRequest

log = logging.getLogger("surakshanet.route_insights")

# India, generously (Andaman and Nicobar to Ladakh, Gujarat to Arunachal). Points outside are refused.
INDIA = {"s": 6.0, "w": 68.0, "n": 37.6, "e": 97.5}
MAX_STRAIGHT_M = {Mode.WALK: 25_000, Mode.TWO_WHEELER: 150_000, Mode.CAR: 150_000}
MIN_STRAIGHT_M = 30
MAX_BOX_DEGREES = 0.3  # about 33 km a side
MAX_ROUTES = 3
DUPLICATE_SHARE = 0.9
SAFE_PLACES_ATTRIBUTION = "Safe places: © OpenStreetMap contributors"
UNAVAILABLE = {"code": "PROVIDER_ERROR", "message": "Route planning isn't available right now. Try again later."}


def enabled(request: Request):
    if not request.app.state.settings.route_insights_enabled:
        raise HTTPException(404, "Not Found")


router = APIRouter(prefix="/api/route-insights", tags=["route insights"], dependencies=[Depends(enabled)])


def provider(request: Request):
    state = request.app.state
    if not hasattr(state, "route_provider"):
        state.route_provider = provider_for(state.settings)
    if state.route_provider is None:
        raise HTTPException(503, {"code": "ROUTE_NOT_CONFIGURED", "message": "Route planning isn't set up yet."})
    return state.route_provider


def gate(request: Request) -> usage.ProviderGate:
    state = request.app.state
    if not hasattr(state, "route_gate"):
        state.route_gate = usage.ProviderGate(state.settings.route_insights_per_minute)
    return state.route_gate


def in_india(lat: float, lng: float) -> bool:
    return INDIA["s"] <= lat <= INDIA["n"] and INDIA["w"] <= lng <= INDIA["e"]


def invalid(message: str):
    return HTTPException(400, {"code": "INVALID_POINTS", "message": message})


def distinct_routes(routes, limit: int = MAX_ROUTES):
    """Fastest first; drops a route when DUPLICATE_SHARE of its vertices are on a route already kept (alternatives
    from the same road graph share exact vertices on shared roads)."""
    kept, seen = [], []
    for route in sorted(routes, key=lambda r: r.duration_s):
        vertices = {(round(x, 5), round(y, 5)) for x, y in route.coordinates}
        if any(len(vertices & other) >= DUPLICATE_SHARE * len(vertices) for other in seen):
            continue
        kept.append(route)
        seen.append(vertices)
        if len(kept) == limit:
            break
    return kept


def counts(found):
    out = {"POLICE": 0, "HOSPITAL": 0, "PHARMACY": 0}
    for place in found:
        out[place["type"]] = out.get(place["type"], 0) + 1
    return out


@router.get("/status")
async def status(request: Request, who=Depends(identity), routing=Depends(provider)):
    """Whether Plan my route is on for this server (a 404 means off), the provider and the per-account limits."""
    settings = request.app.state.settings
    return {"enabled": True, "provider": routing.name, "attribution": [routing.attribution, SAFE_PLACES_ATTRIBUTION],
            "modes": [{"mode": m.value, "notice": "Two-wheeler uses car roads for now." if m == Mode.TWO_WHEELER else None}
                      for m in Mode],
            "limits": {"per_day": settings.route_insights_user_daily,
                       "min_gap_seconds": settings.route_insights_min_gap_seconds}}


@router.post("/routes")
async def plan_routes(body: RouteRequest, request: Request, response: Response, who=Depends(identity),
                      routing=Depends(provider)):
    """Up to 3 de-duplicated routes (GeoJSON LineString, distance, duration) with the safe places within
    ROUTE_INSIGHTS_SAFE_PLACE_RADIUS_M of each. Nothing about the trip is stored or logged."""
    settings = request.app.state.settings
    response.headers["Cache-Control"] = "no-store"
    origin, destination = LatLng(body.origin.lat, body.origin.lng), LatLng(body.destination.lat, body.destination.lng)
    if not (in_india(origin.lat, origin.lng) and in_india(destination.lat, destination.lng)):
        raise invalid("Plan my route works for places in India only.")
    straight = straight_line_m(origin, destination)
    if straight < MIN_STRAIGHT_M:
        raise invalid("Start and destination are the same place.")
    if straight > MAX_STRAIGHT_M[body.mode]:
        raise invalid("That trip is too long for this travel mode.")

    limiter = gate(request)
    limiter.check()
    await usage.take(request.app.state.sessions, who.uid, settings)
    before = getattr(routing, "calls", 0)
    try:
        result = await routing.routes(origin, destination, body.mode)
    except NoRoute:
        return {"provider": routing.name, "mode": body.mode.value, "routes": [], "region": {"status": "NONE"},
                "notices": ["No route found between these places."], "attribution": [routing.attribution]}
    except ProviderBusy:
        limiter.back_off()
        raise usage.busy()
    except ProviderTimeout:
        raise HTTPException(504, {"code": "PROVIDER_TIMEOUT", "message": "Route planning took too long. Try again."})
    except ProviderError:
        raise HTTPException(502, UNAVAILABLE)
    finally:
        limiter.record(max(1, getattr(routing, "calls", 0) - before))

    chosen = distinct_routes(result.routes)
    notices = list(result.notices)
    try:
        async with request.app.state.sessions.begin() as db:
            found = await places.along_routes(db, [r.coordinates for r in chosen],
                                              settings.route_insights_safe_place_radius_m)
    except (SQLAlchemyError, OSError):
        log.warning("Safe places unavailable for a route request")
        found = [({"type": "LineString", "coordinates": [[round(x, 5), round(y, 5)] for x, y in r.coordinates]}, None)
                 for r in chosen]
        notices.append("Safe places aren't available right now.")
    routes = []
    for index, (route, (geometry, near)) in enumerate(zip(chosen, found), start=1):
        routes.append({"id": f"r{index}", "labels": ["FASTEST"] if index == 1 else [],
                       "distance_m": round(route.distance_m), "duration_s": round(route.duration_s),
                       "mode": body.mode.value, "geometry": geometry, "safe_places": near,
                       "safe_place_counts": counts(near) if near is not None else None})
    if len(routes) == 1 and straight <= 70_000:
        notices.append("Only one route found.")
    return {"provider": routing.name, "mode": body.mode.value, "profile": result.profile, "routes": routes,
            # Phase 0 has no past-report data anywhere.
            "region": {"status": "NONE"},
            "notices": notices, "attribution": [routing.attribution, SAFE_PLACES_ATTRIBUTION]}


def parse_bbox(bbox: str):
    try:
        s, w, n, e = (float(v) for v in bbox.split(","))
    except ValueError:
        raise HTTPException(400, {"code": "INVALID_BBOX", "message": "bbox must be s,w,n,e"}) from None
    if not all(v == v and abs(v) != float("inf") for v in (s, w, n, e)) or not (s < n and w < e):
        raise HTTPException(400, {"code": "INVALID_BBOX", "message": "bbox must be s,w,n,e with s < n and w < e"})
    if n - s > MAX_BOX_DEGREES or e - w > MAX_BOX_DEGREES:
        raise HTTPException(400, {"code": "BBOX_TOO_LARGE", "message": "Zoom in to see safe places."})
    if not (in_india(s, w) and in_india(n, e)):
        raise HTTPException(400, {"code": "INVALID_BBOX", "message": "Safe places are available in India only."})
    return s, w, n, e


@router.get("/safe-places")
async def safe_places(request: Request, response: Response, bbox: str = Query(max_length=80),
                      who=Depends(identity)):
    """Police stations, hospitals and 24-hour pharmacies in a box of at most 0.3° a side, nearest the centre first,
    at most 200 (truncated says whether there were more)."""
    s, w, n, e = parse_bbox(bbox)
    try:
        async with request.app.state.sessions.begin() as db:
            found, truncated = await places.in_box(db, s, w, n, e)
    except (SQLAlchemyError, OSError):
        raise HTTPException(503, {"code": "SAFE_PLACES_UNAVAILABLE", "message": "Safe places aren't available right now."})
    response.headers["Cache-Control"] = "private, max-age=3600"
    return {"places": found, "truncated": truncated, "attribution": [SAFE_PLACES_ATTRIBUTION]}
