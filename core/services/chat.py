from __future__ import annotations

from api.helpers import resolve_user_names
from core.database import (
    create_general_chat_message,
    create_trip_chat_message,
    get_trip_by_id,
    list_general_chat_messages,
    list_trip_chat_messages,
)
from core.error_handling import NotFoundError
from core.policy import can_post_trip_chat, require_trip_edit, require_trip_view


def _require_trip(trip_id: str, db):
    trip = get_trip_by_id(trip_id, db=db)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    return trip


def _map_messages(msgs, db, *, include_trip_id: bool = False) -> list[dict]:
    authors = resolve_user_names({m.user_id for m in msgs}, db=db)
    result = []
    for m in msgs:
        item = {
            "id": m.id,
            "user_id": m.user_id,
            "text": m.text,
            "created_at": m.created_at,
            "author_name": authors.get(m.user_id, "Пользователь"),
        }
        if include_trip_id:
            item["trip_id"] = m.trip_id
        result.append(item)
    return result


def list_general_chat(*, db, limit: int = 100, offset: int = 0) -> list[dict]:
    limit = max(1, min(int(limit), 200))
    offset = max(0, int(offset))
    msgs = list_general_chat_messages(limit=limit, offset=offset, db=db)
    return _map_messages(msgs, db)


def post_general_chat(*, db, user_id: str, text: str) -> list[dict]:
    create_general_chat_message(user_id=user_id, text=text, db=db)
    msgs = list_general_chat_messages(limit=100, offset=0, db=db)
    return _map_messages(msgs, db)


def list_trip_chat(*, db, current_user_id: str, trip_id: str, limit: int = 100, offset: int = 0) -> list[dict]:
    trip = _require_trip(trip_id, db)
    require_trip_view(current_user_id, trip, trip_id)
    limit = max(1, min(int(limit), 200))
    offset = max(0, int(offset))
    msgs = list_trip_chat_messages(trip_id, limit=limit, offset=offset, db=db)
    return _map_messages(msgs, db, include_trip_id=True)


def post_trip_chat(*, db, current_user_id: str, trip_id: str, text: str) -> list[dict]:
    trip = _require_trip(trip_id, db)
    if not can_post_trip_chat(current_user_id, trip):
        require_trip_edit(current_user_id, trip, trip_id)
    create_trip_chat_message(trip_id=trip_id, user_id=current_user_id, text=text, db=db)
    msgs = list_trip_chat_messages(trip_id, db=db)
    return _map_messages(msgs, db, include_trip_id=True)
