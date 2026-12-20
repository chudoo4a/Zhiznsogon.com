import io


def _create_trip(client, headers, name="Trip") -> str:
    r = client.post("/trips", headers=headers, json={"name": name, "description": "d", "route_points": [], "route_format": "gpx"})
    assert r.status_code == 200, r.text
    return r.json()["trip"]["id"]


def test_wall_fields_roundtrip_via_wall_endpoints(client, register_user):
    _, headers = register_user("wallu1")
    trip_id = _create_trip(client, headers)

    r = client.put(f"/wall/items/{trip_id}", headers=headers, json={
        "wall_x": 10, "wall_y": 20, "wall_w": 300, "wall_h": 240,
        "wall_bg": "sea", "wall_opacity": 0.8, "wall_order": 3,
    })
    assert r.status_code == 200, r.text
    item = r.json()["item"]
    assert item["wall_x"] == 10
    assert item["wall_y"] == 20
    assert item["wall_w"] == 300
    assert item["wall_h"] == 240
    assert item["wall_bg"] == "sea"
    assert item["wall_opacity"] == 0.8
    assert item["wall_order"] == 3

    # trip list should still return wall fields (from wall entity)
    r = client.get("/trips", headers=headers)
    assert r.status_code == 200
    listed = [t for t in r.json()["trips"] if t["id"] == trip_id][0]
    assert listed["wall_bg"] == "sea"
    assert listed["wall_x"] == 10


def test_wall_layout_batch_updates_positions(client, register_user):
    _, headers = register_user("wallbatch")
    t1 = _create_trip(client, headers, "T1")
    t2 = _create_trip(client, headers, "T2")

    r = client.patch("/wall/layout", headers=headers, json={
        "items": [
            {"trip_id": t1, "wall_x": 11, "wall_y": 22, "wall_w": 320, "wall_h": 260},
            {"trip_id": t2, "wall_x": 400, "wall_y": 22, "wall_w": 300, "wall_h": 200, "wall_order": 2},
        ]
    })
    assert r.status_code == 200, r.text
    assert r.json()["updated"] == 2

    r = client.get("/trips", headers=headers)
    trips = {t["id"]: t for t in r.json()["trips"]}
    assert trips[t1]["wall_x"] == 11
    assert trips[t1]["wall_h"] == 260
    assert trips[t2]["wall_x"] == 400
    assert trips[t2]["wall_order"] == 2


def test_wall_layout_batch_forbidden_for_other_user(client, register_user):
    _, h1 = register_user("wallo1")
    _, h2 = register_user("wallo2")
    t1 = _create_trip(client, h1, "T1")

    r = client.patch("/wall/layout", headers=h2, json={
        "items": [{"trip_id": t1, "wall_x": 1, "wall_y": 2}]
    })
    assert r.status_code == 403


def test_wall_item_update_and_clear(client, register_user):
    _, headers = register_user("wallclr")
    trip_id = _create_trip(client, headers)

    r = client.put(f"/wall/items/{trip_id}", headers=headers, json={
        "wall_bg": "forest", "wall_opacity": 0.5, "wall_size": "l", "wall_x": 5, "wall_y": 6
    })
    assert r.status_code == 200, r.text
    item = r.json()["item"]
    assert item["wall_bg"] == "forest"
    assert item["wall_size"] == "l"

    # clear bg/layout
    r = client.put(f"/wall/items/{trip_id}", headers=headers, json={
        "clear_wall_bg": True, "clear_wall_layout": True
    })
    assert r.status_code == 200, r.text
    item = r.json()["item"]
    assert item["wall_bg"] is None
    assert item["wall_x"] is None
    assert item["wall_y"] is None


def test_wall_item_rejects_bad_bg(client, register_user):
    _, headers = register_user("wallbadbg")
    trip_id = _create_trip(client, headers)
    r = client.put(f"/wall/items/{trip_id}", headers=headers, json={"wall_bg": "javascript:alert(1)"})
    assert r.status_code in (400, 422)


def test_wall_cover_requires_own_photo(client, register_user):
    _, h1 = register_user("wallc1")
    _, h2 = register_user("wallc2")
    trip2 = _create_trip(client, h2)

    # upload photo as user1
    img = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 100)
    r = client.post("/media/upload", headers=h1, files={"file": ("a.png", img, "image/png")})
    # may fail if magic validation is strict; then skip by creating via API differently
    if r.status_code != 200:
        # create as user2 and try to use from user1
        img2 = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 100)
        r2 = client.post("/media/upload", headers=h2, files={"file": ("a.png", img2, "image/png")})
        assert r2.status_code == 200, r2.text
        media_id = r2.json()["media"]["id"]
        # user1 cannot set user2's media as cover on own trip
        trip1 = _create_trip(client, u1["headers"])
        r3 = client.put(f"/wall/items/{trip1}", headers=h1, json={"cover_media_id": media_id})
        assert r3.status_code == 403
        return

    media_id = r.json()["media"]["id"]
    # user2 cannot use user1's media
    r = client.put(f"/wall/items/{trip2}", headers=h2, json={"cover_media_id": media_id})
    assert r.status_code == 403


def test_ratings_batch_endpoint(client, register_user):
    _, headers = register_user("wallrat")
    t1 = _create_trip(client, headers, "T1")
    t2 = _create_trip(client, headers, "T2")
    # rate t1
    r = client.post(f"/trips/{t1}/rating", headers=headers, json={"rating": 4.5})
    assert r.status_code == 200

    r = client.get(f"/trips/ratings/batch?ids={t1},{t2},missing", headers=headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["success"] is True
    assert t1 in data["ratings"]
    assert data["ratings"][t1]["avg_rating"] == 4.5
    # t2 exists but no ratings
    assert t2 in data["ratings"]
    assert data["ratings"][t2]["ratings_count"] == 0


def test_wall_layout_batch_rejects_nonexistent_trip(client, register_user):
    _, headers = register_user("wallmissing")
    r = client.patch("/wall/layout", headers=headers, json={"items": [{"trip_id": "nope", "wall_x": 1, "wall_y": 2}]})
    assert r.status_code == 404


def test_wall_item_updates_still_work_after_entity_split(client, register_user):
    _, headers = register_user("wallsplit")
    trip_id = _create_trip(client, headers)
    r = client.put(f"/wall/items/{trip_id}", headers=headers, json={"wall_x": 33, "wall_y": 44, "wall_bg": "sunset"})
    assert r.status_code == 200
    # clear
    r = client.put(f"/wall/items/{trip_id}", headers=headers, json={"clear_wall_bg": True, "clear_wall_layout": True})
    assert r.status_code == 200
    body = r.json()["item"]
    assert body["wall_bg"] is None
    assert body["wall_x"] is None


def test_wall_layout_batch_is_atomic_on_ownership_error(client, register_user):
    _, h1 = register_user("wbat1")
    _, h2 = register_user("wbat2")
    t1 = _create_trip(client, h1, "T1")
    t2 = _create_trip(client, h2, "T2")  # belongs to other user

    # set initial position for t1
    r = client.patch("/wall/layout", headers=h1, json={"items": [{"trip_id": t1, "wall_x": 10, "wall_y": 10}]})
    assert r.status_code == 200

    # batch contains owned + foreign trip => should fail and not change t1
    r = client.patch("/wall/layout", headers=h1, json={"items": [
        {"trip_id": t1, "wall_x": 999, "wall_y": 999},
        {"trip_id": t2, "wall_x": 1, "wall_y": 1},
    ]})
    assert r.status_code == 403

    trips = {t["id"]: t for t in client.get("/trips", headers=h1).json()["trips"]}
    assert trips[t1]["wall_x"] == 10
    assert trips[t1]["wall_y"] == 10


def test_wall_layout_batch_conflict_on_stale_expected_updated_at(client, register_user):
    _, headers = register_user("wallconf")
    trip_id = _create_trip(client, headers, "Trip C")
    # capture old updated_at
    trip = client.get(f"/trips/{trip_id}", headers=headers).json()["trip"]
    old_ts = trip.get("updated_at")
    # mutate trip so updated_at moves forward
    r = client.put(f"/trips/{trip_id}", headers=headers, json={"description": "changed"})
    assert r.status_code == 200
    # stale expected_updated_at should conflict
    r = client.patch("/wall/layout", headers=headers, json={
        "items": [{"trip_id": trip_id, "wall_x": 111, "wall_y": 222}],
        "expected_updated_at": old_ts,
    })
    assert r.status_code == 409
    body = r.json()
    assert body["error"]["code"] == "ERR_CONFLICT"
