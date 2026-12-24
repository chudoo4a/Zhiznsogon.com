#!/usr/bin/env python3
"""Backfill trips.route_distance_km for existing rows."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from core.database import init_engine, SessionLocal, TripModel, _compute_route_distance_km


def _sqlite_path_from_url(url: str) -> Path | None:
    if not url.startswith("sqlite:///"):
        return None
    p = url.replace("sqlite:///", "", 1)
    if p == ":memory:":
        return None
    return Path(p).expanduser().resolve()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=os.getenv("TRAVEL_DATABASE_URL", "sqlite:///./data/travel.db"))
    args = parser.parse_args()

    db_path = _sqlite_path_from_url(args.db)
    if db_path is not None and not db_path.exists():
        print(f"Refusing to run: SQLite DB does not exist: {db_path}")
        return 2

    init_engine(args.db, preflight=False)
    session = SessionLocal()
    try:
        trips = session.query(TripModel).all()
        updated = 0
        for t in trips:
            try:
                pts = json.loads(t.route_json or '[]')
            except Exception:
                pts = []
            dist = _compute_route_distance_km(pts if isinstance(pts, list) else [])
            if t.route_distance_km != dist:
                t.route_distance_km = dist
                session.add(t)
                updated += 1
        session.commit()
        print(f"Updated {updated} trips")
        return 0
    finally:
        session.close()


if __name__ == '__main__':
    raise SystemExit(main())
