"""Safe places (police stations, hospitals, 24-hour pharmacies) from the safe_places_all view, found with the GIST
indexes on police_stations and safe_places. Route lines are passed as query parameters and never stored."""
import json

from sqlalchemy import text

PER_ROUTE = 30
BBOX_LIMIT = 200
SIMPLIFY_DEGREES = 0.00003  # about 3 m: drops redundant vertices before the line goes back to the phone

ALONG_ROUTES = text("""
WITH r AS (
    SELECT ord, ST_SetSRID(ST_GeomFromGeoJSON(g), 4326) AS geom
      FROM unnest(CAST(:lines AS text[])) WITH ORDINALITY AS t(g, ord)
)
SELECT r.ord, ST_AsGeoJSON(ST_Simplify(r.geom, :tolerance), 5) AS line,
       COALESCE((SELECT json_agg(s ORDER BY s.position) FROM (
           SELECT p.id::text AS id, p.type, p.name, p.phone, p.open_24h,
                  round(ST_Y(p.location::geometry)::numeric, 5)::float AS lat,
                  round(ST_X(p.location::geometry)::numeric, 5)::float AS lng,
                  round(ST_Distance(p.location, r.geom::geography))::int AS distance_m,
                  ST_LineLocatePoint(r.geom, p.location::geometry) AS position
             FROM safe_places_all p
            WHERE ST_DWithin(p.location, r.geom::geography, :radius)
            ORDER BY position LIMIT :per_route) s), '[]'::json) AS places
  FROM r ORDER BY r.ord""")

IN_BOX = text("""
SELECT p.id::text AS id, p.type, p.name, p.phone, p.open_24h,
       round(ST_Y(p.location::geometry)::numeric, 5)::float AS lat,
       round(ST_X(p.location::geometry)::numeric, 5)::float AS lng
  FROM safe_places_all p
 WHERE p.location && ST_MakeEnvelope(:w, :s, :e, :n, 4326)::geography
   AND ST_Intersects(p.location::geometry, ST_MakeEnvelope(:w, :s, :e, :n, 4326))
 ORDER BY p.location <-> ST_SetSRID(ST_MakePoint((:w + :e) / 2, (:s + :n) / 2), 4326)::geography
 LIMIT :limit""")


async def along_routes(db, lines: list[list[tuple[float, float]]], radius_m: int):
    """For each route (lng, lat lists, in order): its simplified GeoJSON line and the safe places within radius_m,
    in the order they are passed. Returns [(geometry dict, places list)]."""
    payload = [json.dumps({"type": "LineString", "coordinates": line}) for line in lines]
    rows = (await db.execute(ALONG_ROUTES, {"lines": payload, "radius": radius_m, "per_route": PER_ROUTE,
                                            "tolerance": SIMPLIFY_DEGREES})).mappings().all()
    out = []
    for row in rows:
        places = row["places"] if isinstance(row["places"], list) else json.loads(row["places"])
        for place in places:
            place.pop("position", None)
        out.append((json.loads(row["line"]), places))
    return out


async def in_box(db, s: float, w: float, n: float, e: float, limit: int = BBOX_LIMIT):
    rows = (await db.execute(IN_BOX, {"s": s, "w": w, "n": n, "e": e, "limit": limit + 1})).mappings().all()
    return [dict(r) for r in rows[:limit]], len(rows) > limit
