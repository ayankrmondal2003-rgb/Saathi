"""The routing-provider contract. A provider turns two points and a mode into up to three routes; it never sees who
asked (no account, token or device ID is sent) and must never log coordinates."""
from dataclasses import dataclass, field
from enum import Enum
from math import asin, cos, radians, sin, sqrt
from typing import Protocol


class Mode(str, Enum):
    WALK = "WALK"
    TWO_WHEELER = "TWO_WHEELER"
    CAR = "CAR"


@dataclass(frozen=True)
class LatLng:
    lat: float
    lng: float


@dataclass(frozen=True)
class ProviderRoute:
    coordinates: list[tuple[float, float]]  # (lng, lat), GeoJSON order
    distance_m: float
    duration_s: float


@dataclass(frozen=True)
class ProviderResult:
    routes: list[ProviderRoute]
    profile: str
    notices: list[str] = field(default_factory=list)


class ProviderFailure(Exception):
    """Base for provider problems. Messages carry no coordinates."""


class NoRoute(ProviderFailure):
    """The provider found no route (for example, a point far from any road or path)."""


class ProviderTimeout(ProviderFailure):
    pass


class ProviderBusy(ProviderFailure):
    """The provider's own rate limit (HTTP 429) or quota was hit."""


class ProviderError(ProviderFailure):
    """Anything else: bad key, server error, malformed response."""


class RoutingProvider(Protocol):
    name: str
    attribution: str

    async def routes(self, origin: LatLng, destination: LatLng, mode: Mode) -> ProviderResult: ...


def straight_line_m(a: LatLng, b: LatLng) -> float:
    """Great-circle distance in metres (haversine)."""
    p1, p2 = radians(a.lat), radians(b.lat)
    dp, dl = p2 - p1, radians(b.lng - a.lng)
    h = sin(dp / 2) ** 2 + cos(p1) * cos(p2) * sin(dl / 2) ** 2
    return 2 * 6371008.8 * asin(min(1.0, sqrt(h)))
