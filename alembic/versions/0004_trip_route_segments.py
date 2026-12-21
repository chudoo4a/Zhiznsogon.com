"""trip route segments

Revision ID: 0004_trip_route_segments
Revises: 0003_trip_route_versions
Create Date: 2026-12-21 14:10:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0004_trip_route_segments"
down_revision = "0003_trip_route_versions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if insp.has_table("trip_route_segments"):
        return
    op.create_table(
        "trip_route_segments",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("trip_id", sa.String(), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("point_idxs_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("color", sa.String(), nullable=False, server_default="#ff3b30"),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_trip_route_segments_trip_id", "trip_route_segments", ["trip_id"])
    op.create_index("ix_trip_route_segments_user_id", "trip_route_segments", ["user_id"])


def downgrade() -> None:
    pass
