"""Тесты эндпоинтов API."""

import pytest


def test_health_endpoint(client):
    """Тест health check эндпоинта."""
    response = client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data
    assert "database" in data


def test_register_user(client):
    """Тест регистрации пользователя."""
    response = client.post(
        "/auth/register",
        json={
            "email": "api_test@example.com",
            "username": "apitestuser",
            "password": "password123",
            "display_name": "API Test User",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "user" in data
    assert data["user"]["username"] == "apitestuser"
    assert data["user"]["display_name"] == "API Test User"
    # Регистрация сразу возвращает токен; пароль в ответе не фигурирует.
    assert data["access_token"]
    assert data["token_type"] == "bearer"
    assert "password" not in data["user"]
    assert "password_hash" not in data["user"]


def test_create_trip(client, register_user):
    """Тест создания путешествия через API."""
    user, headers = register_user()
    response = client.post(
        "/trips",
        headers=headers,
        json={
            "name": "API Test Trip",
            "description": "Testing API endpoints",
            "route_points": [
                {"lat": 55.7558, "lng": 37.6173},
                {"lat": 59.9386, "lng": 30.3141},
            ],
            "route_format": "gpx",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "trip" in data
    assert data["trip"]["name"] == "API Test Trip"
    # Владелец всегда берётся из токена.
    assert data["trip"]["user_id"] == user["id"]


def test_list_trips(client, register_user):
    """Тест списка поездок."""
    _, headers = register_user()
    response = client.get("/trips", headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "trips" in data


def test_list_trips_pagination(client, register_user):
    """Тест пагинации списка поездок."""
    _, headers = register_user()
    for i in range(3):
        r = client.post(
            "/trips",
            headers=headers,
            json={"name": f"Trip {i}", "route_points": [], "route_format": "gpx"},
        )
        assert r.status_code == 200
    r1 = client.get("/trips?limit=2&offset=0", headers=headers)
    assert r1.status_code == 200
    assert len(r1.json()["trips"]) == 2
    r2 = client.get("/trips?limit=2&offset=2", headers=headers)
    assert r2.status_code == 200
    # at least 1 more (we created 3)
    assert len(r2.json()["trips"]) >= 1


def test_get_trip(client, register_user):
    """Тест получения конкретной поездки."""
    _, headers = register_user()
    create_response = client.post(
        "/trips",
        headers=headers,
        json={
            "name": "Get Test Trip",
            "description": "Test",
            "route_points": [{"lat": 55.7558, "lng": 37.6173}],
            "route_format": "gpx",
        },
    )
    trip_id = create_response.json()["trip"]["id"]

    response = client.get(f"/trips/{trip_id}", headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["trip"]["id"] == trip_id


def test_trip_owner_verification(client, register_user):
    """Чужой пользователь может просматривать поездку (read-only), но не является владельцем."""
    _, owner_headers = register_user()
    _, other_headers = register_user()

    create_response = client.post(
        "/trips",
        headers=owner_headers,
        json={
            "name": "Owner Test",
            "description": "Test",
            "route_points": [{"lat": 55.7558, "lng": 37.6173}],
            "route_format": "gpx",
        },
    )
    trip_id = create_response.json()["trip"]["id"]

    # Private trip: other user cannot read.
    response = client.get(f"/trips/{trip_id}", headers=other_headers)
    assert response.status_code == 403

    # Public trip: other user can read but is not owner.
    pub = client.put(f"/trips/{trip_id}", headers=owner_headers, json={"visibility": "public"})
    assert pub.status_code == 200
    response = client.get(f"/trips/{trip_id}", headers=other_headers)
    assert response.status_code == 200
    assert response.json()["trip"]["is_owner"] is False

    # Подмена user_id в query-параметре не даёт прав владельца.
    response = client.get(
        f"/trips/{trip_id}",
        headers=other_headers,
        params={"user_id": create_response.json()["trip"]["user_id"]},
    )
    assert response.status_code == 200
    assert response.json()["trip"]["is_owner"] is False

    # Владелец доступ имеет.
    owner_resp = client.get(f"/trips/{trip_id}", headers=owner_headers)
    assert owner_resp.status_code == 200
    assert owner_resp.json()["trip"]["is_owner"] is True


def test_register_duplicate_username(client):
    """Тест регистрации с повторным именем пользователя."""
    first = client.post(
        "/auth/register",
        json={
            "email": "duplicate@example.com",
            "username": "duplicate_user",
            "password": "pass12345",
            "display_name": "Duplicate",
        },
    )
    assert first.status_code == 200

    response = client.post(
        "/auth/register",
        json={
            "email": "another@example.com",
            "username": "duplicate_user",
            "password": "pass12345",
            "display_name": "Another",
        },
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ERR_DUPLICATE"


def test_api_error_format(client):
    """Тест формата API ошибок."""
    response = client.get("/nonexistent-endpoint")

    assert response.status_code == 404
    data = response.json()
    assert "error" in data
    assert "success" in data
    assert "code" in data["error"]
    assert data["success"] is False


def test_unknown_route_returns_404_json(client):
    resp = client.put("/no-such-route-xyz")
    assert resp.status_code == 404
    data = resp.json()
    assert data["success"] is False
    assert "error" in data
