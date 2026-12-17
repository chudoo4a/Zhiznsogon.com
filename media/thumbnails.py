"""Генерация компактных data-URI превью изображений для карты/попапов."""

from __future__ import annotations

import base64
from io import BytesIO
from typing import Optional

from PIL import Image, ImageOps

DEFAULT_THUMBNAIL_SIZE = 320
DEFAULT_THUMBNAIL_QUALITY = 75


def make_thumbnail_bytes(
    data: Optional[bytes],
    max_size: int = DEFAULT_THUMBNAIL_SIZE,
    quality: int = DEFAULT_THUMBNAIL_QUALITY,
) -> Optional[bytes]:
    """Вернуть JPEG bytes уменьшенной копии изображения."""
    if not data:
        return None
    if max_size <= 0:
        raise ValueError("max_size must be positive")
    if not 1 <= quality <= 95:
        raise ValueError("quality must be between 1 and 95")
    try:
        with Image.open(BytesIO(data)) as image:
            transposed = ImageOps.exif_transpose(image)
            transposed.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
            if transposed.mode != "RGB":
                transposed = transposed.convert("RGB")
            buffer = BytesIO()
            transposed.save(
                buffer,
                format="JPEG",
                quality=quality,
                optimize=True,
            )
    except Exception:
        return None
    return buffer.getvalue()


def make_thumbnail_data_uri(
    data: Optional[bytes],
    max_size: int = DEFAULT_THUMBNAIL_SIZE,
    quality: int = DEFAULT_THUMBNAIL_QUALITY,
) -> Optional[str]:
    """Вернуть JPEG data-URI уменьшенной копии изображения."""
    b = make_thumbnail_bytes(data, max_size=max_size, quality=quality)
    if b is None:
        return None
    encoded = base64.b64encode(b).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"
