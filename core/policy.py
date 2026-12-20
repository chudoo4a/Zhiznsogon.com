"""Central authorization policy (Stage 1).

Pure checks used by routers/services. Keep this as the single place for
access decisions (including future anonymous public-read mode).
"""
from __future__ import annotations

from typing import Any

from core.config import public_read_enabled
from core.error_handling import ForbiddenError, NotFoundError


def _trip_visibility(trip: Any) -> str:
    return getattr(trip, "visibility", "private") or "private"


def is_owner(actor_user_id: str | None, resource_user_id: str | None) -> bool:
    return bool(actor_user_id and resource_user_id and actor_user_id == resource_user_id)


def can_view_trip(actor_user_id: str | None, trip: Any) -> bool:
    if trip is None:
        return False
    if is_owner(actor_user_id, getattr(trip, "user_id", None)):
        return True
    if _trip_visibility(trip) != "public":
        return False
    if actor_user_id is None:
        # Stage 5: anonymous public read only when explicitly enabled.
        return public_read_enabled()
    return True


def can_edit_trip(actor_user_id: str | None, trip: Any) -> bool:
    return trip is not None and is_owner(actor_user_id, getattr(trip, "user_id", None))


def can_view_media(actor_user_id: str | None, media: Any, trip: Any | None = None) -> bool:
    if media is None:
        return False
    if is_owner(actor_user_id, getattr(media, "user_id", None)):
        return True
    if trip is None:
        return False
    # Delegate to trip visibility (includes anonymous-public flag).
    return can_view_trip(actor_user_id, trip)


def can_edit_media(actor_user_id: str | None, media: Any) -> bool:
    return media is not None and is_owner(actor_user_id, getattr(media, "user_id", None))


def can_post_trip_chat(actor_user_id: str | None, trip: Any) -> bool:
    # Chat mutations remain auth-only and owner-only for now.
    return can_edit_trip(actor_user_id, trip)


def can_rate_trip(actor_user_id: str | None, trip: Any) -> bool:
    # Q18=B: ratings mutation requires auth.
    if actor_user_id is None or trip is None:
        return False
    return can_view_trip(actor_user_id, trip)


def require_media_view(actor_user_id: str | None, media: Any, trip: Any | None, media_id: str) -> Any:
    if media is None:
        raise NotFoundError("Media", media_id)
    if not can_view_media(actor_user_id, media, trip=trip):
        raise ForbiddenError("У вас нет доступа к этому файлу")
    return media


def require_media_edit(actor_user_id: str | None, media: Any, media_id: str) -> Any:
    if media is None:
        raise NotFoundError("Media", media_id)
    if not can_edit_media(actor_user_id, media):
        raise ForbiddenError("У вас нет доступа к этому файлу")
    return media


def require_trip_view(actor_user_id: str | None, trip: Any, trip_id: str) -> Any:
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    if not can_view_trip(actor_user_id, trip):
        raise ForbiddenError("У вас нет доступа к этому путешествию")
    return trip


def require_trip_edit(actor_user_id: str | None, trip: Any, trip_id: str) -> Any:
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    if not can_edit_trip(actor_user_id, trip):
        raise ForbiddenError("Только владелец может изменять эту поездку")
    return trip
