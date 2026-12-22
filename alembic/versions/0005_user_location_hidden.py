"""user location hidden flag

Revision ID: 0005_user_location_hidden
Revises: 0004_trip_route_segments
Create Date: 2026-12-22 12:00:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0005_user_location_hidden"
down_revision = "0004_trip_route_segments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if not insp.has_table("users"):
        return
    cols = {c["name"] for c in insp.get_columns("users")}
    if "location_hidden" in cols:
        return
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("location_hidden", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    # pre-MVP: no-op
    pass
