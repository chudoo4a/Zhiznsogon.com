from __future__ import annotations

from core.database import (
    add_trip_expense_participant,
    create_trip_calculator_point,
    create_trip_expense,
    delete_trip_calculator_point,
    delete_trip_expense,
    delete_trip_expense_participant,
    get_trip_by_id,
    get_user_by_id,
    list_trip_calculator_points,
    list_trip_expense_participants,
    list_trip_expenses,
    update_trip_expense,
)
from core.error_handling import NotFoundError, ValidationError
from core.policy import require_trip_edit, require_trip_view
from core.services.expenses import calculate_balances, calculate_settlements


def _get_trip_or_404(trip_id: str, db):
    trip = get_trip_by_id(trip_id, db=db)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    return trip


def list_calculator_points(*, db, current_user_id: str, trip_id: str) -> list[dict]:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_view(current_user_id, trip, trip_id)
    return list_trip_calculator_points(trip_id, db=db)


def add_calculator_point(*, db, current_user, trip_id: str, lat: float, lng: float, name: str | None = None) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    return create_trip_calculator_point(trip_id=trip_id, lat=lat, lng=lng, name=name, created_by=current_user.id, db=db)


def delete_calculator_point(*, db, current_user, trip_id: str, point_id: str) -> None:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    delete_trip_calculator_point(trip_id, point_id, db=db)


def _participant_dict(p) -> dict:
    return {"id": p.id, "trip_id": p.trip_id, "name": p.name, "user_id": p.user_id, "created_at": p.created_at}


def list_participants(*, db, current_user_id: str, trip_id: str) -> list[dict]:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_view(current_user_id, trip, trip_id)
    return [_participant_dict(p) for p in list_trip_expense_participants(trip_id, db=db)]


def add_participant(*, db, current_user, trip_id: str, name: str, user_id: str | None) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    if user_id:
        if get_user_by_id(user_id, db=db) is None:
            raise ValidationError("Пользователь не найден", field="user_id")
    p = add_trip_expense_participant(trip_id, name=name, user_id=user_id, db=db)
    return _participant_dict(p)


def delete_participant(*, db, current_user, trip_id: str, participant_id: str) -> None:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    delete_trip_expense_participant(trip_id, participant_id, db=db)


def list_expenses(*, db, current_user_id: str, trip_id: str, calculator_point_id: str | None = None) -> list[dict]:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_view(current_user_id, trip, trip_id)
    return list_trip_expenses(trip_id, calculator_point_id=calculator_point_id, db=db)


def create_expense(*, db, current_user, trip_id: str, payload) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    return create_trip_expense(
        trip_id=trip_id,
        title=payload.title,
        amount=float(payload.amount),
        currency=payload.currency,
        paid_by_participant_id=payload.paid_by_participant_id,
        participant_ids=payload.participant_ids,
        created_by=current_user.id,
        calculator_point_id=getattr(payload, "calculator_point_id", None),
        db=db,
    )


def update_expense(*, db, current_user, trip_id: str, expense_id: str, payload) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    return update_trip_expense(
        trip_id=trip_id,
        expense_id=expense_id,
        title=payload.title,
        amount=float(payload.amount),
        currency=payload.currency,
        paid_by_participant_id=payload.paid_by_participant_id,
        participant_ids=payload.participant_ids,
        calculator_point_id=getattr(payload, "calculator_point_id", None),
        db=db,
    )


def delete_expense(*, db, current_user, trip_id: str, expense_id: str) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_edit(current_user.id, trip, trip_id)
    return delete_trip_expense(trip_id, expense_id, db=db)


def get_summary(*, db, current_user_id: str, trip_id: str, calculator_point_id: str | None = None) -> dict:
    trip = _get_trip_or_404(trip_id, db)
    require_trip_view(current_user_id, trip, trip_id)
    participants = list_trip_expense_participants(trip_id, db=db)
    expenses = list_trip_expenses(trip_id, calculator_point_id=calculator_point_id, db=db)
    participant_dicts = [{"id": p.id, "name": p.name, "user_id": p.user_id} for p in participants]
    balances = calculate_balances(participant_dicts, expenses)
    settlements = calculate_settlements(balances)
    currency = (expenses[0]["currency"] if expenses else "RUB")
    return {
        "participants": [_participant_dict(p) for p in participants],
        "expenses_count": len(expenses),
        "total": round(sum(float(e["amount"]) for e in expenses), 2),
        "currency": currency,
        "balances": balances,
        "settlements": settlements,
    }
