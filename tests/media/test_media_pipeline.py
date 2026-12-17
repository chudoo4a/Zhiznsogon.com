"""Тесты пайплайна медиа."""

import json
from datetime import datetime, timedelta, timezone

from core.database import create_media, create_trip
from core.shared_types import MediaMetadata, MediaType


def _naive_utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def test_media_creation_with_coordinates(owned_user):
    """Тест создания медиа с координатами."""
    media = create_media(
        trip_id=None,
        user_id=owned_user.id,
        file_name="photo_001.jpg",
        media_type=MediaType.PHOTO,
        lat=40.7128,
        lng=-74.01,
        altitude=5.5,
    )

    assert media.media_type == MediaType.PHOTO
    assert media.coordinate_lat == 40.7128
    assert media.coordinate_lng == -74.01
    assert media.altitude == 5.5


def test_media_creation_without_coordinates(owned_user):
    """Тест создания медиа без координат."""
    media = create_media(
        trip_id=None,
        user_id=owned_user.id,
        file_name="photo_002.jpg",
        media_type="photo",
    )

    assert media.media_type == MediaType.PHOTO
    assert media.coordinate_lat is None
    assert media.coordinate_lng is None
    assert media.altitude is None


def test_media_metadata_storage(owned_user):
    """Тест хранилища метаданных."""
    media = create_media(
        trip_id=None,
        user_id=owned_user.id,
        file_name="video_001.mp4",
        media_type=MediaType.VIDEO,
        lat=35.6895,
        lng=139.6917,
        altitude=0.0,
    )

    assert media.metadata_json is not None
    metadata = json.loads(media.metadata_json)
    assert metadata["lat"] == 35.6895
    assert metadata["lng"] == 139.6917


def test_media_type_enum():
    """Тест перечисления типов медиа."""
    assert MediaType.PHOTO.value == "photo"
    assert MediaType.VIDEO.value == "video"
    assert MediaType.GO_PRO.value == "gopro"


def test_media_temporal_ordering(owned_user):
    """Тест сортировки медиа по времени."""
    media1 = create_media(
        trip_id=None,
        user_id=owned_user.id,
        file_name="morning.jpg",
        media_type="photo",
        taken_at=_naive_utcnow() - timedelta(hours=2),
    )
    media2 = create_media(
        trip_id=None,
        user_id=owned_user.id,
        file_name="evening.jpg",
        media_type="photo",
        taken_at=_naive_utcnow() + timedelta(hours=2),
    )

    assert media1.taken_at < media2.taken_at


def test_media_file_naming(owned_user):
    """Тест именования файлов медиа."""
    media = create_media(
        trip_id=None,
        user_id=owned_user.id,
        file_name="go_pro_001.gpx",
        media_type="gpx",
    )

    assert media.file_name == "go_pro_001.gpx"


def test_media_route_integration(owned_user):
    """Тест интеграции медиа с маршрутом."""
    trip = create_trip(
        user_id=owned_user.id,
        name="Test Route",
        description="Testing media-route integration",
        route_points=[{"lat": 55.7558, "lng": 37.6173}, {"lat": 59.9386, "lng": 30.3141}],
        route_format="gpx",
    )

    media = create_media(
        trip_id=trip.id,
        user_id=owned_user.id,
        file_name="track.gpx",
        media_type="gpx",
        lat=55.7558,
        lng=37.6173,
    )

    assert media.trip_id == trip.id
    assert media.file_name == "track.gpx"
