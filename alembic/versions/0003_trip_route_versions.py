"""trip route versions history

Revision ID: 0003_trip_route_versions
Revises: 0002_trip_route_and_visibility
Create Date: 2026-12-21 13:30:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0003_trip_route_versions"
down_revision = "0002_trip_route_and_visibility"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if insp.has_table("trip_route_versions"):
        return
    op.create_table(
        "trip_route_versions",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("trip_id", sa.String(), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source", sa.String(), nullable=False, server_default="update"),
        sa.Column("route_format", sa.String(), nullable=True),
        sa.Column("points_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("manual_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("labeled_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("distance_km", sa.Float(), nullable=True),
        sa.Column("route_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_trip_route_versions_trip_id", "trip_route_versions", ["trip_id"])
    op.create_index("ix_trip_route_versions_user_id", "trip_route_versions", ["user_id"])
    op.create_index("ix_trip_route_versions_created_at", "trip_route_versions", ["created_at"])


def downgrade() -> None:
    # pre-MVP: no-op
    pass
