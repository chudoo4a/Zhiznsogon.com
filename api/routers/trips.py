from fastapi import APIRouter, Depends

from api.deps import get_current_user
from api.schemas import TripCreateRequest, TripListResponse, TripResponse, TripUpdateRequest
from api.trip_utils import trip_detail_dict, trip_summary_dict
from core.database import (
    UserModel,
    create_trip as db_create_trip,
    create_trip_event,
    get_trip_by_id,
    get_trips_by_user,
    get_user_by_id,
    update_trip as db_update_trip,
)
from core.error_handling import ErrorCodes, ForbiddenError, NotFoundError, TravelError, ValidationError

router = APIRouter()


def _trip_summary_dict(trip) -> dict:
    return trip_summary_dict(trip)


def _trip_detail_dict(trip) -> dict:
    return trip_detail_dict(trip)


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
    return {"success": True, "trip": _trip_detail_dict(trip)}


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
    return {
        "success": True,
        "trips": [_trip_summary_dict(trip) for trip in trips],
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
    data = _trip_detail_dict(trip)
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
        updated = db_update_trip(
            trip_id=trip_id,
            name=payload.name,
            description=payload.description,
            route_points=route_points,
            route_format=payload.route_format,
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
    return {"success": True, "trip": _trip_detail_dict(updated)}

