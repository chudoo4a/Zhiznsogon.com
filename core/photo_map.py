"""Метки фотографий на folium-карте: круглая миниатюра + попап с фото."""

from __future__ import annotations

import html
from typing import Any, Callable, Iterable, Optional

try:
    import folium  # type: ignore
except ImportError:  # optional dependency (map rendering helpers)
    folium = None  # type: ignore

PHOTO_MARKER_SIZE_PX = 52
PHOTO_POPUP_WIDTH_PX = 240
PHOTO_MARKER_BORDER_COLOR = "#6a1b9a"

_PHOTO_MARKER_CSS = (
    "<style>"
    ".photo-marker-icon{background:transparent!important;border:none!important;}"
    ".photo-map-popup img{max-width:100%;height:auto;}"
    "</style>"
)


def _is_safe_image_data_uri(value: Any) -> bool:
    return (
        isinstance(value, str)
        and value.startswith("data:image/")
        and '"' not in value
        and "'" not in value
        and "<" not in value
    )


def photo_marker_html(
    data_uri: Optional[str],
    size: int = PHOTO_MARKER_SIZE_PX,
) -> str:
    """HTML круглой метки-превью фотографии."""
    if _is_safe_image_data_uri(data_uri):
        inner = (
            f'<img src="{data_uri}" alt="Фото" '
            'style="width:100%;height:100%;object-fit:cover;display:block;">'
        )
        background = "#f3e5f5"
    else:
        inner = (
            '<div style="width:100%;height:100%;display:flex;align-items:center;'
            'justify-content:center;font-size:22px;">📷</div>'
        )
        background = "#ede7f6"
    return (
        f'<div style="width:{size}px;height:{size}px;border-radius:50%;'
        f"overflow:hidden;border:3px solid {PHOTO_MARKER_BORDER_COLOR};"
        "box-shadow:0 2px 6px rgba(0,0,0,0.45);"
        f'background:{background};">'
        f"{inner}</div>"
    )


def photo_popup_html(
    data_uri: Optional[str],
    file_name: Any,
    lat: float,
    lng: float,
    max_width: int = PHOTO_POPUP_WIDTH_PX,
    media_id: Any = None,
    trip_id: Any = None,
) -> str:
    """HTML попапа метки: изображение + название + координаты + ссылка в приложение."""
    safe_name = html.escape(str(file_name or "фото"))
    if _is_safe_image_data_uri(data_uri):
        image_html = (
            f'<img src="{data_uri}" alt="{safe_name}" '
            f'style="display:block;width:100%;max-width:{max_width}px;'
            'max-height:240px;object-fit:cover;border-radius:6px;'
            'margin-bottom:6px;">'
        )
    else:
        image_html = (
            f'<div style="width:100%;height:120px;display:flex;align-items:center;'
            'justify-content:center;background:#f3e5f5;border-radius:6px;'
            'margin-bottom:6px;font-size:28px;">📷</div>'
        )
    link_html = ""
    if media_id and trip_id:
        href = f"?pg_open={html.escape(str(media_id))}&pg_trip={html.escape(str(trip_id))}"
        link_html = (
            '<div style="margin-top:6px;font-size:12px;">'
            f'<a href="{href}" style="color:#6a1b9a;font-weight:600;">Открыть фото / удалить привязку</a>'
            '</div>'
        )
    return (
        f'<div class="photo-map-popup" style="width:{max_width}px;'
        'font-family:sans-serif;">'
        f"{image_html}"
        '<div style="font-size:13px;font-weight:600;color:#222;'
        f'word-break:break-word;">📷 {safe_name}</div>'
        '<div style="font-size:11px;color:#555;margin-top:2px;">'
        f"📍 {float(lat):.5f}, {float(lng):.5f}</div>"
        f"{link_html}"
        "</div>"
    )


def add_photo_markers(
    m: folium.Map,
    media_items: Iterable[dict],
    thumbnail_provider: Callable[[dict], Optional[str]],
    popup_max_width: int = PHOTO_POPUP_WIDTH_PX,
    marker_size: int = PHOTO_MARKER_SIZE_PX,
    trip_id: Any = None,
) -> int:
    """Добавить на карту метки всех фото с координатами."""
    added = 0
    for item in media_items or []:
        lat = item.get("coordinate_lat")
        lng = item.get("coordinate_lng")
        if lat is None or lng is None:
            continue
        try:
            lat_f = float(lat)
            lng_f = float(lng)
        except (TypeError, ValueError):
            continue

        file_name = item.get("file_name") or "фото"
        try:
            data_uri = thumbnail_provider(item)
        except Exception:
            data_uri = None

        if _is_safe_image_data_uri(data_uri):
            icon = folium.DivIcon(
                html=photo_marker_html(data_uri, marker_size),
                icon_size=(marker_size, marker_size),
                icon_anchor=(marker_size // 2, marker_size // 2),
                class_name="photo-marker-icon",
            )
        else:
            icon = folium.Icon(color="purple", icon="camera")

        popup_html = photo_popup_html(
            data_uri,
            file_name,
            lat_f,
            lng_f,
            max_width=popup_max_width,
            media_id=item.get("id"),
            trip_id=trip_id or item.get("trip_id"),
        )
        folium.Marker(
            [lat_f, lng_f],
            popup=folium.Popup(
                popup_html,
                max_width=popup_max_width + 40,
                class_name="photo-map-popup",
            ),
            tooltip=f"📷 {file_name}",
            icon=icon,
        ).add_to(m)
        added += 1

    if added:
        try:
            m.get_root().html.add_child(folium.Element(_PHOTO_MARKER_CSS))
        except Exception:
            pass
    return added
