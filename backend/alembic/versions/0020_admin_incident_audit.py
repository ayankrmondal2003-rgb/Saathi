"""Live incidents for the safety-ops team on /admin (admin_incidents.py).

- admin_audit_log.action also allows INCIDENT_LIST_VIEWED, INCIDENT_LOCATION_VIEWED and INCIDENT_ESCALATED, and
  the log gets a nullable incident_id (ON DELETE SET NULL, so account deletion still removes incidents).
- incident_events.actor_user_id becomes nullable: an ops person who never used the app has no users row, so their
  OPS_VIEWED / OPS_ESCALATED events carry the Firebase uid in metadata instead.

Idempotent like 0009-0019.
"""
from alembic import op

revision = "0020"
down_revision = "0019"

OLD_ACTIONS = "'APPLICATION_OPENED', 'DOCUMENT_VIEWED', 'APPLICATION_DECIDED'"
NEW_ACTIONS = OLD_ACTIONS + ", 'INCIDENT_LIST_VIEWED', 'INCIDENT_LOCATION_VIEWED', 'INCIDENT_ESCALATED'"


def upgrade():
    for statement in f"""
        ALTER TABLE admin_audit_log DROP CONSTRAINT IF EXISTS admin_audit_log_action_check;
        ALTER TABLE admin_audit_log ADD CONSTRAINT admin_audit_log_action_check CHECK (action IN ({NEW_ACTIONS}));
        ALTER TABLE admin_audit_log ADD COLUMN IF NOT EXISTS incident_id uuid REFERENCES incidents(id) ON DELETE SET NULL;
        CREATE INDEX IF NOT EXISTS ix_admin_audit_incident ON admin_audit_log(admin_uid, action, incident_id, created_at DESC);
        ALTER TABLE incident_events ALTER COLUMN actor_user_id DROP NOT NULL
    """.split(";"):
        if statement.strip():
            op.execute(statement)


def downgrade():
    for statement in f"""
        DELETE FROM incident_events WHERE actor_user_id IS NULL;
        ALTER TABLE incident_events ALTER COLUMN actor_user_id SET NOT NULL;
        DROP INDEX IF EXISTS ix_admin_audit_incident;
        ALTER TABLE admin_audit_log DROP COLUMN IF EXISTS incident_id;
        DELETE FROM admin_audit_log WHERE action NOT IN ({OLD_ACTIONS});
        ALTER TABLE admin_audit_log DROP CONSTRAINT IF EXISTS admin_audit_log_action_check;
        ALTER TABLE admin_audit_log ADD CONSTRAINT admin_audit_log_action_check CHECK (action IN ({OLD_ACTIONS}))
    """.split(";"):
        if statement.strip():
            op.execute(statement)
