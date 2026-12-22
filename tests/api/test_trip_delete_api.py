def _create_trip(client, headers, name="To delete"):
    resp = client.post(
        "/trips",
        headers=headers,
        json={"name": name, "description": "d", "route_points": [], "route_format": "gpx"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["trip"]["id"]


def test_delete_trip_owner(client, register_user):
    _, headers = register_user()
    trip_id = _create_trip(client, headers)

    resp = client.delete(f"/trips/{trip_id}", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["success"] is True

    get_resp = client.get(f"/trips/{trip_id}", headers=headers)
    assert get_resp.status_code == 404

    list_resp = client.get("/trips", headers=headers)
    assert list_resp.status_code == 200
    ids = [t["id"] for t in list_resp.json()["trips"]]
    assert trip_id not in ids


def test_delete_trip_forbidden_for_other_user(client, register_user):
    _, owner_headers = register_user()
    _, other_headers = register_user()
    trip_id = _create_trip(client, owner_headers, name="Owned")

    resp = client.delete(f"/trips/{trip_id}", headers=other_headers)
    assert resp.status_code == 403
    body = resp.json()
    assert body["success"] is False


def test_delete_trip_not_found(client, register_user):
    _, headers = register_user()
    resp = client.delete("/trips/does-not-exist", headers=headers)
    assert resp.status_code == 404
    body = resp.json()
    assert body["success"] is False
