import logging

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import get_current_user
from api.schemas import (
    LocationBatchRequest,
    LocationBatchResponse,
    LocationLatestResponse,
    LocationLiveResponse,
    LocationSettingsResponse,
    LocationSettingsUpdateRequest,
)
from core.database import UserModel, get_db, get_db_tx
from core.services.location_service import get_latest, get_settings, ingest_batch, list_live, update_settings
from core.observability import log_event

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/location/settings", response_model=LocationSettingsResponse)
def get_location_settings(current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    settings = get_settings(user_id=current_user.id, db=db)
    return {"success": True, "settings": settings}


@router.patch("/location/settings", response_model=LocationSettingsResponse)
def patch_location_settings(
    payload: LocationSettingsUpdateRequest,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
) -> dict:
    log_event(logger, logging.INFO, "location.settings.update.start", user_id=current_user.id)
    settings = update_settings(
        user_id=current_user.id,
        sharing_enabled=payload.sharing_enabled,
        mode=payload.mode,
        interval_minutes=payload.interval_minutes,
        visibility=payload.visibility,
        db=db,
    )
    log_event(logger, logging.INFO, "location.settings.update.ok", user_id=current_user.id, mode=settings.get("mode"), sharing_enabled=settings.get("sharing_enabled"))
    return {"success": True, "settings": settings}


@router.post("/location/batch", response_model=LocationBatchResponse)
def post_location_batch(
    payload: LocationBatchRequest,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
) -> dict:
    log_event(logger, logging.INFO, "location.batch.start", user_id=current_user.id, points=len(payload.points), device_id=payload.device_id)
    result = ingest_batch(
        user_id=current_user.id,
        device_id=payload.device_id,
        points=[p.model_dump() for p in payload.points],
        db=db,
    )
    log_event(logger, logging.INFO, "location.batch.ok", user_id=current_user.id, accepted=result["accepted"], duplicates=result["duplicates"], rejected=result["rejected"])
    return {"success": True, **result}


@router.get("/location/me/latest", response_model=LocationLatestResponse)
def get_my_latest_location(current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    result = get_latest(user_id=current_user.id, db=db)
    return {"success": True, **result}


@router.get("/location/live", response_model=LocationLiveResponse)
def get_live_locations(current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    items = list_live(current_user_id=current_user.id, db=db)
    return {"success": True, "items": items}
