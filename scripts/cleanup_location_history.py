#!/usr/bin/env python3
"""Prune old GPS location history (retention/TTL).

Dry-run by default. Use --apply --yes to delete rows.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import timedelta
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from core.database import init_engine  # noqa: E402
from core.db.models import UserLastLocationModel, UserLocationPointModel, _utcnow  # noqa: E402
from core.db.session import SessionLocal  # noqa: E402

_DEFAULT_DB_URL = f"sqlite:///{_PROJECT_ROOT / 'travel_website.db'}"
_DEFAULT_RETENTION_DAYS = int(os.getenv("TRAVEL_LOCATION_RETENTION_DAYS", "30"))


def _sqlite_path_from_url(url: str) -> Path | None:
    if not url.startswith("sqlite:///"):
        return None
    p = url.replace("sqlite:///", "", 1)
    if p == ":memory:":
        return None
    return Path(p).expanduser().resolve()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Delete old rows (default: dry-run)")
    parser.add_argument("--yes", action="store_true", help="Required with --apply")
    parser.add_argument("--days", type=int, default=_DEFAULT_RETENTION_DAYS, help="Retention period in days")
    parser.add_argument("--db", default=os.getenv("TRAVEL_DATABASE_URL", _DEFAULT_DB_URL), help="DB URL")
    args = parser.parse_args()

    if args.apply and not args.yes:
        print("Refusing --apply without --yes")
        return 2
    if args.days < 1:
        print("--days must be >= 1")
        return 2

    db_path = _sqlite_path_from_url(args.db)
    if db_path is not None and not db_path.exists():
        print(f"Refusing to run: SQLite DB does not exist: {db_path}")
        return 2

    init_engine(args.db, preflight=False)
    cutoff = _utcnow() - timedelta(days=args.days)
    session = SessionLocal()
    try:
        last_old = session.query(UserLastLocationModel).filter(UserLastLocationModel.recorded_at < cutoff).count()
        points_old = session.query(UserLocationPointModel).filter(UserLocationPointModel.recorded_at < cutoff).count()
        print(f"cutoff={cutoff.isoformat()} last_locations_old={last_old} points_old={points_old}")
        if not args.apply:
            print("Dry-run: nothing deleted. Re-run with --apply --yes to delete.")
            return 0
        session.query(UserLastLocationModel).filter(UserLastLocationModel.recorded_at < cutoff).delete(synchronize_session=False)
        session.query(UserLocationPointModel).filter(UserLocationPointModel.recorded_at < cutoff).delete(synchronize_session=False)
        session.commit()
        print("Deleted old location rows.")
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
