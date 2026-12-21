import logging
from core.observability import log_event

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_current_user
from api.schemas import GeneralChatListResponse, TripChatListResponse, TripChatMessageCreate
from core.database import UserModel, get_db, get_db_tx
from core.services.chat import list_general_chat as svc_list_general_chat
from core.services.chat import list_trip_chat as svc_list_trip_chat
from core.services.chat import post_general_chat as svc_post_general_chat
from core.services.chat import post_trip_chat as svc_post_trip_chat

logger = logging.getLogger("travel_website.api")
router = APIRouter()


@router.get("/chat/general", response_model=GeneralChatListResponse)
def list_general_chat(
    limit: int = 100,
    offset: int = 0,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return {"success": True, "messages": svc_list_general_chat(db=db, limit=limit, offset=offset)}


@router.post("/chat/general", response_model=GeneralChatListResponse)
def post_general_chat(
    payload: TripChatMessageCreate,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
) -> dict:
    result = svc_post_general_chat(db=db, user_id=current_user.id, text=payload.text)
    return {"success": True, "messages": result}


@router.get("/trips/{trip_id}/chat", response_model=TripChatListResponse)
def list_trip_chat(
    trip_id: str,
    limit: int = 100,
    offset: int = 0,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    result = svc_list_trip_chat(db=db, current_user_id=current_user.id, trip_id=trip_id, limit=limit, offset=offset)
    logger.info("trip.chat.list user_id=%s trip_id=%s count=%d", current_user.id, trip_id, len(result))
    return {"success": True, "messages": result}


@router.post("/trips/{trip_id}/chat", response_model=TripChatListResponse)
def post_trip_chat(
    trip_id: str,
    payload: TripChatMessageCreate,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
) -> dict:
    result = svc_post_trip_chat(db=db, current_user_id=current_user.id, trip_id=trip_id, text=payload.text)
    logger.info("trip.chat.post user_id=%s trip_id=%s", current_user.id, trip_id)
    return {"success": True, "messages": result}
