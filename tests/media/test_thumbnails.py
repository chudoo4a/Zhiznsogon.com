"""Тесты генерации превью-миниатюр (data-URI) для фото."""

import base64
from io import BytesIO

import pytest
from PIL import ExifTags, Image

from media.thumbnails import make_thumbnail_data_uri


def _image_bytes(size=(800, 400), color=(180, 60, 60), fmt="JPEG", exif=None):
    image = Image.new("RGB", size, color)
    buffer = BytesIO()
    kwargs = {"format": fmt}
    if exif is not None:
        kwargs["exif"] = exif
    image.save(buffer, **kwargs)
    return buffer.getvalue()


def _decode_data_uri(data_uri):
    prefix = "data:image/jpeg;base64,"
    assert data_uri.startswith(prefix)
    return base64.b64decode(data_uri[len(prefix):])


def test_make_thumbnail_preserves_aspect_and_limits_size():
    uri = make_thumbnail_data_uri(_image_bytes((800, 400)), max_size=320)

    assert uri is not None
    raw = _decode_data_uri(uri)
    with Image.open(BytesIO(raw)) as image:
        assert image.format == "JPEG"
        assert image.size == (320, 160)


def test_make_thumbnail_does_not_upscale_small_image():
    uri = make_thumbnail_data_uri(_image_bytes((80, 40)), max_size=320)
    raw = _decode_data_uri(uri)
    with Image.open(BytesIO(raw)) as image:
        assert image.size == (80, 40)


def test_make_thumbnail_applies_exif_orientation():
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = 6  # поворот на 90°
    data = _image_bytes((100, 200), exif=exif.tobytes())

    uri = make_thumbnail_data_uri(data, max_size=50)

    raw = _decode_data_uri(uri)
    with Image.open(BytesIO(raw)) as image:
        assert image.size == (50, 25)


def test_make_thumbnail_converts_palette_or_rgba_to_rgb():
    image = Image.new("RGBA", (60, 40), (10, 20, 30, 128))
    buffer = BytesIO()
    image.save(buffer, format="PNG")

    uri = make_thumbnail_data_uri(buffer.getvalue(), max_size=40)

    raw = _decode_data_uri(uri)
    with Image.open(BytesIO(raw)) as result:
        assert result.mode == "RGB"
        assert result.size == (40, 27)


@pytest.mark.parametrize("bad", [None, b"", b"not-an-image", b"\xff\xd8\xff"])
def test_make_thumbnail_returns_none_for_invalid_data(bad):
    assert make_thumbnail_data_uri(bad) is None


def test_make_thumbnail_validates_parameters():
    data = _image_bytes((20, 20))
    with pytest.raises(ValueError):
        make_thumbnail_data_uri(data, max_size=0)
    with pytest.raises(ValueError):
        make_thumbnail_data_uri(data, quality=0)
    with pytest.raises(ValueError):
        make_thumbnail_data_uri(data, quality=100)
