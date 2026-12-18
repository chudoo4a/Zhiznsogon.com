import mimetypes
from datetime import datetime
from pathlib import Path
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response

from api.deps import get_current_user
from api.schemas import MediaCreateRequest, MediaListResponse, MediaPublic, MediaResponse, MediaUpdateRequest
from api.trip_utils import media_dict as _media_dict, require_owned_trip as _require_owned_trip, require_trip_exists as _require_trip_exists
from core.auth import decode_access_token
from core.database import (
    UserModel,
    clear_media_coordinates,
    create_media as db_create_media,
    get_media_by_id,
    get_media_by_trip,
    get_user_by_id,
    update_media_coordinates,
    get_trip_by_id,
)
from core.error_handling import ErrorCodes, ForbiddenError, NotFoundError, TravelError, UnauthorizedError, ValidationError
from media.metadata import extract_exif_metadata
from media.storage import (
    delete_stored_file,
    get_max_upload_bytes,
    infer_media_type,
    move_to_trash,
    resolve_stored_path,
    sanitize_filename,
    save_upload,
    validate_image_magic_bytes,
    validate_media_type,
)
from media.thumbnails import make_thumbnail_bytes
import logging
from sqlalchemy.exc import IntegrityError

logger = logging.getLogger("travel_website.api")
router = APIRouter()

@router.post("/media", response_model=MediaResponse)
async def create_media_entry(
    payload: MediaCreateRequest,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """Create a metadata-only media entry owned by the authenticated user."""
    if payload.trip_id is not None:
        _require_owned_trip(payload.trip_id, current_user)
    media = db_create_media(
        trip_id=payload.trip_id,
        user_id=current_user.id,
        file_name=payload.file_name,
        media_type=payload.media_type,
        lat=payload.lat,
        lng=payload.lng,
        altitude=payload.altitude,
        taken_at=payload.taken_at,
    )
    return {"success": True, "media": _media_dict(media)}


@router.post("/media/upload", response_model=MediaResponse)
async def upload_media(
    file: UploadFile = File(...),
    trip_id: Optional[str] = Form(None),
    media_type: Optional[str] = Form(None),
    lat: Annotated[Optional[float], Form(ge=-90, le=90)] = None,
    lng: Annotated[Optional[float], Form(ge=-180, le=180)] = None,
    altitude: Optional[float] = Form(None),
    taken_at: Optional[datetime] = Form(None),
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """Upload a media file and persist its metadata."""
    logger.info("ACTION media.upload user_id=%s trip_id=%s filename=%r", current_user.id, trip_id, file.filename)
    if trip_id:
        _require_owned_trip(trip_id, current_user)

    filename = file.filename or ""
    resolved_media_type = (
        validate_media_type(media_type)
        if media_type
        else infer_media_type(filename, file.content_type)
    )
    safe_name = sanitize_filename(filename)

    limit = get_max_upload_bytes()
    try:
        content = await file.read(limit + 1)
    finally:
        await file.close()
    if not content:
        raise TravelError(
            code=ErrorCodes.UPLOAD_FAILED,
            message="Пустой файл",
            status=400,
        )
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

    stored_path = save_upload(content, filename)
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
        )
    except Exception:
        delete_stored_file(stored_path)
        raise
    logger.info("RESULT media.upload ok user_id=%s media_id=%s trip_id=%s", current_user.id, media.id, media.trip_id)
    if trip_id:
        try:
            t = get_trip_by_id(trip_id)
            if t:
                if resolved_media_type == "photo":
                    msg = f"добавил(а) новые фото в «{t.name}» — зацените! 📸"
                else:
                    msg = f"добавил(а) новые файлы в «{t.name}» — загляните! 🎬"
                create_trip_event(trip_id=trip_id, user_id=current_user.id, event_type="media_added", trip_name=t.name, message=msg)
        except Exception:
            pass
    return {"success": True, "media": _media_dict(media)}


@router.get("/trips/{trip_id}/media", response_model=MediaListResponse)
async def list_trip_media(
    trip_id: str,
    current_user: UserModel = Depends(get_current_user),
    limit: int = 500,
    offset: int = 0,
) -> dict:
    """List media attached to a trip (readable by any authenticated user)."""
    trip = get_trip_by_id(trip_id)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    if limit < 1:
        limit = 1
    if limit > 1000:
        limit = 1000
    if offset < 0:
        offset = 0
    items = get_media_by_trip(trip_id, limit=limit, offset=offset)
    return {"success": True, "media": [_media_dict(item) for item in items]}


@router.get("/media/{media_id}/file")
async def download_media_file(
    media_id: str,
    request: Request,
    token: Optional[str] = Query(default=None),
):
    """Download the stored file of a media entry owned by the current user."""
    # Allow token via query param for <img>/<video> tags
    if token:
        try:
            payload = decode_access_token(token)
            user = get_user_by_id(payload["sub"])
        except Exception:
            user = None
        if user is None:
            raise UnauthorizedError("Требуется авторизация")
        current_user = user
    else:
        # Fallback to Bearer header
        auth = request.headers.get("authorization") or request.headers.get("Authorization")
        if not auth or not auth.lower().startswith("bearer "):
            raise UnauthorizedError("Требуется авторизация")
        try:
            payload = decode_access_token(auth.split(" ", 1)[1].strip())
            user = get_user_by_id(payload["sub"])
        except Exception:
            raise UnauthorizedError("Требуется авторизация")
        if user is None:
            raise UnauthorizedError("Требуется авторизация")
        current_user = user
    media = get_media_by_id(media_id)
    if media is None:
        raise NotFoundError("Media", media_id)
    if media.user_id != current_user.id:
        if not media.trip_id:
            raise ForbiddenError("У вас нет доступа к этому файлу")
        trip = get_trip_by_id(media.trip_id)
        if trip is None:
            raise ForbiddenError("У вас нет доступа к этому файлу")
    path = resolve_stored_path(media.file_path)
    if path is None or not path.is_file():
        raise NotFoundError("MediaFile", media_id)
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    safe_name = media.file_name.replace("\r", "_").replace("\n", "_").replace('"', "_")
    # Basic ASCII fallback; keep it simple
    try:
        safe_name.encode("ascii")
        cd = f'inline; filename="{safe_name}"'
    except UnicodeEncodeError:
        import urllib.parse
        cd = f"inline; filename=\"file\"; filename*=UTF-8''{urllib.parse.quote(media.file_name)}"
    return FileResponse(
        path,
        media_type=media_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": cd,
        },
    )


@router.get("/media/{media_id}/thumb")
async def download_media_thumb(
    media_id: str,
    request: Request,
    token: Optional[str] = Query(default=None),
):
    """Return a JPEG thumbnail for a photo owned by the current user."""
    if token:
        try:
            payload = decode_access_token(token)
            user = get_user_by_id(payload["sub"])
        except Exception:
            user = None
        if user is None:
            raise UnauthorizedError("Требуется авторизация")
        current_user = user
    else:
        auth = request.headers.get("authorization") or request.headers.get("Authorization")
        if not auth or not auth.lower().startswith("bearer "):
            raise UnauthorizedError("Требуется авторизация")
        try:
            payload = decode_access_token(auth.split(" ", 1)[1].strip())
            user = get_user_by_id(payload["sub"])
        except Exception:
            raise UnauthorizedError("Требуется авторизация")
        if user is None:
            raise UnauthorizedError("Требуется авторизация")
        current_user = user
    media = get_media_by_id(media_id)
    if media is None:
        raise NotFoundError("Media", media_id)
    if media.user_id != current_user.id:
        if not media.trip_id:
            raise ForbiddenError("У вас нет доступа к этому файлу")
        trip = get_trip_by_id(media.trip_id)
        if trip is None:
            raise ForbiddenError("У вас нет доступа к этому файлу")
    if (media.media_type or "").lower() != "photo":
        raise NotFoundError("MediaThumb", media_id)
    path = resolve_stored_path(media.file_path)
    if path is None or not path.is_file():
        raise NotFoundError("MediaFile", media_id)
    try:
        data = path.read_bytes()
    except OSError:
        raise NotFoundError("MediaFile", media_id)
    thumb = make_thumbnail_bytes(data, max_size=320, quality=75)
    if thumb is None:
        raise NotFoundError("MediaThumb", media_id)
    return Response(
        content=thumb,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "private, max-age=60",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.patch("/media/{media_id}", response_model=MediaResponse)
async def update_media(
    media_id: str,
    payload: MediaUpdateRequest,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """Обновить координаты (геометки) для медиа, принадлежащего текущему пользователю."""
    logger.info(
        "ACTION media.update user_id=%s media_id=%s clear=%s lat=%s lng=%s",
        current_user.id,
        media_id,
        payload.clear_coordinates,
        payload.lat,
        payload.lng,
    )
    media = get_media_by_id(media_id)
    if media is None:
        raise NotFoundError("Media", media_id)
    if media.user_id != current_user.id:
        raise ForbiddenError("У вас нет доступа к этому файлу")

    if payload.clear_coordinates:
        updated = clear_media_coordinates(media_id)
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
        )
    if updated is None:
        raise NotFoundError("Media", media_id)
    logger.info("RESULT media.update ok user_id=%s media_id=%s", current_user.id, media_id)
    return {"success": True, "media": _media_dict(updated)}


@router.delete("/media/{media_id}")
async def delete_media(
    media_id: str,
    current_user: UserModel = Depends(get_current_user),
):
    """Переместить файл медиа в корзину (uploads/trash) и удалить запись БД."""
    logger.info("ACTION media.delete user_id=%s media_id=%s", current_user.id, media_id)
    media = get_media_by_id(media_id)
    if media is None:
        raise NotFoundError("Media", media_id)
    if media.user_id != current_user.id:
        raise ForbiddenError("У вас нет доступа к этому файлу")
    try:
        moved_ok = move_to_trash(media.file_path)
    except Exception as e:
        logger.error("media.delete move_to_trash failed media_id=%s err=%s", media_id, e)
        raise TravelError(
            code=ErrorCodes.STORAGE_FAILED,
            message="Не удалось переместить файл в корзину; удаление отменено",
            status=500,
        )
    if moved_ok is False:
        logger.error("media.delete move_to_trash returned False media_id=%s file_path=%s", media_id, media.file_path)
        raise TravelError(
            code=ErrorCodes.STORAGE_FAILED,
            message="Не удалось переместить файл в корзину; удаление отменено",
            status=500,
        )
    from core.database import Repository
    repo = Repository(type(media))
    try:
        repo.delete(media)
    except IntegrityError as exc:
        logger.error("RESULT media.delete failed user_id=%s media_id=%s detail=%s", current_user.id, media_id, exc)
        raise TravelError(code=ErrorCodes.STORAGE_FAILED, message="Не удалось удалить медиа", status=500)
    logger.info("RESULT media.delete ok user_id=%s media_id=%s", current_user.id, media_id)
    return {"success": True, "deleted_id": media_id}

def get_error_response(error: TravelError) -> dict:
    """Convert TravelError to standardized API response."""
    return {
        "success": False,
        "error": {
            "code": error.code,
            "message": error.message,
            "status": error.status,
            "metadata": error.metadata,
        },
    }


# Catch-all route for unmatched paths - returns standardized 404
