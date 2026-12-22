from __future__ import annotations

import logging
from typing import Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy.orm import Session

from api.deps import get_current_user
from api.schemas import StrictModel
from core.database import UserModel, get_db, get_db_tx
from core.observability import log_event
from core.services.map_markers_usecases import (
    attach_marker_media,
    create_marker,
    delete_marker,
    detach_marker_media,
    list_markers,
    reorder_markers,
    update_marker,
)

router = APIRouter()
logger = logging.getLogger(__name__)


class MapMarkerCreateRequest(StrictModel):
    type: Literal["note", "photo", "album"] = Field(description="Marker type: note/photo/album")
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    text: Optional[str] = Field(default=None, max_length=5000)
    sort_order: Optional[float] = Field(default=None, allow_inf_nan=False)


class MapMarkerUpdateRequest(StrictModel):
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    text: Optional[str] = Field(default=None, max_length=5000)
    sort_order: Optional[float] = Field(default=None, allow_inf_nan=False)


class MapMarkerAttachMediaRequest(StrictModel):
    media_ids: list[str] = Field(min_length=1, max_length=200)


class MapMarkerReorderRequest(StrictModel):
    ordered_ids: list[str] = Field(default_factory=list, max_length=2000)


@router.get("/trips/{trip_id}/map-markers")
def get_trip_map_markers(trip_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return {"success": True, "markers": list_markers(db=db, current_user_id=current_user.id, trip_id=trip_id)}


@router.post("/trips/{trip_id}/map-markers")
def post_trip_map_marker(trip_id: str, payload: MapMarkerCreateRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    log_event(logger, logging.INFO, "map_markers.create.start", user_id=current_user.id, trip_id=trip_id, marker_type=payload.type)
    marker = create_marker(db=db, current_user=current_user, trip_id=trip_id, payload=payload)
    log_event(logger, logging.INFO, "map_markers.create.ok", user_id=current_user.id, trip_id=trip_id, marker_id=marker.get("id"))
    return {"success": True, "marker": marker}


@router.post("/trips/{trip_id}/map-markers/reorder")
def post_trip_map_markers_reorder(trip_id: str, payload: MapMarkerReorderRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    log_event(logger, logging.INFO, "map_markers.reorder.start", user_id=current_user.id, trip_id=trip_id, count=len(payload.ordered_ids))
    markers = reorder_markers(db=db, current_user=current_user, trip_id=trip_id, ordered_ids=payload.ordered_ids)
    log_event(logger, logging.INFO, "map_markers.reorder.ok", user_id=current_user.id, trip_id=trip_id, count=len(markers))
    return {"success": True, "markers": markers}


@router.patch("/trips/{trip_id}/map-markers/{marker_id}")
def patch_trip_map_marker(trip_id: str, marker_id: str, payload: MapMarkerUpdateRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    log_event(logger, logging.INFO, "map_markers.update.start", user_id=current_user.id, trip_id=trip_id, marker_id=marker_id)
    marker = update_marker(db=db, current_user=current_user, trip_id=trip_id, marker_id=marker_id, payload=payload)
    log_event(logger, logging.INFO, "map_markers.update.ok", user_id=current_user.id, trip_id=trip_id, marker_id=marker_id)
    return {"success": True, "marker": marker}


@router.delete("/trips/{trip_id}/map-markers/{marker_id}")
def delete_trip_map_marker_route(trip_id: str, marker_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    log_event(logger, logging.INFO, "map_markers.delete.start", user_id=current_user.id, trip_id=trip_id, marker_id=marker_id)
    result = delete_marker(db=db, current_user=current_user, trip_id=trip_id, marker_id=marker_id)
    log_event(logger, logging.INFO, "map_markers.delete.ok", user_id=current_user.id, trip_id=trip_id, marker_id=marker_id)
    return {"success": True, **result}


@router.post("/trips/{trip_id}/map-markers/{marker_id}/media")
def post_trip_map_marker_media(trip_id: str, marker_id: str, payload: MapMarkerAttachMediaRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    log_event(logger, logging.INFO, "map_markers.media.attach.start", user_id=current_user.id, trip_id=trip_id, marker_id=marker_id, count=len(payload.media_ids))
    marker = attach_marker_media(db=db, current_user=current_user, trip_id=trip_id, marker_id=marker_id, media_ids=payload.media_ids)
    log_event(logger, logging.INFO, "map_markers.media.attach.ok", user_id=current_user.id, trip_id=trip_id, marker_id=marker_id)
    return {"success": True, "marker": marker}


@router.delete("/trips/{trip_id}/map-markers/{marker_id}/media/{media_id}")
def delete_trip_map_marker_media(trip_id: str, marker_id: str, media_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    log_event(logger, logging.INFO, "map_markers.media.detach.start", user_id=current_user.id, trip_id=trip_id, marker_id=marker_id, media_id=media_id)
    marker = detach_marker_media(db=db, current_user=current_user, trip_id=trip_id, marker_id=marker_id, media_id=media_id)
    log_event(logger, logging.INFO, "map_markers.media.detach.ok", user_id=current_user.id, trip_id=trip_id, marker_id=marker_id, media_id=media_id)
    return {"success": True, "marker": marker}
