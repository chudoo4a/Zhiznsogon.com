"""Общие фикстуры и настройки для автотестов."""

import os
os.environ.setdefault('TRAVEL_RATE_LIMIT_ENABLED', '0')
import sys
import tempfile
import uuid
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.auth import hash_password
from core.database import (
    create_media,
    create_trip,
    create_user,
    get_session,
    init_db,
)


def _gen_username(base="testuser"):
    """Generate unique username with UUID suffix."""
    return f"{base}_{uuid.uuid4().hex[:8]}"


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    """Настройка базы данных для сессии тестов.

    По умолчанию — временная SQLite. Для stage 4 portability/CI можно передать
    TRAVEL_DATABASE_URL (например postgres) снаружи.
    """
    external_db_url = os.environ.get("TRAVEL_DATABASE_URL")
    db_path = None
    if external_db_url:
        test_db_url = external_db_url
        os.environ.setdefault("TRAVEL_DB_RESET", "1")
    else:
        db_path = Path(tempfile.gettempdir()) / f"test_travel_{uuid.uuid4().hex}.db"
        if db_path.exists():
            db_path.unlink()
        test_db_url = f"sqlite:///{db_path.as_posix()}"
        os.environ["TRAVEL_DATABASE_URL"] = test_db_url
        os.environ.pop("TRAVEL_DB_RESET", None)

    init_db(database_url=test_db_url)

    yield

    if not external_db_url:
        os.environ.pop("TRAVEL_DATABASE_URL", None)
        if db_path and db_path.exists():
            db_path.unlink()


@pytest.fixture(scope="function")
def db_session(setup_database):
    """Сессия базы данных для каждого теста."""
    session = get_session()
    yield session
    session.rollback()


@pytest.fixture
def test_user(db_session):
    """Создает тестового пользователя с уникальным именем."""
    username = _gen_username("testuser")
    user = create_user(
        email=f"{username}@example.com",
        username=username,
        password_hash=hash_password("testpass123"),
        display_name="Test User",
    )
    yield user


@pytest.fixture
def owned_user(db_session):
    """Пользователь для тестов, работающих напрямую с БД (без API)."""
    username = _gen_username("owner")
    return create_user(
        email=f"{username}@example.com",
        username=username,
        password_hash=hash_password("ownerpass123"),
        display_name="Owner",
    )


@pytest.fixture
def test_trip(db_session, test_user):
    """Создает тестовое путешествие."""
    trip = create_trip(
        user_id=test_user.id,
        name="Test Trip",
        description="A test journey",
        route_points=[{"lat": 40.7128, "lng": -74.01}, {"lat": 34.0522, "lng": -118.2437}],
        route_format="gpx",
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
        altitude=10.5,
    )
    yield media


@pytest.fixture
def client():
    """HTTP-клиент FastAPI (DB инициализирована session-фикстурой)."""
    from fastapi.testclient import TestClient
    from api.main import app

    return TestClient(app)


@pytest.fixture
def register_user(client):
    """Хелпер: регистрирует пользователя через API и возвращает (user, headers)."""
    def _register(
        username=None,
        email=None,
        password="password123",
        display_name="API Test User",
    ):
        username = username or _gen_username("api")
        email = email or f"{username}@example.com"
        resp = client.post(
            "/auth/register",
            json={
                "email": email,
                "username": username,
                "password": password,
                "display_name": display_name,
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        headers = {"Authorization": f"Bearer {data['access_token']}"}
        return data["user"], headers

    return _register
