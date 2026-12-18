from fastapi import APIRouter, Depends

from api.deps import get_current_user
from api.schemas import TripCreateRequest, TripListResponse, TripResponse, TripUpdateRequest
from api.trip_utils import trip_detail_dict, trip_summary_dict
from core.database import (
    UserModel,
    create_trip as db_create_trip,
    create_trip_event,
    get_media_by_id,
    get_trip_by_id,
    get_trip_wall_item,
    get_trip_wall_items,
    get_trips_by_user,
    get_user_by_id,
    update_trip as db_update_trip,
)
from core.error_handling import ErrorCodes, ForbiddenError, NotFoundError, TravelError, ValidationError

router = APIRouter()


def _trip_summary_dict(trip, wall=None) -> dict:
    return trip_summary_dict(trip, wall=wall)


def _trip_detail_dict(trip, wall=None) -> dict:
    return trip_detail_dict(trip, wall=wall)


@router.post("/trips", response_model=TripResponse)
async def create_trip(
    payload: TripCreateRequest,
    current_user: UserModel = Depends(get_current_user),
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
    )
    try:
        create_trip_event(
            trip_id=trip.id,
            user_id=current_user.id,
            event_type="created",
            trip_name=trip.name,
            message=f"добавил(а) новую поездку «{trip.name}»! Кто с нами? 🚀",
        )
    except Exception:
        pass
    wall = get_trip_wall_item(trip.id)
    return {"success": True, "trip": _trip_detail_dict(trip, wall=wall)}


@router.get("/trips", response_model=TripListResponse)
async def list_trips(
    current_user: UserModel = Depends(get_current_user),
    limit: int = 500,
    offset: int = 0,
) -> dict:
    """List all trips of the authenticated user (without route_json)."""
    if limit < 1:
        limit = 1
    if limit > 1000:
        limit = 1000
    if offset < 0:
        offset = 0
    trips = get_trips_by_user(user_id=current_user.id, limit=limit, offset=offset)
    wall_map = get_trip_wall_items([t.id for t in trips])
    return {
        "success": True,
        "trips": [_trip_summary_dict(trip, wall=wall_map.get(trip.id)) for trip in trips],
    }


@router.get("/trips/{trip_id}", response_model=TripResponse)
async def get_trip(
    trip_id: str,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """Get a specific trip (readable by any authenticated user)."""
    trip = get_trip_by_id(trip_id=trip_id)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    wall = get_trip_wall_item(trip_id)
    data = _trip_detail_dict(trip, wall=wall)
    data["is_owner"] = trip.user_id == current_user.id
    owner = get_user_by_id(trip.user_id)
    data["owner_name"] = (owner.display_name or owner.username) if owner else None
    return {"success": True, "trip": data}


@router.put("/trips/{trip_id}", response_model=TripResponse)
async def update_trip_endpoint(
    trip_id: str,
    payload: TripUpdateRequest,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """Update a trip (name/description/route) if owned by the current user."""
    trip = get_trip_by_id(trip_id=trip_id)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    if trip.user_id != current_user.id:
        raise ForbiddenError("У вас нет доступа к этому путешествию")
    route_points = None
    if payload.route_points is not None:
        route_points = []
        for p in payload.route_points:
            t = p.time
            if hasattr(t, "isoformat"):
                t = t.isoformat()
            route_points.append({"lat": p.lat, "lng": p.lng, "elevation": p.elevation, "time": t})
    try:
        cover_media_id = ...  # not provided
        if payload.clear_cover:
            cover_media_id = None
        elif payload.cover_media_id is not None:
            media = get_media_by_id(payload.cover_media_id)
            if media is None:
                raise NotFoundError("Media", payload.cover_media_id)
            if media.user_id != current_user.id:
                raise ForbiddenError("Нельзя использовать чужое медиа как обложку")
            if media.media_type != "photo":
                raise ValidationError("Обложкой может быть только фото", field="cover_media_id")
            cover_media_id = payload.cover_media_id
        wall_order = None if payload.clear_wall_layout else (payload.wall_order if payload.wall_order is not None else ...)
        wall_w = None if payload.clear_wall_layout else (payload.wall_w if payload.wall_w is not None else ...)
        wall_h = None if payload.clear_wall_layout else (payload.wall_h if payload.wall_h is not None else ...)
        wall_x = None if payload.clear_wall_layout else (payload.wall_x if payload.wall_x is not None else ...)
        wall_y = None if payload.clear_wall_layout else (payload.wall_y if payload.wall_y is not None else ...)
        if payload.clear_wall_bg:
            wall_bg = None
        elif payload.wall_bg is not None:
            allowed_bgs = {"page","paper","sand","sea","forest","sunset","photo-map","photo-sea"}
            if payload.wall_bg not in allowed_bgs:
                raise ValidationError("Недопустимый фон карточки", field="wall_bg")
            wall_bg = payload.wall_bg
        else:
            wall_bg = ...
        updated = db_update_trip(
            trip_id=trip_id,
            name=payload.name,
            description=payload.description,
            route_points=route_points,
            route_format=payload.route_format,
            cover_media_id=cover_media_id,
            wall_size=payload.wall_size,
            wall_opacity=payload.wall_opacity,
            wall_order=wall_order,
            wall_w=wall_w,
            wall_h=wall_h,
            wall_x=wall_x,
            wall_y=wall_y,
            wall_bg=wall_bg,
        )
    except ValidationError as e:
        raise TravelError(code=ErrorCodes.VALIDATION_ERROR, message=str(e.message), status=422, metadata=e.metadata)
    if updated is None:
        raise NotFoundError("Trip", trip_id)
    try:
        changed = []
        if payload.name is not None and payload.name != trip.name:
            changed.append("название")
        if payload.route_points is not None:
            changed.append("маршрут")
        if payload.description is not None and payload.description != (trip.description or ""):
            changed.append("описание")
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
        )
    except Exception:
        pass
    wall = get_trip_wall_item(trip_id)
    return {"success": True, "trip": _trip_detail_dict(updated, wall=wall)}

