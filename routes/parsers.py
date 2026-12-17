"""XML parsers for route files (GPX, TCX, KML).

All parsers return a JSON-serialisable list of points::

    {"lat": float, "lng": float, "elevation": float?, "time": str?}

Coordinates are validated to be inside valid latitude/longitude ranges.
Malformed XML or missing/empty tracks raise ``TravelError`` subclasses
from ``core.error_handling`` (``ParsingError`` / ``RouteError``), never
raw ElementTree exceptions.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import PurePath
from typing import Any, Dict, List, Optional, Union

from core.error_handling import ErrorCodes, ParsingError, RouteError, TravelError

SUPPORTED_FORMATS = ("gpx", "tcx", "kml")
_EXTENSION_MAP = {".gpx": "gpx", ".tcx": "tcx", ".kml": "kml"}
# Reject DTD/entity declarations before handing content to ElementTree.
_FORBIDDEN_XML_MARKERS = ("<!DOCTYPE", "<!ENTITY")


def detect_route_format(filename: Optional[str]) -> Optional[str]:
    """Detect route format from a file name/extension.

    Returns ``"gpx" | "tcx" | "kml"`` or ``None`` when unknown.
    """
    if not filename:
        return None
    suffix = PurePath(filename).suffix.lower()
    return _EXTENSION_MAP.get(suffix)


def _local_name(tag: str) -> str:
    """Strip an XML namespace from a tag name."""
    if "}" in tag:
        return tag.rsplit("}", 1)[-1]
    return tag


def _read_xml(data: Union[bytes, str], fmt: str) -> ET.Element:
    if isinstance(data, bytes):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ParsingError(format=fmt, detail=f"invalid UTF-8: {exc}")
    else:
        text = data.lstrip("\ufeff")
    upper = text.upper()
    for marker in _FORBIDDEN_XML_MARKERS:
        if marker in upper:
            raise ParsingError(format=fmt, detail=f"DTD/entity declarations are not allowed ({marker})")
    try:
        return ET.fromstring(text)
    except ET.ParseError as exc:
        raise ParsingError(format=fmt, detail=f"malformed XML: {exc}")


def _parse_iso_time(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    value = raw.strip()
    if not value:
        return None
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    return dt.isoformat()


def _validate_coordinates(lat_raw: Any, lng_raw: Any, fmt: str) -> tuple[float, float]:
    try:
        lat = float(lat_raw)
        lng = float(lng_raw)
    except (TypeError, ValueError):
        raise ParsingError(format=fmt, detail=f"invalid coordinates: lat={lat_raw!r}, lng={lng_raw!r}")
    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lng <= 180.0):
        raise ParsingError(format=fmt, detail=f"coordinates out of range: lat={lat}, lng={lng}")
    return lat, lng


def _parse_float(raw: Optional[str]) -> Optional[float]:
    if raw is None:
        return None
    value = raw.strip()
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _point(lat: Any, lng: Any, fmt: str, elevation: Optional[float] = None, time: Optional[str] = None) -> Dict[str, Any]:
    lat_f, lng_f = _validate_coordinates(lat, lng, fmt)
    point: Dict[str, Any] = {"lat": lat_f, "lng": lng_f}
    if elevation is not None:
        point["elevation"] = elevation
    if time is not None:
        point["time"] = time
    return point


def _ensure_not_empty(points: List[Dict[str, Any]], fmt: str) -> List[Dict[str, Any]]:
    if not points:
        raise RouteError(
            code=ErrorCodes.EMPTY_ROUTE,
            message=f"Маршрут ({fmt}) не содержит точек",
            metadata={"format": fmt},
        )
    return points


def parse_gpx(data: Union[bytes, str]) -> List[Dict[str, Any]]:
    """Parse GPX track points (``trkpt``/``rtept``)."""
    root = _read_xml(data, "gpx")
    points: List[Dict[str, Any]] = []
    for element in root.iter():
        name = _local_name(element.tag)
        if name not in ("trkpt", "rtept"):
            continue
        lat = element.attrib.get("lat")
        lon = element.attrib.get("lon")
        if lat is None or lon is None:
            raise ParsingError(format="gpx", detail="track point is missing lat/lon attributes")
        elevation = None
        time = None
        for child in element:
            child_name = _local_name(child.tag)
            if child_name == "ele":
                elevation = _parse_float(child.text)
            elif child_name == "time":
                time = _parse_iso_time(child.text)
        points.append(_point(lat, lon, "gpx", elevation=elevation, time=time))
    return _ensure_not_empty(points, "gpx")


def parse_tcx(data: Union[bytes, str]) -> List[Dict[str, Any]]:
    """Parse TCX ``Trackpoint`` entries."""
    root = _read_xml(data, "tcx")
    points: List[Dict[str, Any]] = []
    for element in root.iter():
        if _local_name(element.tag) != "Trackpoint":
            continue
        position = None
        time_raw = None
        altitude_raw = None
        for child in element:
            child_name = _local_name(child.tag)
            if child_name == "Position":
                position = child
            elif child_name == "Time":
                time_raw = child.text
            elif child_name == "AltitudeMeters":
                altitude_raw = child.text
        if position is None:
            # Trackpoints without a position (e.g. pauses) carry no route data.
            continue
        lat_raw = None
        lon_raw = None
        for child in position:
            child_name = _local_name(child.tag)
            if child_name == "LatitudeDegrees":
                lat_raw = child.text
            elif child_name == "LongitudeDegrees":
                lon_raw = child.text
        if lat_raw is None or lon_raw is None:
            raise ParsingError(format="tcx", detail="Trackpoint Position is missing latitude/longitude")
        points.append(
            _point(
                lat_raw,
                lon_raw,
                "tcx",
                elevation=_parse_float(altitude_raw),
                time=_parse_iso_time(time_raw),
            )
        )
    return _ensure_not_empty(points, "tcx")


def parse_kml(data: Union[bytes, str]) -> List[Dict[str, Any]]:
    """Parse KML ``LineString`` coordinates (lon,lat[,alt] tuples)."""
    root = _read_xml(data, "kml")
    points: List[Dict[str, Any]] = []
    for element in root.iter():
        if _local_name(element.tag) != "LineString":
            continue
        for child in element.iter():
            if _local_name(child.tag) != "coordinates":
                continue
            raw_text = (child.text or "").strip()
            if not raw_text:
                continue
            for token in re.split(r"\s+", raw_text):
                if not token:
                    continue
                parts = token.split(",")
                if len(parts) < 2:
                    raise ParsingError(format="kml", detail=f"invalid coordinate tuple: {token!r}")
                lon, lat = parts[0], parts[1]
                elevation = _parse_float(parts[2]) if len(parts) >= 3 else None
                points.append(_point(lat, lon, "kml", elevation=elevation))
    return _ensure_not_empty(points, "kml")


_PARSERS = {
    "gpx": parse_gpx,
    "tcx": parse_tcx,
    "kml": parse_kml,
}


def parse_route(data: Union[bytes, str], fmt: str) -> List[Dict[str, Any]]:
    """Parse route content using the requested format.

    Raises ``TravelError(ERR_ROUTE_UNSUPPORTED)`` for unknown formats.
    """
    normalized = (fmt or "").strip().lower().lstrip(".")
    parser = _PARSERS.get(normalized)
    if parser is None:
        raise TravelError(
            code=ErrorCodes.FORMAT_UNSUPPORTED,
            message=f"Формат маршрута '{fmt}' не поддерживается (доступны: gpx, tcx, kml)",
            status=400,
            metadata={"format": fmt},
        )
    return parser(data)
