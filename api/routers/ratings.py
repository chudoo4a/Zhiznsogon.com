from fastapi import APIRouter, Depends
from pydantic import field_validator

from api.deps import get_current_user
from api.schemas import StrictModel
from core.database import UserModel, get_trip_by_id, get_user_by_id
from core.services.ratings import get_trip_rating_summary, list_top_trips, upsert_trip_rating
from core.error_handling import NotFoundError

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
async def get_top_trips(limit: int = 20, current_user: UserModel = Depends(get_current_user)) -> dict:
    """List top rated trips."""
    items = list_top_trips(limit=limit)
    user_cache = {}
    for it in items:
        uid = it["user_id"]
        if uid not in user_cache:
            u = get_user_by_id(uid)
            user_cache[uid] = (u.display_name or u.username) if u else "Пользователь"
        it["owner_name"] = user_cache[uid]
        it["is_owner"] = uid == current_user.id
    return {"success": True, "trips": items}


@router.get("/trips/ratings/batch")
async def get_trip_ratings_batch(ids: str = "", current_user: UserModel = Depends(get_current_user)) -> dict:
    """Return rating summaries for multiple trips (ids comma-separated)."""
    raw = [x.strip() for x in ids.split(",") if x.strip()]
    # dedupe, cap
    seen = set()
    trip_ids = []
    for tid in raw:
        if tid in seen:
            continue
        seen.add(tid)
        trip_ids.append(tid)
        if len(trip_ids) >= 200:
            break
    result = {}
    for tid in trip_ids:
        trip = get_trip_by_id(tid)
        if trip is None:
            continue
        result[tid] = get_trip_rating_summary(tid, user_id=current_user.id)
    return {"success": True, "ratings": result}


@router.get("/trips/{trip_id}/rating")
async def get_trip_rating(trip_id: str, current_user: UserModel = Depends(get_current_user)) -> dict:
    trip = get_trip_by_id(trip_id)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    summary = get_trip_rating_summary(trip_id, user_id=current_user.id)
    return {"success": True, **summary}


@router.post("/trips/{trip_id}/rating")
async def post_trip_rating(trip_id: str, payload: TripRatingRequest, current_user: UserModel = Depends(get_current_user)) -> dict:
    trip = get_trip_by_id(trip_id)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    upsert_trip_rating(trip_id=trip_id, user_id=current_user.id, rating=float(payload.rating))
    summary = get_trip_rating_summary(trip_id, user_id=current_user.id)
    return {"success": True, **summary}
