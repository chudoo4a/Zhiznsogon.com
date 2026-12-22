from __future__ import annotations

from core.database import (
    attach_media_to_marker,
    create_trip_map_marker,
    delete_trip_map_marker,
    detach_media_from_marker,
    get_trip_by_id,
    list_trip_map_markers,
    reorder_trip_map_markers,
    update_trip_map_marker,
)
from core.error_handling import NotFoundError, ValidationError
from core.policy import require_trip_edit, require_trip_view


def _get_trip_or_404(trip_id: str, db):
    trip = get_trip_by_id(trip_id, db=db)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    return trip


def list_markers(*, db, current_user_id: str, trip_id: str) -> list[dict]:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_view(current_user_id, trip, trip_id)
    return list_trip_map_markers(trip_id, db=db)


def create_marker(*, db, current_user, trip_id: str, payload) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    return create_trip_map_marker(
        trip_id=trip_id,
        marker_type=payload.type,
        lat=float(payload.lat),
        lng=float(payload.lng),
        text=getattr(payload, "text", None),
        sort_order=getattr(payload, "sort_order", None),
        created_by=current_user.id,
        db=db,
    )


def update_marker(*, db, current_user, trip_id: str, marker_id: str, payload) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    data = payload.model_dump(exclude_unset=True) if hasattr(payload, "model_dump") else dict(payload)
    if not data:
        raise ValidationError("Нет данных для обновления")
    return update_trip_map_marker(
        trip_id=trip_id,
        marker_id=marker_id,
        lat=data.get("lat"),
        lng=data.get("lng"),
        text=data.get("text"),
        sort_order=data.get("sort_order"),
        db=db,
    )


def delete_marker(*, db, current_user, trip_id: str, marker_id: str) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    return delete_trip_map_marker(trip_id=trip_id, marker_id=marker_id, db=db)


def attach_marker_media(*, db, current_user, trip_id: str, marker_id: str, media_ids: list[str]) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    return attach_media_to_marker(trip_id=trip_id, marker_id=marker_id, media_ids=media_ids, db=db)


def detach_marker_media(*, db, current_user, trip_id: str, marker_id: str, media_id: str) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    return detach_media_from_marker(trip_id=trip_id, marker_id=marker_id, media_id=media_id, db=db)


def reorder_markers(*, db, current_user, trip_id: str, ordered_ids: list[str]) -> list[dict]:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    if not isinstance(ordered_ids, list):
        raise ValidationError("ordered_ids должен быть списком", field="ordered_ids")
    return reorder_trip_map_markers(trip_id=trip_id, ordered_ids=ordered_ids, db=db)
