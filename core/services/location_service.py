from __future__ import annotations

import os
from datetime import datetime, timedelta

from core.db.models import _utcnow
from core.error_handling import NotFoundError, ValidationError
from core.repos import location as location_repo
from core.database import get_user_by_id

# MVP defaults
DEFAULT_STALE_SECONDS = 30 * 60  # 30 minutes
# Live map only exposes recent points (hard privacy cutoff, configurable).
LIVE_MAX_AGE_SECONDS = max(60, int(os.getenv("TRAVEL_LIVE_MAX_AGE_SECONDS", str(24 * 60 * 60))))
LIVE_MAX_ITEMS = max(1, min(5000, int(os.getenv("TRAVEL_LIVE_MAX_ITEMS", "500"))))


def _age_and_stale(recorded_at: datetime, *, stale_seconds: int = DEFAULT_STALE_SECONDS) -> tuple[int, bool]:
    now = _utcnow()
    rec = location_repo.to_naive_utc(recorded_at)
    age = max(0, int((now - rec).total_seconds()))
    return age, age >= stale_seconds


def _settings_dict(row) -> dict:
    return {
        "sharing_enabled": bool(row.sharing_enabled),
        "mode": row.mode,
        "interval_minutes": row.interval_minutes,
        "visibility": row.visibility,
        "updated_at": row.updated_at,
    }


def get_settings(*, user_id: str, db=None) -> dict:
    row = location_repo.get_location_settings(user_id, db=db)
    return _settings_dict(row)


def update_settings(*, user_id: str, sharing_enabled=None, mode=None, interval_minutes=None, visibility=None, db=None) -> dict:
    if get_user_by_id(user_id, db=db) is None:
        raise NotFoundError("User", user_id)
    if mode == "periodic" and interval_minutes is None:
        # keep existing or default to 15
        existing = location_repo.get_location_settings(user_id, db=db)
        if existing.interval_minutes is None:
            interval_minutes = 15
    row = location_repo.upsert_location_settings(
        user_id,
        sharing_enabled=sharing_enabled,
        mode=mode,
        interval_minutes=interval_minutes,
        visibility=visibility,
        db=db,
    )
    return _settings_dict(row)


def ingest_batch(*, user_id: str, device_id: str, points: list[dict], db=None) -> dict:
    if get_user_by_id(user_id, db=db) is None:
        raise NotFoundError("User", user_id)
    if not points:
        raise ValidationError("points не может быть пустым", field="points")

    # Normalize datetimes to naive UTC; per-point validation (future timestamps etc.)
    # happens in the repository so one bad point cannot poison the whole batch.
    normalized = []
    for p in points:
        recorded_at = p["recorded_at"]
        if not isinstance(recorded_at, datetime):
            raise ValidationError("recorded_at должен быть datetime", field="recorded_at")
        normalized.append({**p, "recorded_at": location_repo.to_naive_utc(recorded_at)})

    result = location_repo.insert_location_points_batch(user_id, device_id=device_id or "", points=normalized, db=db)
    return {
        "accepted": result["accepted"],
        "duplicates": result["duplicates"],
        "rejected": result["rejected"],
        "rejected_ids": result.get("rejected_ids", []),
        "last_received_at": result["received_at"],
    }


def get_latest(*, user_id: str, db=None) -> dict:
    settings = location_repo.get_location_settings(user_id, db=db)
    last = location_repo.get_last_location(user_id, db=db)
    point = None
    if last is not None:
        age, is_stale = _age_and_stale(last.recorded_at)
        point = {
            "lat": last.lat,
            "lng": last.lng,
            "accuracy_m": last.accuracy_m,
            "recorded_at": last.recorded_at,
            "received_at": last.received_at,
            "age_seconds": age,
            "is_stale": is_stale,
            "source": last.source,
        }
    return {"point": point, "sharing_enabled": bool(settings.sharing_enabled)}


def list_live(*, current_user_id: str | None = None, db=None) -> list[dict]:
    cutoff = _utcnow() - timedelta(seconds=LIVE_MAX_AGE_SECONDS)
    rows = location_repo.list_live_locations(
        current_user_id=current_user_id,
        cutoff=cutoff,
        limit=LIVE_MAX_ITEMS,
        db=db,
    )
    items = []
    for row in rows:
        age, is_stale = _age_and_stale(row["recorded_at"])
        items.append({
            "user_id": row["user_id"],
            "display_name": row["display_name"],
            "avatar_url": row["avatar_url"],
            "lat": row["lat"],
            "lng": row["lng"],
            "accuracy_m": row["accuracy_m"],
            "recorded_at": row["recorded_at"],
            "received_at": row["received_at"],
            "age_seconds": age,
            "is_stale": is_stale,
        })
    return items
