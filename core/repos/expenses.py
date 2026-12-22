from __future__ import annotations

import uuid

from core.db.models import (
    TripExpenseModel,
    TripExpenseParticipantModel,
    TripExpenseShareModel,
    _utcnow,
)
from core.db.session import SessionLocal, _managed_session
from core.error_handling import NotFoundError, ValidationError


def list_trip_expense_participants(trip_id: str, db=None) -> list[TripExpenseParticipantModel]:
    if db is not None:
        return db.query(TripExpenseParticipantModel).filter_by(trip_id=trip_id).order_by(TripExpenseParticipantModel.created_at.asc()).all()
    session = SessionLocal()
    try:
        return session.query(TripExpenseParticipantModel).filter_by(trip_id=trip_id).order_by(TripExpenseParticipantModel.created_at.asc()).all()
    finally:
        session.close()


def add_trip_expense_participant(trip_id: str, name: str, user_id: str | None = None, db=None) -> TripExpenseParticipantModel:
    with _managed_session(db) as session:
        name = (name or "").strip()
        if not name:
            raise ValidationError("Имя участника не может быть пустым", field="name")
        existing = session.query(TripExpenseParticipantModel).filter_by(trip_id=trip_id).all()
        if any((p.name or "").strip().lower() == name.lower() for p in existing):
            raise ValidationError("Участник с таким именем уже есть", field="name")
        p = TripExpenseParticipantModel(id=str(uuid.uuid4()), trip_id=trip_id, name=name, user_id=user_id, created_at=_utcnow())
        session.add(p)
        session.flush()
        if db is None:
            session.refresh(p)
        else:
            session.flush()
        return p


def delete_trip_expense_participant(trip_id: str, participant_id: str, db=None) -> None:
    with _managed_session(db) as session:
        p = session.query(TripExpenseParticipantModel).filter_by(trip_id=trip_id, id=participant_id).first()
        if p is None:
            raise NotFoundError("Participant", participant_id)
        used = session.query(TripExpenseModel).filter_by(trip_id=trip_id, paid_by_participant_id=participant_id).first()
        if not used:
            used = session.query(TripExpenseShareModel).filter_by(participant_id=participant_id).first()
        if used:
            raise ValidationError("Нельзя удалить участника: он используется в расходах", field="participant_id")
        session.delete(p)
        session.flush()


def list_trip_expenses(trip_id: str, db=None) -> list[dict]:
    with _managed_session(db) as session:
        expenses = session.query(TripExpenseModel).filter_by(trip_id=trip_id).order_by(TripExpenseModel.created_at.desc()).all()
        expense_ids = [e.id for e in expenses]
        shares_by_expense: dict[str, list[TripExpenseShareModel]] = {eid: [] for eid in expense_ids}
        if expense_ids:
            shares = session.query(TripExpenseShareModel).filter(TripExpenseShareModel.expense_id.in_(expense_ids)).all()
            for s in shares:
                shares_by_expense.setdefault(s.expense_id, []).append(s)
        result = []
        for e in expenses:
            shares = shares_by_expense.get(e.id, [])
            result.append({
                "id": e.id,
                "trip_id": e.trip_id,
                "title": e.title,
                "amount": float(e.amount),
                "currency": e.currency or "RUB",
                "paid_by_participant_id": e.paid_by_participant_id,
                "created_by": e.created_by,
                "created_at": e.created_at,
                "shares": [{"participant_id": s.participant_id, "share_amount": float(s.share_amount)} for s in shares],
            })
        return result


def create_trip_expense(*, trip_id: str, title: str, amount: float, currency: str, paid_by_participant_id: str, participant_ids: list[str], created_by: str | None, db=None) -> dict:
    with _managed_session(db) as session:
        title = (title or "").strip()
        if not title:
            raise ValidationError("Название расхода не может быть пустым", field="title")
        if amount is None or float(amount) <= 0:
            raise ValidationError("Сумма должна быть больше 0", field="amount")
        currency = (currency or "RUB").strip().upper() or "RUB"
        if len(currency) > 8:
            raise ValidationError("Некорректная валюта", field="currency")
        existing_currency = session.query(TripExpenseModel.currency).filter(TripExpenseModel.trip_id == trip_id).first()
        if existing_currency and (existing_currency[0] or "RUB").upper() != currency:
            raise ValidationError("Все расходы поездки должны быть в одной валюте", field="currency")
        participants = session.query(TripExpenseParticipantModel).filter_by(trip_id=trip_id).all()
        ids = {p.id for p in participants}
        if paid_by_participant_id not in ids:
            raise ValidationError("Плательщик не найден среди участников поездки", field="paid_by_participant_id")
        clean_ids = []
        seen = set()
        for pid in participant_ids or []:
            if pid in ids and pid not in seen:
                clean_ids.append(pid); seen.add(pid)
        if not clean_ids:
            raise ValidationError("Нужно выбрать хотя бы одного участника для разделения", field="participant_ids")
        amount_cents = int(round(float(amount) * 100))
        base, rem = divmod(amount_cents, len(clean_ids))
        shares = [(base + (1 if i < rem else 0)) / 100.0 for i in range(len(clean_ids))]

        expense = TripExpenseModel(
            id=str(uuid.uuid4()), trip_id=trip_id, title=title, amount=float(amount), currency=currency,
            paid_by_participant_id=paid_by_participant_id, created_by=created_by, created_at=_utcnow(),
        )
        session.add(expense)
        session.flush()
        for pid, sa in zip(clean_ids, shares):
            session.add(TripExpenseShareModel(id=str(uuid.uuid4()), expense_id=expense.id, participant_id=pid, share_amount=float(sa)))
        session.flush()
        return {
            "id": expense.id, "trip_id": trip_id, "title": title, "amount": float(amount), "currency": currency,
            "paid_by_participant_id": paid_by_participant_id, "created_by": created_by, "created_at": expense.created_at,
            "shares": [{"participant_id": pid, "share_amount": float(sa)} for pid, sa in zip(clean_ids, shares)],
        }


def update_trip_expense(*, trip_id: str, expense_id: str, title: str, amount: float, currency: str, paid_by_participant_id: str, participant_ids: list[str], db=None) -> dict:
    with _managed_session(db) as session:
        e = session.query(TripExpenseModel).filter_by(trip_id=trip_id, id=expense_id).first()
        if e is None:
            raise NotFoundError("Expense", expense_id)
        title = (title or "").strip()
        if not title:
            raise ValidationError("Название расхода не может быть пустым", field="title")
        if amount is None or float(amount) <= 0:
            raise ValidationError("Сумма должна быть больше 0", field="amount")
        currency = (currency or "RUB").strip().upper() or "RUB"
        if len(currency) > 8:
            raise ValidationError("Некорректная валюта", field="currency")
        existing_currency = session.query(TripExpenseModel.currency).filter(TripExpenseModel.trip_id == trip_id, TripExpenseModel.id != expense_id).first()
        if existing_currency and (existing_currency[0] or "RUB").upper() != currency:
            raise ValidationError("Все расходы поездки должны быть в одной валюте", field="currency")
        participants = session.query(TripExpenseParticipantModel).filter_by(trip_id=trip_id).all()
        ids = {p.id for p in participants}
        if paid_by_participant_id not in ids:
            raise ValidationError("Плательщик не найден среди участников поездки", field="paid_by_participant_id")
        clean_ids = []
        seen = set()
        for pid in participant_ids or []:
            if pid in ids and pid not in seen:
                clean_ids.append(pid); seen.add(pid)
        if not clean_ids:
            raise ValidationError("Нужно выбрать хотя бы одного участника для разделения", field="participant_ids")
        amount_cents = int(round(float(amount) * 100))
        base, rem = divmod(amount_cents, len(clean_ids))
        shares = [(base + (1 if i < rem else 0)) / 100.0 for i in range(len(clean_ids))]

        e.title = title
        e.amount = float(amount)
        e.currency = currency
        e.paid_by_participant_id = paid_by_participant_id
        session.query(TripExpenseShareModel).filter_by(expense_id=expense_id).delete()
        for pid, sa in zip(clean_ids, shares):
            session.add(TripExpenseShareModel(id=str(uuid.uuid4()), expense_id=expense_id, participant_id=pid, share_amount=float(sa)))
        session.flush()
        if db is None:
            session.refresh(e)
        return {
            "id": e.id, "trip_id": trip_id, "title": title, "amount": float(amount), "currency": currency,
            "paid_by_participant_id": paid_by_participant_id, "created_by": e.created_by, "created_at": e.created_at,
            "shares": [{"participant_id": pid, "share_amount": float(sa)} for pid, sa in zip(clean_ids, shares)],
        }


def delete_trip_expense(trip_id: str, expense_id: str, db=None) -> None:
    with _managed_session(db) as session:
        e = session.query(TripExpenseModel).filter_by(trip_id=trip_id, id=expense_id).first()
        if e is None:
            raise NotFoundError("Expense", expense_id)
        session.query(TripExpenseShareModel).filter_by(expense_id=expense_id).delete()
        session.delete(e)
        session.flush()
