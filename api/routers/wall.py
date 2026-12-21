import logging
from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy.orm import Session

from api.deps import get_current_user
from api.schemas import StrictModel
from core.database import UserModel, get_db, get_db_tx, get_media_by_id
from core.error_handling import ErrorCodes, ForbiddenError, NotFoundError, TravelError, ValidationError
from core.services.wall import batch_update_layout, build_wall_update_fields, update_wall_item, wall_item_response
from core.observability import log_event

router = APIRouter()
logger = logging.getLogger(__name__)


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
    log_event(logger, logging.INFO, "wall.layout.start", user_id=current_user.id, items_count=len(payload.items))
    batch_update_layout(user_id=current_user.id, items=[i.model_dump(exclude_none=True) for i in payload.items], expected_updated_at=payload.expected_updated_at, db=db)
    log_event(logger, logging.INFO, "wall.layout.ok", user_id=current_user.id, items_count=len(payload.items))
    return {"success": True, "updated": len(payload.items)}


@router.put("/wall/items/{trip_id}")
def put_wall_item(trip_id: str, payload: WallItemUpdateRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    log_event(logger, logging.INFO, "wall.item.update.start", user_id=current_user.id, trip_id=trip_id)
    fields = build_wall_update_fields(db=db, user_id=current_user.id, payload=payload)
    item = update_wall_item(trip_id=trip_id, user_id=current_user.id, db=db, expected_updated_at=payload.expected_updated_at, **fields)
    log_event(logger, logging.INFO, "wall.item.update.ok", user_id=current_user.id, trip_id=trip_id)
    return {"success": True, "item": wall_item_response(trip_id, item)}
