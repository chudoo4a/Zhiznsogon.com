from fastapi import APIRouter, Depends
from pydantic import field_validator
from sqlalchemy.orm import Session

from api.deps import get_current_user
from api.schemas import StrictModel
from core.database import UserModel, get_db, get_db_tx, get_trip_by_id, get_user_by_id
from core.services.ratings import get_rating_summary, get_visible_top_trips, set_trip_rating
from core.error_handling import ForbiddenError, NotFoundError

router = APIRouter()


class TripRatingRequest(StrictModel):
    rating: float

    @field_validator("rating")
    @classmethod
    def validate_rating(cls, v: float) -> float:
        allowed = {1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0}
        if v not in allowed:
            raise ValueError("Рейтинг должен быть от 1 до 5 с шагом 0.5")
        return v


@router.get("/trips/top")
def get_top_trips(limit: int = 20, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    """List top rated trips."""
    limit = max(1, min(int(limit), 100))
    items = get_visible_top_trips(limit=limit, current_user_id=current_user.id, db=db)
    user_ids = list({it["user_id"] for it in items})
    user_cache = {}
    if user_ids:
        users = db.query(UserModel).filter(UserModel.id.in_(user_ids)).all()
        user_cache = {u.id: (u.display_name or u.username) for u in users}
    for it in items:
        uid = it["user_id"]
        it["owner_name"] = user_cache.get(uid, "Пользователь")
        it["is_owner"] = uid == current_user.id
    return {"success": True, "trips": items}


@router.get("/trips/ratings/batch")
def get_trip_ratings_batch(ids: str = "", current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    """Return rating summaries for multiple trips (ids comma-separated)."""
    raw = [x.strip() for x in ids.split(",") if x.strip()]
    seen = set()
    trip_ids = []
    for tid in raw:
        if tid in seen:
            continue
        seen.add(tid)
        trip_ids.append(tid)
        if len(trip_ids) >= 200:
            break
    if not trip_ids:
        return {"success": True, "ratings": {}}

    from core.database import TripModel, TripRatingModel
    from sqlalchemy import func

    trips = db.query(TripModel).filter(TripModel.id.in_(trip_ids)).all()
    allowed_ids = []
    for trip in trips:
        visibility = getattr(trip, "visibility", "private") or "private"
        if trip.user_id == current_user.id or visibility == "public":
            allowed_ids.append(trip.id)
    if not allowed_ids:
        return {"success": True, "ratings": {}}

    agg_rows = (
        db.query(TripRatingModel.trip_id, func.avg(TripRatingModel.rating), func.count(TripRatingModel.id))
        .filter(TripRatingModel.trip_id.in_(allowed_ids))
        .group_by(TripRatingModel.trip_id)
        .all()
    )
    agg = {tid: {"avg_rating": float(avg) if avg is not None else None, "ratings_count": int(cnt)} for tid, avg, cnt in agg_rows}

    my_rows = (
        db.query(TripRatingModel.trip_id, TripRatingModel.rating)
        .filter(TripRatingModel.trip_id.in_(allowed_ids), TripRatingModel.user_id == current_user.id)
        .all()
    )
    my = {tid: float(r) for tid, r in my_rows}

    result = {}
    for tid in allowed_ids:
        base = agg.get(tid, {"avg_rating": None, "ratings_count": 0})
        result[tid] = {**base, "my_rating": my.get(tid)}
    return {"success": True, "ratings": result}


@router.get("/trips/{trip_id}/rating")
def get_trip_rating(trip_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    summary = get_rating_summary(trip_id, current_user_id=current_user.id, db=db)
    return {"success": True, **summary}


@router.post("/trips/{trip_id}/rating")
def post_trip_rating(trip_id: str, payload: TripRatingRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    summary = set_trip_rating(trip_id, current_user_id=current_user.id, rating=float(payload.rating), db=db)
    return {"success": True, **summary}
