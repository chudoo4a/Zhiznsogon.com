from fastapi import APIRouter, Depends

from api.deps import get_current_user
from api.helpers import resolve_user_names
from api.schemas import GeneralChatListResponse, TripChatMessageCreate
from core.database import UserModel
from core.services.chat import create_general_chat_message, list_general_chat_messages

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
