"""Тесты извлечения EXIF-метаданных (геометки, высота, время съёмки)."""

import io
from datetime import datetime

from PIL import Image, ExifTags

from media.metadata import extract_exif_metadata


def make_jpeg_with_exif(
    lat_ref="N",
    lat=(55.0, 45.0, 30.0),
    lng_ref="E",
    lng=(37.0, 37.0, 0.0),
    altitude=150.5,
    taken_at="2026:12:12 09:00:00",
) -> bytes:
    image = Image.new("RGB", (16, 16), (120, 130, 140))
    exif = Image.Exif()
    exif[ExifTags.IFD.GPSInfo] = {
        1: lat_ref,
        2: lat,
        3: lng_ref,
        4: lng,
        5: 0,
        6: altitude,
    }
    if taken_at:
        exif[ExifTags.IFD.Exif] = {36867: taken_at}
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", exif=exif)
    return buffer.getvalue()


def test_extract_exif_gps_north_east():
    data = extract_exif_metadata(make_jpeg_with_exif())

    assert data["lat"] == 55.0 + 45.0 / 60.0 + 30.0 / 3600.0
    assert data["lng"] == 37.0 + 37.0 / 60.0
    assert data["altitude"] == 150.5
    assert data["taken_at"] == datetime(2026, 12, 12, 9, 0, 0)


def test_extract_exif_gps_south_west_is_negative():
    data = extract_exif_metadata(
        make_jpeg_with_exif(
            lat_ref="S",
            lat=(10.0, 0.0, 0.0),
            lng_ref="W",
            lng=(20.0, 30.0, 0.0),
        )
    )

    assert data["lat"] == -10.0
    assert data["lng"] == -20.5


def test_extract_exif_without_metadata_returns_empty():
    image = Image.new("RGB", (8, 8), (10, 20, 30))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG")

    assert extract_exif_metadata(buffer.getvalue()) == {}


def test_extract_exif_handles_invalid_data():
    assert extract_exif_metadata(b"") == {}
    assert extract_exif_metadata(b"not an image at all") == {}
