from pydantic import Field

from app.route_insights.providers import Mode
from app.schemas import Input


class Point(Input):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class RouteRequest(Input):
    origin: Point
    destination: Point
    mode: Mode
