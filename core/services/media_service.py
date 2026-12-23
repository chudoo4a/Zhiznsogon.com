from __future__ import annotations

import logging
import mimetypes
import urllib.parse
from datetime import datetime

from fastapi.responses import FileResponse, Response

from api.trip_utils import require_owned_trip, require_trip_read_access
from core.database import (
    clear_cover_media_references,
    clear_media_coordinates,
    create_media as db_create_media,
    create_trip_event,
    get_media_by_id,
    get_media_by_trip,
    get_trip_by_id,
    update_media_coordinates,
)
from core.db.session import run_after_commit
from core.db.models import TripMapMarkerMediaModel, TripMapMarkerModel
from core.error_handling import ErrorCodes, NotFoundError, TravelError, UnauthorizedError
from core.policy import require_media_edit, require_media_view
from media.metadata import extract_exif_metadata
from media.storage import (
    default_storage,
    get_max_upload_bytes,
    infer_media_type,
    move_to_trash,
    sanitize_filename,
    validate_image_magic_bytes,
    validate_media_type,
)
from media.thumbnails import make_thumbnail_bytes

logger = logging.getLogger("travel_website.api")


def resolve_media_user(*, request, db):
    from core.services.auth_service import resolve_user_from_request
    return resolve_user_from_request(request, db)


def resolve_optional_media_user(*, request, db):
    from core.services.auth_service import resolve_optional_user_from_request
    return resolve_optional_user_from_request(request, db)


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


def create_media_entry(*, db, current_user, payload):
    if payload.trip_id is not None:
        require_owned_trip(payload.trip_id, current_user, db=db)
    media = db_create_media(
        trip_id=payload.trip_id,
        user_id=current_user.id,
        file_name=payload.file_name,
        media_type=payload.media_type,
        lat=payload.lat,
        lng=payload.lng,
        altitude=payload.altitude,
        taken_at=payload.taken_at,
        db=db,
    )
    return media


def upload_media_item(
    *,
    db,
    current_user,
    content: bytes,
    filename: str,
    content_type: str | None,
    trip_id: str | None,
    media_type: str | None,
    lat: float | None,
    lng: float | None,
    altitude: float | None,
    taken_at: datetime | None,
):
    if trip_id:
        require_owned_trip(trip_id, current_user, db=db)

    resolved_media_type = (
        validate_media_type(media_type)
        if media_type
        else infer_media_type(filename, content_type)
    )
    safe_name = sanitize_filename(filename)

    limit = get_max_upload_bytes()
    if not content:
        raise TravelError(code=ErrorCodes.UPLOAD_FAILED, message="Пустой файл", status=400)
    if len(content) > limit:
        raise TravelError(
            code=ErrorCodes.UPLOAD_FAILED,
            message=f"Файл слишком большой (максимум {limit} байт)",
            status=413,
            metadata={"limit": limit},
        )

    if resolved_media_type == "photo":
        validate_image_magic_bytes(content)
        exif = extract_exif_metadata(content)
        if lat is None:
            lat = exif.get("lat")
        if lng is None:
            lng = exif.get("lng")
        if altitude is None:
            altitude = exif.get("altitude")
        if taken_at is None:
            taken_at = exif.get("taken_at")

    stored_path = default_storage.save(content, filename)
    try:
        media = db_create_media(
            trip_id=trip_id or None,
            user_id=current_user.id,
            file_name=safe_name,
            media_type=resolved_media_type,
            lat=lat,
            lng=lng,
            altitude=altitude,
            taken_at=taken_at,
            file_path=stored_path,
            db=db,
        )
    except Exception:
        default_storage.delete(stored_path)
        raise

    if trip_id:
        try:
            t = get_trip_by_id(trip_id, db=db)
            if t:
                if resolved_media_type == "photo":
                    msg = f"добавил(а) новые фото в «{t.name}» — зацените! 📸"
                else:
                    msg = f"добавил(а) новые файлы в «{t.name}» — загляните! 🎬"
                create_trip_event(
                    trip_id=trip_id,
                    user_id=current_user.id,
                    event_type="media_added",
                    trip_name=t.name,
                    message=msg,
                    db=db,
                )
        except Exception:
            logger.warning("Failed to create media_added event for trip %s", trip_id, exc_info=True)
    return media


def list_trip_media_items_for_user(*, db, current_user, trip_id: str, limit: int, offset: int):
    require_trip_read_access(trip_id, current_user, db=db)
    limit = max(1, min(int(limit), 1000))
    offset = max(0, int(offset))
    return get_media_by_trip(trip_id, limit=limit, offset=offset, db=db)


def update_media_item(*, db, current_user, media_id: str, payload) -> object:
    media = get_media_by_id(media_id, db=db)
    require_media_edit(current_user.id, media, media_id)
    if (
        payload.lat is None
        and payload.lng is None
        and payload.altitude is None
        and not payload.clear_coordinates
    ):
        return media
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
        # Collect affected map markers before media delete (DB cascade removes links).
        affected_marker_ids = [
            row[0]
            for row in db.query(TripMapMarkerMediaModel.marker_id).filter_by(media_id=media_id).all()
        ]
        db.delete(media)
        db.flush()
        # Policy A: remove empty photo markers left after media deletion.
        for marker_id in affected_marker_ids:
            marker = db.query(TripMapMarkerModel).filter_by(id=marker_id).first()
            if marker is None:
                continue
            remaining = db.query(TripMapMarkerMediaModel.id).filter_by(marker_id=marker_id).first()
            if remaining is None and marker.type == "photo":
                db.delete(marker)
        if affected_marker_ids:
            db.flush()
    except Exception as exc:
        logger.error("RESULT media.delete failed user_id=%s media_id=%s detail=%s", current_user_id, media_id, exc)
        raise TravelError(code=ErrorCodes.STORAGE_FAILED, message="Не удалось удалить медиа", status=500)
    run_after_commit(db, _cleanup_deleted_media_file, file_path)
    return media_id


def _content_disposition_inline(file_name: str) -> str:
    safe_name = (file_name or "file").replace("\r", "_").replace("\n", "_").replace('"', "_")
    try:
        safe_name.encode("ascii")
        return f'inline; filename="{safe_name}"'
    except UnicodeEncodeError:
        return f"inline; filename=\"file\"; filename*=UTF-8''{urllib.parse.quote(file_name or 'file')}"


def get_media_file_response(*, db, current_user_id: str, media_id: str):
    media = get_media_by_id(media_id, db=db)
    trip = get_trip_by_id(media.trip_id, db=db) if media and media.trip_id else None
    require_media_view(current_user_id, media, trip, media_id)
    path = default_storage.resolve(media.file_path)
    if path is None or not path.is_file():
        raise NotFoundError("MediaFile", media_id)
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(
        path,
        media_type=media_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": _content_disposition_inline(media.file_name),
        },
    )


def get_media_thumb_response(*, db, current_user_id: str, media_id: str):
    media = get_media_by_id(media_id, db=db)
    trip = get_trip_by_id(media.trip_id, db=db) if media and media.trip_id else None
    require_media_view(current_user_id, media, trip, media_id)
    if (media.media_type or "").lower() != "photo":
        raise NotFoundError("MediaThumb", media_id)
    path = default_storage.resolve(media.file_path)
    if path is None or not path.is_file():
        raise NotFoundError("MediaFile", media_id)
    thumb_path = path.with_name(path.name + ".thumb.jpg")
    thumb = None
    if thumb_path.is_file():
        try:
            thumb = thumb_path.read_bytes()
        except OSError:
            thumb = None
    if thumb is None:
        try:
            data = path.read_bytes()
        except OSError:
            raise NotFoundError("MediaFile", media_id)
        thumb = make_thumbnail_bytes(data, max_size=320, quality=75)
        if thumb is None:
            raise NotFoundError("MediaThumb", media_id)
        try:
            thumb_path.write_bytes(thumb)
        except OSError:
            pass
    return Response(
        content=thumb,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "private, max-age=86400",
            "X-Content-Type-Options": "nosniff",
        },
    )
