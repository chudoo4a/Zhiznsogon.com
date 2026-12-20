import logging

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_current_user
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
    trip = db_create_trip(
        user_id=current_user.id,
        name=payload.name,
        description=payload.description,
        route_points=route_points,
        route_format=payload.route_format,
        db=db,
    )
    try:
        create_trip_event(
            trip_id=trip.id,
            user_id=current_user.id,
            event_type="created",
            trip_name=trip.name,
            message=f"добавил(а) новую поездку «{trip.name}»! Кто с нами? 🚀",
            db=db,
        )
    except Exception:
        pass
    wall = get_trip_wall_item(trip.id, db=db)
    return {"success": True, "trip": _enrich_trip_detail(trip, current_user, wall=wall, db=db)}


@router.get("/trips", response_model=TripListResponse)
def list_trips(
    current_user: UserModel = Depends(get_current_user),
    limit: int = 500,
    offset: int = 0,
    db: Session = Depends(get_db_tx),
) -> dict:
    """List all trips of the authenticated user (without route_json)."""
    limit = max(1, min(int(limit), 500))
    offset = max(0, int(offset))
    trips = get_trips_by_user(user_id=current_user.id, limit=limit, offset=offset, db=db)
    wall_map = get_trip_wall_items([t.id for t in trips], db=db)
    return {
        "success": True,
        "trips": [_trip_summary_dict(trip, wall=wall_map.get(trip.id)) for trip in trips],
    }


@router.get("/trips/{trip_id}", response_model=TripResponse)
def get_trip(
    trip_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
) -> dict:
    """Get a specific trip (owner or public)."""
    trip = require_trip_read_access(trip_id, current_user, db=db)
    wall = get_trip_wall_item(trip_id, db=db)
    return {"success": True, "trip": _enrich_trip_detail(trip, current_user, wall=wall, db=db)}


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
            raise TravelError(code=ErrorCodes.CONFLICT, message="Поездка была изменена другим запросом. Обновите страницу.", status=409)
    old_name = trip.name
    old_description = trip.description or ""
    route_points = None
    if payload.route_points is not None:
        route_points = []
        for p in payload.route_points:
            t = p.time
            if hasattr(t, "isoformat"):
                t = t.isoformat()
            route_points.append({"lat": p.lat, "lng": p.lng, "elevation": p.elevation, "time": t})
    try:
        # Compat: wall fields accepted here, but wall mutations are routed through wall service (#14).
        wall_fields: dict = {}
        if payload.clear_cover:
            wall_fields["cover_media_id"] = None
        elif payload.cover_media_id is not None:
            media = get_media_by_id(payload.cover_media_id, db=db)
            if media is None:
                raise NotFoundError("Media", payload.cover_media_id)
            if media.user_id != current_user.id:
                raise ForbiddenError("Нельзя использовать чужое медиа как обложку")
            if media.media_type != "photo":
                raise ValidationError("Обложкой может быть только фото", field="cover_media_id")
            wall_fields["cover_media_id"] = payload.cover_media_id

        if payload.clear_wall_bg:
            wall_fields["wall_bg"] = None
        elif payload.wall_bg is not None:
            allowed_bgs = {"page","paper","sand","sea","forest","sunset","photo-map","photo-sea"}
            if payload.wall_bg not in allowed_bgs:
                raise ValidationError("Недопустимый фон карточки", field="wall_bg")
            wall_fields["wall_bg"] = payload.wall_bg

        if payload.wall_size is not None:
            wall_fields["wall_size"] = payload.wall_size
        if payload.wall_opacity is not None:
            wall_fields["wall_opacity"] = payload.wall_opacity

        if payload.clear_wall_layout:
            for k in ("wall_order","wall_w","wall_h","wall_x","wall_y"):
                wall_fields[k] = None
        else:
            for k in ("wall_order","wall_w","wall_h","wall_x","wall_y"):
                v = getattr(payload, k)
                if v is not None:
                    wall_fields[k] = v

        if wall_fields:
            from core.services.wall import update_wall_item
            update_wall_item(
                trip_id=trip_id,
                user_id=current_user.id,
                db=db,
                expected_updated_at=payload.expected_updated_at.isoformat() if payload.expected_updated_at else None,
                **wall_fields,
            )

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
        raise TravelError(code=ErrorCodes.VALIDATION_ERROR, message=str(e.message), status=422, metadata=e.metadata)
    if updated is None:
        raise NotFoundError("Trip", trip_id)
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
    return {"success": True, "trip": _enrich_trip_detail(updated, current_user, wall=wall, db=db)}

