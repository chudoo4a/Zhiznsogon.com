from core.database import UserModel, get_trip_by_id
from core.error_handling import ForbiddenError, NotFoundError


def trip_summary_dict(trip, wall=None) -> dict:
    src = wall or trip
    return {
        "id": trip.id,
        "user_id": trip.user_id,
        "name": trip.name,
        "description": trip.description,
        "route_format": trip.route_format,
        "cover_media_id": getattr(src, "cover_media_id", None),
        "wall_size": getattr(src, "wall_size", "m") or "m",
        "wall_opacity": getattr(src, "wall_opacity", 1.0) if getattr(src, "wall_opacity", None) is not None else 1.0,
        "wall_order": getattr(src, "wall_order", None),
        "wall_w": getattr(src, "wall_w", None),
        "wall_h": getattr(src, "wall_h", None),
        "wall_x": getattr(src, "wall_x", None),
        "wall_y": getattr(src, "wall_y", None),
        "wall_bg": getattr(src, "wall_bg", None),
        "route_distance_km": getattr(trip, "route_distance_km", None),
        "visibility": getattr(trip, "visibility", "private"),
        "created_at": trip.created_at,
    }


def trip_detail_dict(trip, wall=None) -> dict:
    data = trip_summary_dict(trip, wall=wall)
    data["route_json"] = trip.route_json
    data["original_route_json"] = getattr(trip, "original_route_json", None)
    data["updated_at"] = trip.updated_at
    return data


def media_dict(media) -> dict:
    mid = media.id
    return {
        "id": mid,
        "trip_id": media.trip_id,
        "user_id": media.user_id,
        "file_name": media.file_name,
        "media_type": media.media_type,
        "coordinate_lat": media.coordinate_lat,
        "coordinate_lng": media.coordinate_lng,
        "altitude": media.altitude,
        "taken_at": media.taken_at,
        "file_url": f"/media/{mid}/file",
        "thumb_url": f"/media/{mid}/thumb",
    }


def require_trip_exists(trip_id: str, db=None) -> object:
    """Validate that the trip exists."""
    trip = get_trip_by_id(trip_id, db=db)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    return trip


def require_trip_read_access(trip_id: str, user, db=None):
    """Read access: owner or public trip (authenticated required at router)."""
    trip = require_trip_exists(trip_id, db=db)
    visibility = getattr(trip, "visibility", "private") or "private"
    if trip.user_id != user.id and visibility != "public":
        raise ForbiddenError("У вас нет доступа к этому путешествию")
    return trip


def require_owned_trip(trip_id: str, user: UserModel, db=None):
    """Validate that the trip exists and belongs to the current user."""
    trip = require_trip_exists(trip_id, db=db)
    if trip.user_id != user.id:
        raise ForbiddenError("У вас нет доступа к этому путешествию")
    return trip
