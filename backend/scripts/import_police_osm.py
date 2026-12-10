"""Import police stations (amenity=police) from OpenStreetMap into police_stations, for a bounding box.

Run by hand, never at runtime (and never during an SOS). One Overpass request per run, with a polite timeout;
Overpass is a shared free service, so don't run it in a loop: https://wiki.openstreetmap.org/wiki/Overpass_API#Public_Overpass_API_instances

    cd backend
    .venv\\Scripts\\python.exe scripts\\import_police_osm.py --dry-run          # show what would be imported
    .venv\\Scripts\\python.exe scripts\\import_police_osm.py                    # Purba Medinipur (default box)
    .venv\\Scripts\\python.exe scripts\\import_police_osm.py --bbox 21.5,87.3,22.4,88.2 --district "Purba Medinipur"

Uses DATABASE_URL (like the API). Rows come in as source='OSM', verified=false: an admin or the safety team checks the
phone number and marks a station verified on /admin -> Police stations. Re-running updates only OSM rows nobody has
verified or edited by hand (verified=false and updated_at = created_at); verified or edited stations are left alone.
"""
import argparse
import asyncio
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

OVERPASS = "https://overpass-api.de/api/interpreter"
# Purba Medinipur district, West Bengal (south, west, north, east), generous by a few km.
DEFAULT_BBOX = (21.55, 87.35, 22.45, 88.20)
# A generic client name: no personal or account details go to the Overpass operators.
USER_AGENT = "Maitri-police-import/1.0 (one-off manual import)"


def query(bbox):
    s, w, n, e = bbox
    return f"""[out:json][timeout:60];
(node["amenity"="police"]({s},{w},{n},{e});way["amenity"="police"]({s},{w},{n},{e});relation["amenity"="police"]({s},{w},{n},{e}););
out center tags;"""


def fetch(bbox):
    data = urllib.parse.urlencode({"data": query(bbox)}).encode()
    request = urllib.request.Request(OVERPASS, data=data, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.load(response)["elements"]


def stations(elements, district):
    out = []
    for el in elements:
        tags = el.get("tags", {})
        lat = el.get("lat", el.get("center", {}).get("lat"))
        lng = el.get("lon", el.get("center", {}).get("lon"))
        if lat is None or lng is None:
            continue
        name = (tags.get("name:en") or tags.get("name") or "Police station").strip()[:200]
        address = ", ".join(v for v in (tags.get("addr:housenumber"), tags.get("addr:street"), tags.get("addr:city"),
                                        tags.get("addr:postcode")) if v) or None
        phone = (tags.get("contact:phone") or tags.get("phone") or "").split(";")[0].strip()[:32] or None
        out.append({"osm_id": f"{el['type']}/{el['id']}", "name": name, "address": address, "phone": phone,
                    "district": tags.get("addr:district") or district, "lat": lat, "lng": lng})
    return out


async def save(rows):
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import async_sessionmaker
    from app.config import load_settings
    from app.database.engine import make_engine
    engine = make_engine(load_settings().database_url.get_secret_value())
    try:
        async with async_sessionmaker(engine).begin() as db:
            for r in rows:
                await db.execute(text("""INSERT INTO police_stations(osm_id, name, address, phone, district, location, source)
                    VALUES (:osm_id, :name, :address, :phone, :district, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, 'OSM')
                    ON CONFLICT (osm_id) DO UPDATE SET name = excluded.name, address = excluded.address, phone = excluded.phone,
                        district = excluded.district, location = excluded.location, updated_at = now(), created_at = now()
                    WHERE police_stations.source = 'OSM' AND NOT police_stations.verified
                      AND police_stations.updated_at = police_stations.created_at"""), r)
    finally:
        await engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bbox", help="south,west,north,east (default: Purba Medinipur)")
    parser.add_argument("--district", help="district to record when OSM has none (the box can cross district lines)")
    parser.add_argument("--dry-run", action="store_true", help="print the stations, don't write to the database")
    args = parser.parse_args()
    bbox = tuple(float(x) for x in args.bbox.split(",")) if args.bbox else DEFAULT_BBOX
    if len(bbox) != 4:
        sys.exit("--bbox needs four numbers: south,west,north,east")
    rows = stations(fetch(bbox), args.district)
    for r in rows:
        print(f"{r['osm_id']:>18}  {r['lat']:.5f},{r['lng']:.5f}  {r['name']}  {r['phone'] or '(no phone)'}")
    print(f"{len(rows)} police station(s) in {bbox}")
    if not args.dry_run and rows:
        asyncio.run(save(rows))
        print("Saved as source=OSM, verified=false. Verify them on /admin -> Police stations.")


if __name__ == "__main__":
    main()
