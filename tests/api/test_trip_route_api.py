"""Тесты API нового функционала: детали поездки отдают route_json для карты."""

import json

import pytest


def _create_trip(client, headers, points, name="Route API Trip"):
    resp = client.post(
        "/trips",
        headers=headers,
        json={
            "name": name,
            "description": "route api test",
            "route_points": points,
            "route_format": "gpx",
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["trip"]["id"]


def test_trip_detail_contains_route_json(client, register_user):
    _, headers = register_user()
    points = [
        {"lat": 54.190061, "lng": 45.170224},
        {"lat": 54.185, "lng": 45.1715},
        {"lat": 54.149532, "lng": 45.124563},
    ]
    trip_id = _create_trip(client, headers, points)

    resp = client.get(f"/trips/{trip_id}", headers=headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "route_json" in data["trip"]
    assert json.loads(data["trip"]["route_json"]) == points
    assert data["trip"]["route_format"] == "gpx"


def test_trip_detail_route_json_empty_list(client, register_user):
    _, headers = register_user()
    trip_id = _create_trip(client, headers, [], name="Empty Route")

    resp = client.get(f"/trips/{trip_id}", headers=headers)

    assert resp.status_code == 200
    assert json.loads(resp.json()["trip"]["route_json"]) == []


def test_list_endpoint_omits_route_json(client, register_user):
    """Список поездок лёгкий: route_json грузится только в деталях."""
    _, headers = register_user()
    trip_id = _create_trip(client, headers, [{"lat": 1.0, "lng": 2.0}], name="List Contract")

    resp = client.get("/trips", headers=headers)

    assert resp.status_code == 200
    trips = {t["id"]: t for t in resp.json()["trips"]}
    assert trip_id in trips
    assert "route_json" not in trips[trip_id]


def test_trip_detail_not_found_returns_404(client, register_user):
    _, headers = register_user()
    resp = client.get("/trips/does-not-exist", headers=headers)

    assert resp.status_code == 404
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "ERR_NOT_FOUND"


def test_trip_detail_other_user_can_read_public_but_not_owner(client, register_user):
    _, owner_headers = register_user()
    _, other_headers = register_user()
    trip_id = _create_trip(client, owner_headers, [{"lat": 1.0, "lng": 2.0}], name="Owner Check")

    # private by default -> forbidden for other user
    resp = client.get(f"/trips/{trip_id}", headers=other_headers)
    assert resp.status_code == 403

    # publish -> readable
    pub = client.put(f"/trips/{trip_id}", headers=owner_headers, json={"visibility": "public"})
    assert pub.status_code == 200
    resp = client.get(f"/trips/{trip_id}", headers=other_headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["trip"]["is_owner"] is False
    assert data["trip"]["name"] == "Owner Check"


def test_trip_chat_empty(client, register_user):
    _, headers = register_user()
    trip_id = _create_trip(client, headers, [{"lat": 1.0, "lng": 2.0}], name="Chat Trip")
    resp = client.get(f"/trips/{trip_id}/chat", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["success"] is True
    assert resp.json()["messages"] == []


def test_trip_chat_post_and_list(client, register_user):
    _, headers = register_user()
    trip_id = _create_trip(client, headers, [{"lat": 1.0, "lng": 2.0}], name="Chat Trip")
    resp = client.post(f"/trips/{trip_id}/chat", headers=headers, json={"text": "Hello chat"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert len(data["messages"]) == 1
    assert data["messages"][0]["text"] == "Hello chat"
    assert "author_name" in data["messages"][0]


def test_trip_chat_other_user_read_only_for_public_trip(client, register_user):
    _, owner_headers = register_user()
    _, other_headers = register_user()
    trip_id = _create_trip(client, owner_headers, [{"lat": 1.0, "lng": 2.0}], name="Chat Trip")
    # private by default -> cannot read/post
    resp = client.get(f"/trips/{trip_id}/chat", headers=other_headers)
    assert resp.status_code == 403
    # publish trip
    pub = client.put(f"/trips/{trip_id}", headers=owner_headers, json={"visibility": "public"})
    assert pub.status_code == 200
    # read is allowed for public trip
    resp = client.get(f"/trips/{trip_id}/chat", headers=other_headers)
    assert resp.status_code == 200
    assert resp.json()["success"] is True
    # post is still forbidden for non-owner
    resp2 = client.post(f"/trips/{trip_id}/chat", headers=other_headers, json={"text": "hi"})
    assert resp2.status_code == 403


def test_many_sequential_requests_do_not_exhaust_connection_pool(client, register_user):
    """Регрессия: read-only сессии не закрывались, пул соединений исчерпывался."""
    _, headers = register_user()
    for _ in range(25):
        resp = client.get("/trips", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["success"] is True
