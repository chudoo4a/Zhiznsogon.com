"""trip map markers (notes/photo/album markers)

Revision ID: 0007_trip_map_markers
Revises: 0006_trip_calculator_points
Create Date: 2026-12-22 20:00:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0007_trip_map_markers"
down_revision = "0006_trip_calculator_points"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not insp.has_table("trip_map_markers"):
        op.create_table(
            "trip_map_markers",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("trip_id", sa.String(), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
            sa.Column("type", sa.String(), nullable=False),
            sa.Column("lat", sa.Float(), nullable=False),
            sa.Column("lng", sa.Float(), nullable=False),
            sa.Column("text", sa.Text(), nullable=True),
            sa.Column("sort_order", sa.Float(), nullable=False, server_default="0"),
            sa.Column("created_by", sa.String(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_trip_map_markers_trip_id", "trip_map_markers", ["trip_id"])
        op.create_index("ix_trip_map_markers_trip_type", "trip_map_markers", ["trip_id", "type"])
        op.create_index("ix_trip_map_markers_trip_order", "trip_map_markers", ["trip_id", "sort_order"])

    if not insp.has_table("trip_map_marker_media"):
        op.create_table(
            "trip_map_marker_media",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("marker_id", sa.String(), sa.ForeignKey("trip_map_markers.id", ondelete="CASCADE"), nullable=False),
            sa.Column("media_id", sa.String(), sa.ForeignKey("media.id", ondelete="CASCADE"), nullable=False),
            sa.Column("sort_order", sa.Float(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("media_id", name="uq_trip_map_marker_media_media_id"),
            sa.UniqueConstraint("marker_id", "media_id", name="uq_trip_map_marker_media_marker_media"),
        )
        op.create_index("ix_trip_map_marker_media_marker_id", "trip_map_marker_media", ["marker_id"])
        op.create_index("ix_trip_map_marker_media_media_id", "trip_map_marker_media", ["media_id"], unique=True)


def downgrade() -> None:
    # pre-MVP: no-op
    pass
