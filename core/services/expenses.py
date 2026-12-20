from __future__ import annotations

from dataclasses import dataclass


def calculate_balances(participants: list[dict], expenses: list[dict]) -> list[dict]:
    """Return net balance per participant.
    Positive balance => participant should receive money.
    Negative balance => participant owes money.
    """
    balances: dict[str, float] = {p["id"]: 0.0 for p in participants}
    for e in expenses:
        payer = e.get("paid_by_participant_id")
        amount = float(e.get("amount") or 0)
        if payer in balances:
            balances[payer] += amount
        for s in e.get("shares") or []:
            pid = s.get("participant_id")
            sa = float(s.get("share_amount") or 0)
            if pid in balances:
                balances[pid] -= sa
    out = []
    for p in participants:
        b = round(balances.get(p["id"], 0.0), 2)
        out.append({
            "participant_id": p["id"],
            "name": p.get("name"),
            "paid": round(sum(float(e.get("amount") or 0) for e in expenses if e.get("paid_by_participant_id") == p["id"]), 2),
            "owed": round(sum(float(s.get("share_amount") or 0) for e in expenses for s in (e.get("shares") or []) if s.get("participant_id") == p["id"]), 2),
            "balance": b,
        })
    return out


def calculate_settlements(balances: list[dict]) -> list[dict]:
    """Greedy settlement: who pays whom to settle balances."""
    debtors = []  # owe money (negative)
    creditors = []  # should receive (positive)
    for b in balances:
        amt = round(float(b.get("balance") or 0), 2)
        if amt < -0.009:
            debtors.append({"participant_id": b["participant_id"], "name": b.get("name"), "amount": round(-amt, 2)})
        elif amt > 0.009:
            creditors.append({"participant_id": b["participant_id"], "name": b.get("name"), "amount": amt})
    # deterministic order
    debtors.sort(key=lambda x: (-x["amount"], x["name"] or ""))
    creditors.sort(key=lambda x: (-x["amount"], x["name"] or ""))

    transfers = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        d = debtors[i]
        c = creditors[j]
        pay = round(min(d["amount"], c["amount"]), 2)
        if pay > 0:
            transfers.append({
                "from_participant_id": d["participant_id"],
                "from_name": d["name"],
                "to_participant_id": c["participant_id"],
                "to_name": c["name"],
                "amount": pay,
            })
        d["amount"] = round(d["amount"] - pay, 2)
        c["amount"] = round(c["amount"] - pay, 2)
        if d["amount"] <= 0.009:
            i += 1
        if c["amount"] <= 0.009:
            j += 1
    return transfers
