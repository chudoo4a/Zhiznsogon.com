from __future__ import annotations

import logging
import mimetypes
from pathlib import Path

from fastapi.responses import FileResponse

from core.database import (
    clear_cover_media_references,
    clear_media_coordinates,
    get_media_by_id,
    get_media_by_trip,
    get_trip_by_id,
    update_media_coordinates,
)
from core.db.session import run_after_commit
from core.error_handling import NotFoundError, TravelError, ErrorCodes
from core.policy import require_media_edit, require_media_view
from media.storage import default_storage, move_to_trash

logger = logging.getLogger("travel_website.api")


def _cleanup_deleted_media_file(file_path: str | None) -> None:
    if not file_path:
        return
    try:
        moved_ok = move_to_trash(file_path)
    except Exception as e:
        logger.error("media.delete move_to_trash failed err=%s path=%s", e, file_path)
        moved_ok = False
    if moved_ok is False:
        logger.warning("media.delete file not moved to trash (will remain orphan) file_path=%s", file_path)
    try:
        pth = default_storage.resolve(file_path)
        if pth is not None:
            tp = pth.with_name(pth.name + ".thumb.jpg")
            if tp.exists():
                tp.unlink()
    except Exception:
        pass


def list_trip_media_items(*, db, current_user_id: str, trip_id: str, limit: int, offset: int):
    from api.trip_utils import require_trip_read_access
    # require trip read access
    from core.database import get_trip_by_id as _get_trip
    from core.error_handling import NotFoundError as _NF
    trip = _get_trip(trip_id, db=db)
    if trip is None:
        raise _NF("Trip", trip_id)
    from core.policy import require_trip_view
    require_trip_view(current_user_id, trip, trip_id)
    limit = max(1, min(int(limit), 1000))
    offset = max(0, int(offset))
    return get_media_by_trip(trip_id, limit=limit, offset=offset, db=db)


def update_media_item(*, db, current_user_id: str, media_id: str, payload) -> object:
    media = get_media_by_id(media_id, db=db)
    require_media_edit(current_user_id, media, media_id)
    if payload.clear_coordinates:
        updated = clear_media_coordinates(media_id, db=db)
    else:
        if payload.lat is None or payload.lng is None:
            raise TravelError(
                code=ErrorCodes.VALIDATION_ERROR,
                message="Нужно указать и lat, и lng, либо установить clear_coordinates=true",
                status=422,
                metadata={"field": "lat/lng"},
            )
        updated = update_media_coordinates(
            media_id,
            lat=payload.lat,
            lng=payload.lng,
            altitude=payload.altitude,
            db=db,
        )
    if updated is None:
        raise NotFoundError("Media", media_id)
    return updated


def delete_media_item(*, db, current_user_id: str, media_id: str) -> str:
    media = get_media_by_id(media_id, db=db)
    require_media_edit(current_user_id, media, media_id)
    try:
        clear_cover_media_references(media_id, db=db)
    except Exception:
        logger.warning("Failed to clear cover references for media %s", media_id, exc_info=True)
    file_path = media.file_path
    try:
        db.delete(media)
        db.flush()
    except Exception as exc:
        logger.error("RESULT media.delete failed user_id=%s media_id=%s detail=%s", current_user_id, media_id, exc)
        raise TravelError(code=ErrorCodes.STORAGE_FAILED, message="Не удалось удалить медиа", status=500)
    run_after_commit(db, _cleanup_deleted_media_file, file_path)
    return media_id
