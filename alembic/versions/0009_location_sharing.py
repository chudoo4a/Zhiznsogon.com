"""location sharing settings and points

Revision ID: 0009_location_sharing
Revises: 0008_hide_existing_home_locations
Create Date: 2026-03-17 12:00:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0009_location_sharing"
down_revision = "0008_hide_existing_home_locations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not insp.has_table("user_location_settings"):
        op.create_table(
            "user_location_settings",
            sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("sharing_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("mode", sa.String(), nullable=False, server_default="manual"),
            sa.Column("interval_minutes", sa.Integer(), nullable=True),
            sa.Column("visibility", sa.String(), nullable=False, server_default="private"),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )

    if not insp.has_table("user_location_points"):
        op.create_table(
            "user_location_points",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("device_id", sa.String(), nullable=False, server_default=""),
            sa.Column("client_point_id", sa.String(), nullable=False),
            sa.Column("lat", sa.Float(), nullable=False),
            sa.Column("lng", sa.Float(), nullable=False),
            sa.Column("accuracy_m", sa.Float(), nullable=True),
            sa.Column("recorded_at", sa.DateTime(), nullable=False),
            sa.Column("received_at", sa.DateTime(), nullable=False),
            sa.Column("source", sa.String(), nullable=True),
            sa.Column("mode", sa.String(), nullable=True),
            sa.UniqueConstraint("user_id", "device_id", "client_point_id", name="uq_user_location_points_client_id"),
        )
    if not insp.has_table("user_last_locations"):
        op.create_table(
            "user_last_locations",
            sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("point_id", sa.String(), sa.ForeignKey("user_location_points.id", ondelete="SET NULL"), nullable=True),
            sa.Column("lat", sa.Float(), nullable=False),
            sa.Column("lng", sa.Float(), nullable=False),
            sa.Column("accuracy_m", sa.Float(), nullable=True),
            sa.Column("recorded_at", sa.DateTime(), nullable=False),
            sa.Column("received_at", sa.DateTime(), nullable=False),
            sa.Column("source", sa.String(), nullable=True),
        )

    # Indexes are ensured independently so partially-created schemas still get them.
    # Re-inspect after DDL (inspector may have cached pre-creation table state).
    insp = sa.inspect(bind)

    def _ensure_index(name: str, table: str, columns: list[str]) -> None:
        if not insp.has_table(table):
            return
        existing = {i["name"] for i in insp.get_indexes(table)}
        if name not in existing:
            op.create_index(name, table, columns)

    _ensure_index("ix_user_location_points_user_id", "user_location_points", ["user_id"])
    _ensure_index("ix_user_location_points_user_recorded_at", "user_location_points", ["user_id", "recorded_at"])
    _ensure_index("ix_user_last_locations_point_id", "user_last_locations", ["point_id"])


def downgrade() -> None:
    # pre-MVP: no-op
    pass
