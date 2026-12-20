from fastapi import APIRouter, Depends
import logging
from sqlalchemy.orm import Session

from api.deps import get_current_user
from api.helpers import resolve_user_names
from api.schemas import GeneralChatListResponse, TripChatListResponse, TripChatMessageCreate
from core.database import UserModel, create_general_chat_message, create_trip_chat_message, get_db, get_db_tx, get_trip_by_id, list_general_chat_messages, list_trip_chat_messages
from core.policy import can_post_trip_chat, require_trip_edit, require_trip_view
from core.error_handling import NotFoundError

logger = logging.getLogger("travel_website.api")
router = APIRouter()


def _require_trip(trip_id: str, db: Session):
    trip = get_trip_by_id(trip_id, db=db)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    return trip


@router.get("/chat/general", response_model=GeneralChatListResponse)
def list_general_chat(
    limit: int = 100,
    offset: int = 0,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
) -> dict:
    limit = max(1, min(int(limit), 200))
    offset = max(0, int(offset))
    msgs = list_general_chat_messages(limit=limit, offset=offset, db=db)
    authors = resolve_user_names({m.user_id for m in msgs}, db=db)
    result = []
    for m in msgs:
        result.append({
            "id": m.id,
            "user_id": m.user_id,
            "text": m.text,
            "created_at": m.created_at,
            "author_name": authors.get(m.user_id, "Пользователь"),
        })
    return {"success": True, "messages": result}


@router.post("/chat/general", response_model=GeneralChatListResponse)
def post_general_chat(
    payload: TripChatMessageCreate,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
) -> dict:
    # TODO(role-model): restrict/allow by role (guest/user/admin) when RBAC is added
    create_general_chat_message(user_id=current_user.id, text=payload.text, db=db)
    msgs = list_general_chat_messages(limit=100, offset=0, db=db)
    authors = resolve_user_names({m.user_id for m in msgs}, db=db)
    result = []
    for m in msgs:
        result.append({
            "id": m.id,
            "user_id": m.user_id,
            "text": m.text,
            "created_at": m.created_at,
            "author_name": authors.get(m.user_id, "Пользователь"),
        })
    return {"success": True, "messages": result}


@router.get("/trips/{trip_id}/chat", response_model=TripChatListResponse)
def list_trip_chat(
    trip_id: str,
    limit: int = 100,
    offset: int = 0,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
) -> dict:
    trip = _require_trip(trip_id, db)
    require_trip_view(current_user.id, trip, trip_id)
    limit = max(1, min(int(limit), 200))
    offset = max(0, int(offset))
    msgs = list_trip_chat_messages(trip_id, limit=limit, offset=offset, db=db)
    authors = resolve_user_names({m.user_id for m in msgs}, db=db)
    result = []
    for m in msgs:
        result.append({
            "id": m.id,
            "trip_id": m.trip_id,
            "user_id": m.user_id,
            "text": m.text,
            "created_at": m.created_at,
            "author_name": authors.get(m.user_id, "Пользователь"),
        })
    logger.info("trip.chat.list user_id=%s trip_id=%s count=%d", current_user.id, trip_id, len(result))
    return {"success": True, "messages": result}


@router.post("/trips/{trip_id}/chat", response_model=TripChatListResponse)
def post_trip_chat(
    trip_id: str,
    payload: TripChatMessageCreate,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
) -> dict:
    trip = _require_trip(trip_id, db)
    if not can_post_trip_chat(current_user.id, trip):
        # policy: owner-only for now
        require_trip_edit(current_user.id, trip, trip_id)
    create_trip_chat_message(trip_id=trip_id, user_id=current_user.id, text=payload.text, db=db)
    msgs = list_trip_chat_messages(trip_id, db=db)
    authors = resolve_user_names({m.user_id for m in msgs}, db=db)
    result = []
    for m in msgs:
        result.append({
            "id": m.id,
            "trip_id": m.trip_id,
            "user_id": m.user_id,
            "text": m.text,
            "created_at": m.created_at,
            "author_name": authors.get(m.user_id, "Пользователь"),
        })
    logger.info("trip.chat.post user_id=%s trip_id=%s", current_user.id, trip_id)
    return {"success": True, "messages": result}
