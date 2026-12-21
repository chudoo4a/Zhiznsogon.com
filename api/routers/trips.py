import logging

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_current_user, get_optional_current_user
from core.config import public_read_enabled
from core.error_handling import UnauthorizedError
from api.schemas import TripCreateRequest, TripListResponse, TripResponse, TripUpdateRequest
from api.trip_utils import trip_detail_dict, trip_summary_dict, require_trip_read_access
from core.database import (
    UserModel,
    create_trip as db_create_trip,
    create_trip_event,
    get_media_by_id,
    get_trip_by_id,
    get_trip_wall_item,
    get_trip_wall_items,
    get_trips_by_user,
    get_db, get_db_tx,
    get_user_by_id,
    update_trip as db_update_trip,
)
from core.error_handling import ErrorCodes, ForbiddenError, NotFoundError, TravelError, ValidationError
from core.policy import require_trip_edit, require_trip_view
from core.services.trips_service import create_trip_with_event, enrich_trip_detail, list_route_versions, list_trips_for_user, record_route_version
from core.observability import log_event

router = APIRouter()
logger = logging.getLogger(__name__)


def _trip_summary_dict(trip, wall=None) -> dict:
    return trip_summary_dict(trip, wall=wall)


def _trip_detail_dict(trip, wall=None) -> dict:
    return trip_detail_dict(trip, wall=wall)


def _enrich_trip_detail(trip, current_user, wall=None, db: Session | None = None) -> dict:
    data = _trip_detail_dict(trip, wall=wall)
    is_owner = trip.user_id == current_user.id
    data["is_owner"] = is_owner
    owner = get_user_by_id(trip.user_id, db=db)
    data["owner_name"] = (owner.display_name or owner.username) if owner else None
    if not is_owner:
        data["original_route_json"] = None
    return data


@router.post("/trips", response_model=TripResponse)
def create_trip(
    payload: TripCreateRequest,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
) -> dict:
    """Create a new trip owned by the authenticated user."""

    route_points = [
        point.model_dump(mode="json", exclude_none=True)
        for point in payload.route_points
    ]
    log_event(logger, logging.INFO, "trip.create.start", user_id=current_user.id, name=payload.name, points_count=len(route_points), route_format=payload.route_format)
    trip, wall = create_trip_with_event(
        db=db,
        current_user_id=current_user.id,
        name=payload.name,
        description=payload.description,
        route_points=route_points,
        route_format=payload.route_format,
    )
    log_event(logger, logging.INFO, "trip.create.ok", user_id=current_user.id, trip_id=trip.id, name=trip.name)
    return {"success": True, "trip": enrich_trip_detail(db=db, trip=trip, current_user=current_user, wall=wall)}


@router.get("/trips", response_model=TripListResponse)
def list_trips(
    current_user: UserModel = Depends(get_current_user),
    limit: int = 500,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> dict:
    """List all trips of the authenticated user (without route_json)."""
    limit = max(1, min(int(limit), 500))
    offset = max(0, int(offset))
    items = list_trips_for_user(db=db, user_id=current_user.id, limit=limit, offset=offset)
    log_event(logger, logging.INFO, "trip.list.ok", user_id=current_user.id, count=len(items), limit=limit, offset=offset)
    return {"success": True, "trips": items}


@router.get("/trips/{trip_id}", response_model=TripResponse)
def get_trip(
    trip_id: str,
    current_user: UserModel | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Get a specific trip (owner or public; anonymous only when public-read flag enabled)."""
    if current_user is None and not public_read_enabled():
        from core.error_handling import UnauthorizedError
        raise UnauthorizedError("Требуется авторизация")
    trip = get_trip_by_id(trip_id=trip_id, db=db)
    require_trip_view(getattr(current_user, "id", None), trip, trip_id)
    wall = get_trip_wall_item(trip.id, db=db)
    log_event(logger, logging.INFO, "trip.get.ok", user_id=getattr(current_user, "id", None), trip_id=trip_id, owner_id=trip.user_id)
    return {"success": True, "trip": enrich_trip_detail(db=db, trip=trip, current_user=current_user, wall=wall)}


@router.put("/trips/{trip_id}", response_model=TripResponse)
def update_trip_endpoint(
    trip_id: str,
    payload: TripUpdateRequest,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
) -> dict:
    """Update a trip (name/description/route) if owned by the current user."""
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
    return {"success": True, "trip": enrich_trip_detail(db=db, trip=updated, current_user=current_user, wall=wall)}



@router.get("/trips/{trip_id}/route-versions")
def get_trip_route_versions(
    trip_id: str,
    limit: int = 20,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """List route version snapshots for trip owner (lightweight audit/debug)."""
    trip = get_trip_by_id(trip_id=trip_id, db=db)
    require_trip_edit(current_user.id, trip, trip_id)
    items = list_route_versions(db=db, trip_id=trip_id, limit=limit)
    log_event(logger, logging.INFO, "trip.route_versions.list.ok", user_id=current_user.id, trip_id=trip_id, count=len(items))
    return {"success": True, "versions": items}
