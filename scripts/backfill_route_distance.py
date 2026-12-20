#!/usr/bin/env python3
"""Backfill trips.route_distance_km for existing rows."""
from __future__ import annotations

import json
from core.database import init_db, SessionLocal, TripModel, _compute_route_distance_km


def main() -> int:
    init_db()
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
