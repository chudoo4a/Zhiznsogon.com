"""baseline

Revision ID: 0001_baseline
Revises: 
Create Date: 2026-12-20 00:00:00
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from alembic import op

# revision identifiers, used by Alembic.
revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def _baseline_metadata():
    """Load the frozen baseline schema snapshot (never live ORM metadata)."""
    path = Path(__file__).resolve().parent.parent / "baseline_schema.py"
    spec = importlib.util.spec_from_file_location("_travel_baseline_schema", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Baseline schema snapshot not found: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.metadata


def upgrade() -> None:
    # Frozen baseline snapshot. Later revisions (0002+) evolve this schema.
    # Existing pre-Alembic DBs can be stamped to 0001_baseline.
    _baseline_metadata().create_all(bind=op.get_bind())


def downgrade() -> None:
    # Baseline downgrade is intentionally no-op.
    pass
