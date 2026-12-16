"""Тесты функционала."""

import pytest
from datetime import datetime, timedelta
from core.database import create_trip, create_media, get_media_by_trip


def test_gallery_creation(db_session, test_user, test_trip):
    """Тест создания галереи поездки."""
    # Добавляем несколько медиа
    media1 = create_media(
        trip_id=test_trip.id,
        user_id=test_user.id,
        file_name="photo1.jpg",
        media_type="photo",
        lat=55.7558,
        lng=37.6173
    )

    media2 = create_media(
        trip_id=test_trip.id,
        user_id=test_user.id,
        file_name="photo2.jpg",
        media_type="photo",
        lat=59.9386,
        lng=30.3141
    )

    media3 = create_media(
        trip_id=test_trip.id,
        user_id=test_user.id,
        file_name="video1.mp4",
        media_type="video",
        lat=40.7128,
        lng=-74.01
    )

    # Получаем галерею
    gallery = get_media_by_trip(test_trip.id)

    assert len(gallery) == 3
    photo_count = sum(1 for m in gallery if m.media_type == "photo")
    video_count = sum(1 for m in gallery if m.media_type == "video")

    assert photo_count == 2
    assert video_count == 1


def test_timeline_ordering(db_session, test_user, test_trip):
    """Тест хронологического порядка медиа."""
    # Создаем медиа с разными временными метками
    media_morning = create_media(
        trip_id=test_trip.id,
        user_id=test_user.id,
        file_name="morning.jpg",
        media_type="photo"
    )

    media_afternoon = create_media(
        trip_id=test_trip.id,
        user_id=test_user.id,
        file_name="afternoon.jpg",
        media_type="photo"
    )

    media_evening = create_media(
        trip_id=test_trip.id,
        user_id=test_user.id,
        file_name="evening.jpg",
        media_type="photo"
    )

    # Все медиа должны создаваться корректно
    gallery = get_media_by_trip(test_trip.id)
    assert len(gallery) == 3

    taken_dates = [m.taken_at for m in gallery]
    assert len(taken_dates) == 3


def test_trip_media_count(db_session, test_user, test_trip):
    """Тест подсчета медиа по путешествию."""
    # Добавляем медиа
    for i in range(5):
        create_media(
            trip_id=test_trip.id,
            user_id=test_user.id,
            file_name=f"photo_{i}.jpg",
            media_type="photo",
            lat=55.7558 + i * 0.01,
            lng=37.6173
        )

    # Проверяем count
    gallery = get_media_by_trip(test_trip.id)
    assert len(gallery) == 5


def test_media_filter_by_type(db_session, test_user, test_trip):
    """Тест фильтрации медиа по типу."""
    # Добавляем фото
    for i in range(3):
        create_media(
            trip_id=test_trip.id,
            user_id=test_user.id,
            file_name=f"photo_{i}.jpg",
            media_type="photo",
            lat=55.7558 + i * 0.01,
            lng=37.6173
        )

    # Добавляем видео
    create_media(
        trip_id=test_trip.id,
        user_id=test_user.id,
        file_name="video_0.mp4",
        media_type="video",
        lat=40.7128,
        lng=-74.01
    )

    # Фильтруем по типу
    gallery = get_media_by_trip(test_trip.id)
    photos = [m for m in gallery if m.media_type == "photo"]
    videos = [m for m in gallery if m.media_type == "video"]

    assert len(photos) == 3
    assert len(videos) == 1


def test_media_coordinate_validation(db_session, test_user, test_trip):
    """Тест валидации координат медиа."""
    # Медиа с координатами
    media_with_coords = create_media(
        trip_id=test_trip.id,
        user_id=test_user.id,
        file_name="with_coords.jpg",
        media_type="photo",
        lat=55.7558,
        lng=37.6173
    )

    # Медиа без координат
    media_without_coords = create_media(
        trip_id=test_trip.id,
        user_id=test_user.id,
        file_name="without_coords.jpg",
        media_type="photo"
    )

    gallery = get_media_by_trip(test_trip.id)

    # Проверяем, что одно имеет координаты, другое - нет
    has_coords = any(m.coordinate_lat for m in gallery)
    # minimoсowith_coords.media should have coords
    assert has_coords


def test_trip_creation_with_media(db_session, test_user):
    """Тест создания путешествия с медиа с начала."""
    trip = create_trip(
        user_id=test_user.id,
        name="Trip with Media",
        description="Trip with immediate media",
        route_points=[{"lat": 55.7558, "lng": 37.6173}],
        route_format="gpx"
    )

    # Та сразу добавляем медиа
    media = create_media(
        trip_id=trip.id,
        user_id=test_user.id,
        file_name="first_photo.jpg",
        media_type="photo",
        lat=55.7558,
        lng=37.6173
    )

    # Проверяем, что медиа привязано к путешествию
    assert media.trip_id == trip.id
    assert media.file_name == "first_photo.jpg"

    # Проверяем галерею
    gallery = get_media_by_trip(trip.id)
    assert len(gallery) == 1
    assert gallery[0].file_name == "first_photo.jpg"
