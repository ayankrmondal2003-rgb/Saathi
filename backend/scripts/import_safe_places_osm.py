"""Import safe places from OpenStreetMap, one Indian state at a time: police stations (into police_stations, like
import_police_osm.py), hospitals and 24-hour pharmacies (into safe_places). Run by hand, never at runtime.

    cd backend
    .venv\\Scripts\\python.exe scripts\\import_safe_places_osm.py --state WB --dry-run   # counts and estimated size
    .venv\\Scripts\\python.exe scripts\\import_safe_places_osm.py --state WB             # import West Bengal
    .venv\\Scripts\\python.exe scripts\\import_safe_places_osm.py --all                  # every state, resumable

Polite to the shared, free Overpass service (https://wiki.openstreetmap.org/wiki/Overpass_API): one request per
state, at least --pause seconds (default 60, minimum 30) between states, a back-off on 429 or 504, a generic
User-Agent with no personal details, and each answer cached in backend/.osm_import/ for 7 days so a dry run followed
by an import asks only once. --all records finished states in backend/.osm_import/progress.json and skips them on
the next run (--restart forgets them).

Licence: OpenStreetMap data is ODbL 1.0; every row records licence 'ODbL-1.0' and the app shows
"© OpenStreetMap contributors". Duplicates are skipped: the same osm_id, or the same kind of place with the same name
within 50 m (OSM often maps one hospital as a point and a building). Police stations that an admin verified or
edited are never overwritten (the rule from import_police_osm.py), and an OSM station within 50 m of one an admin
added is skipped.

Uses DATABASE_URL, like the API.
"""
import argparse
import asyncio
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from math import cos, radians, sqrt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

OVERPASS = "https://overpass-api.de/api/interpreter"
USER_AGENT = "Maitri-safe-places-import/1.0 (manual import, one request per state)"
CACHE = Path(__file__).resolve().parents[1] / ".osm_import"
CACHE_DAYS = 7
NEAR_M = 50
# Bytes per row including its share of the GIST and unique indexes; replaced by real sizes after an import.
EST_BYTES = {"POLICE": 400, "HOSPITAL": 350, "PHARMACY": 350}

STATES = {  # ISO 3166-2:IN codes, as tagged on OSM state boundaries
    "AN": "Andaman and Nicobar Islands", "AP": "Andhra Pradesh", "AR": "Arunachal Pradesh", "AS": "Assam",
    "BR": "Bihar", "CH": "Chandigarh", "CG": "Chhattisgarh", "DH": "Dadra and Nagar Haveli and Daman and Diu",
    "DL": "Delhi", "GA": "Goa", "GJ": "Gujarat", "HR": "Haryana", "HP": "Himachal Pradesh",
    "JK": "Jammu and Kashmir", "JH": "Jharkhand", "KA": "Karnataka", "KL": "Kerala", "LA": "Ladakh",
    "LD": "Lakshadweep", "MP": "Madhya Pradesh", "MH": "Maharashtra", "MN": "Manipur", "ML": "Meghalaya",
    "MZ": "Mizoram", "NL": "Nagaland", "OD": "Odisha", "PY": "Puducherry", "PB": "Punjab", "RJ": "Rajasthan",
    "SK": "Sikkim", "TN": "Tamil Nadu", "TS": "Telangana", "TR": "Tripura", "UP": "Uttar Pradesh",
    "UK": "Uttarakhand", "WB": "West Bengal",
}


def query(code):
    return f"""[out:json][timeout:180];
area["ISO3166-2"="IN-{code}"]["boundary"="administrative"]->.a;
(nwr["amenity"="police"](area.a);
 nwr["amenity"="hospital"](area.a);
 nwr["amenity"="pharmacy"]["opening_hours"~"^ *24 */ *7 *$"](area.a););
out center tags;"""


def fetch(code, refresh=False):
    CACHE.mkdir(exist_ok=True)
    cached = CACHE / f"IN-{code}.json"
    if not refresh and cached.exists() and time.time() - cached.stat().st_mtime < CACHE_DAYS * 86400:
        print(f"  using cached answer {cached.name}")
        return json.loads(cached.read_text(encoding="utf-8"))["elements"]
    data = urllib.parse.urlencode({"data": query(code)}).encode()
    for attempt in range(4):
        request = urllib.request.Request(OVERPASS, data=data, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=240) as response:
                body = response.read()
            break
        except urllib.error.HTTPError as error:
            if error.code not in (429, 504) or attempt == 3:
                raise
            wait = 60 * (attempt + 1)
            print(f"  Overpass answered {error.code}; waiting {wait} s")
            time.sleep(wait)
    cached.write_bytes(body)
    return json.loads(body)["elements"]


def kind(tags):
    amenity = tags.get("amenity")
    if amenity == "police":
        return "POLICE"
    if amenity == "hospital":
        return "HOSPITAL"
    if amenity == "pharmacy":
        return "PHARMACY"
    return None


def open_24h(tags):
    return tags.get("opening_hours", "").replace(" ", "") == "24/7"


DEFAULT_NAME = {"POLICE": "Police station", "HOSPITAL": "Hospital", "PHARMACY": "Pharmacy (24 hours)"}


def places(elements, state):
    out = []
    for el in elements:
        tags = el.get("tags", {})
        what = kind(tags)
        lat = el.get("lat", el.get("center", {}).get("lat"))
        lng = el.get("lon", el.get("center", {}).get("lon"))
        if what is None or lat is None or lng is None:
            continue
        if what == "PHARMACY" and not open_24h(tags):
            continue
        name = (tags.get("name:en") or tags.get("name") or DEFAULT_NAME[what]).strip()[:200] or DEFAULT_NAME[what]
        phone = (tags.get("contact:phone") or tags.get("phone") or "").split(";")[0].strip()[:32] or None
        address = ", ".join(v for v in (tags.get("addr:housenumber"), tags.get("addr:street"), tags.get("addr:city"),
                                        tags.get("addr:postcode")) if v) or None
        out.append({"osm_id": f"{el['type']}/{el['id']}", "type": what, "name": name, "phone": phone,
                    "address": address, "district": tags.get("addr:district"), "state": state,
                    "open_24h": open_24h(tags), "lat": float(lat), "lng": float(lng)})
    return dedupe(out)


def metres(a, b):
    dy = (a["lat"] - b["lat"]) * 111_320
    dx = (a["lng"] - b["lng"]) * 111_320 * cos(radians(a["lat"]))
    return sqrt(dx * dx + dy * dy)


def dedupe(rows):
    """Same kind, same name (case-insensitive), within NEAR_M: keep the first (ways and relations sort before nodes,
    since a mapped building usually carries more tags than a bare point)."""
    rows = sorted(rows, key=lambda r: (r["osm_id"].startswith("node/"), r["osm_id"]))
    kept, buckets = [], {}
    for row in rows:
        key = (row["type"], row["name"].casefold())
        if any(metres(row, other) <= NEAR_M for other in buckets.get(key, [])):
            continue
        buckets.setdefault(key, []).append(row)
        kept.append(row)
    return kept


def summary(rows):
    counts = {k: sum(1 for r in rows if r["type"] == k) for k in EST_BYTES}
    estimate = sum(EST_BYTES[k] * n for k, n in counts.items())
    with_phone = sum(1 for r in rows if r["phone"])
    return counts, estimate, with_phone


POLICE_SQL = """
INSERT INTO police_stations (osm_id, name, address, phone, district, location, source)
SELECT CAST(:osm_id AS varchar), CAST(:name AS varchar), :address, :phone, :district, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, 'OSM'
 WHERE NOT EXISTS (SELECT 1 FROM police_stations p WHERE p.source <> 'OSM'
                      AND ST_DWithin(p.location, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, 50))
ON CONFLICT (osm_id) DO UPDATE SET name = excluded.name, address = excluded.address, phone = excluded.phone,
    district = excluded.district, location = excluded.location, updated_at = now(), created_at = now()
 WHERE police_stations.source = 'OSM' AND NOT police_stations.verified
   AND police_stations.updated_at = police_stations.created_at
   AND (police_stations.name, police_stations.address, police_stations.phone, police_stations.district,
        police_stations.location::text)
       IS DISTINCT FROM (excluded.name, excluded.address, excluded.phone, excluded.district, excluded.location::text)"""

PLACE_SQL = """
INSERT INTO safe_places (osm_id, type, name, phone, open_24h, location, state, source, licence)
SELECT CAST(:osm_id AS varchar), CAST(:type AS varchar), CAST(:name AS varchar), :phone, :open_24h,
       ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, :state, 'OSM', 'ODbL-1.0'
 WHERE NOT EXISTS (SELECT 1 FROM safe_places s WHERE s.osm_id IS DISTINCT FROM CAST(:osm_id AS varchar)
                      AND s.type = CAST(:type AS varchar) AND lower(s.name) = lower(CAST(:name AS varchar))
                      AND ST_DWithin(s.location, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, 50))
ON CONFLICT (osm_id) DO UPDATE SET name = excluded.name, phone = excluded.phone, open_24h = excluded.open_24h,
    location = excluded.location, state = excluded.state, updated_at = now()
 WHERE safe_places.source = 'OSM'
   AND (safe_places.name, safe_places.phone, safe_places.open_24h, safe_places.location::text, safe_places.state)
       IS DISTINCT FROM (excluded.name, excluded.phone, excluded.open_24h, excluded.location::text, excluded.state)"""

SIZES_SQL = """SELECT pg_total_relation_size('safe_places') AS safe_places,
    pg_total_relation_size('police_stations') AS police_stations, pg_database_size(current_database()) AS database"""


async def save(rows):
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import async_sessionmaker
    from app.config import load_settings
    from app.database.engine import make_engine
    engine = make_engine(load_settings().database_url.get_secret_value())
    police = [{k: r[k] for k in ("osm_id", "name", "address", "phone", "district", "lat", "lng")}
              for r in rows if r["type"] == "POLICE"]
    other = [{k: r[k] for k in ("osm_id", "type", "name", "phone", "open_24h", "lat", "lng", "state")}
             for r in rows if r["type"] != "POLICE"]
    try:
        async with async_sessionmaker(engine).begin() as db:
            if police:
                await db.execute(text(POLICE_SQL), police)
            if other:
                await db.execute(text(PLACE_SQL), other)
        async with engine.connect() as db:
            await db.execute(text("ANALYZE police_stations"))
            await db.execute(text("ANALYZE safe_places"))
            return dict((await db.execute(text(SIZES_SQL))).mappings().one())
    finally:
        await engine.dispose()


def mb(n):
    return f"{n / 1024 / 1024:.1f} MB"


def run_state(code, args):
    name = STATES[code]
    print(f"{name} (IN-{code})")
    rows = places(fetch(code, args.refresh), name)
    counts, estimate, with_phone = summary(rows)
    print(f"  police {counts['POLICE']}, hospitals {counts['HOSPITAL']}, 24-hour pharmacies {counts['PHARMACY']}"
          f" ({len(rows)} after duplicates removed; {with_phone} with a phone number)")
    print(f"  estimated size: {mb(estimate)}")
    if args.dry_run or not rows:
        return
    sizes = asyncio.run(save(rows))
    print(f"  saved. Measured now: safe_places {mb(sizes['safe_places'])}, police_stations "
          f"{mb(sizes['police_stations'])}, whole database {mb(sizes['database'])} of the 500 MB free limit")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--state", choices=sorted(STATES), help="one state or union territory (ISO 3166-2:IN code)")
    which.add_argument("--all", action="store_true", help="every state, skipping those already done (resumable)")
    parser.add_argument("--dry-run", action="store_true", help="count and estimate only; don't write to the database")
    parser.add_argument("--refresh", action="store_true", help="ignore cached Overpass answers")
    parser.add_argument("--restart", action="store_true", help="with --all: forget which states are done")
    parser.add_argument("--pause", type=int, default=60, help="seconds between states (minimum 30)")
    args = parser.parse_args()
    if args.state:
        run_state(args.state, args)
        return
    progress_file = CACHE / "progress.json"
    CACHE.mkdir(exist_ok=True)
    done = set() if args.restart or not progress_file.exists() else set(json.loads(progress_file.read_text()))
    todo = [c for c in sorted(STATES) if c not in done]
    for index, code in enumerate(todo):
        if index:
            time.sleep(max(30, args.pause))
        run_state(code, args)
        if not args.dry_run:
            done.add(code)
            progress_file.write_text(json.dumps(sorted(done)))
    print(f"Done: {len(done)} of {len(STATES)} states imported." if not args.dry_run else "Dry run finished.")


if __name__ == "__main__":
    main()
