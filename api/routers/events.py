from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_current_user, get_optional_current_user
from core.config import public_read_enabled
from core.database import UserModel, get_db
from core.services.events import list_collapsed_trip_events

router = APIRouter()


@router.get("/events/trips")
def get_trip_events(
    q: str | None = None,
    limit: int = 50,
    current_user: UserModel | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """List trip activity events (public events visible anonymously when flag enabled)."""
    if current_user is None and not public_read_enabled():
        from core.error_handling import UnauthorizedError
        raise UnauthorizedError("Требуется авторизация")
    items = list_collapsed_trip_events(q=q, limit=limit, current_user_id=getattr(current_user, "id", None), db=db)
    return {"success": True, "events": items}
