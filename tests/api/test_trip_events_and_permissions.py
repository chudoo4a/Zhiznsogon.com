"""Tests for trip events feed and read-only access to others' trips."""

import time


def _create_trip(client, headers, name="Trip", points=None):
    resp = client.post(
        "/trips",
        headers=headers,
        json={
            "name": name,
            "description": "",
            "route_points": points or [{"lat": 1.0, "lng": 2.0}],
            "route_format": "gpx",
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["trip"]["id"]


def test_trip_create_and_update_creates_events(client, register_user):
    _, headers = register_user()
    trip_id = _create_trip(client, headers, name="Event Trip")

    # update trip to generate another event
    resp = client.put(f"/trips/{trip_id}", headers=headers, json={"name": "Event Trip Renamed"})
    assert resp.status_code == 200

    events_resp = client.get("/events/trips", headers=headers)
    assert events_resp.status_code == 200
    events = events_resp.json()["events"]
    assert len(events) >= 2
    types = {e["event_type"] for e in events}
    assert "created" in types
    assert "updated" in types
    # messages are lively (not dry)
    assert any("новую поездку" in (e["message"] or "").lower() or "переименовал" in (e["message"] or "").lower() for e in events)


def test_trip_events_search_filter(client, register_user):
    _, headers = register_user()
    _create_trip(client, headers, name="Alpha Trip")
    _create_trip(client, headers, name="Beta Trip")

    resp = client.get("/events/trips?q=Alpha", headers=headers)
    assert resp.status_code == 200
    events = resp.json()["events"]
    assert len(events) >= 1
    assert all("Alpha" in (e["trip_name"] or "") or "Alpha" in (e["message"] or "") for e in events)


def test_trip_events_collapse_media_bursts(client, register_user):
    _, headers = register_user()
    trip_id = _create_trip(client, headers, name="Media Trip")

    # simulate burst by calling event-creating action multiple times: upload-like via direct DB insert is not available here,
    # but we can create multiple updates quickly which will also be collapsible by same type/user/trip within window.
    for i in range(3):
        r = client.put(f"/trips/{trip_id}", headers=headers, json={"description": f"desc {i}"})
        assert r.status_code == 200

    resp = client.get("/events/trips?limit=50", headers=headers)
    assert resp.status_code == 200
    events = resp.json()["events"]
    # find updated events for this trip
    upd = [e for e in events if e["trip_id"] == trip_id and e["event_type"] == "updated"]
    # should be collapsed into 1 (or at least fewer than 3)
    assert len(upd) <= 2
    assert any("несколько раз" in (e["message"] or "") or len(upd) == 1 for e in upd) or len(upd) < 3


def test_other_user_can_read_public_trip_but_not_private_and_cannot_mutate(client, register_user):
    _, owner = register_user()
    _, other = register_user()
    trip_id = _create_trip(client, owner, name="Foreign Trip")

    # private by default: other cannot read
    r = client.get(f"/trips/{trip_id}", headers=other)
    assert r.status_code == 403

    # owner makes trip public
    pub = client.put(f"/trips/{trip_id}", headers=owner, json={"visibility": "public"})
    assert pub.status_code == 200
    assert pub.json()["trip"]["visibility"] == "public"

    # other can read public trip
    r = client.get(f"/trips/{trip_id}", headers=other)
    assert r.status_code == 200
    body = r.json()
    assert body["trip"]["is_owner"] is False
    assert body["trip"]["name"] == "Foreign Trip"

    # other can read media list of public trip
    r2 = client.get(f"/trips/{trip_id}/media", headers=other)
    assert r2.status_code == 200
    assert r2.json()["success"] is True

    # other cannot update trip
    r3 = client.put(f"/trips/{trip_id}", headers=other, json={"name": "Hacked"})
    assert r3.status_code == 403

    # owner still can update
    r4 = client.put(f"/trips/{trip_id}", headers=owner, json={"name": "Owner Update"})
    assert r4.status_code == 200


def test_events_visibility_for_other_users(client, register_user):
    _, owner = register_user()
    _, other = register_user()
    trip_id = _create_trip(client, owner, name="Public Feed Trip")
    # private by default -> not visible
    resp = client.get("/events/trips", headers=other)
    assert resp.status_code == 200
    events = resp.json()["events"]
    assert not any(e["trip_name"] == "Public Feed Trip" for e in events)
    # make public -> visible
    pub = client.put(f"/trips/{trip_id}", headers=owner, json={"visibility": "public"})
    assert pub.status_code == 200
    resp2 = client.get("/events/trips", headers=other)
    assert resp2.status_code == 200
    events2 = resp2.json()["events"]
    assert any(e["trip_name"] == "Public Feed Trip" for e in events2)

def test_general_chat_post_and_list(client, register_user):
    _, headers = register_user()
    r = client.post("/chat/general", headers=headers, json={"text": "Привет всем"})
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert any(m["text"] == "Привет всем" for m in data["messages"])

    r2 = client.get("/chat/general", headers=headers)
    assert r2.status_code == 200
    assert any(m["text"] == "Привет всем" for m in r2.json()["messages"])

def test_trip_rating_upsert_and_validation(client, register_user):
    _, headers = register_user("rater")
    # create a trip to rate
    tr = client.post("/trips", headers=headers, json={"name": "Rated trip"})
    assert tr.status_code == 200
    trip_id = tr.json()["trip"]["id"]

    # set rating
    r = client.post(f"/trips/{trip_id}/rating", headers=headers, json={"rating": 4.5})
    assert r.status_code == 200
    body = r.json()
    assert body["avg_rating"] == 4.5
    assert body["ratings_count"] == 1
    assert body["my_rating"] == 4.5

    # update rating (upsert contract)
    r2 = client.post(f"/trips/{trip_id}/rating", headers=headers, json={"rating": 3.0})
    assert r2.status_code == 200
    body2 = r2.json()
    assert body2["avg_rating"] == 3.0
    assert body2["ratings_count"] == 1
    assert body2["my_rating"] == 3.0

    # invalid step
    bad = client.post(f"/trips/{trip_id}/rating", headers=headers, json={"rating": 4.2})
    assert bad.status_code in (400, 422)

    # invalid range
    bad2 = client.post(f"/trips/{trip_id}/rating", headers=headers, json={"rating": 6})
    assert bad2.status_code in (400, 422)

    # summary endpoint
    g = client.get(f"/trips/{trip_id}/rating", headers=headers)
    assert g.status_code == 200
    assert g.json()["my_rating"] == 3.0


def test_top_trips_endpoint(client, register_user):
    _, h1 = register_user("user1")
    _, h2 = register_user("user2")
    t1 = client.post("/trips", headers=h1, json={"name": "Trip A"}).json()["trip"]["id"]
    t2 = client.post("/trips", headers=h1, json={"name": "Trip B"}).json()["trip"]["id"]
    # make public so other user can rate
    assert client.put(f"/trips/{t1}", headers=h1, json={"visibility": "public"}).status_code == 200
    assert client.put(f"/trips/{t2}", headers=h1, json={"visibility": "public"}).status_code == 200
    client.post(f"/trips/{t1}/rating", headers=h1, json={"rating": 5.0})
    client.post(f"/trips/{t1}/rating", headers=h2, json={"rating": 4.0})
    client.post(f"/trips/{t2}/rating", headers=h1, json={"rating": 3.0})

    r = client.get("/trips/top?limit=10", headers=h1)
    assert r.status_code == 200
    trips = r.json()["trips"]
    assert len(trips) >= 2
    assert trips[0]["id"] == t1
    assert trips[0]["ratings_count"] == 2

def test_map_trips_endpoint(client, register_user):
    _, headers = register_user("mapu")
    cr = client.post("/trips", headers=headers, json={"name": "Map trip", "route_points": [{"lat": 55.75, "lng": 37.61}]})
    trip_id = cr.json()["trip"]["id"]
    # private trip should not be shown on shared map
    r = client.get("/map/trips?limit=10", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert not any(t["name"] == "Map trip" for t in data["trips"])

    # public trip should be shown
    pub = client.put(f"/trips/{trip_id}", headers=headers, json={"visibility": "public"})
    assert pub.status_code == 200
    r2 = client.get("/map/trips?limit=10", headers=headers)
    assert r2.status_code == 200
    data2 = r2.json()
    assert any(t["name"] == "Map trip" for t in data2["trips"])
    trip = next(t for t in data2["trips"] if t["name"] == "Map trip")
    assert "route_points" in trip
    assert trip["is_owner"] is True


def test_users_locations_requires_auth_and_returns_shape(client, register_user):
    r = client.get("/users/locations")
    assert r.status_code in (401, 403)

    _, headers = register_user("locu")
    r2 = client.get("/users/locations", headers=headers)
    assert r2.status_code == 200
    body = r2.json()
    assert body["success"] is True
    assert "users" in body

def test_trip_rating_not_found(client, register_user):
    _, headers = register_user("rnf")
    r = client.post("/trips/00000000-0000-0000-0000-000000000000/rating", headers=headers, json={"rating": 4.0})
    assert r.status_code == 404
    r2 = client.get("/trips/00000000-0000-0000-0000-000000000000/rating", headers=headers)
    assert r2.status_code == 404


def test_general_chat_requires_auth(client):
    r = client.get("/chat/general")
    assert r.status_code in (401, 403)


def test_trip_update_returns_owner_contract(client, register_user):
    _, headers = register_user()
    # create
    resp = client.post("/trips", headers=headers, json={"name": "Contract Trip", "description": "", "route_points": [{"lat": 1.0, "lng": 2.0}], "route_format": "gpx"})
    assert resp.status_code == 200
    created = resp.json()["trip"]
    assert created["is_owner"] is True
    trip_id = created["id"]

    # read
    r = client.get(f"/trips/{trip_id}", headers=headers)
    assert r.status_code == 200
    assert r.json()["trip"]["is_owner"] is True

    # update
    r2 = client.put(f"/trips/{trip_id}", headers=headers, json={"name": "Contract Trip 2"})
    assert r2.status_code == 200
    updated = r2.json()["trip"]
    assert updated["is_owner"] is True
    assert updated["name"] == "Contract Trip 2"
    assert "owner_name" in updated


def test_media_upload_creates_media_added_event(client, register_user, tmp_path, monkeypatch):
    monkeypatch.setenv("TRAVEL_UPLOAD_DIR", str(tmp_path))
    _, headers = register_user()
    trip_id = _create_trip(client, headers, name="Photo Trip")

    from PIL import Image
    import io
    buf = io.BytesIO()
    Image.new("RGB", (10, 10), color=(255, 0, 0)).save(buf, format="PNG")
    files = {"file": ("photo.png", buf.getvalue(), "image/png")}
    data = {"trip_id": trip_id, "media_type": "photo"}
    r = client.post("/media/upload", headers=headers, files=files, data=data)
    assert r.status_code == 200, r.text

    events_resp = client.get("/events/trips?limit=50", headers=headers)
    assert events_resp.status_code == 200
    events = events_resp.json()["events"]
    media_events = [e for e in events if e["trip_id"] == trip_id and e["event_type"] == "media_added"]
    assert len(media_events) >= 1


def test_private_trip_rating_forbidden_for_other_user_until_public(client, register_user):
    _, owner = register_user("rate_owner")
    _, other = register_user("rate_other")
    trip_id = _create_trip(client, owner, name="Rated Trip")

    # private by default: other cannot rate/read rating
    r = client.post(f"/trips/{trip_id}/rating", headers=other, json={"rating": 5.0})
    assert r.status_code == 403
    r2 = client.get(f"/trips/{trip_id}/rating", headers=other)
    assert r2.status_code == 403

    # owner makes public
    pub = client.put(f"/trips/{trip_id}", headers=owner, json={"visibility": "public"})
    assert pub.status_code == 200

    r3 = client.post(f"/trips/{trip_id}/rating", headers=other, json={"rating": 4.5})
    assert r3.status_code == 200
    r4 = client.get(f"/trips/{trip_id}/rating", headers=other)
    assert r4.status_code == 200
    assert r4.json()["my_rating"] == 4.5
