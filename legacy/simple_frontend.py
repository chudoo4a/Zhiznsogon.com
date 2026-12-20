"""
DEPRECATED / LEGACY (P3 #23)
Этот Streamlit-фронтенд оставлен только для локальной отладки старых сценариев.
Основной frontend: /frontend (React + Vite + MUI).
Не расширять функциональность здесь; новые фичи делать в frontend/.
"""

"""Прототип Travel Website: список поездок, карта, детали поездки и маршрут.

Сценарий:
- авторизация в сайдбаре (вход / регистрация) -> JWT-токен;
- главный экран: список поездок + карта;
- выбрали поездку -> детали + карта с маршрутом ниже;
- «Открыть подробнее» -> отдельный экран поездки с опциями карты.
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote

import folium
import requests
import streamlit as st
from streamlit_folium import folium_static, st_folium

from core.photo_map import add_photo_markers
from core.route_map import draw_route
from media.thumbnails import make_thumbnail_data_uri
from ui.components.gallery import gallery_mosaic_grid, ensure_bind_cursor_uri, ensure_detail_preview
from ui.components.fullscreen_viewer import show_fullscreen_image_overlay

st.set_page_config(page_title="Travel Prototype", layout="wide")

# Логирование действий пользователя/фронтенда (для отладки и аудита действий)
_UI_LOG_DIR = Path(__file__).resolve().parent / "logs"
try:
    _UI_LOG_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    pass
_ui_logger = logging.getLogger("travel_website.ui")
_ui_logger.setLevel(logging.INFO)
_ui_logger.propagate = False
if not _ui_logger.handlers:
    _logged_to_file = False
    try:
        _ufh = logging.FileHandler(_UI_LOG_DIR / "ui_actions.log", encoding="utf-8")
        _ufh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        _ui_logger.addHandler(_ufh)
        _logged_to_file = True
    except Exception:
        pass
    if not _logged_to_file:
        try:
            _ufh2 = logging.FileHandler("/tmp/travel_ui_actions.log", encoding="utf-8")
            _ufh2.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            _ui_logger.addHandler(_ufh2)
        except Exception:
            pass
    _ush = logging.StreamHandler()
    _ush.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    _ui_logger.addHandler(_ush)

_ui_logger.info("UI page run started")

BACKEND_URL = "http://localhost:8000"
MAP_CENTER = [55.7558, 37.6173]
YANDEX_TILES = (
    "https://vec0{1,2,3}.maps.yandex.net/tiles?l=map&v=21.11.18-1"
    "&lang=ru_RU&x={x}&y={y}&z={z}"
)
# Ключ токена в URL: переживает полное обновление страницы (session_state — нет).
TOKEN_QUERY_KEY = "access_token"
# «Запомнить меня»: токен хранится в cookie + localStorage до нажатия «Выйти».
REMEMBER_COOKIE_NAME = "travel_remember_token"
REMEMBER_STORAGE_KEY = "travel_remember_token"
# Браузеры ограничивают Max-Age cookie 400 днями; срок обновляется при каждом входе.
REMEMBER_COOKIE_MAX_AGE = 400 * 24 * 60 * 60

# ============ Session state ============
if "access_token" not in st.session_state:
    st.session_state.access_token = None
if "current_user" not in st.session_state:
    st.session_state.current_user = None
if "remembered_session" not in st.session_state:
    st.session_state.remembered_session = False
if "auth_restore_blocked" not in st.session_state:
    st.session_state.auth_restore_blocked = False
if "trips" not in st.session_state:
    st.session_state.trips = []
if "map_provider" not in st.session_state:
    st.session_state.map_provider = "OpenStreetMap"
if "selected_trip_id" not in st.session_state:
    st.session_state.selected_trip_id = None
if "view_mode" not in st.session_state:
    st.session_state.view_mode = "main"  # "main" | "trip_detail"
if "pending_bind_media_id" not in st.session_state:
    st.session_state.pending_bind_media_id = None
if "pending_bind_media_bytes" not in st.session_state:
    st.session_state.pending_bind_media_bytes = None
if "pending_bind_media_name" not in st.session_state:
    st.session_state.pending_bind_media_name = None
if "pg_open_media" not in st.session_state:
    st.session_state.pg_open_media = None
if "pg_open_media_bytes" not in st.session_state:
    st.session_state.pg_open_media_bytes = None
if "pg_fullscreen_bytes" not in st.session_state:
    st.session_state.pg_fullscreen_bytes = None
if "pg_fullscreen_name" not in st.session_state:
    st.session_state.pg_fullscreen_name = None
if "selected_map_media_id" not in st.session_state:
    st.session_state.selected_map_media_id = None


# ============ Helpers ============
def auth_headers():
    """Заголовок Authorization для запросов к API."""
    token = st.session_state.get("access_token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def error_message(resp, default="Ошибка запроса"):
    try:
        return resp.json().get("error", {}).get("message") or default
    except Exception:
        return default


def save_token_to_query():
    if st.session_state.get("remembered_session"):
        clear_token_from_query()
        return
    token = st.session_state.get("access_token")
    if token:
        st.query_params[TOKEN_QUERY_KEY] = token


def clear_token_from_query():
    try:
        st.query_params.clear()
    except Exception:
        pass


def _render_hidden_script(js_code):
    """Выполнить небольшой JS в same-origin iframe Streamlit (доступ к parent)."""
    html = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'></head>"
        f"<body><script>{js_code}</script></body></html>"
    )
    try:
        st.iframe(html, width=1, height=1)
    except Exception:
        pass


def queue_remember_cookie(token):
    st.session_state.pending_cookie_action = ("set", token)


def queue_clear_remember_cookie():
    st.session_state.pending_cookie_action = ("clear", None)


def get_remember_cookie_token():
    """Прочитать токен «Запомнить меня» из cookie браузера."""
    try:
        raw = st.context.cookies.get(REMEMBER_COOKIE_NAME)
    except Exception:
        return None
    if isinstance(raw, (list, tuple)):
        raw = raw[0] if raw else None
    if not raw:
        return None
    token = unquote(str(raw)).strip()
    return token or None


def render_pending_cookie_action():
    """Отрисовать отложенное действие с cookie; True — если cookie очищалась."""
    action = st.session_state.pop("pending_cookie_action", None)
    if not action:
        return False
    kind, token = action
    name_js = json.dumps(REMEMBER_COOKIE_NAME)
    storage_js = json.dumps(REMEMBER_STORAGE_KEY)
    if kind == "set" and token:
        token_js = json.dumps(token)
        js = (
            "(function(){"
            f"var name={name_js};var token={token_js};"
            "var cookie=name+'='+encodeURIComponent(token)+"
            f"'; Path=/; Max-Age={REMEMBER_COOKIE_MAX_AGE}; SameSite=Lax';"
            "try{window.parent.document.cookie=cookie;}"
            "catch(e){try{document.cookie=cookie;}catch(e2){}}"
            f"try{{window.parent.localStorage.setItem({storage_js},token);}}catch(e){{}}"
            "})();"
        )
        _render_hidden_script(js)
        return False
    if kind == "clear":
        js = (
            "(function(){"
            f"var name={name_js};"
            "var expired=name+'=; Path=/; Max-Age=0; SameSite=Lax';"
            "try{window.parent.document.cookie=expired;}"
            "catch(e){try{document.cookie=expired;}catch(e2){}}"
            f"try{{window.parent.localStorage.removeItem({storage_js});}}catch(e){{}}"
            "})();"
        )
        _render_hidden_script(js)
        return True
    return False


def render_remember_cookie_bootstrap():
    """Если cookie истекла, но localStorage помнит токен — восстановить cookie."""
    name_js = json.dumps(REMEMBER_COOKIE_NAME)
    storage_js = json.dumps(REMEMBER_STORAGE_KEY)
    js = (
        "(function(){try{"
        "var parent=window.parent;"
        f"var token=parent.localStorage.getItem({storage_js});"
        "if(!token){return;}"
        f"parent.document.cookie={name_js}+'='+encodeURIComponent(token)+"
        f"'; Path=/; Max-Age={REMEMBER_COOKIE_MAX_AGE}; SameSite=Lax';"
        "parent.location.reload();"
        "}catch(e){}})();"
    )
    _render_hidden_script(js)


def reset_auth_state():
    st.session_state.access_token = None
    st.session_state.current_user = None
    st.session_state.remembered_session = False
    st.session_state.auth_restore_blocked = True
    st.session_state.trips = []
    st.session_state.selected_trip_id = None
    st.session_state.view_mode = "main"
    st.session_state.detail_trip_id = None
    st.session_state.pop("media_thumbnail_cache", None)
    try:
        st.session_state.login_remember_me = False
    except Exception:
        pass
    queue_clear_remember_cookie()
    clear_token_from_query()


def handle_unauthorized(resp):
    if resp.status_code == 401:
        reset_auth_state()
        return True
    return False


def fetch_trips():
    if not st.session_state.get("access_token"):
        st.session_state.trips = []
        return
    try:
        resp = requests.get(
            f"{BACKEND_URL}/trips",
            headers=auth_headers(),
            timeout=5,
        )
        if resp.status_code == 200:
            st.session_state.trips = resp.json().get("trips", [])
        elif not handle_unauthorized(resp):
            st.session_state.trips = []
    except Exception:
        st.session_state.trips = []


def login_api(login_value, password, remember_me=False):
    try:
        resp = requests.post(
            f"{BACKEND_URL}/auth/login",
            json={
                "username": login_value,
                "password": password,
                "remember_me": bool(remember_me),
            },
            timeout=5,
        )
    except Exception as e:
        return False, f"Ошибка соединения: {e}"
    if resp.status_code == 200:
        data = resp.json()
        token = data.get("access_token")
        st.session_state.access_token = token
        st.session_state.current_user = data.get("user")
        st.session_state.remembered_session = bool(remember_me)
        st.session_state.auth_restore_blocked = False
        st.session_state.selected_trip_id = None
        st.session_state.view_mode = "main"
        st.session_state.detail_trip_id = None
        if remember_me:
            clear_token_from_query()
            queue_remember_cookie(token)
        else:
            queue_clear_remember_cookie()
            save_token_to_query()
        fetch_trips()
        return True, None
    return False, error_message(resp, "Не удалось войти")


def register_api(email, username, password, display_name):
    try:
        resp = requests.post(
            f"{BACKEND_URL}/auth/register",
            json={
                "email": email,
                "username": username,
                "password": password,
                "display_name": display_name,
            },
            timeout=5,
        )
    except Exception as e:
        return False, f"Ошибка соединения: {e}"
    if resp.status_code == 200:
        data = resp.json()
        st.session_state.access_token = data.get("access_token")
        st.session_state.current_user = data.get("user")
        st.session_state.remembered_session = False
        st.session_state.auth_restore_blocked = False
        st.session_state.selected_trip_id = None
        st.session_state.view_mode = "main"
        st.session_state.detail_trip_id = None
        queue_clear_remember_cookie()
        save_token_to_query()
        fetch_trips()
        return True, None
    return False, error_message(resp, "Не удалось зарегистрироваться")


def create_trip_api(name):
    try:
        resp = requests.post(
            f"{BACKEND_URL}/trips",
            headers=auth_headers(),
            json={
                "name": name,
                "description": "",
                "route_points": [],
                "route_format": "gpx",
            },
            timeout=5,
        )
        if resp.status_code == 200:
            fetch_trips()
            st.success("Поездка создана!")
        elif handle_unauthorized(resp):
            st.warning("Сессия истекла, войдите снова.")
        else:
            st.error(f"Ошибка: {resp.status_code} — {error_message(resp)}")
    except Exception as e:
        st.error(f"Ошибка соединения: {e}")


def get_trip_by_id(trip_id):
    """Полные данные поездки (с route_json) с API, с fallback на локальный список."""
    if st.session_state.get("access_token"):
        try:
            resp = requests.get(
                f"{BACKEND_URL}/trips/{trip_id}",
                headers=auth_headers(),
                timeout=5,
            )
            if resp.status_code == 200:
                return resp.json().get("trip")
            handle_unauthorized(resp)
        except Exception:
            pass
    for t in st.session_state.trips:
        if t.get("id") == trip_id:
            return t
    return None


def fetch_trip_media(trip_id):
    """Фото, привязанные к поездке (с координатами из EXIF, если есть)."""
    if not st.session_state.get("access_token"):
        return []
    try:
        resp = requests.get(
            f"{BACKEND_URL}/trips/{trip_id}/media",
            headers=auth_headers(),
            timeout=5,
        )
        if resp.status_code == 200:
            return resp.json().get("media", [])
        handle_unauthorized(resp)
    except Exception:
        pass
    return []


def fetch_media_file(media_id):
    """Байты файла медиа для показа в галерее."""
    if not st.session_state.get("access_token"):
        return None
    try:
        resp = requests.get(
            f"{BACKEND_URL}/media/{media_id}/file",
            headers=auth_headers(),
            timeout=10,
        )
        if resp.status_code == 200:
            return resp.content
        handle_unauthorized(resp)
    except Exception:
        pass
    return None


def patch_media_coordinates(media_id, lat, lng):
    """Установить координаты медиа через API."""
    if not st.session_state.get("access_token"):
        return False
    _ui_logger.info("UI action patch_media_coordinates media_id=%s lat=%s lng=%s", media_id, lat, lng)
    try:
        resp = requests.patch(
            f"{BACKEND_URL}/media/{media_id}",
            headers=auth_headers(),
            json={"lat": float(lat), "lng": float(lng)},
            timeout=8,
        )
        _ui_logger.info("UI result patch_media_coordinates media_id=%s status=%s", media_id, resp.status_code)
        if resp.status_code == 200:
            return True
        handle_unauthorized(resp)
        st.error(f"Не удалось сохранить координаты: {error_message(resp)}")
    except Exception as e:
        _ui_logger.exception("UI error patch_media_coordinates media_id=%s", media_id)
        st.error(f"Ошибка соединения: {e}")
    return False


def clear_media_coordinates_api(media_id):
    """Очистить привязку координат медиа."""
    if not st.session_state.get("access_token"):
        return False
    _ui_logger.info("UI action clear_media_coordinates media_id=%s", media_id)
    try:
        resp = requests.patch(
            f"{BACKEND_URL}/media/{media_id}",
            headers=auth_headers(),
            json={"clear_coordinates": True},
            timeout=8,
        )
        _ui_logger.info("UI result clear_media_coordinates media_id=%s status=%s", media_id, resp.status_code)
        if resp.status_code == 200:
            return True
        handle_unauthorized(resp)
        st.error(f"Не удалось удалить привязку: {error_message(resp)}")
    except Exception as e:
        _ui_logger.exception("UI error clear_media_coordinates media_id=%s", media_id)
        st.error(f"Ошибка соединения: {e}")
    return False


def _clear_media_caches(media_id):
    """Удалить все кеши/preview конкретного фото после изменения привязки."""
    for cache_name, prefix_keys in (
        ("media_thumbnail_cache", True),
        ("pg_detail_uris", True),
        ("pg_image_bytes", False),
        ("pg_bind_cursor_uris", False),
    ):
        cache = st.session_state.setdefault(cache_name, {})
        for k in list(cache.keys()):
            if (prefix_keys and str(k).startswith(f"{media_id}:")) or (
                not prefix_keys and str(k) == str(media_id)
            ):
                cache.pop(k, None)


def unbind_media_from_map(media_id):
    """Снять привязку координат: убрать точку/метку с карты."""
    if not media_id:
        return False
    return clear_media_coordinates_api(media_id)


def delete_media_api(media_id):
    """Удалить медиа (перенос в корзину на сервере)."""
    if not media_id or not st.session_state.get("access_token"):
        return False
    _ui_logger.info("UI action delete_media media_id=%s", media_id)
    try:
        resp = requests.delete(
            f"{BACKEND_URL}/media/{media_id}",
            headers=auth_headers(),
            timeout=8,
        )
        _ui_logger.info("UI result delete_media media_id=%s status=%s", media_id, resp.status_code)
        if resp.status_code == 200:
            return True
        handle_unauthorized(resp)
        st.error(f"Не удалось удалить фото: {error_message(resp)}")
    except Exception as e:
        _ui_logger.exception("UI error delete_media media_id=%s", media_id)
        st.error(f"Ошибка соединения: {e}")
    return False


def upload_media_api(trip_id, file_bytes, file_name):
    """Загрузить фото в поездку через POST /media/upload."""
    if not st.session_state.get("access_token") or not trip_id:
        return None
    try:
        resp = requests.post(
            f"{BACKEND_URL}/media/upload",
            headers=auth_headers(),
            files={"file": (file_name, file_bytes)},
            data={"trip_id": trip_id},
            timeout=60,
        )
        if resp.status_code == 200:
            return resp.json().get("media")
        handle_unauthorized(resp)
        st.error(f"Не удалось загрузить фото: {error_message(resp)}")
    except Exception as e:
        st.error(f"Ошибка соединения: {e}")
    return None


def apply_pending_map_click(map_data):
    """Обработка клика по карте: режим привязки или выбор метки."""
    if not map_data:
        return
    clicked = map_data.get("last_clicked")
    if not clicked or "lat" not in clicked or "lng" not in clicked:
        return
    lat, lng = clicked["lat"], clicked["lng"]
    pending_id = st.session_state.get("pending_bind_media_id")

    trip_id = st.session_state.get("detail_trip_id") or st.session_state.get("selected_trip_id")
    existing = fetch_trip_media(trip_id) if trip_id else []

    if pending_id:
        # Режим привязки
        for item in existing:
            other_id = item.get("id")
            if not other_id or str(other_id) == str(pending_id):
                continue
            ex_lat, ex_lng = item.get("coordinate_lat"), item.get("coordinate_lng")
            if ex_lat is None or ex_lng is None:
                continue
            try:
                d_lat = abs(float(ex_lat) - float(lat))
                d_lng = abs(float(ex_lng) - float(lng))
                if d_lat < 0.0006 and d_lng < 0.0006:
                    if clear_media_coordinates_api(str(other_id)):
                        _clear_media_caches(str(other_id))
            except (TypeError, ValueError):
                continue
        if patch_media_coordinates(pending_id, lat, lng):
            _clear_media_caches(pending_id)
            st.success(f"Координаты привязаны: {lat:.5f}, {lng:.5f}")
            st.session_state.pending_bind_media_id = None
            st.session_state.pending_bind_media_bytes = None
            st.session_state.pending_bind_media_name = None
            st.rerun()
        else:
            st.session_state.pending_bind_media_id = None
            st.session_state.pending_bind_media_bytes = None
            st.session_state.pending_bind_media_name = None
        return

    # Обычный режим: выбрать метку по клику рядом
    for item in existing:
        ex_lat, ex_lng = item.get("coordinate_lat"), item.get("coordinate_lng")
        if ex_lat is None or ex_lng is None:
            continue
        try:
            d_lat = abs(float(ex_lat) - float(lat))
            d_lng = abs(float(ex_lng) - float(lng))
            if d_lat < 0.0006 and d_lng < 0.0006:
                st.session_state.selected_map_media_id = item.get("id")
                _ui_logger.info("UI action select_map_marker media_id=%s", item.get("id"))
                st.rerun()
                return
        except (TypeError, ValueError):
            continue
    if st.session_state.get("selected_map_media_id"):
        st.session_state.selected_map_media_id = None
        st.rerun()


def cache_photo_thumbnail(media_id, image_bytes, max_size=320):
    if not media_id or not image_bytes:
        return None
    cache = st.session_state.setdefault("media_thumbnail_cache", {})
    key = f"{media_id}:{max_size}"
    if key in cache:
        return cache[key]
    uri = make_thumbnail_data_uri(image_bytes, max_size=max_size)
    if uri:
        cache[key] = uri
    return uri


def get_photo_thumbnail(media_id, max_size=320):
    """Превью фото для метки/попапа на карте (кешируется в сессии)."""
    if not media_id:
        return None
    cache = st.session_state.setdefault("media_thumbnail_cache", {})
    key = f"{media_id}:{max_size}"
    if key in cache:
        return cache[key]
    img_bytes = fetch_media_file(media_id)
    return cache_photo_thumbnail(media_id, img_bytes, max_size)


def add_provider_tiles(m):
    """Добавить тайлы выбранного провайдера (Яндекс — экспериментально)."""
    if st.session_state.map_provider == "Яндекс Карты":
        try:
            folium.TileLayer(
                tiles=YANDEX_TILES,
                attr="© Yandex",
                name="Yandex",
                overlay=False,
                control=True,
            ).add_to(m)
        except Exception:
            pass


# ============ Восстановление сессии после обновления страницы ============
if not st.session_state.get("access_token") and not st.session_state.get(
    "auth_restore_blocked"
):
    raw_token = st.query_params.get(TOKEN_QUERY_KEY)
    if isinstance(raw_token, (list, tuple)):
        raw_token = raw_token[0] if raw_token else None
    cookie_token = get_remember_cookie_token()
    if cookie_token:
        # «Запомнить меня»: cookie/localStorage переживают перезапуск браузера.
        st.session_state.access_token = cookie_token
        st.session_state.remembered_session = True
    elif raw_token:
        st.session_state.access_token = raw_token
        st.session_state.remembered_session = False

if st.session_state.get("access_token") and not st.session_state.get("current_user"):
    try:
        me_resp = requests.get(
            f"{BACKEND_URL}/auth/me",
            headers=auth_headers(),
            timeout=5,
        )
        if me_resp.status_code == 200:
            st.session_state.current_user = me_resp.json().get("user")
            if st.session_state.get("remembered_session"):
                # Продлеваем cookie/localStorage при каждом визите.
                queue_remember_cookie(st.session_state.access_token)
        elif me_resp.status_code == 401:
            reset_auth_state()
    except Exception:
        pass

# Открыть фото по клику на миниатюре/ссылке из карты (query param)
try:
    _pg_open_raw = st.query_params.get("pg_open")
except Exception:
    _pg_open_raw = None
if isinstance(_pg_open_raw, (list, tuple)):
    _pg_open_raw = _pg_open_raw[0] if _pg_open_raw else None
try:
    _pg_trip_raw = st.query_params.get("pg_trip")
except Exception:
    _pg_trip_raw = None
if isinstance(_pg_trip_raw, (list, tuple)):
    _pg_trip_raw = _pg_trip_raw[0] if _pg_trip_raw else None

if _pg_open_raw and st.session_state.get("access_token"):
    _open_id = str(_pg_open_raw).strip()
    _trip_id_from_q = str(_pg_trip_raw).strip() if _pg_trip_raw else ""
    _ui_logger.info("UI action open_from_query pg_open=%s pg_trip=%s", _open_id, _trip_id_from_q)
    if _trip_id_from_q:
        st.session_state.detail_trip_id = _trip_id_from_q
        st.session_state.view_mode = "trip_detail"
    if _open_id and st.session_state.get("pg_open_media") is None and st.session_state.get("detail_trip_id"):
        _gallery = fetch_trip_media(st.session_state.detail_trip_id)
        for _it in _gallery:
            if str(_it.get("id")) == _open_id:
                _imgb = st.session_state.get("pg_image_bytes", {}).get(_open_id)
                if _imgb is None:
                    _imgb = fetch_media_file(_open_id)
                    if _imgb:
                        st.session_state.setdefault("pg_image_bytes", {})[_open_id] = _imgb
                if _imgb:
                    cache_photo_thumbnail(_open_id, _imgb, max_size=320)
                st.session_state.pg_open_media = _it
                st.session_state.pg_open_media_bytes = _imgb
                _ui_logger.info("UI result open_from_query opened media_id=%s", _open_id)
                try:
                    st.query_params.clear()
                except Exception:
                    pass
                st.rerun()
                break
        else:
            _ui_logger.warning("UI result open_from_query not_found media_id=%s trip_id=%s", _open_id, st.session_state.get("detail_trip_id"))
    if _open_id and st.session_state.get("pg_open_media") is not None:
        try:
            st.query_params.clear()
        except Exception:
            pass

# ============ Header + sidebar ============
st.title("🗺️ Travel Website — Прототип")

with st.sidebar:
    st.markdown("### 👤 Пользователь")
    current_user = st.session_state.get("current_user")
    if not current_user:
        login_tab, register_tab = st.tabs(["Вход", "Регистрация"])
        with login_tab:
            with st.form("login_form"):
                login_value = st.text_input(
                    "Логин или email", key="login_username"
                )
                login_password = st.text_input(
                    "Пароль", type="password", key="login_password"
                )
                remember_me = st.checkbox(
                    "Запомнить меня", key="login_remember_me"
                )
                login_submitted = st.form_submit_button("Войти")
                if login_submitted:
                    ok, err = login_api(
                        login_value, login_password, remember_me=remember_me
                    )
                    if ok:
                        st.rerun()
                    else:
                        st.error(err)
        with register_tab:
            with st.form("register_form"):
                reg_email = st.text_input("Email", key="reg_email")
                reg_username = st.text_input("Имя пользователя", key="reg_username")
                reg_password = st.text_input(
                    "Пароль (от 8 символов)", type="password", key="reg_password"
                )
                reg_display_name = st.text_input(
                    "Отображаемое имя", key="reg_display_name"
                )
                reg_submitted = st.form_submit_button("Зарегистрироваться")
                if reg_submitted:
                    ok, err = register_api(
                        reg_email, reg_username, reg_password, reg_display_name
                    )
                    if ok:
                        st.rerun()
                    else:
                        st.error(err)
    else:
        display_name = current_user.get("display_name") or current_user.get("username")
        st.success(f"Вы вошли как **{display_name}**")
        st.caption(f"Логин: {current_user.get('username')}")
        if st.button("Выйти", use_container_width=True):
            reset_auth_state()
            st.rerun()

    st.markdown("---")
    st.markdown("### 🗺️ Карты")
    map_provider = st.radio(
        "Провайдер карт:",
        ["OpenStreetMap", "Яндекс Карты"],
        index=0 if st.session_state.map_provider == "OpenStreetMap" else 1,
    )
    st.session_state.map_provider = map_provider

    if st.session_state.get("view_mode") != "trip_detail":
        st.markdown("---")
        st.markdown("### ➕ Новая поездка")
        if st.session_state.get("current_user"):
            with st.form("new_trip", clear_on_submit=True):
                name = st.text_input("Название поездки")
                submitted = st.form_submit_button("Создать")
                if submitted and name:
                    create_trip_api(name)
        else:
            st.caption("Войдите, чтобы создавать поездки.")
    else:
        st.markdown("---")
        st.caption("Создание поездки доступно на главном экране.")

    # Папка «Фотогалерея» в сайдбаре — только на экране «Открыть подробнее»
    if (
        st.session_state.get("current_user")
        and st.session_state.get("view_mode") == "trip_detail"
        and st.session_state.get("detail_trip_id")
    ):
        st.markdown("---")
        st.markdown("### 📁 Фотогалерея")
        gallery_media = fetch_trip_media(st.session_state.detail_trip_id)
        with st.expander("📁 Фотогалерея", expanded=True):
            uploaded = st.file_uploader(
                "Добавить фото в эту поездку",
                type=["jpg", "jpeg", "png", "gif", "webp", "bmp", "heic", "heif", "tiff"],
                key=f"pg_uploader_{st.session_state.detail_trip_id}",
                accept_multiple_files=False,
            )
            if uploaded is not None:
                data = uploaded.getvalue()
                if data:
                    with st.spinner("Загрузка фото…"):
                        media = upload_media_api(st.session_state.detail_trip_id, data, uploaded.name)
                    if media:
                        st.session_state.setdefault("pg_image_bytes", {})[media["id"]] = data
                        cache_photo_thumbnail(media["id"], data, max_size=320)
                        st.success("Фото добавлено.")
                        st.rerun()
            def _open_from_gallery(item, img_bytes):
                st.session_state.pg_open_media = item
                st.session_state.pg_open_media_bytes = img_bytes
                st.rerun()
            gallery_mosaic_grid(
                gallery_media,
                fetch_media_file,
                on_open=_open_from_gallery,
                cols_count=3,
                trip_id=st.session_state.detail_trip_id,
            )

    st.markdown("---")
    st.markdown("### ℹ️ Инфо")
    try:
        r = requests.get(f"{BACKEND_URL}/health", timeout=3)
        if r.status_code == 200:
            st.success(f"Бэкенд: {r.json().get('status', 'ok')}")
        else:
            st.error("Бэкенд ошибка")
    except Exception:
        st.error("Бэкенд недоступен")

# Load trips once
if st.session_state.get("access_token") and not st.session_state.trips:
    fetch_trips()

center = MAP_CENTER

# Значение опции: читаем ключ виджета до его отрисовки (свежее значение уже в state)
show_points = st.session_state.get("show_intermediate_points_cb", False)

# ============ VIEW: Trip detail page ============
if st.session_state.view_mode == "trip_detail" and st.session_state.detail_trip_id:
    if st.button("← Назад к списку"):
        st.session_state.view_mode = "main"
        st.session_state.detail_trip_id = None
        st.rerun()

    trip = get_trip_by_id(st.session_state.detail_trip_id)
    if trip:
        st.header(f"📍 {trip.get('name', 'Без имени')}")
        st.markdown("---")
        col_a, col_b, col_opts = st.columns([1, 2, 1])
        with col_a:
            st.markdown(f"**ID:** `{trip.get('id', '')}`")
            st.markdown(f"**Пользователь:** {trip.get('user_id', '')}")
            st.markdown(f"**Формат маршрута:** {trip.get('route_format', 'gpx')}")
            st.markdown(f"**Создана:** {trip.get('created_at', '—')}")
            desc = trip.get("description") or "(нет описания)"
            st.markdown(f"**Описание:** {desc}")
        with col_b:
            m = folium.Map(location=center, zoom_start=6, tiles="OpenStreetMap")
            add_provider_tiles(m)
            if not draw_route(m, trip.get("route_json"), show_points):
                folium.Marker(
                    center, popup="Местоположение",
                    icon=folium.Icon(color="red", icon="home"),
                ).add_to(m)
            # Метки фото с геометками: круглая миниатюра + фото в попапе
            _detail_media = fetch_trip_media(st.session_state.detail_trip_id)
            add_photo_markers(
                m,
                _detail_media,
                lambda item: get_photo_thumbnail(item.get("id")),
                trip_id=st.session_state.detail_trip_id,
            )
            map_data = st_folium(
                m,
                key="map_detail_view",
                height=400,
                width=550,
                returned_objects=["last_clicked"],
            )
            apply_pending_map_click(map_data)
            sel_id_d = st.session_state.get("selected_map_media_id")
            if sel_id_d:
                sel_item_d = next((it for it in _detail_media if str(it.get("id")) == str(sel_id_d)), None)
                if sel_item_d:
                    st.success(f"Выбрано: **{sel_item_d.get('file_name') or 'фото'}** ({float(sel_item_d.get('coordinate_lat')):.5f}, {float(sel_item_d.get('coordinate_lng')):.5f})")
                    dc1, dc2, dc3 = st.columns(3)
                    with dc1:
                        if st.button("🗑 Отвязать с карты", key="unbind_sel_detail"):
                            if unbind_media_from_map(sel_id_d):
                                _clear_media_caches(sel_id_d)
                                st.session_state.selected_map_media_id = None
                                st.success("Привязка удалена.")
                                st.rerun()
                            else:
                                st.error("Не удалось отвязать.")
                    with dc2:
                        if st.button("🖼 Открыть фото", key="open_sel_detail"):
                            img_b = st.session_state.get("pg_image_bytes", {}).get(sel_id_d)
                            if img_b is None:
                                img_b = fetch_media_file(sel_id_d)
                            st.session_state.pg_open_media = sel_item_d
                            st.session_state.pg_open_media_bytes = img_b
                            st.session_state.selected_map_media_id = None
                            st.rerun()
                    with dc3:
                        if st.button("Снять выбор", key="clear_sel_detail"):
                            st.session_state.selected_map_media_id = None
                            st.rerun()
                else:
                    st.session_state.selected_map_media_id = None
            _bound = [it for it in _detail_media if it.get("coordinate_lat") is not None and it.get("coordinate_lng") is not None]
            if _bound:
                st.markdown("**Привязанные на карте (выбрать для отвязки):**")
                opts_d = {f"{it.get('file_name') or 'фото'} ({float(it.get('coordinate_lat')):.4f}, {float(it.get('coordinate_lng')):.4f})": it.get("id") for it in _bound[:200]}
                chosen_d = st.selectbox("Фото", options=["—"] + list(opts_d.keys()), key="map_bound_select_detail")
                if chosen_d != "—":
                    mid_d = opts_d[chosen_d]
                    if st.button("Отвязать выбранное", key="unbind_chosen_detail"):
                        if unbind_media_from_map(mid_d):
                            _clear_media_caches(mid_d)
                            if str(st.session_state.get("selected_map_media_id")) == str(mid_d):
                                st.session_state.selected_map_media_id = None
                            st.success("Привязка удалена.")
                            st.rerun()
                        else:
                            st.error("Не удалось отвязать.")
        with col_opts:
            st.markdown("**Опции карты**")
            st.checkbox(
                "Отображать промежуточные точки",
                key="show_intermediate_points_cb",
            )
            st.caption(
                "Показывает зелёные отметки каждые ~1 км маршрута "
                "(не более одной на километр)."
            )
    else:
        st.error("Поездка не найдена. Войдите или выберите поездку из списка.")
        if st.button("← Назад"):
            st.session_state.view_mode = "main"
            st.rerun()

else:
    # ============ VIEW: Main (list + map + details) ============
    col_left, col_right = st.columns([1, 2])

    with col_left:
        st.markdown("### 📋 Мои поездки")
        if not st.session_state.get("current_user"):
            st.info("Войдите или зарегистрируйтесь в меню слева.")
        elif not st.session_state.trips:
            st.info("Поездок нет. Создайте первую в меню слева.")
        else:
            for t in st.session_state.trips:
                is_selected = st.session_state.selected_trip_id == t.get("id")
                label = (
                    f"✅ {t.get('name', 'Без имени')}"
                    if is_selected
                    else f"🗺️ {t.get('name', 'Без имени')}"
                )
                if st.button(
                    label, key=f"trip_btn_{t.get('id')}", use_container_width=True
                ):
                    st.session_state.selected_trip_id = t.get("id")
                    st.rerun()
                desc = t.get("description") or ""
                if desc:
                    st.caption(desc[:40] + ("..." if len(desc) > 40 else ""))
                st.divider()

    with col_right:
        selected_id = st.session_state.selected_trip_id
        if selected_id:
            trip = next(
                (t for t in st.session_state.trips if t.get("id") == selected_id),
                None,
            )
            if trip:
                st.markdown("### 📄 Детали поездки")
                st.markdown(f"**Название:** {trip.get('name', 'Без имени')}")
                st.markdown(f"**Формат:** {trip.get('route_format', 'gpx')}")
                st.markdown(f"**Создана:** {trip.get('created_at', '—')}")
                desc = trip.get("description") or "(нет описания)"
                st.markdown(f"**Описание:** {desc}")
                st.markdown("")
                if st.button("🔍 Открыть подробнее", use_container_width=True):
                    st.session_state.view_mode = "trip_detail"
                    st.session_state.detail_trip_id = selected_id
                    st.rerun()
            else:
                st.warning("Поездка не найдена. Выберите другую.")
        else:
            st.markdown("### 🗺️ Карта (центр)")
            m = folium.Map(location=center, zoom_start=6, tiles="OpenStreetMap")
            add_provider_tiles(m)
            folium.Marker(
                center, popup="Местоположение",
                icon=folium.Icon(color="red", icon="home"),
            ).add_to(m)
            folium_static(m, width=600, height=400)

    # Карта ниже — при выбранной поездке, с тем же маршрутом и опцией
    if selected_id:
        st.markdown("---")
        st.markdown("### 🗺️ Карта (ниже)")
        st.checkbox(
            "Отображать промежуточные точки",
            key="show_intermediate_points_cb",
        )
        m2 = folium.Map(location=center, zoom_start=6, tiles="OpenStreetMap")
        add_provider_tiles(m2)
        trip_full = get_trip_by_id(selected_id)
        route_json = trip_full.get("route_json") if trip_full else None
        if not draw_route(m2, route_json, show_points):
            folium.Marker(
                center, popup="Местоположение",
                icon=folium.Icon(color="red", icon="home"),
            ).add_to(m2)
        _main_media = fetch_trip_media(selected_id)
        add_photo_markers(
            m2,
            _main_media,
            lambda item: get_photo_thumbnail(item.get("id")),
            trip_id=selected_id,
        )
        map_data = st_folium(
            m2,
            key="map_main_selected",
            height=400,
            width=1000,
            returned_objects=["last_clicked"],
        )
        apply_pending_map_click(map_data)
        _bound2 = [it for it in _main_media if it.get("coordinate_lat") is not None and it.get("coordinate_lng") is not None]
        sel_id = st.session_state.get("selected_map_media_id")
        if sel_id:
            sel_item = next((it for it in _main_media if str(it.get("id")) == str(sel_id)), None)
            if sel_item:
                st.success(f"Выбрано: **{sel_item.get('file_name') or 'фото'}** ({float(sel_item.get('coordinate_lat')):.5f}, {float(sel_item.get('coordinate_lng')):.5f})")
                c1, c2, c3 = st.columns(3)
                with c1:
                    if st.button("🗑 Отвязать с карты", key="unbind_sel_main"):
                        if unbind_media_from_map(sel_id):
                            _clear_media_caches(sel_id)
                            st.session_state.selected_map_media_id = None
                            st.success("Привязка удалена.")
                            st.rerun()
                        else:
                            st.error("Не удалось отвязать.")
                with c2:
                    if st.button("🖼 Открыть фото", key="open_sel_main"):
                        img_b = st.session_state.get("pg_image_bytes", {}).get(sel_id)
                        if img_b is None:
                            img_b = fetch_media_file(sel_id)
                        st.session_state.pg_open_media = sel_item
                        st.session_state.pg_open_media_bytes = img_b
                        st.session_state.selected_map_media_id = None
                        st.rerun()
                with c3:
                    if st.button("Снять выбор", key="clear_sel_main"):
                        st.session_state.selected_map_media_id = None
                        st.rerun()
            else:
                st.session_state.selected_map_media_id = None
        if _bound2:
            st.markdown("**Привязанные на карте (выбрать для отвязки):**")
            opts = {f"{it.get('file_name') or 'фото'} ({float(it.get('coordinate_lat')):.4f}, {float(it.get('coordinate_lng')):.4f})": it.get("id") for it in _bound2[:200]}
            chosen = st.selectbox("Фото", options=["—"] + list(opts.keys()), key="map_bound_select_main")
            if chosen != "—":
                mid = opts[chosen]
                if st.button("Отвязать выбранное", key="unbind_chosen_main"):
                    if unbind_media_from_map(mid):
                        _clear_media_caches(mid)
                        if str(st.session_state.get("selected_map_media_id")) == str(mid):
                            st.session_state.selected_map_media_id = None
                        st.success("Привязка удалена.")
                        st.rerun()
                    else:
                        st.error("Не удалось отвязать.")

st.markdown("---")
st.caption(
    "Travel Website MVP • Войдите → выберите поездку → детали справа → «Открыть подробнее»"
)


# ============ Диалог просмотра фото (модуль галереи) ============
@st.dialog("Просмотр фото", width="large")
def photo_view_dialog():
    item = st.session_state.get("pg_open_media")
    img_bytes = st.session_state.get("pg_open_media_bytes")
    if not item:
        st.write("Фото не выбрано.")
        if st.button("Закрыть", key="pg_close_empty"):
            st.session_state.pg_open_media = None
            st.session_state.pg_open_media_bytes = None
            st.rerun()
        return
    media_id = item.get("id")
    fname = item.get("file_name") or "фото"
    lat = item.get("coordinate_lat")
    lng = item.get("coordinate_lng")
    st.markdown(f"**{fname}**")
    if img_bytes:
        st.image(img_bytes, use_container_width=True)
    else:
        st.warning("Не удалось загрузить файл изображения.")
    if lat is not None and lng is not None:
        st.info(f"📍 Текущие координаты: {float(lat):.6f}, {float(lng):.6f}")
    else:
        st.warning("Координаты не привязаны. Нажмите «Привязать координаты», затем кликните по карте.")
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("⛶ Полный экран", key="pg_fullscreen", use_container_width=True, disabled=img_bytes is None):
            st.session_state.pg_fullscreen_bytes = img_bytes
            st.session_state.pg_fullscreen_name = fname
            st.rerun()
    with col2:
        if st.button("📌 Привязать координаты", key="pg_bind_coords", use_container_width=True, disabled=img_bytes is None):
            st.session_state.pending_bind_media_id = media_id
            st.session_state.pending_bind_media_bytes = img_bytes
            st.session_state.pending_bind_media_name = fname
            st.session_state.pg_open_media = None
            st.session_state.pg_open_media_bytes = None
            st.rerun()
    with col3:
        if st.button("← Назад к проекту", key="pg_back_project", use_container_width=True):
            st.session_state.pg_open_media = None
            st.session_state.pg_open_media_bytes = None
            st.rerun()
    if lat is not None and lng is not None and media_id:
        if st.button("🗑 Удалить привязку (убрать с карты)", key="pg_unbind"):
            _ui_logger.info("UI action click_unbind media_id=%s", media_id)
            if unbind_media_from_map(media_id):
                _clear_media_caches(media_id)
                st.session_state.pg_open_media = None
                st.session_state.pg_open_media_bytes = None
                _ui_logger.info("UI result click_unbind success media_id=%s", media_id)
                st.success("Привязка удалена. Метка убрана с карты.")
                st.rerun()
            else:
                _ui_logger.warning("UI result click_unbind failed media_id=%s", media_id)
                st.error("Не удалось удалить привязку.")
    st.markdown("---")
    if media_id:
        confirm_key = f"pg_confirm_delete_{media_id}"
        if not st.session_state.get(confirm_key):
            if st.button("🗑 Удалить фото", key="pg_delete_open"):
                st.session_state[confirm_key] = True
                st.rerun()
        else:
            st.warning("Удалить фото? Файл будет перемещён в папку «корзина» (uploads/trash).")
            c1, c2 = st.columns(2)
            with c1:
                if st.button("Да, удалить", key="pg_delete_yes"):
                    if delete_media_api(media_id):
                        _clear_media_caches(media_id)
                        st.session_state.pop(confirm_key, None)
                        st.session_state.pg_open_media = None
                        st.session_state.pg_open_media_bytes = None
                        st.success("Фото перемещено в корзину.")
                        st.rerun()
                    else:
                        st.session_state.pop(confirm_key, None)
            with c2:
                if st.button("Отмена", key="pg_delete_no"):
                    st.session_state.pop(confirm_key, None)
                    st.rerun()

if st.session_state.get("pg_open_media") is not None:
    photo_view_dialog()

# Полноэкранный оверлей (компонент из библиотеки)
if st.session_state.get("pg_fullscreen_bytes"):
    show_fullscreen_image_overlay(
        st.session_state.pg_fullscreen_bytes,
        st.session_state.get("pg_fullscreen_name") or "Фото",
    )
    if st.button("✖ Закрыть полноэкранный просмотр", key="pg_close_fullscreen_overlay"):
        st.session_state.pg_fullscreen_bytes = None
        st.session_state.pg_fullscreen_name = None
        st.rerun()

# Курсор «кружок с превью» в режиме привязки
if st.session_state.get("pending_bind_media_id") and st.session_state.get("pending_bind_media_bytes"):
    _bind_uri = ensure_bind_cursor_uri(
        st.session_state.pending_bind_media_id,
        st.session_state.pending_bind_media_bytes,
    )
    if _bind_uri:
        _safe = _bind_uri.replace("'", "%27")
        st.markdown(
            f"""
            <style>
            [data-testid="stAppViewContainer"], .stApp, iframe {{
                cursor: url("{_safe}") 24 24, crosshair !important;
            }}
            </style>
            <div style="position:fixed;top:70px;right:12px;z-index:9999;background:#fff3cd;border:1px solid #ffc107;padding:8px 10px;border-radius:6px;max-width:300px;font-size:13px;">
                Режим привязки: кликните по карте, чтобы привязать координаты к фото <b>{st.session_state.get("pending_bind_media_name") or "фото"}</b>.
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.info("Режим привязки активен: кликните по карте, чтобы привязать координаты к фото.")
    if st.button("✖ Отменить привязку", key="pg_cancel_bind"):
        st.session_state.pending_bind_media_id = None
        st.session_state.pending_bind_media_bytes = None
        st.session_state.pending_bind_media_name = None
        st.rerun()

# ============ Синхронизация «Запомнить меня» (cookie + localStorage) ============
_cookie_was_cleared = render_pending_cookie_action()
if (
    not _cookie_was_cleared
    and not st.session_state.get("access_token")
    and not st.session_state.get("current_user")
    and not st.session_state.get("auth_restore_blocked")
):
    render_remember_cookie_bootstrap()
