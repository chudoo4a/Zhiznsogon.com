from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy.orm import Session

from api.deps import get_current_user
from api.schemas import StrictModel
from core.database import UserModel, get_db, get_db_tx, get_media_by_id
from core.error_handling import ErrorCodes, ForbiddenError, NotFoundError, TravelError, ValidationError
from core.services.wall import ALLOWED_WALL_BGS, batch_update_layout, update_wall_item

router = APIRouter()


class WallLayoutItem(StrictModel):
    trip_id: str = Field(min_length=1)
    wall_x: Optional[float] = Field(default=None, ge=-5000, le=50000)
    wall_y: Optional[float] = Field(default=None, ge=-5000, le=100000)
    wall_w: Optional[float] = Field(default=None, ge=1, le=2000)
    wall_h: Optional[float] = Field(default=None, ge=1, le=1200)
    wall_order: Optional[float] = Field(default=None, ge=-100000, le=100000)
    expected_updated_at: Optional[str] = None


class WallLayoutBatchRequest(StrictModel):
    items: List[WallLayoutItem] = Field(default_factory=list, max_length=500)
    expected_updated_at: Optional[str] = None


class WallItemUpdateRequest(StrictModel):
    cover_media_id: Optional[str] = Field(default=None, max_length=100)
    clear_cover: Optional[bool] = False
    wall_size: Optional[str] = Field(default=None, pattern="^(s|m|l)$")
    wall_opacity: Optional[float] = Field(default=None, ge=0.05, le=1.0)
    wall_bg: Optional[str] = Field(default=None, max_length=64)
    clear_wall_bg: Optional[bool] = False
    wall_x: Optional[float] = Field(default=None, ge=-5000, le=50000)
    wall_y: Optional[float] = Field(default=None, ge=-5000, le=100000)
    wall_w: Optional[float] = Field(default=None, ge=1, le=2000)
    wall_h: Optional[float] = Field(default=None, ge=1, le=1200)
    wall_order: Optional[float] = Field(default=None, ge=-100000, le=100000)
    clear_wall_layout: Optional[bool] = False
    expected_updated_at: Optional[str] = None


@router.patch("/wall/layout")
def patch_wall_layout(payload: WallLayoutBatchRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    batch_update_layout(user_id=current_user.id, items=[i.model_dump(exclude_none=True) for i in payload.items], expected_updated_at=payload.expected_updated_at, db=db)
    return {"success": True, "updated": len(payload.items)}


@router.put("/wall/items/{trip_id}")
def put_wall_item(trip_id: str, payload: WallItemUpdateRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    fields = {}
    if payload.clear_cover:
        fields["cover_media_id"] = None
    elif payload.cover_media_id is not None:
        media = get_media_by_id(payload.cover_media_id, db=db)
        if media is None:
            raise NotFoundError("Media", payload.cover_media_id)
        if media.user_id != current_user.id:
            raise ForbiddenError("Нельзя использовать чужое медиа как обложку")
        if media.media_type != "photo":
            raise TravelError(code=ErrorCodes.VALIDATION_ERROR, message="Обложкой может быть только фото", status=422, metadata={"field": "cover_media_id"})
        fields["cover_media_id"] = payload.cover_media_id

    if payload.clear_wall_bg:
        fields["wall_bg"] = None
    elif payload.wall_bg is not None:
        if payload.wall_bg not in ALLOWED_WALL_BGS:
            raise ValidationError("Недопустимый фон карточки", field="wall_bg")
        fields["wall_bg"] = payload.wall_bg

    if payload.wall_size is not None:
        fields["wall_size"] = payload.wall_size
    if payload.wall_opacity is not None:
        fields["wall_opacity"] = payload.wall_opacity

    if payload.clear_wall_layout:
        for k in ("wall_x", "wall_y", "wall_w", "wall_h", "wall_order"):
            fields[k] = None
    else:
        for k in ("wall_x", "wall_y", "wall_w", "wall_h", "wall_order"):
            v = getattr(payload, k)
            if v is not None:
                fields[k] = v

    item = update_wall_item(trip_id=trip_id, user_id=current_user.id, db=db, expected_updated_at=payload.expected_updated_at, **fields)
    return {"success": True, "item": {
        "trip_id": trip_id,
        "cover_media_id": item.cover_media_id if item else None,
        "wall_size": item.wall_size if item else "m",
        "wall_opacity": item.wall_opacity if item else 1.0,
        "wall_order": item.wall_order if item else None,
        "wall_w": item.wall_w if item else None,
        "wall_h": item.wall_h if item else None,
        "wall_x": item.wall_x if item else None,
        "wall_y": item.wall_y if item else None,
        "wall_bg": item.wall_bg if item else None,
    }}
