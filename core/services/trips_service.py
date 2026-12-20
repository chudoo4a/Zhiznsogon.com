from __future__ import annotations

import logging

from core.database import create_trip as db_create_trip, create_trip_event, get_trip_wall_item

logger = logging.getLogger("travel_website.api")


def create_trip_with_event(*, db, current_user_id: str, name: str, description: str, route_points: list, route_format: str):
    trip = db_create_trip(
        user_id=current_user_id,
        name=name,
        description=description,
        route_points=route_points,
        route_format=route_format,
        db=db,
    )
    try:
        create_trip_event(
            trip_id=trip.id,
            user_id=current_user_id,
            event_type="created",
            trip_name=trip.name,
            message=f"добавил(а) новую поездку «{trip.name}»! Кто с нами? 🚀",
            db=db,
        )
    except Exception:
        logger.warning("Failed to create trip event for trip_id=%s", trip.id, exc_info=True)
    wall = get_trip_wall_item(trip.id, db=db)
    return trip, wall

from core.database import get_trip_by_id, get_user_by_id, update_trip as db_update_trip
from core.error_handling import ErrorCodes, NotFoundError, TravelError
from core.policy import require_trip_edit


def update_trip_with_event(*, db, current_user, trip_id: str, payload) -> tuple[object, object]:
    trip = get_trip_by_id(trip_id=trip_id, db=db)
    require_trip_edit(current_user.id, trip, trip_id)
    if payload.expected_updated_at is not None and trip.updated_at is not None:
        if trip.updated_at.replace(tzinfo=None) != payload.expected_updated_at.replace(tzinfo=None):
            raise TravelError(code=ErrorCodes.CONFLICT, message="Поездка была изменена другим запросом. Обновите страницу.", status=409)
    old_name = trip.name
    old_description = trip.description or ""
    route_points = None
    if payload.route_points is not None:
        route_points = []
        for p in payload.route_points:
            t = p.time
            if hasattr(t, "isoformat"):
                t = t.isoformat()
            route_points.append({"lat": p.lat, "lng": p.lng, "elevation": p.elevation, "time": t})
    updated = db_update_trip(
        trip_id=trip_id,
        name=payload.name,
        description=payload.description,
        route_points=route_points,
        route_format=payload.route_format,
        visibility=payload.visibility,
        db=db,
    )
    if updated is None:
        raise NotFoundError("Trip", trip_id)
    try:
        changed = []
        if payload.name is not None and payload.name != old_name:
            changed.append("название")
        if payload.route_points is not None:
            changed.append("маршрут")
        if payload.description is not None and payload.description != old_description:
            changed.append("описание")
        if changed:
            if "маршрут" in changed:
                msg = f"обновил(а) маршрут в «{updated.name}» — зацените, что получилось! 🗺️"
            elif "название" in changed:
                msg = f"переименовал(а) поездку в «{updated.name}». Звучит бодро! ✨"
            else:
                msg = f"подкрутил(а) детали поездки «{updated.name}». Загляните! 👀"
            create_trip_event(trip_id=trip_id, user_id=current_user.id, event_type="updated", trip_name=updated.name, message=msg, db=db)
    except Exception:
        logger.warning("Failed to create trip event for trip_id=%s", trip_id, exc_info=True)
    wall = get_trip_wall_item(trip_id, db=db)
    return updated, wall

from api.trip_utils import trip_detail_dict, trip_summary_dict
from core.database import get_trip_wall_items, get_trips_by_user, get_user_by_id


def enrich_trip_detail(*, db, trip, current_user, wall=None) -> dict:
    data = trip_detail_dict(trip, wall=wall)
    current_user_id = getattr(current_user, "id", None)
    is_owner = bool(current_user_id and trip.user_id == current_user_id)
    data["is_owner"] = is_owner
    owner = get_user_by_id(trip.user_id, db=db)
    data["owner_name"] = (owner.display_name or owner.username) if owner else None
    if not is_owner:
        data["original_route_json"] = None
    data["route_distance_km"] = getattr(trip, "route_distance_km", None)
    return data


def list_trips_for_user(*, db, user_id: str, limit: int, offset: int) -> list[dict]:
    trips = get_trips_by_user(user_id, limit=limit, offset=offset, db=db)
    wall_map = get_trip_wall_items([t.id for t in trips], db=db)
    return [trip_summary_dict(t, wall=wall_map.get(t.id)) for t in trips]
