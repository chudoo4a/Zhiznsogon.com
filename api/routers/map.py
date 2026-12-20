from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_current_user
from core.database import UserModel, get_db
from core.services.map import get_map_trips, get_user_locations

router = APIRouter()


@router.get("/users/locations")
def list_user_locations(current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """List users with home location set (for map)."""
    return {"success": True, "users": get_user_locations(current_user.id, db=db)}


@router.get("/map/trips")
def list_map_trips(limit: int = 100, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """List trips for start-page map layer (readable by authenticated users)."""
    return {"success": True, "trips": get_map_trips(limit=limit, current_user_id=current_user.id, db=db)}
