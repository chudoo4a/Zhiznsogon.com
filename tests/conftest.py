"""Общие фикстуры и настройки для автотестов."""

import pytest
import os
import json
import uuid
from datetime import datetime, timedelta

import sys
sys.path.insert(0, '/home/grodon/travel_website')

from core.database import init_db, create_user, create_trip, create_media, get_session
from core.error_handling import AppError, ErrorCodes
from core.shared_types import RouteModel, MediaMetadata, MapProviderConfig, MediaType, RouteFormat, Coordinate, Point, AppError


def _gen_username(base="testuser"):
    """Generate unique username with UUID suffix."""
    return f"{base}_{uuid.uuid4().hex[:8]}"


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    """Настройка базы данных для сессии тестов."""
    # Используем уникальное имя файла БД для каждой сессии
    db_name = f"test_travel_{datetime.now().strftime('%Y%m%d%H%M%S')}.db"
    
    # Удаляем старую БД если существует
    if os.path.exists(db_name):
        os.remove(db_name)
    
    # Инициализируем БД
    init_db(database_url=f"sqlite:///{db_name}")
    
    yield  # Тесты запускаются здесь
    
    # Убираем БД после завершения
    if os.path.exists(db_name):
        os.remove(db_name)


@pytest.fixture(scope="function")
def db_session(setup_database):
    """Сессия базы данных для каждого теста."""
    from core.database import get_session
    session = get_session()
    yield session
    session.rollback()


@pytest.fixture
def test_user(db_session):
    """Создает тестового пользователя с уникальным именем."""
    username = _gen_username("testuser")
    user = create_user(
        email=f"test_{username}@example.com",
        username=username,
        password_hash="testpass123",
        display_name="Test User"
    )
    yield user


@pytest.fixture
def test_trip(db_session, test_user):
    """Создает тестового путешествие."""
    trip = create_trip(
        user_id=test_user.id,
        name="Test Trip",
        description="A test journey",
        route_points=[{"lat": 40.7128, "lng": -74.01}, {"lat": 34.0522, "lng": -118.2437}],
        route_format="gpx"
    )
    yield trip


@pytest.fixture
def test_media(db_session, test_user, test_trip):
    """Создает тестовое медиа."""
    media = create_media(
        trip_id=test_trip.id,
        user_id=test_user.id,
        file_name="test_photo.jpg",
        media_type="photo",
        lat=40.7128,
        lng=-74.01,
        altitude=10.5
    )
    yield media