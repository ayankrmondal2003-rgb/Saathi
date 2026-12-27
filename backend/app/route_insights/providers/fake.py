"""Deterministic routes without any network call: for tests and for running Plan my route locally without a key.
The first route bends slightly; alternatives bend further to either side, so they are longer and slower."""
from app.route_insights.providers.base import (LatLng, Mode, ProviderResult, ProviderRoute, straight_line_m)
from app.route_insights.providers.ors import PROFILES, TWO_WHEELER_NOTICE

SPEED_M_S = {Mode.WALK: 1.3, Mode.TWO_WHEELER: 8.0, Mode.CAR: 9.0}
BENDS = (0.05, 0.25, -0.30)


class FakeProvider:
    name = "fake"
    attribution = "Simulated routes (no routing provider)"

    def __init__(self):
        self.calls = 0

    async def routes(self, origin: LatLng, destination: LatLng, mode: Mode) -> ProviderResult:
        self.calls += 1
        straight = straight_line_m(origin, destination)
        routes = []
        for bend in BENDS:
            # A three-segment line through a point pushed sideways by `bend` of the trip length.
            mid_lat = (origin.lat + destination.lat) / 2 - bend * (destination.lng - origin.lng)
            mid_lng = (origin.lng + destination.lng) / 2 + bend * (destination.lat - origin.lat)
            points = [(origin.lng, origin.lat), ((origin.lng + mid_lng) / 2, (origin.lat + mid_lat) / 2),
                      (mid_lng, mid_lat), ((mid_lng + destination.lng) / 2, (mid_lat + destination.lat) / 2),
                      (destination.lng, destination.lat)]
            distance = straight * (1.25 + abs(bend))
            routes.append(ProviderRoute(points, round(distance, 1), round(distance / SPEED_M_S[mode], 1)))
        return ProviderResult(routes, PROFILES[mode], [TWO_WHEELER_NOTICE] if mode == Mode.TWO_WHEELER else [])
