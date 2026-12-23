"""Pure, UI-independent helpers for drawing routes on folium maps.

Extracted from the Streamlit prototype so the route logic (distance
calculation, kilometre markers, rendering) can be unit-tested without
running the UI.

The module is intentionally free of Streamlit imports.
"""

from __future__ import annotations

import json
import math
from typing import Any, Iterable, List, Optional, Sequence

try:
    import folium  # type: ignore
except ImportError:  # optional dependency (map rendering helpers)
    folium = None  # type: ignore

EARTH_RADIUS_M = 6371000.0
KM_MARKER_COLOR = "#2e7d32"
KM_MARKER_SIZE_PX = 36
DEFAULT_KM_STEP_M = 1000.0

# Type alias: [lat, lng]
LatLng = List[float]


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points in metres."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def parse_route_points(route_json: Any) -> List[LatLng]:
    """Parse ``route_json`` (JSON string or list) into ``[[lat, lng], ...]``.

    Invalid entries are skipped instead of raising, so a corrupted route
    degrades gracefully to "no route" in the UI.
    """
    if not route_json:
        return []
    if isinstance(route_json, str):
        try:
            route_json = json.loads(route_json)
        except (ValueError, TypeError):
            return []
    if not isinstance(route_json, list):
        return []
    points: List[LatLng] = []
    for item in route_json:
        if not isinstance(item, dict):
            continue
        lat = item.get("lat")
        lng = item.get("lng")
        if lat is None or lng is None:
            continue
        try:
            points.append([float(lat), float(lng)])
        except (TypeError, ValueError):
            continue
    return points


def km_marker_html(label: str) -> str:
    """HTML for a green filled circle with the label centred inside."""
    size = KM_MARKER_SIZE_PX
    return (
        f'<div style="width:{size}px;height:{size}px;line-height:{size}px;'
        "text-align:center;border-radius:50%;"
        f"background:{KM_MARKER_COLOR};color:#fff;font-size:10px;"
        'font-weight:bold;border:2px solid #fff;box-shadow:0 0 3px #000;">'
        f"{label}</div>"
    )


def build_km_markers(
    latlngs: Sequence[LatLng],
    step_m: float = DEFAULT_KM_STEP_M,
) -> List[dict]:
    """Return one marker per completed kilometre of the route.

    At most one marker is emitted per route point. If a single segment
    jumps over several kilometre boundaries (sparse track), the marker
    is labelled with the last boundary crossed, because intermediate
    coordinates are unknown.

    Each item: ``{"index": i, "km": n, "lat": ..., "lng": ...}``.
    """
    if step_m <= 0:
        raise ValueError("step_m must be positive")
    if len(latlngs) < 2:
        return []

    markers: List[dict] = []
    cumulative = 0.0
    next_km = 1.0

    for i in range(1, len(latlngs)):
        prev_lat, prev_lng = latlngs[i - 1][0], latlngs[i - 1][1]
        cur_lat, cur_lng = latlngs[i][0], latlngs[i][1]
        cumulative += haversine(prev_lat, prev_lng, cur_lat, cur_lng)

        if cumulative >= next_km * step_m:
            crossed_km = int(next_km)
            while cumulative >= next_km * step_m:
                crossed_km = int(next_km)
                next_km += 1.0
            markers.append(
                {
                    "index": i,
                    "km": crossed_km,
                    "lat": cur_lat,
                    "lng": cur_lng,
                }
            )
    return markers


def draw_route(
    m: folium.Map,
    route_json: Any,
    show_points: bool = False,
    fit: bool = True,
) -> bool:
    """Draw a route (line, start/finish, optional km circles) on a map.

    Returns ``True`` when a route was drawn, ``False`` when there was no
    valid route data.
    """
    latlngs = parse_route_points(route_json)
    if not latlngs:
        return False

    folium.PolyLine(latlngs, color="blue", weight=4, opacity=0.8).add_to(m)

    if show_points:
        for marker in build_km_markers(latlngs):
            folium.Marker(
                location=[marker["lat"], marker["lng"]],
                icon=folium.DivIcon(
                    html=km_marker_html(f"{marker['km']}км"),
                    icon_size=(KM_MARKER_SIZE_PX, KM_MARKER_SIZE_PX),
                    icon_anchor=(KM_MARKER_SIZE_PX // 2, KM_MARKER_SIZE_PX // 2),
                ),
            ).add_to(m)

    folium.Marker(
        latlngs[0],
        popup="Старт",
        icon=folium.Icon(color="green", icon="play"),
    ).add_to(m)
    folium.Marker(
        latlngs[-1],
        popup="Финиш",
        icon=folium.Icon(color="red", icon="stop"),
    ).add_to(m)

    if fit:
        m.location = latlngs[0]
        try:
            m.fit_bounds(latlngs)
        except Exception:
            pass
    return True


def route_markers(m: folium.Map) -> Iterable[dict]:
    """Debug helper: iterate over km markers currently on the map."""
    for child in m._children.values():
        if isinstance(child, folium.Marker) and isinstance(child.icon, folium.DivIcon):
            yield child.icon.options.get("html", "")
