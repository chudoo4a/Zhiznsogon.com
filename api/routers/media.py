import logging
from datetime import datetime
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy.orm import Session

from api.deps import get_current_user, get_optional_current_user
from core.config import public_read_enabled
from api.schemas import MediaCreateRequest, MediaListResponse, MediaResponse, MediaUpdateRequest
from api.trip_utils import media_dict as _media_dict
from core.database import UserModel, get_db, get_db_tx
from core.services.media_service import (
    create_media_entry as svc_create_media_entry,
    delete_media_item,
    get_media_file_response,
    get_media_thumb_response,
    list_trip_media_items_for_user,
    resolve_media_user,
    resolve_optional_media_user,
    update_media_item,
    upload_media_item,
)

logger = logging.getLogger("travel_website.api")
router = APIRouter()


@router.post("/media", response_model=MediaResponse)
def create_media_entry(
    payload: MediaCreateRequest,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
) -> dict:
    """Create a metadata-only media entry owned by the authenticated user."""
    media = svc_create_media_entry(db=db, current_user=current_user, payload=payload)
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
    db: Session = Depends(get_db_tx),
) -> dict:
    """Upload a media file and persist its metadata."""
    logger.info("ACTION media.upload user_id=%s trip_id=%s filename=%r", current_user.id, trip_id, file.filename)
    filename = file.filename or ""
    from media.storage import get_max_upload_bytes
    limit = get_max_upload_bytes()
    try:
        content = await file.read(limit + 1)
    finally:
        await file.close()

    media = upload_media_item(
        db=db,
        current_user=current_user,
        content=content,
        filename=filename,
        content_type=file.content_type,
        trip_id=trip_id,
        media_type=media_type,
        lat=lat,
        lng=lng,
        altitude=altitude,
        taken_at=taken_at,
    )
    logger.info("RESULT media.upload ok user_id=%s media_id=%s trip_id=%s", current_user.id, media.id, media.trip_id)
    return {"success": True, "media": _media_dict(media)}


@router.get("/trips/{trip_id}/media", response_model=MediaListResponse)
def list_trip_media(
    trip_id: str,
    current_user: UserModel | None = Depends(get_optional_current_user),
    limit: int = 500,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> dict:
    """List media attached to a trip (public readable anonymously when feature flag enabled)."""
    if current_user is None and not public_read_enabled():
        from core.error_handling import UnauthorizedError
        raise UnauthorizedError("Требуется авторизация")
    items = list_trip_media_items_for_user(db=db, current_user=current_user, trip_id=trip_id, limit=limit, offset=offset)
    return {"success": True, "media": [_media_dict(item) for item in items]}


@router.get("/media/{media_id}/file")
def download_media_file(
    media_id: str,
    request: Request,
    db: Session = Depends(get_db),
):
    """Download the stored file of a media entry (public when flag enabled)."""
    current_user = resolve_optional_media_user(request=request, db=db)
    if current_user is None and not public_read_enabled():
        from core.error_handling import UnauthorizedError
        raise UnauthorizedError("Требуется авторизация")
    return get_media_file_response(db=db, current_user_id=getattr(current_user, "id", None), media_id=media_id)


@router.get("/media/{media_id}/thumb")
def download_media_thumb(
    media_id: str,
    request: Request,
    db: Session = Depends(get_db),
):
    """Return a JPEG thumbnail for a photo (public when flag enabled)."""
    current_user = resolve_optional_media_user(request=request, db=db)
    if current_user is None and not public_read_enabled():
        from core.error_handling import UnauthorizedError
        raise UnauthorizedError("Требуется авторизация")
    return get_media_thumb_response(db=db, current_user_id=getattr(current_user, "id", None), media_id=media_id)


@router.patch("/media/{media_id}", response_model=MediaResponse)
def update_media(
    media_id: str,
    payload: MediaUpdateRequest,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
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
    updated = update_media_item(db=db, current_user=current_user, media_id=media_id, payload=payload)
    logger.info("RESULT media.update ok user_id=%s media_id=%s", current_user.id, media_id)
    return {"success": True, "media": _media_dict(updated)}


@router.delete("/media/{media_id}")
def delete_media(
    media_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
):
    """Переместить файл медиа в корзину (uploads/trash) и удалить запись БД."""
    logger.info("ACTION media.delete user_id=%s media_id=%s", current_user.id, media_id)
    deleted_id = delete_media_item(db=db, current_user_id=current_user.id, media_id=media_id)
    logger.info("RESULT media.delete ok user_id=%s media_id=%s", current_user.id, deleted_id)
    return {"success": True, "deleted_id": deleted_id}
