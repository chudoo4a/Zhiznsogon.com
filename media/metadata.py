"""EXIF metadata extraction for uploaded photos.

Currently extracts GPS coordinates (decimal degrees), altitude and the
original capture time from JPEG/TIFF EXIF blocks. Missing or malformed
metadata never raises: the helper simply returns only what could be read.
"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from typing import Any, Dict, Optional

from PIL import Image, ExifTags

_TAG_DATETIME_ORIGINAL = 36867
_TAG_DATETIME_DIGITIZED = 36868
_TAG_DATETIME = 306


def _to_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    # Pillow represents EXIF rationals either as IFDRational or (num, den).
    if isinstance(value, tuple) and len(value) == 2:
        num, den = value
        try:
            return float(num) / float(den) if float(den) != 0 else None
        except (TypeError, ValueError, ZeroDivisionError):
            return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _dms_to_decimal(dms: Any, ref: Any) -> Optional[float]:
    """Convert EXIF (deg, min, sec) + ref (N/S/E/W) to decimal degrees."""
    if not dms or not isinstance(dms, (list, tuple)) or len(dms) < 3:
        return None
    deg = _to_float(dms[0])
    minutes = _to_float(dms[1])
    seconds = _to_float(dms[2])
    if deg is None or minutes is None or seconds is None:
        return None
    decimal = deg + minutes / 60.0 + seconds / 3600.0
    if str(ref).upper() in ("S", "W"):
        decimal = -decimal
    return decimal


def _parse_exif_datetime(raw: Any) -> Optional[datetime]:
    if raw is None:
        return None
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8", errors="ignore")
        except Exception:
            return None
    text = str(raw).strip().strip("\x00")
    if not text:
        return None
    try:
        return datetime.strptime(text, "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None


def extract_exif_metadata(data: bytes) -> Dict[str, Any]:
    """Extract geotag/time metadata from image bytes.

    Returns a dict with any of: ``lat``, ``lng``, ``altitude``, ``taken_at``.
    """
    result: Dict[str, Any] = {}
    if not data:
        return result
    try:
        with Image.open(BytesIO(data)) as image:
            exif = image.getexif()
            if not exif:
                return result

            gps = exif.get_ifd(ExifTags.IFD.GPSInfo) or {}
            if gps:
                lat = _dms_to_decimal(gps.get(2), gps.get(1))
                lng = _dms_to_decimal(gps.get(4), gps.get(3))
                if lat is not None and -90.0 <= lat <= 90.0:
                    result["lat"] = lat
                if lng is not None and -180.0 <= lng <= 180.0:
                    result["lng"] = lng
                altitude = _to_float(gps.get(6))
                if altitude is not None:
                    altitude_ref = gps.get(5)
                    if altitude_ref in (1, b"\x01"):
                        altitude = -abs(altitude)
                    result["altitude"] = altitude

            exif_ifd = exif.get_ifd(ExifTags.IFD.Exif) or {}
            taken_at = (
                _parse_exif_datetime(exif_ifd.get(_TAG_DATETIME_ORIGINAL))
                or _parse_exif_datetime(exif_ifd.get(_TAG_DATETIME_DIGITIZED))
                or _parse_exif_datetime(exif.get(_TAG_DATETIME))
            )
            if taken_at is not None:
                result["taken_at"] = taken_at
    except Exception:
        # Corrupt EXIF or non-image bytes: treat as "no metadata".
        return result
    return result
