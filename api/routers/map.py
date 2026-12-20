from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_current_user
from core.database import get_db_tx, UserModel, get_db
from core.database import get_trip_by_id
from core.policy import require_trip_view
from core.services.map import get_map_trip, get_map_trips, get_user_locations

router = APIRouter()


@router.get("/users/locations")
def list_user_locations(current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    """List users with home location set (for map)."""
    return {"success": True, "users": get_user_locations(current_user.id, db=db)}


@router.get("/map/trips")
def list_map_trips(limit: int = 100, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    """List trips for start-page map layer (readable by authenticated users)."""
    return {"success": True, "trips": get_map_trips(limit=limit, current_user_id=current_user.id, db=db)}

@router.get("/map/trips/{trip_id}")
def get_map_trip_endpoint(trip_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    """Get one trip geometry for map selection (respects trip visibility)."""
    trip = get_trip_by_id(trip_id, db=db)
    require_trip_view(current_user.id, trip, trip_id)
    return {"success": True, "trip": get_map_trip(trip=trip, current_user_id=current_user.id, db=db)}

