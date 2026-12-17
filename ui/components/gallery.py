"""Компоненты галереи фотографий для веб-интерфейса (Streamlit).

Библиотека переиспользуемых UI-компонентов: галерея, превью, курсор привязки.
"""

from __future__ import annotations

import base64
from typing import Any, Callable, Optional

import streamlit as st

from media.thumbnails import make_thumbnail_data_uri

DETAIL_PREVIEW_SIZE = 900
BIND_CURSOR_SIZE = 48


def ensure_detail_preview(media_id: str, img_bytes: Optional[bytes]) -> Optional[str]:
    if not media_id or not img_bytes:
        return None
    cache = st.session_state.setdefault("pg_detail_uris", {})
    key = f"{media_id}:{DETAIL_PREVIEW_SIZE}"
    if key in cache:
        return cache[key]
    uri = make_thumbnail_data_uri(img_bytes, max_size=DETAIL_PREVIEW_SIZE)
    if uri:
        cache[key] = uri
    return uri


def ensure_bind_cursor_uri(media_id: str, img_bytes: Optional[bytes]) -> Optional[str]:
    if not media_id or not img_bytes:
        return None
    cache = st.session_state.setdefault("pg_bind_cursor_uris", {})
    key = media_id
    if key in cache:
        return cache[key]
    uri = make_thumbnail_data_uri(img_bytes, max_size=BIND_CURSOR_SIZE)
    if uri:
        cache[key] = uri
    return uri


def _thumbnail_clickable_html(img_bytes: bytes, width_px: int = 110, key: str = "", trip_id: str = "") -> str:
    """HTML: миниатюра как кликабельная кнопка (открытие через query param)."""
    b64 = base64.b64encode(img_bytes).decode("ascii")
    safe_key = (key or "").replace('"', "&quot;").replace("'", "&#39;")
    safe_trip = (trip_id or "").replace('"', "&quot;").replace("'", "&#39;")
    return f"""
<div style="margin:0 0 4px 0;">
  <form method="get" style="margin:0;padding:0;">
    <input type="hidden" name="pg_open" value="{safe_key}" />
    <input type="hidden" name="pg_trip" value="{safe_trip}" />
    <button type="submit" title="Открыть фото" style="
      border:2px solid #7b1fa2;
      border-radius:6px;
      padding:0;
      background:#fff;
      cursor:pointer;
      line-height:0;
      width:{width_px}px;
      height:{width_px}px;
      overflow:hidden;
    ">
      <img src="data:image/jpeg;base64,{b64}" alt="Открыть" style="
        width:{width_px}px;
        height:{width_px}px;
        object-fit:cover;
        display:block;
      " />
    </button>
  </form>
</div>
"""


def gallery_mosaic_grid(
    items: list[dict[str, Any]],
    fetch_image_bytes: Callable[[str], Optional[bytes]],
    on_open: Callable[[dict[str, Any], Optional[bytes]], None],
    cols_count: int = 3,
    trip_id: str | None = None,
) -> None:
    """Мозаика фото: клик по миниатюре открывает просмотр (через query param pg_open)."""
    if not items:
        st.caption("В этой поездке пока нет фотографий.")
        return

    st.caption(f"Фотографий: {len(items)}")

    cache_imgs = st.session_state.setdefault("pg_image_bytes", {})

    rows = [items[i : i + cols_count] for i in range(0, len(items), cols_count)]
    for row_items in rows:
        cols = st.columns(cols_count, gap="small")
        for col_idx, item in enumerate(row_items):
            with cols[col_idx]:
                media_id = item.get("id")
                fname = item.get("file_name") or "фото"
                lat = item.get("coordinate_lat")
                lng = item.get("coordinate_lng")

                if media_id not in cache_imgs:
                    cache_imgs[media_id] = fetch_image_bytes(media_id)
                img_bytes = cache_imgs.get(media_id)

                if img_bytes and media_id:
                    st.markdown(
                        _thumbnail_clickable_html(
                            img_bytes, width_px=110, key=str(media_id), trip_id=str(trip_id or "")
                        ),
                        unsafe_allow_html=True,
                    )
                else:
                    st.caption("—")

                short_name = fname[:12] + "…" if len(fname) > 12 else fname
                if lat is not None and lng is not None:
                    line = f"📍 {short_name}"
                else:
                    line = short_name
                st.caption(line)
