"""baseline schema

Revision ID: 0001_baseline
Revises: 
Create Date: 2026-12-20 00:00:00
"""
from __future__ import annotations

from alembic import op

# Baseline: existing schema is managed by core.database.init_db() historically.
# This revision is a stamp point for existing deployments.
revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # No-op baseline. Run `alembic stamp 0001_baseline` on existing DB,
    # then apply future revisions.
    pass


def downgrade() -> None:
    pass
