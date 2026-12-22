"""trip calculator points

Revision ID: 0006_trip_calculator_points
Revises: 0005_user_location_hidden
Create Date: 2026-12-22 18:00:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0006_trip_calculator_points"
down_revision = "0005_user_location_hidden"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not insp.has_table("trip_calculator_points"):
        op.create_table(
            "trip_calculator_points",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("trip_id", sa.String(), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
            sa.Column("lat", sa.Float(), nullable=False),
            sa.Column("lng", sa.Float(), nullable=False),
            sa.Column("name", sa.String(), nullable=True),
            sa.Column("created_by", sa.String(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_trip_calculator_points_trip_id", "trip_calculator_points", ["trip_id"])

    if insp.has_table("trip_expenses"):
        cols = {c["name"] for c in insp.get_columns("trip_expenses")}
        if "calculator_point_id" not in cols:
            with op.batch_alter_table("trip_expenses") as batch:
                batch.add_column(sa.Column("calculator_point_id", sa.String(), nullable=True))
                batch.create_index("ix_trip_expenses_calculator_point_id", ["calculator_point_id"])
                # SQLite batch mode recreates table; FK is best-effort here.
                try:
                    batch.create_foreign_key(
                        "fk_trip_expenses_calculator_point_id",
                        "trip_calculator_points",
                        ["calculator_point_id"],
                        ["id"],
                        ondelete="SET NULL",
                    )
                except Exception:
                    pass


def downgrade() -> None:
    # pre-MVP: no-op
    pass
