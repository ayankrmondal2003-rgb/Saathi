"""Plan my route (route insights), Phase 0: regions, safe places, and route-planning usage counters.

- regions: places where past-report data could one day be scored. Phase 0 creates the table only; every region is
  NONE and nothing is scored. Boundaries are used on the server only, never drawn in the app.
- safe_places: hospitals and 24-hour pharmacies from OpenStreetMap (ODbL), imported offline by
  scripts/import_safe_places_osm.py. Police stations stay in police_stations (same import, same admin flow).
- safe_places_all: one view over both, which the route-insights queries read.
- route_insights_usage: how many routes each account (and the whole server, user_id NULL) planned per UTC day.
  Counts only: no origin, destination or route is ever stored. Rows older than 7 days are deleted by maintenance.

Idempotent like 0009-0021. Rows referencing users cascade, so account deletion keeps working.
"""
from alembic import op

revision = "0022"
down_revision = "0021"


def run(script):
    for statement in script.split(";"):
        if statement.strip():
            op.execute(statement)


def upgrade():
    run("""
        CREATE TABLE IF NOT EXISTS regions (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            country char(2) NOT NULL DEFAULT 'IN',
            state varchar(80) NOT NULL,
            district varchar(120),
            name varchar(160) NOT NULL CHECK (length(btrim(name)) > 0),
            level varchar(12) NOT NULL CHECK (level IN ('STATE', 'DISTRICT', 'CITY', 'CAMPUS')),
            lgd_code varchar(16),
            boundary geography(MultiPolygon, 4326) NOT NULL,
            boundary_source varchar(40) NOT NULL,
            boundary_licence varchar(80) NOT NULL,
            status varchar(8) NOT NULL DEFAULT 'NONE' CHECK (status IN ('NONE', 'DEMO', 'PILOT', 'LIVE', 'STALE')),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS ix_regions_boundary ON regions USING gist (boundary);
        CREATE TABLE IF NOT EXISTS safe_places (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            type varchar(10) NOT NULL CHECK (type IN ('HOSPITAL', 'PHARMACY')),
            name varchar(200) NOT NULL CHECK (length(btrim(name)) > 0),
            phone varchar(32),
            open_24h boolean NOT NULL DEFAULT false,
            location geography(Point, 4326) NOT NULL,
            state varchar(60),
            source varchar(8) NOT NULL DEFAULT 'OSM' CHECK (source IN ('OSM', 'ADMIN')),
            osm_id varchar(40) UNIQUE,
            licence varchar(40) NOT NULL DEFAULT 'ODbL-1.0',
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS ix_safe_places_location ON safe_places USING gist (location);
        CREATE OR REPLACE VIEW safe_places_all AS
            SELECT id, 'POLICE'::varchar(10) AS type, name, phone, true AS open_24h, location, source,
                   CASE WHEN source = 'OSM' THEN 'ODbL-1.0' END::varchar(40) AS licence
              FROM police_stations WHERE active
            UNION ALL
            SELECT id, type, name, phone, open_24h, location, source, licence FROM safe_places;
        CREATE TABLE IF NOT EXISTS route_insights_usage (
            day date NOT NULL,
            user_id uuid REFERENCES users(id) ON DELETE CASCADE,
            count integer NOT NULL DEFAULT 0 CHECK (count >= 0),
            last_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE UNIQUE INDEX IF NOT EXISTS ux_route_insights_usage ON route_insights_usage (day, user_id) NULLS NOT DISTINCT
    """)


def downgrade():
    run("""
        DROP TABLE IF EXISTS route_insights_usage;
        DROP VIEW IF EXISTS safe_places_all;
        DROP TABLE IF EXISTS safe_places;
        DROP TABLE IF EXISTS regions
    """)
