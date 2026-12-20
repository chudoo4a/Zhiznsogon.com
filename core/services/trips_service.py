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
