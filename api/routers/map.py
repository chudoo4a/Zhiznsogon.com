from fastapi import APIRouter, Depends

from api.deps import get_current_user
from core.database import UserModel
from core.services.map import get_map_trips, get_user_locations

router = APIRouter()


@router.get("/users/locations")
async def list_user_locations(current_user: UserModel = Depends(get_current_user)) -> dict:
    """List users with home location set (for map)."""
    return {"success": True, "users": get_user_locations(current_user.id)}


@router.get("/map/trips")
async def list_map_trips(limit: int = 100, current_user: UserModel = Depends(get_current_user)) -> dict:
    """List trips for start-page map layer (readable by authenticated users)."""
    return {"success": True, "trips": get_map_trips(limit=limit, current_user_id=current_user.id)}
