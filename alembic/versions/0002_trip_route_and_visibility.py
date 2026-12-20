"""trip route metadata and visibility

Revision ID: 0002_trip_route_and_visibility
Revises: 0001_baseline
Create Date: 2026-12-20 00:10:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0002_trip_route_and_visibility"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if not insp.has_table("trips"):
        return
    cols = {c["name"] for c in insp.get_columns("trips")}
    with op.batch_alter_table("trips") as batch:
        if "original_route_json" not in cols:
            batch.add_column(sa.Column("original_route_json", sa.Text(), nullable=True))
        if "route_distance_km" not in cols:
            batch.add_column(sa.Column("route_distance_km", sa.Float(), nullable=True))
        if "visibility" not in cols:
            batch.add_column(sa.Column("visibility", sa.String(), nullable=False, server_default="private"))


def downgrade() -> None:
    # SQLite downgrade is non-trivial; keep as no-op for pre-MVP.
    pass
