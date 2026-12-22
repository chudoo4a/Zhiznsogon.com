from __future__ import annotations

import logging

from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy.orm import Session

from api.deps import get_current_user
from api.schemas import StrictModel
from core.database import UserModel, get_db, get_db_tx
from core.observability import log_event
from core.services.expenses_usecases import (
    add_calculator_point,
    add_participant,
    create_expense,
    delete_calculator_point,
    delete_expense as svc_delete_expense,
    delete_participant as svc_delete_participant,
    get_summary,
    list_calculator_points,
    list_expenses as svc_list_expenses,
    list_participants as svc_list_participants,
    update_expense as svc_update_expense,
)

router = APIRouter()
logger = logging.getLogger(__name__)


class ParticipantCreateRequest(StrictModel):
    name: str = Field(min_length=1, max_length=100)
    user_id: Optional[str] = None


class ExpenseCreateRequest(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    amount: float = Field(gt=0, le=1_000_000_000)
    currency: str = Field(default="RUB", min_length=1, max_length=8)
    paid_by_participant_id: str = Field(min_length=1)
    participant_ids: List[str] = Field(min_length=1, max_length=200)
    calculator_point_id: Optional[str] = None


class CalculatorPointCreateRequest(StrictModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    name: Optional[str] = Field(default=None, max_length=120)


@router.get("/trips/{trip_id}/expenses/calculator-points")
def get_calculator_points(trip_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return {"success": True, "points": list_calculator_points(db=db, current_user_id=current_user.id, trip_id=trip_id)}


@router.post("/trips/{trip_id}/expenses/calculator-points")
def post_calculator_point(trip_id: str, payload: CalculatorPointCreateRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    point = add_calculator_point(db=db, current_user=current_user, trip_id=trip_id, lat=payload.lat, lng=payload.lng, name=payload.name)
    return {"success": True, "point": point}


@router.delete("/trips/{trip_id}/expenses/calculator-points/{point_id}")
def remove_calculator_point(trip_id: str, point_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    delete_calculator_point(db=db, current_user=current_user, trip_id=trip_id, point_id=point_id)
    return {"success": True}


@router.get("/trips/{trip_id}/expenses/participants")
def get_expense_participants(trip_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return {"success": True, "participants": svc_list_participants(db=db, current_user_id=current_user.id, trip_id=trip_id)}


@router.post("/trips/{trip_id}/expenses/participants")
def post_expense_participant(trip_id: str, payload: ParticipantCreateRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    log_event(logger, logging.INFO, "expenses.participant.add.start", user_id=current_user.id, trip_id=trip_id, name=payload.name)
    p = add_participant(db=db, current_user=current_user, trip_id=trip_id, name=payload.name, user_id=payload.user_id)
    log_event(logger, logging.INFO, "expenses.participant.add.ok", user_id=current_user.id, trip_id=trip_id, participant_id=p.get("id") if isinstance(p, dict) else None)
    return {"success": True, "participant": p}


@router.delete("/trips/{trip_id}/expenses/participants/{participant_id}")
def delete_expense_participant(trip_id: str, participant_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    log_event(logger, logging.INFO, "expenses.participant.delete.start", user_id=current_user.id, trip_id=trip_id, participant_id=participant_id)
    svc_delete_participant(db=db, current_user=current_user, trip_id=trip_id, participant_id=participant_id)
    log_event(logger, logging.INFO, "expenses.participant.delete.ok", user_id=current_user.id, trip_id=trip_id, participant_id=participant_id)
    return {"success": True}


@router.get("/trips/{trip_id}/expenses")
def get_expenses(trip_id: str, calculator_point_id: str | None = None, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return {"success": True, "expenses": svc_list_expenses(db=db, current_user_id=current_user.id, trip_id=trip_id, calculator_point_id=calculator_point_id)}


@router.post("/trips/{trip_id}/expenses")
def post_expense(trip_id: str, payload: ExpenseCreateRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    log_event(logger, logging.INFO, "expenses.create.start", user_id=current_user.id, trip_id=trip_id, amount=getattr(payload, 'amount', None))
    expense = create_expense(db=db, current_user=current_user, trip_id=trip_id, payload=payload)
    log_event(logger, logging.INFO, "expenses.create.ok", user_id=current_user.id, trip_id=trip_id, expense_id=expense.get("id") if isinstance(expense, dict) else None)
    return {"success": True, "expense": expense}


@router.put("/trips/{trip_id}/expenses/{expense_id}")
def put_expense(trip_id: str, expense_id: str, payload: ExpenseCreateRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    log_event(logger, logging.INFO, "expenses.update.start", user_id=current_user.id, trip_id=trip_id, expense_id=expense_id)
    expense = svc_update_expense(db=db, current_user=current_user, trip_id=trip_id, expense_id=expense_id, payload=payload)
    log_event(logger, logging.INFO, "expenses.update.ok", user_id=current_user.id, trip_id=trip_id, expense_id=expense_id)
    return {"success": True, "expense": expense}


@router.delete("/trips/{trip_id}/expenses/{expense_id}")
def delete_expense(trip_id: str, expense_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    log_event(logger, logging.INFO, "expenses.delete.start", user_id=current_user.id, trip_id=trip_id, expense_id=expense_id)
    result = svc_delete_expense(db=db, current_user=current_user, trip_id=trip_id, expense_id=expense_id)
    log_event(logger, logging.INFO, "expenses.delete.ok", user_id=current_user.id, trip_id=trip_id, expense_id=expense_id)
    return {"success": True, **(result or {})}


@router.get("/trips/{trip_id}/expenses/summary")
def get_expenses_summary(trip_id: str, calculator_point_id: str | None = None, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    summary = get_summary(db=db, current_user_id=current_user.id, trip_id=trip_id, calculator_point_id=calculator_point_id)
    return {"success": True, **summary}
