"""Share my trip: an optional destination (from Plan my route), shown to the circle while the trip is active.

circle_sessions.destination: {"latitude", "longitude", "eta_minutes", "mode"} as JSON, like latest_fix. Visible to the
same people as the trip's location, only while it is active, and erased with the location when the trip expires
(circle_sharing.cleanup). Idempotent like 0009-0022.
"""
from alembic import op

revision = "0023"
down_revision = "0022"


def upgrade():
    op.execute("ALTER TABLE circle_sessions ADD COLUMN IF NOT EXISTS destination jsonb")


def downgrade():
    op.execute("ALTER TABLE circle_sessions DROP COLUMN IF EXISTS destination")
