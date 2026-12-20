from __future__ import annotations

import uuid

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from core.db.models import TripModel, TripRatingModel, _utcnow
from core.db.session import _commit, _managed_session
from core.error_handling import ValidationError


def upsert_trip_rating(trip_id: str, user_id: str, rating: float, db=None) -> TripRatingModel:
    """Create or update a user's rating for a trip (one rating per user/trip)."""
    allowed = {1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0}
    if rating not in allowed:
        raise ValidationError("Рейтинг должен быть от 1 до 5 с шагом 0.5", field="rating")
    with _managed_session(db) as session:
        existing = session.query(TripRatingModel).filter_by(trip_id=trip_id, user_id=user_id).first()
        if existing:
            try:
                existing.rating = rating
                _commit(db, session)
                if db is None:
                    session.refresh(existing)
                return existing
            except SQLAlchemyError:
                if db is None:
                    session.rollback()
                raise
        obj = TripRatingModel(id=str(uuid.uuid4()), trip_id=trip_id, user_id=user_id, rating=rating, created_at=_utcnow())
        try:
            session.add(obj)
            _commit(db, session)
            if db is None:
                session.refresh(obj)
            return obj
        except IntegrityError:
            if db is None:
                session.rollback()
            else:
                session.rollback()
            existing = session.query(TripRatingModel).filter_by(trip_id=trip_id, user_id=user_id).first()
            if existing is None:
                raise
            existing.rating = rating
            _commit(db, session)
            if db is None:
                session.refresh(existing)
            return existing


def get_trip_rating_summary(trip_id: str, user_id: str | None = None, db=None) -> dict:
    with _managed_session(db) as session:
        row = session.query(func.avg(TripRatingModel.rating), func.count(TripRatingModel.id)).filter_by(trip_id=trip_id).first()
        avg = float(row[0]) if row and row[0] is not None else None
        count = int(row[1]) if row else 0
        my = None
        if user_id:
            mine = session.query(TripRatingModel).filter_by(trip_id=trip_id, user_id=user_id).first()
            if mine:
                my = float(mine.rating)
        return {"avg_rating": avg, "ratings_count": count, "my_rating": my}


def list_top_trips(limit: int = 20, db=None, current_user_id: str | None = None) -> list[dict]:
    with _managed_session(db) as session:
        q = (
            session.query(
                TripModel,
                func.avg(TripRatingModel.rating).label("avg_rating"),
                func.count(TripRatingModel.id).label("ratings_count"),
            )
            .join(TripRatingModel, TripRatingModel.trip_id == TripModel.id)
        )
        if current_user_id:
            q = q.filter(or_(TripModel.user_id == current_user_id, TripModel.visibility == "public"))
        else:
            q = q.filter(TripModel.visibility == "public")
        rows = (
            q.group_by(TripModel.id)
            .order_by(func.avg(TripRatingModel.rating).desc(), func.count(TripRatingModel.id).desc(), TripModel.created_at.desc())
            .limit(max(1, min(int(limit), 100)))
            .all()
        )
        result = []
        for trip, avg_rating, ratings_count in rows:
            result.append({
                "id": trip.id,
                "name": trip.name,
                "user_id": trip.user_id,
                "avg_rating": float(avg_rating) if avg_rating is not None else None,
                "ratings_count": int(ratings_count),
            })
        return result
