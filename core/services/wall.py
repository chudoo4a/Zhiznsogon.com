from typing import Any, Optional

from core.database import get_trip_by_id, get_trip_wall_item, get_trip_wall_items, upsert_trip_wall_item, upsert_trip_wall_items_batch
from core.error_handling import NotFoundError, ValidationError
from core.policy import require_trip_edit

ALLOWED_WALL_BGS = {"page", "paper", "sand", "sea", "forest", "sunset", "photo-map", "photo-sea"}


def _ensure_owned_trip(trip_id: str, user_id: str, db=None):
    trip = get_trip_by_id(trip_id, db=db)
    return require_trip_edit(user_id, trip, trip_id)


def get_wall_item(trip_id: str, db=None):
    return get_trip_wall_item(trip_id, db=db)


def get_wall_items(trip_ids: list[str], db=None):
    return get_trip_wall_items(trip_ids, db=db)


def update_wall_item(*, trip_id: str, user_id: str, db=None, expected_updated_at: str | None = None, **fields: Any):
    trip = _ensure_owned_trip(trip_id, user_id, db=db)
    if expected_updated_at:
        from datetime import datetime
        from core.error_handling import TravelError, ErrorCodes
        try:
            expected = datetime.fromisoformat(expected_updated_at.replace("Z", "+00:00")).replace(tzinfo=None)
        except Exception:
            expected = None
        if expected is not None and trip.updated_at is not None and trip.updated_at.replace(tzinfo=None) > expected:
            raise TravelError(code=ErrorCodes.CONFLICT, message="Карточка была изменена. Обновите страницу.", status=409, metadata={"trip_id": trip.id})
    clean: dict[str, Any] = {}
    for k, v in fields.items():
        if v is ...:
            continue
        clean[k] = v
    if "wall_bg" in clean and clean["wall_bg"] is not None and clean["wall_bg"] not in ALLOWED_WALL_BGS:
        raise ValidationError("Недопустимый фон карточки", field="wall_bg")
    if not clean:
        return get_trip_wall_item(trip_id, db=db)
    return upsert_trip_wall_item(trip_id, db=db, **clean)


def _parse_iso_dt(value: str | None):
    if not value:
        return None
    from datetime import datetime
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
    except Exception:
        return None


def batch_update_layout(*, user_id: str, items: list[dict[str, Any]], expected_updated_at: str | None = None, db=None):
    # Validate all first (no writes before validation passes)
    # Keep last occurrence for same trip.
    deduped: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        trip_id = str(item.get("trip_id") or "")
        if not trip_id:
            raise ValidationError("trip_id обязателен", field="trip_id")
        if trip_id in seen:
            deduped = [p for p in deduped if str(p.get("trip_id") or "") != trip_id]
        seen.add(trip_id)
        deduped.append(item)

    trip_ids = [str(item.get("trip_id") or "") for item in deduped]
    trips_by_id: dict[str, Any] = {}
    if trip_ids:
        if db is not None:
            from core.db.models import TripModel
            rows = db.query(TripModel).filter(TripModel.id.in_(trip_ids)).all()
            trips_by_id = {t.id: t for t in rows}
        else:
            for tid in trip_ids:
                trips_by_id[tid] = get_trip_by_id(tid)

    prepared: list[dict[str, Any]] = []
    affected: list[tuple[object, str | None]] = []
    for item in deduped:
        trip_id = str(item.get("trip_id") or "")
        trip = require_trip_edit(user_id, trips_by_id.get(trip_id), trip_id)
        affected.append((trip, item.get("expected_updated_at") or expected_updated_at))
        fields: dict[str, Any] = {"trip_id": trip_id}
        for key in ("wall_x", "wall_y", "wall_w", "wall_h", "wall_order"):
            if key in item:
                fields[key] = item[key]
        if len(fields) == 1:
            continue
        prepared.append(fields)

    for trip, expected_raw in affected:
        expected = _parse_iso_dt(expected_raw)
        if expected is not None and getattr(trip, "updated_at", None) is not None and trip.updated_at.replace(tzinfo=None) > expected:
            from core.error_handling import TravelError, ErrorCodes
            raise TravelError(code=ErrorCodes.CONFLICT, message="Стена была изменена. Обновите страницу.", status=409, metadata={"trip_id": trip.id})

    if not prepared:
        return []
    return upsert_trip_wall_items_batch(prepared, db=db)

from core.database import get_media_by_id
from core.error_handling import ErrorCodes, ForbiddenError, TravelError


def build_wall_update_fields(*, db, user_id: str, payload) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    if payload.clear_cover:
        fields["cover_media_id"] = None
    elif payload.cover_media_id is not None:
        media = get_media_by_id(payload.cover_media_id, db=db)
        if media is None:
            raise NotFoundError("Media", payload.cover_media_id)
        if media.user_id != user_id:
            raise ForbiddenError("Нельзя использовать чужое медиа как обложку")
        if media.media_type != "photo":
            raise TravelError(code=ErrorCodes.VALIDATION_ERROR, message="Обложкой может быть только фото", status=422, metadata={"field": "cover_media_id"})
        fields["cover_media_id"] = payload.cover_media_id

    if payload.clear_wall_bg:
        fields["wall_bg"] = None
    elif payload.wall_bg is not None:
        if payload.wall_bg not in ALLOWED_WALL_BGS:
            raise ValidationError("Недопустимый фон карточки", field="wall_bg")
        fields["wall_bg"] = payload.wall_bg

    if payload.wall_size is not None:
        fields["wall_size"] = payload.wall_size
    if payload.wall_opacity is not None:
        fields["wall_opacity"] = payload.wall_opacity

    if payload.clear_wall_layout:
        for k in ("wall_x", "wall_y", "wall_w", "wall_h", "wall_order"):
            fields[k] = None
    else:
        for k in ("wall_x", "wall_y", "wall_w", "wall_h", "wall_order"):
            v = getattr(payload, k)
            if v is not None:
                fields[k] = v
    return fields


def wall_item_response(trip_id: str, item) -> dict:
    return {
        "trip_id": trip_id,
        "cover_media_id": item.cover_media_id if item else None,
        "wall_size": item.wall_size if item else "m",
        "wall_opacity": item.wall_opacity if item else 1.0,
        "wall_order": item.wall_order if item else None,
        "wall_w": item.wall_w if item else None,
        "wall_h": item.wall_h if item else None,
        "wall_x": item.wall_x if item else None,
        "wall_y": item.wall_y if item else None,
        "wall_bg": item.wall_bg if item else None,
    }
