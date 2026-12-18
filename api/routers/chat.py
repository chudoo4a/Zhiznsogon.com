from fastapi import APIRouter, Depends
import logging

from api.deps import get_current_user
from api.helpers import resolve_user_names
from api.schemas import GeneralChatListResponse, TripChatListResponse, TripChatMessageCreate
from api.trip_utils import require_owned_trip
from core.database import UserModel, create_general_chat_message, create_trip_chat_message, get_trip_by_id, list_general_chat_messages, list_trip_chat_messages
from core.error_handling import NotFoundError

logger = logging.getLogger("travel_website.api")
router = APIRouter()


@router.get("/chat/general", response_model=GeneralChatListResponse)
async def list_general_chat(
    limit: int = 100,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    msgs = list_general_chat_messages(limit=limit)
    authors = resolve_user_names({m.user_id for m in msgs})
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
async def post_general_chat(
    payload: TripChatMessageCreate,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    # TODO(role-model): restrict/allow by role (guest/user/admin) when RBAC is added
    create_general_chat_message(user_id=current_user.id, text=payload.text)
    msgs = list_general_chat_messages()
    authors = resolve_user_names({m.user_id for m in msgs})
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
async def list_trip_chat(
    trip_id: str,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    trip = get_trip_by_id(trip_id)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    msgs = list_trip_chat_messages(trip_id)
    authors = resolve_user_names({m.user_id for m in msgs})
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
async def post_trip_chat(
    trip_id: str,
    payload: TripChatMessageCreate,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    require_owned_trip(trip_id, current_user)
    create_trip_chat_message(trip_id=trip_id, user_id=current_user.id, text=payload.text)
    msgs = list_trip_chat_messages(trip_id)
    authors = resolve_user_names({m.user_id for m in msgs})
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
