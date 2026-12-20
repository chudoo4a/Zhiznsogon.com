def _register(client, name):
    r = client.post("/auth/register", json={
        "email": f"{name}@example.com",
        "username": name,
        "password": "Password123",
        "display_name": name,
    })
    assert r.status_code == 200, r.text
    return {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}, "user": r.json()["user"]}


def _trip(client, headers, name="Trip"):
    r = client.post("/trips", headers=headers, json={"name": name, "description": "d", "route_points": [], "route_format": "gpx"})
    assert r.status_code == 200, r.text
    return r.json()["trip"]["id"]


def test_expenses_flow_and_summary(client, register_user):
    _, headers = register_user("exp1")
    trip_id = _trip(client, headers)

    # participants
    r = client.post(f"/trips/{trip_id}/expenses/participants", headers=headers, json={"name": "Аня"})
    assert r.status_code == 200, r.text
    p1 = r.json()["participant"]["id"]
    r = client.post(f"/trips/{trip_id}/expenses/participants", headers=headers, json={"name": "Боря"})
    assert r.status_code == 200
    p2 = r.json()["participant"]["id"]
    r = client.post(f"/trips/{trip_id}/expenses/participants", headers=headers, json={"name": "Вася"})
    assert r.status_code == 200
    p3 = r.json()["participant"]["id"]

    # expense: Anya paid 900 for all 3 => each owes 300, Anya should receive 600
    r = client.post(f"/trips/{trip_id}/expenses", headers=headers, json={
        "title": "Отель",
        "amount": 900,
        "currency": "RUB",
        "paid_by_participant_id": p1,
        "participant_ids": [p1, p2, p3],
    })
    assert r.status_code == 200, r.text

    # expense: Borya paid 300 for Borya+Vasya => each owes 150
    r = client.post(f"/trips/{trip_id}/expenses", headers=headers, json={
        "title": "Такси",
        "amount": 300,
        "currency": "RUB",
        "paid_by_participant_id": p2,
        "participant_ids": [p2, p3],
    })
    assert r.status_code == 200, r.text

    r = client.get(f"/trips/{trip_id}/expenses/summary", headers=headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["total"] == 1200.0

    balances = {b["name"]: b["balance"] for b in data["balances"]}
    # Anya paid 900, owed 300 => +600
    assert balances["Аня"] == 600.0
    # Borya paid 300, owed 300+150 => -150
    assert balances["Боря"] == -150.0
    # Vasya paid 0, owed 300+150 => -450
    assert balances["Вася"] == -450.0

    settlements = data["settlements"]
    # should be two transfers totaling 600
    assert round(sum(s["amount"] for s in settlements), 2) == 600.0
    assert {s["from_name"] for s in settlements} == {"Боря", "Вася"}
    assert {s["to_name"] for s in settlements} == {"Аня"}


def test_expenses_owner_only_mutations(client, register_user):
    _, h1 = register_user("expown1")
    _, h2 = register_user("expown2")
    trip_id = _trip(client, h1)
    r = client.post(f"/trips/{trip_id}/expenses/participants", headers=h1, json={"name": "A"})
    assert r.status_code == 200
    # other user cannot add
    r = client.post(f"/trips/{trip_id}/expenses/participants", headers=h2, json={"name": "B"})
    assert r.status_code == 403
    # private trip: other user cannot read
    r = client.get(f"/trips/{trip_id}/expenses/participants", headers=h2)
    assert r.status_code == 403
    # public trip: other user can read
    pub = client.put(f"/trips/{trip_id}", headers=h1, json={"visibility": "public"})
    assert pub.status_code == 200
    r = client.get(f"/trips/{trip_id}/expenses/participants", headers=h2)
    assert r.status_code == 200
