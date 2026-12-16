"""Тесты общих типовых данных."""

import pytest
import os
from datetime import datetime
from core.shared_types import (
    RouteModel, MediaMetadata, MapProviderConfig, 
    MediaType, RouteFormat, Coordinate, Point, AppError
)


def test_route_model_creation():
    """Тест создания модели маршрута."""
    route = RouteModel(
        id="test-route-1",
        name="Test Route",
        description="A test hiking route",
        points=[],
        total_distance_km=0.0,
        total_elevation_gain_m=0,
        total_duration_seconds=None,
        format=RouteFormat.GPX,
        created_at=datetime.utcnow(),
        user_id="user-1"
    )
    
    assert route["id"] == "test-route-1"
    assert route["name"] == "Test Route"
    assert route["format"] == RouteFormat.GPX
    assert route["total_distance_km"] == 0.0


def test_media_metadata_creation():
    """Тест создания метаданных медиа."""
    metadata = MediaMetadata(
        id="test-media-1",
        file_path="/photos/test.jpg",
        media_type=MediaType.PHOTO,
        taken_at=datetime.utcnow(),
        coordinate={"lat": 40.7128, "lng": -74.01},
        altitude=10.5,
        heading=45.0,
        camera_make="Apple",
        camera_model="iPhone 15"
    )
    
    assert metadata["id"] == "test-media-1"
    assert metadata["media_type"] == MediaType.PHOTO
    assert metadata["coordinate"]["lat"] == 40.7128
    assert metadata["coordinate"]["lng"] == -74.01


def test_map_provider_config():
    """Тест конфигурации провайдера карты."""
    config = MapProviderConfig(
        name="mapbox",
        api_key="pk-test-key-12345",
        style_url="mapbox://styles/mapbox/streets-v11",
        clustering_enabled=True
    )
    
    assert config["name"] == "mapbox"
    assert config["clustering_enabled"] == True


def test_app_error_creation():
    """Тест создания пользовательской ошибки."""
    error = AppError(
        code="ERR_TEST",
        message="Тестовая ошибка",
        status=400,
        metadata={"field": "test_field"}
    )
    
    assert error["code"] == "ERR_TEST"
    assert error["message"] == "Тестовая ошибка"
    assert error["status"] == 400
    assert error["metadata"] == {"field": "test_field"}


def test_coordinate_type():
    """Тест типа координат."""
    coord: Coordinate = {"lat": 55.7558, "lng": 37.6173}
    assert coord["lat"] == 55.7558
    assert coord["lng"] == 37.6173


def test_point_type():
    """Тест типа точки маршрута."""
    point: Point = {
        "coordinate": {"lat": 1.0, "lng": 2.0},
        "elevation": 100.5,
        "time": datetime.utcnow()
    }
    assert point["coordinate"]["lat"] == 1.0
    assert point["elevation"] == 100.5


def test_app_error_defaults():
    error = AppError(code="ERR_TEST", message="Test message", status=500, metadata=None)
    assert error["code"] == "ERR_TEST"
    assert error["message"] == "Test message"
    assert error["status"] == 500
    assert error["metadata"] is None
    """Тест AppError с значениями по умолчанию."""
    error = AppError(code="ERR_TEST", message="Test message", status=500, metadata=None)
    assert error["code"] == "ERR_TEST"
    assert error["message"] == "Test message"
    assert error["status"] == 500
    assert error["metadata"] is None


def test_app_error_with_metadata():
    """Тест AppError с метаданными."""
    error = AppError(
        code="ERR_CUSTOM",
        message="Custom error",
        status=422,
        metadata={"field": "name", "value": ""}
    )
    assert error["status"] == 422
    assert error["metadata"] == {"field": "name", "value": ""}