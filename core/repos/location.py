from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError

from core.db.models import (
    UserLastLocationModel,
    UserLocationPointModel,
    UserLocationSettingsModel,
    UserModel,
    _utcnow,
)
from core.db.session import _managed_session
from core.error_handling import ValidationError

_ALLOWED_MODES = {"off", "manual", "periodic"}
_ALLOWED_VISIBILITY = {"private", "public"}


def to_naive_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def _default_settings(user_id: str) -> UserLocationSettingsModel:
    """Transient defaults for users without a settings row (never persisted on read)."""
    return UserLocationSettingsModel(
        user_id=user_id,
        sharing_enabled=False,
        mode="manual",
        interval_minutes=None,
        visibility="private",
        updated_at=None,
    )


def get_location_settings(user_id: str, db=None) -> UserLocationSettingsModel:
    with _managed_session(db) as session:
        row = session.query(UserLocationSettingsModel).filter_by(user_id=user_id).first()
        if row:
            return row
        return _default_settings(user_id)


def upsert_location_settings(user_id: str, *, sharing_enabled=None, mode=None, interval_minutes=None, visibility=None, db=None) -> UserLocationSettingsModel:
    with _managed_session(db) as session:
        row = session.query(UserLocationSettingsModel).filter_by(user_id=user_id).first()
        if row is None:
            try:
                with session.begin_nested():
                    row = UserLocationSettingsModel(user_id=user_id, updated_at=_utcnow())
                    session.add(row)
                    session.flush()
            except IntegrityError:
                row = session.query(UserLocationSettingsModel).filter_by(user_id=user_id).first()
                if row is None:
                    raise
        if sharing_enabled is not None:
            row.sharing_enabled = bool(sharing_enabled)
        if mode is not None:
            if mode not in _ALLOWED_MODES:
                raise ValidationError("Недопустимый mode", field="mode")
            row.mode = mode
        if interval_minutes is not None:
            if int(interval_minutes) < 1 or int(interval_minutes) > 24 * 60:
                raise ValidationError("interval_minutes вне диапазона", field="interval_minutes")
            row.interval_minutes = int(interval_minutes)
        if visibility is not None:
            if visibility not in _ALLOWED_VISIBILITY:
                raise ValidationError("Недопустимое visibility", field="visibility")
            row.visibility = visibility
        # Consistency: off mode disables sharing.
        if row.mode == "off":
            row.sharing_enabled = False
        row.updated_at = _utcnow()
        session.add(row)
        session.flush()
        if db is None:
            session.refresh(row)
        return row


def insert_location_points_batch(user_id: str, *, device_id: str, points: list[dict], db=None) -> dict:
    """Insert points idempotently. Invalid points are rejected individually.

    Returns counts, rejected client ids and the latest accepted recorded_at.
    """
    now = _utcnow()
    accepted = 0
    duplicates = 0
    rejected = 0
    rejected_ids: list[str] = []
    latest_recorded = None
    device_id = str(device_id or "")

    with _managed_session(db) as session:
        for p in points:
            client_point_id = str(p["client_point_id"])
            recorded_at = to_naive_utc(p["recorded_at"])
            # Reject far-future timestamps (> 10 min) per point instead of failing the batch.
            if (recorded_at - now).total_seconds() > 600:
                rejected += 1
                rejected_ids.append(client_point_id)
                continue

            exists = (
                session.query(UserLocationPointModel.id)
                .filter_by(user_id=user_id, device_id=device_id, client_point_id=client_point_id)
                .first()
            )
            if exists:
                duplicates += 1
                continue

            row = UserLocationPointModel(
                id=str(uuid.uuid4()),
                user_id=user_id,
                device_id=device_id,
                client_point_id=client_point_id,
                lat=float(p["lat"]),
                lng=float(p["lng"]),
                accuracy_m=p.get("accuracy_m"),
                recorded_at=recorded_at,
                received_at=now,
                source=(p.get("source") or None),
                mode=(p.get("mode") or None),
            )
            try:
                with session.begin_nested():
                    session.add(row)
                    session.flush()
            except IntegrityError:
                # race/duplicate
                exists = (
                    session.query(UserLocationPointModel.id)
                    .filter_by(user_id=user_id, device_id=device_id, client_point_id=client_point_id)
                    .first()
                )
                if exists:
                    duplicates += 1
                    continue
                raise
            accepted += 1
            if latest_recorded is None or recorded_at > latest_recorded:
                latest_recorded = recorded_at

            _upsert_last_location_if_newer(
                session,
                user_id=user_id,
                point_id=row.id,
                lat=row.lat,
                lng=row.lng,
                accuracy_m=row.accuracy_m,
                recorded_at=row.recorded_at,
                received_at=row.received_at,
                source=row.source,
            )

        return {
            "accepted": accepted,
            "duplicates": duplicates,
            "rejected": rejected,
            "rejected_ids": rejected_ids,
            "last_recorded_at": latest_recorded,
            "received_at": now,
        }


def _upsert_last_location_if_newer(session, *, user_id: str, point_id: str, lat: float, lng: float, accuracy_m, recorded_at: datetime, received_at: datetime, source):
    row = session.query(UserLastLocationModel).filter_by(user_id=user_id).first()
    if row is None:
        try:
            with session.begin_nested():
                row = UserLastLocationModel(
                    user_id=user_id,
                    point_id=point_id,
                    lat=lat,
                    lng=lng,
                    accuracy_m=accuracy_m,
                    recorded_at=recorded_at,
                    received_at=received_at,
                    source=source,
                )
                session.add(row)
                session.flush()
            return row
        except IntegrityError:
            # Another concurrent session created the row first; fall through to update it if newer.
            row = session.query(UserLastLocationModel).filter_by(user_id=user_id).first()
            if row is None:
                raise
    if row.recorded_at and recorded_at <= row.recorded_at:
        return row
    row.point_id = point_id
    row.lat = lat
    row.lng = lng
    row.accuracy_m = accuracy_m
    row.recorded_at = recorded_at
    row.received_at = received_at
    row.source = source
    session.add(row)
    session.flush()
    return row


def get_last_location(user_id: str, db=None) -> UserLastLocationModel | None:
    with _managed_session(db) as session:
        return session.query(UserLastLocationModel).filter_by(user_id=user_id).first()


def list_live_locations(
    *,
    current_user_id: str | None = None,
    cutoff: datetime | None = None,
    limit: int = 500,
    db=None,
) -> list[dict]:
    """Return visible latest locations. MVP: public+sharing_enabled, or self."""
    with _managed_session(db) as session:
        q = (
            session.query(UserLastLocationModel, UserModel, UserLocationSettingsModel)
            .join(UserModel, UserModel.id == UserLastLocationModel.user_id)
            .outerjoin(UserLocationSettingsModel, UserLocationSettingsModel.user_id == UserLastLocationModel.user_id)
        )
        if cutoff is not None:
            q = q.filter(UserLastLocationModel.recorded_at >= cutoff)
        rows = (
            q.order_by(UserLastLocationModel.recorded_at.desc())
            .limit(max(1, int(limit)))
            .all()
        )
        items: list[dict] = []
        for last, user, settings in rows:
            is_self = current_user_id is not None and user.id == current_user_id
            sharing_enabled = bool(settings.sharing_enabled) if settings is not None else False
            visibility = settings.visibility if settings is not None else "private"
            visible = is_self or (sharing_enabled and visibility == "public")
            if not visible:
                continue
            items.append({
                "user_id": user.id,
                "display_name": user.display_name or user.username,
                "avatar_url": f"/auth/avatar?uid={user.id}" if user.avatar_path else None,
                "lat": last.lat,
                "lng": last.lng,
                "accuracy_m": last.accuracy_m,
                "recorded_at": last.recorded_at,
                "received_at": last.received_at,
                "source": last.source,
                "is_self": is_self,
            })
        return items
