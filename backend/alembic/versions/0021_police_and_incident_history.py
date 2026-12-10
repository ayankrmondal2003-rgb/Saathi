"""Nearest police station, police-report records (reporting off), and ended-SOS details for the safety-ops team.

- police_stations: directory (OSM import or added by an admin), GIST index for the nearest-station search.
- users.police_report_opt_in: the user's own switch (default off). incidents: the nearest station and its distance,
  the point it was computed from (recomputed after 500 m), the user's switch and the app build at SOS start.
- police_reports: one row per SOS (SKIPPED with a reason while reporting is off).
- incident_location_snapshots: last known points kept for INCIDENT_RETENTION_DAYS after an SOS ends (victim at close,
  each responder on accept and at close, the victim every 60 s during the SOS, capped).
- admin_audit_log: police-station and incident-detail actions, and a police_station_id.

Idempotent like 0009-0020. Rows referencing incidents or users cascade, so account deletion keeps working.
"""
from alembic import op

revision = "0021"
down_revision = "0020"

OLD_ACTIONS = ("'APPLICATION_OPENED', 'DOCUMENT_VIEWED', 'APPLICATION_DECIDED', 'INCIDENT_LIST_VIEWED', "
               "'INCIDENT_LOCATION_VIEWED', 'INCIDENT_ESCALATED'")
NEW_ACTIONS = OLD_ACTIONS + (", 'INCIDENT_DETAIL_VIEWED', 'INCIDENT_HISTORY_VIEWED', 'RESPONDER_DOCUMENT_VIEWED', "
                             "'POLICE_STATION_ADDED', 'POLICE_STATION_UPDATED', 'POLICE_STATION_VERIFIED', "
                             "'POLICE_STATION_DEACTIVATED'")


def run(script):
    for statement in script.split(";"):
        if statement.strip():
            op.execute(statement)


def upgrade():
    run(f"""
        CREATE TABLE IF NOT EXISTS police_stations (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            name varchar(200) NOT NULL CHECK (length(btrim(name)) > 0),
            address varchar(500),
            phone varchar(32),
            alt_phone varchar(32),
            location geography(Point, 4326) NOT NULL,
            district varchar(120),
            source varchar(8) NOT NULL DEFAULT 'ADMIN' CHECK (source IN ('OSM', 'ADMIN')),
            osm_id varchar(40) UNIQUE,
            verified boolean NOT NULL DEFAULT false,
            active boolean NOT NULL DEFAULT true,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS ix_police_stations_location ON police_stations USING gist (location);
        ALTER TABLE users ADD COLUMN IF NOT EXISTS police_report_opt_in boolean NOT NULL DEFAULT false;
        ALTER TABLE incidents ADD COLUMN IF NOT EXISTS nearest_police_station_id uuid REFERENCES police_stations(id) ON DELETE SET NULL;
        ALTER TABLE incidents ADD COLUMN IF NOT EXISTS nearest_police_distance_m integer;
        ALTER TABLE incidents ADD COLUMN IF NOT EXISTS nearest_police_from geography(Point, 4326);
        ALTER TABLE incidents ADD COLUMN IF NOT EXISTS police_report_opt_in boolean;
        ALTER TABLE incidents ADD COLUMN IF NOT EXISTS client_build varchar(16);
        ALTER TABLE incidents DROP CONSTRAINT IF EXISTS incidents_client_build_check;
        ALTER TABLE incidents ADD CONSTRAINT incidents_client_build_check CHECK (client_build IN ('release', 'beta', 'debug'));
        CREATE TABLE IF NOT EXISTS police_reports (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            incident_id uuid NOT NULL UNIQUE REFERENCES incidents(id) ON DELETE CASCADE,
            station_id uuid REFERENCES police_stations(id) ON DELETE SET NULL,
            status varchar(8) NOT NULL CHECK (status IN ('SKIPPED', 'QUEUED', 'SENT', 'FAILED')),
            reason varchar(32),
            message_preview text,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE IF NOT EXISTS incident_location_snapshots (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            incident_id uuid NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
            subject varchar(10) NOT NULL CHECK (subject IN ('VICTIM', 'RESPONDER')),
            user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            location geography(Point, 4326) NOT NULL,
            accuracy_m double precision,
            recorded_at timestamptz,
            captured_at timestamptz NOT NULL DEFAULT now(),
            reason varchar(10) NOT NULL CHECK (reason IN ('CLOSE', 'ACCEPT', 'PERIODIC'))
        );
        CREATE INDEX IF NOT EXISTS ix_location_snapshots_incident ON incident_location_snapshots (incident_id, captured_at);
        ALTER TABLE admin_audit_log ADD COLUMN IF NOT EXISTS police_station_id uuid REFERENCES police_stations(id) ON DELETE SET NULL;
        ALTER TABLE admin_audit_log DROP CONSTRAINT IF EXISTS admin_audit_log_action_check;
        ALTER TABLE admin_audit_log ADD CONSTRAINT admin_audit_log_action_check CHECK (action IN ({NEW_ACTIONS}))
    """)


def downgrade():
    run(f"""
        DELETE FROM admin_audit_log WHERE action NOT IN ({OLD_ACTIONS});
        ALTER TABLE admin_audit_log DROP CONSTRAINT IF EXISTS admin_audit_log_action_check;
        ALTER TABLE admin_audit_log ADD CONSTRAINT admin_audit_log_action_check CHECK (action IN ({OLD_ACTIONS}));
        ALTER TABLE admin_audit_log DROP COLUMN IF EXISTS police_station_id;
        DROP TABLE IF EXISTS incident_location_snapshots;
        DROP TABLE IF EXISTS police_reports;
        ALTER TABLE incidents DROP CONSTRAINT IF EXISTS incidents_client_build_check;
        ALTER TABLE incidents DROP COLUMN IF EXISTS client_build;
        ALTER TABLE incidents DROP COLUMN IF EXISTS police_report_opt_in;
        ALTER TABLE incidents DROP COLUMN IF EXISTS nearest_police_from;
        ALTER TABLE incidents DROP COLUMN IF EXISTS nearest_police_distance_m;
        ALTER TABLE incidents DROP COLUMN IF EXISTS nearest_police_station_id;
        ALTER TABLE users DROP COLUMN IF EXISTS police_report_opt_in;
        DROP TABLE IF EXISTS police_stations
    """)
