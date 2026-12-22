from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

from core.database import create_trip as db_create_trip, create_trip_event, get_trip_wall_item
from core.db.models import TripRouteVersionModel
from core.error_handling import NotFoundError, ValidationError
from core.observability import log_event

logger = logging.getLogger("travel_website.api")

def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def record_route_version(*, db, trip_id: str, user_id: str, source: str, route_format: str | None, route_points: list, distance_km: float | None = None) -> None:
    """Store lightweight route snapshot for audit/debug (no secrets, no PII beyond ids)."""
    points = route_points or []
    manual_count = sum(1 for p in points if isinstance(p, dict) and p.get("manual"))
    labeled_count = sum(1 for p in points if isinstance(p, dict) and p.get("label"))
    v = TripRouteVersionModel(
        id=str(uuid.uuid4()),
        trip_id=trip_id,
        user_id=user_id,
        source=source,
        route_format=route_format,
        points_count=len(points),
        manual_count=manual_count,
        labeled_count=labeled_count,
        distance_km=distance_km,
        route_json=json.dumps(points, ensure_ascii=False),
        created_at=_utcnow_naive(),
    )
    try:
        with db.begin_nested():
            db.add(v)
            db.flush()
    except Exception:
        # Audit trail must never break primary flow.
        logger.warning("Failed to record route version trip_id=%s", trip_id, exc_info=True)


def list_route_versions(*, db, trip_id: str, limit: int = 20) -> list[dict]:
    rows = (
        db.query(TripRouteVersionModel)
        .filter(TripRouteVersionModel.trip_id == trip_id)
        .order_by(TripRouteVersionModel.created_at.desc())
        .limit(max(1, min(int(limit), 100)))
        .all()
    )
    out = []
    for r in rows:
        out.append({
            "id": r.id,
            "trip_id": r.trip_id,
            "user_id": r.user_id,
            "source": r.source,
            "route_format": r.route_format,
            "points_count": r.points_count,
            "manual_count": r.manual_count,
            "labeled_count": r.labeled_count,
            "distance_km": r.distance_km,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        })
    return out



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
        with db.begin_nested():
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
from core.error_handling import ErrorCodes, TravelError
from core.policy import require_trip_edit


def update_trip_with_event(*, db, current_user, trip_id: str, payload) -> tuple[object, object]:
    trip = get_trip_by_id(trip_id=trip_id, db=db)
    require_trip_edit(current_user.id, trip, trip_id)
    if payload.expected_updated_at is not None and trip.updated_at is not None:
        # optimistic concurrency guard (P1 #12)
        if trip.updated_at.replace(tzinfo=None) != payload.expected_updated_at.replace(tzinfo=None):
            log_event(logger, logging.WARNING, "trip.update.conflict", user_id=current_user.id, trip_id=trip_id)
            raise TravelError(code=ErrorCodes.CONFLICT, message="Поездка была изменена другим запросом. Обновите страницу.", status=409)
    old_name = trip.name
    old_description = trip.description or ""
    route_points = None
    route_points_count = None
    route_manual_count = None
    route_labeled_count = None
    if payload.route_points is not None:
        route_points = []
        for p in payload.route_points:
            t = p.time
            if hasattr(t, "isoformat"):
                t = t.isoformat()
            item = {"lat": p.lat, "lng": p.lng, "elevation": p.elevation, "time": t}
            if getattr(p, "label", None):
                item["label"] = p.label
            if getattr(p, "manual", None) is not None:
                item["manual"] = bool(p.manual)
            route_points.append(item)
        route_points_count = len(route_points)
        route_manual_count = sum(1 for p in route_points if p.get("manual"))
        route_labeled_count = sum(1 for p in route_points if p.get("label"))
    log_event(
        logger, logging.INFO, "trip.update.start",
        user_id=current_user.id, trip_id=trip_id,
        name_changed=payload.name is not None and payload.name != old_name,
        description_changed=payload.description is not None and payload.description != old_description,
        route_changed=payload.route_points is not None,
        visibility_changed=payload.visibility is not None,
        route_points_count=route_points_count,
        route_manual_count=route_manual_count,
        route_labeled_count=route_labeled_count,
        route_format=payload.route_format,
    )
    try:
        updated = db_update_trip(
            trip_id=trip_id,
            name=payload.name,
            description=payload.description,
            route_points=route_points,
            route_format=payload.route_format,
            visibility=payload.visibility,
            db=db,
        )
    except ValidationError as e:
        log_event(logger, logging.WARNING, "trip.update.validation_error", user_id=current_user.id, trip_id=trip_id, error=str(e.message))
        raise TravelError(code=ErrorCodes.VALIDATION_ERROR, message=str(e.message), status=422, metadata=e.metadata)
    if updated is None:
        raise NotFoundError("Trip", trip_id)
    if payload.route_points is not None:
        record_route_version(
            db=db,
            trip_id=trip_id,
            user_id=current_user.id,
            source="update",
            route_format=payload.route_format or updated.route_format,
            route_points=route_points or [],
            distance_km=getattr(updated, "route_distance_km", None),
        )
    try:
        changed = []
        if payload.name is not None and payload.name != old_name:
            changed.append("название")
        if payload.route_points is not None:
            changed.append("маршрут")
        if payload.description is not None and payload.description != old_description:
            changed.append("описание")
        # Do not emit noisy feed events for wall/layout-only updates.
        if changed:
            if "маршрут" in changed:
                msg = f"обновил(а) маршрут в «{updated.name}» — зацените, что получилось! 🗺️"
            elif "название" in changed:
                msg = f"переименовал(а) поездку в «{updated.name}». Звучит бодро! ✨"
            else:
                msg = f"подкрутил(а) детали поездки «{updated.name}». Загляните! 👀"
            with db.begin_nested():
                create_trip_event(
                    trip_id=updated.id,
                    user_id=current_user.id,
                    event_type="updated",
                    trip_name=updated.name,
                    message=msg,
                    db=db,
                )
    except Exception:
        logger.warning("Failed to create trip_updated event for trip %s", trip_id, exc_info=True)
    wall = get_trip_wall_item(trip_id, db=db)
    log_event(logger, logging.INFO, "trip.update.ok", user_id=current_user.id, trip_id=trip_id, route_points_count=route_points_count, route_manual_count=route_manual_count, route_labeled_count=route_labeled_count)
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
