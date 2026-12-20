from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy.orm import Session

from api.deps import get_current_user
from api.schemas import StrictModel
from core.database import (
    UserModel,
    add_trip_expense_participant,
    create_trip_expense,
    delete_trip_expense,
    delete_trip_expense_participant,
    get_db, get_db_tx,
    get_trip_by_id,
    get_user_by_id,
    list_trip_expense_participants,
    list_trip_expenses,
    update_trip_expense,
)
from core.error_handling import ForbiddenError, NotFoundError
from core.policy import require_trip_edit, require_trip_view
from core.services.expenses import calculate_balances, calculate_settlements

router = APIRouter()


def _get_trip_or_404(trip_id: str, db: Session):
    trip = get_trip_by_id(trip_id, db=db)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    return trip


def _require_owner(trip, current_user: UserModel):
    if trip.user_id != current_user.id:
        raise ForbiddenError("У вас нет доступа к этому путешествию")


def _participant_dict(p) -> dict:
    return {"id": p.id, "trip_id": p.trip_id, "name": p.name, "user_id": p.user_id, "created_at": p.created_at}


class ParticipantCreateRequest(StrictModel):
    name: str = Field(min_length=1, max_length=100)
    user_id: Optional[str] = None


class ExpenseCreateRequest(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    amount: float = Field(gt=0, le=1_000_000_000)
    currency: str = Field(default="RUB", min_length=1, max_length=8)
    paid_by_participant_id: str = Field(min_length=1)
    participant_ids: List[str] = Field(min_length=1, max_length=200)


@router.get("/trips/{trip_id}/expenses/participants")
def get_expense_participants(trip_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_view(current_user.id, trip, trip_id)
    participants = list_trip_expense_participants(trip_id, db=db)
    return {"success": True, "participants": [_participant_dict(p) for p in participants]}


@router.post("/trips/{trip_id}/expenses/participants")
def post_expense_participant(trip_id: str, payload: ParticipantCreateRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    user_id = payload.user_id
    if user_id:
        # allow linking to known user; ignore if not found
        if not get_user_by_id(user_id):
            user_id = None
    p = add_trip_expense_participant(trip_id, payload.name, user_id=user_id, db=db)
    return {"success": True, "participant": _participant_dict(p)}


@router.delete("/trips/{trip_id}/expenses/participants/{participant_id}")
def delete_expense_participant(trip_id: str, participant_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    delete_trip_expense_participant(trip_id, participant_id, db=db)
    return {"success": True}


@router.get("/trips/{trip_id}/expenses")
def get_expenses(trip_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_view(current_user.id, trip, trip_id)
    expenses = list_trip_expenses(trip_id, db=db)
    return {"success": True, "expenses": expenses}


@router.post("/trips/{trip_id}/expenses")
def post_expense(trip_id: str, payload: ExpenseCreateRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    expense = create_trip_expense(
        trip_id=trip_id,
        title=payload.title,
        amount=payload.amount,
        currency=payload.currency,
        paid_by_participant_id=payload.paid_by_participant_id,
        participant_ids=payload.participant_ids,
        created_by=current_user.id,
        db=db,
    )
    return {"success": True, "expense": expense}


@router.put("/trips/{trip_id}/expenses/{expense_id}")
def put_expense(trip_id: str, expense_id: str, payload: ExpenseCreateRequest, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    expense = update_trip_expense(
        trip_id=trip_id,
        expense_id=expense_id,
        title=payload.title,
        amount=payload.amount,
        currency=payload.currency,
        paid_by_participant_id=payload.paid_by_participant_id,
        participant_ids=payload.participant_ids,
        db=db,
    )
    return {"success": True, "expense": expense}


@router.delete("/trips/{trip_id}/expenses/{expense_id}")
def delete_expense(trip_id: str, expense_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    delete_trip_expense(trip_id, expense_id, db=db)
    return {"success": True}


@router.get("/trips/{trip_id}/expenses/summary")
def get_expenses_summary(trip_id: str, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db_tx)) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_view(current_user.id, trip, trip_id)
    participants = list_trip_expense_participants(trip_id, db=db)
    expenses = list_trip_expenses(trip_id, db=db)
    participant_dicts = [{"id": p.id, "name": p.name, "user_id": p.user_id} for p in participants]
    balances = calculate_balances(participant_dicts, expenses)
    settlements = calculate_settlements(balances)
    currency = (expenses[0]["currency"] if expenses else "RUB")
    return {
        "success": True,
        "participants": [_participant_dict(p) for p in participants],
        "expenses_count": len(expenses),
        "total": round(sum(float(e["amount"]) for e in expenses), 2),
        "currency": currency,
        "balances": balances,
        "settlements": settlements,
    }
