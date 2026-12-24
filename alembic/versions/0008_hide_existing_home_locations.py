"""hide existing home locations by default

Revision ID: 0008_hide_existing_home_locations
Revises: 0007_trip_map_markers
Create Date: 2026-12-23 10:00:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0008_hide_existing_home_locations"
down_revision = "0007_trip_map_markers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if not insp.has_table("users"):
        return
    cols = {c["name"] for c in insp.get_columns("users")}
    if "location_hidden" not in cols:
        return
    # Privacy fix: existing users with home coordinates must be hidden by default
    # until they explicitly opt in to sharing.
    op.execute(
        sa.text(
            """
            UPDATE users
            SET location_hidden = TRUE
            WHERE (home_lat IS NOT NULL OR home_lng IS NOT NULL)
              AND (location_hidden IS NULL OR location_hidden = FALSE)
            """
        )
    )


def downgrade() -> None:
    # pre-MVP: no-op
    pass
