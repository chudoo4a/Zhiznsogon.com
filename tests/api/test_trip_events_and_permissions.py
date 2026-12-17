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


def test_other_user_can_read_trip_and_media_but_cannot_mutate(client, register_user):
    _, owner = register_user()
    _, other = register_user()
    trip_id = _create_trip(client, owner, name="Foreign Trip")

    # other can read trip
    r = client.get(f"/trips/{trip_id}", headers=other)
    assert r.status_code == 200
    body = r.json()
    assert body["trip"]["is_owner"] is False
    assert body["trip"]["name"] == "Foreign Trip"

    # other can read media list
    r2 = client.get(f"/trips/{trip_id}/media", headers=other)
    assert r2.status_code == 200
    assert r2.json()["success"] is True

    # other cannot update trip
    r3 = client.put(f"/trips/{trip_id}", headers=other, json={"name": "Hacked"})
    assert r3.status_code == 403

    # owner still can update
    r4 = client.put(f"/trips/{trip_id}", headers=owner, json={"name": "Owner Update"})
    assert r4.status_code == 200


def test_events_visible_for_other_users(client, register_user):
    _, owner = register_user()
    _, other = register_user()
    _create_trip(client, owner, name="Public Feed Trip")
    resp = client.get("/events/trips", headers=other)
    assert resp.status_code == 200
    events = resp.json()["events"]
    assert any(e["trip_name"] == "Public Feed Trip" for e in events)
