from sqlalchemy import func

from core.database import TripModel, TripRatingModel, get_trip_by_id, get_trip_rating_summary, list_top_trips, upsert_trip_rating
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


def get_ratings_batch(*, db, current_user_id: str, trip_ids: list[str]) -> dict[str, dict]:
    if not trip_ids:
        return {}
    trips = db.query(TripModel).filter(TripModel.id.in_(trip_ids)).all()
    allowed_ids = []
    for trip in trips:
        visibility = getattr(trip, "visibility", "private") or "private"
        if trip.user_id == current_user_id or visibility == "public":
            allowed_ids.append(trip.id)
    if not allowed_ids:
        return {}

    agg_rows = (
        db.query(TripRatingModel.trip_id, func.avg(TripRatingModel.rating), func.count(TripRatingModel.id))
        .filter(TripRatingModel.trip_id.in_(allowed_ids))
        .group_by(TripRatingModel.trip_id)
        .all()
    )
    agg = {tid: {"avg_rating": float(avg) if avg is not None else None, "ratings_count": int(cnt)} for tid, avg, cnt in agg_rows}

    my_rows = (
        db.query(TripRatingModel.trip_id, TripRatingModel.rating)
        .filter(TripRatingModel.trip_id.in_(allowed_ids), TripRatingModel.user_id == current_user_id)
        .all()
    )
    my = {tid: float(r) for tid, r in my_rows}

    result = {}
    for tid in allowed_ids:
        base = agg.get(tid, {"avg_rating": None, "ratings_count": 0})
        result[tid] = {**base, "my_rating": my.get(tid)}
    return result
