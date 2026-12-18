from typing import Any, Optional

from core.database import get_trip_by_id, get_trip_wall_item, get_trip_wall_items, upsert_trip_wall_item
from core.error_handling import ForbiddenError, NotFoundError, ValidationError

ALLOWED_WALL_BGS = {"page", "paper", "sand", "sea", "forest", "sunset", "photo-map", "photo-sea"}


def _ensure_owned_trip(trip_id: str, user_id: str):
    trip = get_trip_by_id(trip_id)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    if trip.user_id != user_id:
        raise ForbiddenError("У вас нет доступа к этому путешествию")
    return trip


def get_wall_item(trip_id: str):
    return get_trip_wall_item(trip_id)


def get_wall_items(trip_ids: list[str]):
    return get_trip_wall_items(trip_ids)


def update_wall_item(*, trip_id: str, user_id: str, **fields: Any):
    _ensure_owned_trip(trip_id, user_id)
    clean: dict[str, Any] = {}
    for k, v in fields.items():
        if v is ...:
            continue
        clean[k] = v
    if "wall_bg" in clean and clean["wall_bg"] is not None and clean["wall_bg"] not in ALLOWED_WALL_BGS:
        raise ValidationError("Недопустимый фон карточки", field="wall_bg")
    if not clean:
        return get_trip_wall_item(trip_id)
    return upsert_trip_wall_item(trip_id, **clean)


def batch_update_layout(*, user_id: str, items: list[dict[str, Any]]):
    updated = []
    for item in items:
        trip_id = str(item.get("trip_id") or "")
        if not trip_id:
            raise ValidationError("trip_id обязателен", field="trip_id")
        _ensure_owned_trip(trip_id, user_id)
        fields = {}
        for key in ("wall_x", "wall_y", "wall_w", "wall_h", "wall_order"):
            if key in item:
                fields[key] = item[key]
        if not fields:
            continue
        updated.append(upsert_trip_wall_item(trip_id, **fields))
    return updated
