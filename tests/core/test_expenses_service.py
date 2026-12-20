from core.services.expenses import calculate_balances, calculate_settlements


def test_calculate_balances_and_settlements_basic():
    participants = [
        {"id": "p1", "name": "Аня"},
        {"id": "p2", "name": "Боря"},
        {"id": "p3", "name": "Вася"},
    ]
    expenses = [
        {"amount": 900, "paid_by_participant_id": "p1", "shares": [
            {"participant_id": "p1", "share_amount": 300},
            {"participant_id": "p2", "share_amount": 300},
            {"participant_id": "p3", "share_amount": 300},
        ]},
        {"amount": 300, "paid_by_participant_id": "p2", "shares": [
            {"participant_id": "p2", "share_amount": 150},
            {"participant_id": "p3", "share_amount": 150},
        ]},
    ]
    balances = calculate_balances(participants, expenses)
    by = {b["name"]: b for b in balances}
    assert by["Аня"]["balance"] == 600.0
    assert by["Боря"]["balance"] == -150.0
    assert by["Вася"]["balance"] == -450.0

    settlements = calculate_settlements(balances)
    assert round(sum(s["amount"] for s in settlements), 2) == 600.0
    assert all(s["to_name"] == "Аня" for s in settlements)


def test_settlements_empty_when_balanced():
    participants = [{"id": "p1", "name": "A"}, {"id": "p2", "name": "B"}]
    expenses = [
        {"amount": 100, "paid_by_participant_id": "p1", "shares": [
            {"participant_id": "p1", "share_amount": 50},
            {"participant_id": "p2", "share_amount": 50},
        ]},
        {"amount": 100, "paid_by_participant_id": "p2", "shares": [
            {"participant_id": "p1", "share_amount": 50},
            {"participant_id": "p2", "share_amount": 50},
        ]},
    ]
    settlements = calculate_settlements(calculate_balances(participants, expenses))
    assert settlements == []
