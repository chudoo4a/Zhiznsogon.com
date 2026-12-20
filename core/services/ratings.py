from core.database import get_trip_by_id, get_trip_rating_summary, list_top_trips, upsert_trip_rating
from core.policy import can_rate_trip, require_trip_view


def require_trip_rating_access(trip_id: str, current_user_id: str, db=None):
    trip = get_trip_by_id(trip_id, db=db)
    require_trip_view(current_user_id, trip, trip_id)
    return trip


def get_rating_summary(trip_id: str, current_user_id: str, db=None):
    require_trip_rating_access(trip_id, current_user_id, db=db)
    return get_trip_rating_summary(trip_id, user_id=current_user_id, db=db)


def set_trip_rating(trip_id: str, current_user_id: str, rating: float, db=None):
    trip = get_trip_by_id(trip_id, db=db)
    require_trip_view(current_user_id, trip, trip_id)
    # explicit: rating mutation follows policy (currently same as view+auth)
    if not can_rate_trip(current_user_id, trip):
        from core.error_handling import ForbiddenError
        raise ForbiddenError("Недостаточно прав для оценки поездки")
    upsert_trip_rating(trip_id=trip_id, user_id=current_user_id, rating=float(rating), db=db)
    return get_trip_rating_summary(trip_id, user_id=current_user_id, db=db)


def get_visible_top_trips(limit: int, current_user_id: str, db=None):
    return list_top_trips(limit=limit, db=db, current_user_id=current_user_id)


__all__ = [
    "upsert_trip_rating", "get_trip_rating_summary", "list_top_trips",
    "require_trip_rating_access", "get_rating_summary", "set_trip_rating", "get_visible_top_trips",
]
