from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Optional

from core.db.models import MediaModel, TripModel, TripWallItemModel, _utcnow
from core.db.session import SessionLocal, _commit, _managed_session
from core.error_handling import ForbiddenError, NotFoundError, ValidationError


def create_media(
    trip_id: Optional[str],
    user_id: str,
    file_name: str,
    media_type: str,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    altitude: Optional[float] = None,
    taken_at: Optional[datetime] = None,
    file_path: Optional[str] = None,
    db=None,
) -> MediaModel:
    """Create a new media entry."""
    if not file_name or not media_type:
        raise ValidationError("file_name и media_type обязательны")
    from core.database import get_trip_by_id, get_user_by_id
    if get_user_by_id(user_id, db=db) is None:
        raise NotFoundError("User", user_id)
    if trip_id is not None:
        trip = get_trip_by_id(trip_id, db=db)
        if trip is None:
            raise NotFoundError("Trip", trip_id)
        if trip.user_id != user_id:
            raise ForbiddenError("Нельзя привязать медиа к чужой поездке")
    with _managed_session(db) as session:
        meta = {"lat": lat, "lng": lng, "altitude": altitude}
        media = MediaModel(
            id=str(uuid.uuid4()), trip_id=trip_id, user_id=user_id,
            file_name=file_name, media_type=media_type,
            file_path=file_path or f"uploads/{file_name}",
            metadata_json=json.dumps(meta),
            taken_at=taken_at or _utcnow(),
            coordinate_lat=lat, coordinate_lng=lng, altitude=altitude,
            created_at=_utcnow(), updated_at=_utcnow(),
        )
        session.add(media)
        _commit(db, session)
        if db is None:
            session.refresh(media)
        return media


def get_media_by_id(media_id: str, db=None) -> Optional[MediaModel]:
    if db is not None:
        return db.query(MediaModel).filter_by(id=media_id).first()
    session = SessionLocal()
    try:
        return session.query(MediaModel).filter_by(id=media_id).first()
    finally:
        session.close()


def update_media_coordinates(media_id: str, lat: Optional[float] = None, lng: Optional[float] = None, altitude: Optional[float] = None, db=None) -> Optional[MediaModel]:
    """Update media coordinates (sets both lat and lng together)."""
    with _managed_session(db) as session:
        media = session.query(MediaModel).filter_by(id=media_id).first() if db is not None else get_media_by_id(media_id)
        if media is None:
            return None
        meta = {}
        try:
            meta = json.loads(media.metadata_json) if media.metadata_json else {}
        except Exception:
            meta = {}
        meta["lat"] = lat
        meta["lng"] = lng
        meta["altitude"] = altitude
        media.coordinate_lat = lat
        media.coordinate_lng = lng
        media.altitude = altitude
        media.metadata_json = json.dumps(meta)
        media.updated_at = _utcnow()
        session.add(media)
        _commit(db, session)
        if db is None:
            session.refresh(media)
        return media


def clear_media_coordinates(media_id: str, db=None) -> Optional[MediaModel]:
    """Clear media coordinates (remove geotags)."""
    with _managed_session(db) as session:
        media = session.query(MediaModel).filter_by(id=media_id).first() if db is not None else get_media_by_id(media_id)
        if media is None:
            return None
        meta = {}
        try:
            meta = json.loads(media.metadata_json) if media.metadata_json else {}
        except Exception:
            meta = {}
        meta["lat"] = None
        meta["lng"] = None
        meta["altitude"] = None
        media.coordinate_lat = None
        media.coordinate_lng = None
        media.altitude = None
        media.metadata_json = json.dumps(meta)
        media.updated_at = _utcnow()
        session.add(media)
        _commit(db, session)
        if db is None:
            session.refresh(media)
        return media


def get_media_by_trip(trip_id: str, limit: int = 500, offset: int = 0, db=None) -> list[MediaModel]:
    with _managed_session(db) as session:
        return (
            session.query(MediaModel)
            .filter_by(trip_id=trip_id)
            .order_by(MediaModel.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )


def clear_cover_media_references(media_id: str, db=None) -> None:
    """Clear cover references when a media is deleted."""
    with _managed_session(db) as session:
        session.query(TripModel).filter(TripModel.cover_media_id == media_id).update({TripModel.cover_media_id: None})
        session.query(TripWallItemModel).filter(TripWallItemModel.cover_media_id == media_id).update({TripWallItemModel.cover_media_id: None})
        _commit(db, session)
