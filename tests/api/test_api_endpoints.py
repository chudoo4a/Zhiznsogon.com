"""Тесты эндпоинтов API."""

import pytest
import json
from fastapi.testclient import TestClient
from api.main import app


def test_health_endpoint():
    """Тест health check эндпоинта."""
    client = TestClient(app)
    response = client.get("/health")
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data
    assert "database" in data


def test_register_user():
    """Тест регистрации пользователя."""
    client = TestClient(app)
    response = client.post(
        "/auth/register",
        json={
            "email": "api_test@example.com",
            "username": "apitestuser",
            "password": "password123",
            "display_name": "API Test User"
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["success"] == True
    assert "user" in data
    assert data["user"]["username"] == "apitestuser"
    assert data["user"]["display_name"] == "API Test User"


def test_create_trip():
    """Тест создания путешествия через API."""
    client = TestClient(app)
    response = client.post(
        "/trips",
        json={
            "name": "API Test Trip",
            "description": "Testing API endpoints",
            "route_points": [{"lat": 55.7558, "lng": 37.6173}, {"lat": 59.9386, "lng": 30.3141}],
            "route_format": "gpx"
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["success"] == True
    assert "trip" in data
    assert data["trip"]["name"] == "API Test Trip"


def test_list_trips():
    """Тест списка поездок."""
    client = TestClient(app)
    response = client.get("/trips")
    
    assert response.status_code == 200
    data = response.json()
    assert data["success"] == True
    assert "trips" in data


def test_get_trip():
    """Тест получения конкретной поездки."""
    client = TestClient(app)
    
    # Сначала создаем поездку
    create_response = client.post(
        "/trips",
        json={"name": "Get Test Trip", "description": "Test", "route_points": [{"lat": 55.7558, "lng": 37.6173}], "route_format": "gpx"}
    )
    trip_id = create_response.json()["trip"]["id"]
    
    # Затем получаем её
    response = client.get(f"/trips/{trip_id}")
    
    assert response.status_code == 200
    data = response.json()
    assert data["success"] == True
    assert data["trip"]["id"] == trip_id


def test_trip_owner_verification():
    """Тест проверки владельца поездки."""
    client = TestClient(app)
    
    # Создаем поездку от пользователя 1
    create_response = client.post(
        "/trips",
        json={"name": "Owner Test", "description": "Test", "route_points": [{"lat": 55.7558, "lng": 37.6173}], "route_format": "gpx", "user_id": "user-1"}
    )
    
    # Пытаемся получить поездку от другого пользователя
    response = client.get(f"/trips/{create_response.json()['trip']['id']}?user_id=user-2")
    
    # Должен быть запрет (403)
    assert response.status_code == 403


def test_register_duplicate_username():
    """Тест регистрации с повторным именем пользователя."""
    client = TestClient(app)
    
    # Регистрируем первого пользователя
    client.post("/auth/register", json={
        "email": "duplicate@example.com",
        "username": "duplicate_user",
        "password": "pass123",
        "display_name": "Duplicate"
    })
    
    # Пытаемся зарегистрировать второго с тем же именем
    response = client.post("/auth/register", json={
        "email": "another@example.com",
        "username": "duplicate_user",  # То же имя
        "password": "pass123",
        "display_name": "Another"
    })
    
    # Должен быть конфликт (409)
    assert response.status_code == 409


def test_api_error_format():
    """Тест формата API ошибок."""
    client = TestClient(app)
    response = client.get("/nonexistent-endpoint")
    
    assert response.status_code == 404
    data = response.json()
    assert "error" in data
    assert "success" in data
    assert "code" in data["error"]