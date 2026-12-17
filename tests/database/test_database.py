"""Тесты работы с базой данных."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from core.database import (
    TripModel,
    create_media,
    create_trip,
    create_user,
    get_media_by_id,
    get_media_by_trip,
    get_trip_by_id,
    get_trips_by_user,
    get_user_by_id,
)
from core.error_handling import ForbiddenError, NotFoundError


def test_create_user(db_session):
    """Тест создания пользователя."""
    username = f"dbtest_{uuid.uuid4().hex[:8]}"
    user = create_user(
        email=f"{username}@example.com",
        username=username,
        password_hash="hashed_password",
        display_name="DB Test User",
    )

    assert user is not None
    assert user.email == f"{username}@example.com"
    assert user.username == username
    assert user.display_name == "DB Test User"
    assert user.id is not None


def test_get_user_by_id(db_session, test_user):
    """Тест получения пользователя по ID."""
    user = get_user_by_id(test_user.id)
    assert user is not None
    assert user.username == test_user.username


def test_create_trip(db_session, test_user):
    """Тест создания путешествия."""
    trip = create_trip(
        user_id=test_user.id,
        name="DB Test Trip",
        description="Testing database operations",
        route_points=[{"lat": 55.7558, "lng": 37.6173}, {"lat": 59.9386, "lng": 30.3141}],
        route_format="gpx",
    )

    assert trip is not None
    assert trip.name == "DB Test Trip"
    assert trip.user_id == test_user.id
    assert trip.route_format == "gpx"


def test_get_trip_by_id(db_session, test_trip):
    """Тест получения путешествия по ID."""
    trip = get_trip_by_id(test_trip.id)
    assert trip is not None
    assert trip.name == "Test Trip"


def test_create_media(db_session, test_user, test_trip):
    """Тест создания медиа."""
    media = create_media(
        trip_id=test_trip.id,
        user_id=test_user.id,
        file_name="test_gpx_route.gpx",
        media_type="gpx",
        lat=55.7558,
        lng=37.6173,
        altitude=100.0,
    )

    assert media is not None
    assert media.file_name == "test_gpx_route.gpx"
    assert media.media_type == "gpx"
    assert media.trip_id == test_trip.id


def test_get_media_by_id(db_session, test_media):
    """Тест получения медиа по ID."""
    media = get_media_by_id(test_media.id)
    assert media is not None
    assert media.file_name == "test_photo.jpg"


def test_get_media_by_trip(db_session, owned_user):
    """Тест получения медиа по путешествию."""
    trip = create_trip(
        user_id=owned_user.id,
        name="Test Trip",
        description="A test journey",
        route_points=[{"lat": 40.7128, "lng": -74.01}],
        route_format="gpx",
    )
    media = create_media(
        trip_id=trip.id,
        user_id=owned_user.id,
        file_name="test_photo.jpg",
        media_type="photo",
        lat=40.7128,
        lng=-74.01,
    )
    media_list = get_media_by_trip(trip.id)
    assert len(media_list) == 1
    assert media_list[0].id == media.id


def test_user_trips_relationship(db_session):
    """Тест отношений пользователь-путешествия."""
    username = f"trips_test_{uuid.uuid4().hex[:8]}"
    user = create_user(
        email=f"{username}@example.com",
        username=username,
        password_hash="testpass123",
        display_name="Trips Test User",
    )
    trip = create_trip(
        user_id=user.id,
        name="Test Trip",
        description="A test journey",
        route_points=[{"lat": 40.7128, "lng": -74.01}],
        route_format="gpx",
    )
    trips = get_trips_by_user(user_id=user.id)
    assert [t.id for t in trips] == [trip.id]


def test_trip_media_relationship(db_session, owned_user):
    """Тест отношений путешествие-медиа."""
    trip = create_trip(
        user_id=owned_user.id,
        name="Test Trip",
        description="A test journey",
        route_points=[{"lat": 40.7128, "lng": -74.01}],
        route_format="gpx",
    )
    create_media(
        trip_id=trip.id,
        user_id=owned_user.id,
        file_name="test_photo.jpg",
        media_type="photo",
        lat=40.7128,
        lng=-74.01,
    )
    media_list = get_media_by_trip(trip.id)
    assert len(media_list) == 1


# ============ Foreign keys & existence checks ============


def test_foreign_keys_enabled_on_sqlalchemy_connection(db_session):
    """PRAGMA foreign_keys=ON должен действовать на каждом соединении."""
    assert db_session.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_create_trip_unknown_user_raises_not_found(db_session):
    with pytest.raises(NotFoundError):
        create_trip(
            user_id=f"missing-{uuid.uuid4().hex[:8]}",
            name="Orphan Trip",
            description="",
            route_points=[],
            route_format="gpx",
        )


def test_create_media_unknown_user_raises_not_found(db_session):
    with pytest.raises(NotFoundError):
        create_media(
            trip_id=None,
            user_id=f"missing-{uuid.uuid4().hex[:8]}",
            file_name="photo.jpg",
            media_type="photo",
        )


def test_create_media_unknown_trip_raises_not_found(db_session, owned_user):
    with pytest.raises(NotFoundError):
        create_media(
            trip_id=f"missing-{uuid.uuid4().hex[:8]}",
            user_id=owned_user.id,
            file_name="photo.jpg",
            media_type="photo",
        )


def test_create_media_for_another_users_trip_is_forbidden(db_session, owned_user, test_trip):
    with pytest.raises(ForbiddenError):
        create_media(
            trip_id=test_trip.id,
            user_id=owned_user.id,
            file_name="photo.jpg",
            media_type="photo",
        )


def test_foreign_key_constraint_rejects_orphan_row(db_session):
    """Прямая вставка через ORM с несуществующим user_id отклоняется БД."""
    orphan = TripModel(
        id=f"orphan-{uuid.uuid4().hex[:8]}",
        user_id=f"missing-{uuid.uuid4().hex[:8]}",
        name="Orphan",
        description="",
        route_json="[]",
        route_format="gpx",
    )
    db_session.add(orphan)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
