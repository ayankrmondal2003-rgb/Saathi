"""openrouteservice (HeiGIT) Directions V2, Standard plan.

Checked 27 Dec 2026 (account.heigit.org/info/plans, /info/tos, and the hosted API restrictions page):
- Standard plan, free: Directions 2,000 requests a day, 40 a minute. Over the limit ORS answers with an error, and
  repeated overuse can block the key, so the caller's caps (usage.py) stay below these.
- Alternative routes: up to 3, only for routes up to 100 km. We ask for them only when the straight-line distance is
  under ALTERNATIVES_MAX_STRAIGHT_M, and retry once without them if ORS says the request exceeds its limits.
- Results are CC-BY-SA 4.0; attribution "© openrouteservice by HeiGIT | Data from OpenStreetMap".
- The terms forbid sending personal data: the request carries two coordinate pairs and options only, from the server.
Two-wheeler: ORS has no motorcycle or scooter profile, so it uses driving-car with a notice.
"""
import logging

import httpx

from app.route_insights.providers.base import (LatLng, Mode, NoRoute, ProviderBusy, ProviderError, ProviderResult,
                                                ProviderRoute, ProviderTimeout, straight_line_m)

log = logging.getLogger("surakshanet.route_insights")

PROFILES = {Mode.WALK: "foot-walking", Mode.CAR: "driving-car", Mode.TWO_WHEELER: "driving-car"}
TWO_WHEELER_NOTICE = "Two-wheeler uses car roads for now."
ATTRIBUTION = "© openrouteservice by HeiGIT | Data from OpenStreetMap"
ALTERNATIVES = {"target_count": 3, "weight_factor": 1.4, "share_factor": 0.6}
ALTERNATIVES_MAX_STRAIGHT_M = 70_000  # ORS limit is 100 km of route; roads are longer than the straight line
NO_ROUTE_CODES = {2009, 2010}  # route not found; point not routable
LIMIT_CODE = 2004  # request exceeds the server's configured limits


class OrsProvider:
    name = "ors"
    attribution = ATTRIBUTION

    def __init__(self, api_key: str, base_url: str, timeout: float, client: httpx.AsyncClient | None = None):
        self._key = api_key
        self._base = base_url.rstrip("/")
        self._timeout = timeout
        self._client = client
        self.calls = 0  # ORS requests made, for the per-minute window

    async def routes(self, origin: LatLng, destination: LatLng, mode: Mode) -> ProviderResult:
        profile = PROFILES[mode]
        notices = [TWO_WHEELER_NOTICE] if mode == Mode.TWO_WHEELER else []
        body = {"coordinates": [[origin.lng, origin.lat], [destination.lng, destination.lat]],
                "instructions": False, "units": "m"}
        alternatives = straight_line_m(origin, destination) <= ALTERNATIVES_MAX_STRAIGHT_M
        if alternatives:
            body["alternative_routes"] = ALTERNATIVES
        try:
            data = await self._post(profile, body)
        except _LimitExceeded:
            if not alternatives:
                raise ProviderError("limit exceeded without alternatives") from None
            body.pop("alternative_routes")
            data = await self._post(profile, body)
        return ProviderResult(parse(data), profile, notices)

    async def _post(self, profile: str, body: dict) -> dict:
        url = f"{self._base}/v2/directions/{profile}/geojson"
        headers = {"Authorization": self._key, "Accept": "application/geo+json, application/json",
                   "Content-Type": "application/json"}
        self.calls += 1
        client = self._client or httpx.AsyncClient()
        try:
            response = await client.post(url, json=body, headers=headers, timeout=self._timeout)
        except httpx.TimeoutException:
            raise ProviderTimeout("timeout") from None
        except httpx.HTTPError:
            raise ProviderError("network") from None
        finally:
            if self._client is None:
                await client.aclose()
        code = _error_code(response)
        if response.status_code == 429:
            raise ProviderBusy("rate limited")
        if code in NO_ROUTE_CODES:
            raise NoRoute("no route")
        if code == LIMIT_CODE:
            raise _LimitExceeded()
        if response.status_code != 200:
            # Status and ORS error code only: never the body, which can echo the coordinates.
            log.warning("Route provider error: status=%s code=%s", response.status_code, code)
            raise ProviderError(f"status {response.status_code}")
        try:
            return response.json()
        except ValueError:
            raise ProviderError("malformed") from None


class _LimitExceeded(Exception):
    pass


def _error_code(response: httpx.Response) -> int | None:
    if response.status_code == 200:
        return None
    try:
        error = response.json().get("error")
        return int(error.get("code")) if isinstance(error, dict) else None
    except (ValueError, AttributeError, TypeError):
        return None


def parse(data) -> list[ProviderRoute]:
    """GeoJSON FeatureCollection → routes. Anything unexpected is a ProviderError, never a crash."""
    try:
        features = data["features"]
        if not isinstance(features, list):
            raise TypeError
        routes = []
        for feature in features:
            geometry = feature["geometry"]
            if geometry.get("type") != "LineString":
                raise TypeError
            coordinates = [(float(c[0]), float(c[1])) for c in geometry["coordinates"]]
            summary = feature.get("properties", {}).get("summary", {})
            distance, duration = float(summary.get("distance", 0)), float(summary.get("duration", 0))
            if len(coordinates) < 2 or distance <= 0 or duration <= 0:
                continue
            if not all(-180 <= x <= 180 and -90 <= y <= 90 for x, y in coordinates):
                raise ValueError
            routes.append(ProviderRoute(coordinates, distance, duration))
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        raise ProviderError("malformed") from None
    if not routes:
        raise NoRoute("no usable route")
    return routes
