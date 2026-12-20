"""baseline

Revision ID: 0001_baseline
Revises: 
Create Date: 2026-12-20 00:00:00
"""
from __future__ import annotations

from alembic import op

# revision identifiers, used by Alembic.
revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Idempotent baseline for clean DBs: create any missing tables from ORM metadata.
    # Existing DBs can be stamped to 0001_baseline.
    from core.db.models import Base
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    # Baseline downgrade is intentionally no-op.
    pass
