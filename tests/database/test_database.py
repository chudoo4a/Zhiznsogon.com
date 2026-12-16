"""Тесты работы с базой данных."""

import pytest
from core.database import init_db, create_user, get_user_by_id, create_trip, get_trip_by_id, create_media, get_media_by_id, get_media_by_trip
from core.database import UserModel, TripModel, MediaModel


def test_create_user(db_session):
    """Тест создания пользователя."""
    user = create_user(
        email="dbtest@example.com",
        username="dbtestuser",
        password_hash="hashed_password",
        display_name="DB Test User"
    )
    
    assert user is not None
    assert user.email == "dbtest@example.com"
    assert user.username == "dbtestuser"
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
        route_format="gpx"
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
        altitude=100.0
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


def test_get_media_by_trip(db_session):
    """Тест получения медиа по путешествию."""
    from core.database import create_trip, create_media
    trip = create_trip(
        user_id="user-1",
        name="Test Trip",
        description="A test journey",
        route_points=[{"lat": 40.7128, "lng": -74.01}],
        route_format="gpx"
    )
    media = create_media(
        trip_id=trip.id,
        user_id="user-1",
        file_name="test_photo.jpg",
        media_type="photo",
        lat=40.7128,
        lng=-74.01
    )
    media_list = get_media_by_trip(trip.id)
    assert len(media_list) > 0


def test_user_trips_relationship(db_session):
    """Тест отношений пользователь-путешествия."""
    from core.database import create_user, get_trips_by_user
    user = create_user(
        email="trips_test@example.com",
        username="trips_test_user",
        password_hash="testpass123",
        display_name="Trips Test User"
    )
    trip = create_trip(
        user_id=user.id,
        name="Test Trip",
        description="A test journey",
        route_points=[{"lat": 40.7128, "lng": -74.01}],
        route_format="gpx"
    )
    trips = get_trips_by_user(user_id=user.id)
    assert len(trips) > 0
def test_trip_media_relationship(db_session):
    """Тест отношений путешествие-медиа."""
    from core.database import create_trip, create_media
    trip = create_trip(
        user_id="user-1",
        name="Test Trip",
        description="A test journey",
        route_points=[{"lat": 40.7128, "lng": -74.01}],
        route_format="gpx"
    )
    media = create_media(
        trip_id=trip.id,
        user_id="user-1",
        file_name="test_photo.jpg",
        media_type="photo",
        lat=40.7128,
        lng=-74.01
    )
    media_list = get_media_by_trip(trip.id)
    assert len(media_list) > 0
