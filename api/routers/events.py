from fastapi import APIRouter, Depends

from api.deps import get_current_user
from core.database import UserModel
from core.services.events import list_collapsed_trip_events

router = APIRouter()


@router.get("/events/trips")
async def get_trip_events(
    q: str | None = None,
    limit: int = 50,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """List trip activity events (creation/updates), collapsing bursts."""
    items = list_collapsed_trip_events(q=q, limit=limit, current_user_id=current_user.id)
    return {"success": True, "events": items}
