"""Main FastAPI Application for Travel Website.

API layer between the frontend and backend modules (media, routes, maps,
features). All incoming payloads are validated with Pydantic schemas;
all errors use the standardized ``TravelError`` format from
``core/error_handling``; authentication is JWT Bearer token based and the
acting ``user_id`` is taken exclusively from the token.
"""

from __future__ import annotations

import json
import logging
import mimetypes
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.encoders import jsonable_encoder
from pydantic import field_validator
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from core.auth import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from core.database import (
    UserModel,
    TripModel,
    clear_media_coordinates,
    create_media as db_create_media,
    create_trip as db_create_trip,
    create_trip_chat_message,
    create_trip_event,
    create_user,
    create_general_chat_message,
    get_media_by_id,
    get_media_by_trip,
    get_trip_by_id,
    get_trips_by_user,
    get_user_by_email,
    get_user_by_id,
    get_user_by_username,
    init_db,
    list_trip_chat_messages,
    list_trip_events,
    list_general_chat_messages,
    list_top_trips,
    get_trip_rating_summary,
    upsert_trip_rating,
    remove_session,
    get_session,
    list_users_with_home_location,
    update_media_coordinates,
    update_trip as db_update_trip,
    update_user_profile,
)
from core.error_handling import (
    ErrorCodes,
    ForbiddenError,
    NotFoundError,
    TravelError,
    UnauthorizedError,
    ValidationError,
)
from core.route_map import haversine
from media.metadata import extract_exif_metadata
from media.storage import (
    delete_stored_file,
    get_max_upload_bytes,
    infer_media_type,
    move_to_trash,
    resolve_stored_path,
    sanitize_filename,
    save_upload,
    validate_image_magic_bytes,
    validate_media_type,
)
from media.thumbnails import make_thumbnail_bytes
from routes.parsers import detect_route_format, parse_route

from api.schemas import (
    AuthResponse,
    LoginRequest,
    MediaCreateRequest,
    MediaListResponse,
    MediaResponse,
    MediaUpdateRequest,
    RegisterRequest,
    RouteParseResponse,
    TripChatListResponse,
    GeneralChatListResponse,
    TripChatMessageCreate,
    TripCreateRequest,
    TripListResponse,
    TripResponse,
    TripSummaryResponse,
    TripUpdateRequest,
    UserResponse,
    UserUpdateRequest,
    StrictModel,
)

logger = logging.getLogger("travel_website.api")
logger.setLevel(logging.INFO)
if not logger.handlers:
    _log_dir = Path(__file__).resolve().parent.parent / "logs"
    _ok = False
    try:
        _log_dir.mkdir(parents=True, exist_ok=True)
        _fh = logging.FileHandler(_log_dir / "api_actions.log", encoding="utf-8")
        _fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(_fh)
        _ok = True
    except Exception:
        pass
    if not _ok:
        try:
            _fh2 = logging.FileHandler("/tmp/travel_api_actions.log", encoding="utf-8")
            _fh2.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            logger.addHandler(_fh2)
        except Exception:
            pass
    _sh = logging.StreamHandler()
    _sh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(_sh)

logger.info("API logger started")

# Default DB lives in the project root; can be overridden for deployments/tests.
_DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "travel_website.db"
DEFAULT_DATABASE_URL = f"sqlite:///{_DEFAULT_DB_PATH}"
MAX_ROUTE_FILE_BYTES = int(os.getenv("TRAVEL_MAX_ROUTE_FILE_BYTES", str(10 * 1024 * 1024)))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database connection when the server starts.

    Not executed at import time, so importing ``api.main`` (e.g. in tests)
    never touches the production database file.
    """
    init_db(
        database_url=os.getenv("TRAVEL_DATABASE_URL", DEFAULT_DATABASE_URL),
        reset=os.getenv("TRAVEL_DB_RESET", "").lower() in ("1", "true", "yes"),
    )
    try:
        yield
    finally:
        remove_session()


app = FastAPI(
    title="Travel Website API",
    description="Modular architecture for personal travel adventures",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan,
)

# CORS for Vite dev server (and optional prod origins via env)
_cors_origins_env = os.getenv("TRAVEL_CORS_ORIGINS", "")
_cors_origins = [o.strip() for o in _cors_origins_env.split(",") if o.strip()]
if not _cors_origins:
    _cors_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def db_session_cleanup(request: Request, call_next):
    """Close the scoped DB session after each request.

    Read-only queries leave transactions open; without this cleanup the
    connection pool gets exhausted (QueuePool limit reached).
    """
    try:
        return await call_next(request)
    finally:
        remove_session()


# ============ Error handlers ============

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with standardized format."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {
                "code": getattr(exc, "error_code", ErrorCodes.INTERNAL_ERROR),
                "message": exc.detail,
                "status": exc.status_code,
                "metadata": getattr(exc, "metadata", None),
            },
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Return standardized 422 errors for invalid request payloads."""
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": {
                "code": ErrorCodes.VALIDATION_ERROR,
                "message": "Ошибка валидации запроса",
                "status": 422,
                "metadata": {"errors": jsonable_encoder(exc.errors())},
            },
        },
    )


@app.exception_handler(TravelError)
async def travel_error_handler(request: Request, exc: TravelError):
    """Handle TravelError with standardized format."""
    return JSONResponse(
        status_code=exc.status,
        content={
            "success": False,
            "error": {
                "code": exc.code,
                "message": exc.message,
                "status": exc.status,
                "metadata": exc.metadata,
            },
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions with standardized format and logging."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {
                "code": ErrorCodes.INTERNAL_ERROR,
                "message": "Внутренняя ошибка сервера",
                "status": 500,
                "metadata": None,
            },
        },
    )


# ============ Auth dependency ============

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> UserModel:
    """Resolve the authenticated user from the Bearer JWT token.

    Declared ``async`` on purpose: sync dependencies run in a worker
    thread, where the thread-local ``scoped_session`` would not be closed
    by the request middleware and would leak connection-pool slots.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Требуется авторизация")
    payload = decode_access_token(credentials.credentials)
    user = get_user_by_id(payload["sub"])
    if user is None:
        raise UnauthorizedError("Пользователь не найден")
    return user


# ============ Serialization helpers ============

def _user_dict(user: UserModel) -> dict:
    has_avatar = bool(getattr(user, "avatar_path", None))
    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "display_name": user.display_name,
        "created_at": user.created_at,
        "avatar_url": f"/auth/avatar?uid={user.id}" if has_avatar else None,
        "home_lat": getattr(user, "home_lat", None),
        "home_lng": getattr(user, "home_lng", None),
    }


def _trip_summary_dict(trip) -> dict:
    return {
        "id": trip.id,
        "user_id": trip.user_id,
        "name": trip.name,
        "description": trip.description,
        "route_format": trip.route_format,
        "created_at": trip.created_at,
    }


def _trip_detail_dict(trip) -> dict:
    data = _trip_summary_dict(trip)
    data["route_json"] = trip.route_json
    data["updated_at"] = trip.updated_at
    return data


def _media_dict(media) -> dict:
    mid = media.id
    return {
        "id": mid,
        "trip_id": media.trip_id,
        "user_id": media.user_id,
        "file_name": media.file_name,
        "media_type": media.media_type,
        "coordinate_lat": media.coordinate_lat,
        "coordinate_lng": media.coordinate_lng,
        "altitude": media.altitude,
        "taken_at": media.taken_at,
        "file_url": f"/media/{mid}/file",
        "thumb_url": f"/media/{mid}/thumb",
    }


def _require_trip_exists(trip_id: str) -> object:
    """Validate that the trip exists (read access)."""
    trip = get_trip_by_id(trip_id)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    return trip


def _require_owned_trip(trip_id: str, user: UserModel):
    """Validate that the trip exists and belongs to the current user."""
    trip = _require_trip_exists(trip_id)
    if trip.user_id != user.id:
        raise ForbiddenError("У вас нет доступа к этому путешествию")
    return trip


# ============ Health check ============

@app.get("/health")
async def health_check():
    """Health check for deployment monitoring."""
    try:
        session = get_session()
        session.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception:
        db_status = "disconnected"
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "database": db_status,
            },
        )
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": db_status,
    }


# ============ AUTHENTICATION ROUTES ============

@app.post("/auth/register", response_model=AuthResponse)
async def register(payload: RegisterRequest) -> dict:
    """Register a new user and return an access token."""
    try:
        user = create_user(
            email=payload.email.lower(),
            username=payload.username,
            password_hash=hash_password(payload.password),
            display_name=payload.display_name,
        )
    except IntegrityError:
        raise TravelError(
            code=ErrorCodes.DUPLICATE_RESOURCE,
            message="Пользователь с таким email или именем уже существует",
            status=409,
        )

    token = create_access_token(user_id=user.id, username=user.username)
    return {
        "success": True,
        "user": _user_dict(user),
        "access_token": token,
        "token_type": "bearer",
    }


@app.post("/auth/login", response_model=AuthResponse)
async def login(payload: LoginRequest) -> dict:
    """Login with username or email + password and return an access token."""
    login_name = payload.username
    user = get_user_by_username(login_name)
    if user is None:
        user = get_user_by_email(login_name.lower()) or get_user_by_email(login_name)
    if user is None or not verify_password(payload.password, user.password_hash):
        # Same generic error for unknown user and wrong password.
        raise UnauthorizedError("Неверный логин или пароль")

    token = create_access_token(
        user_id=user.id,
        username=user.username,
        remember=payload.remember_me,
    )
    return {
        "success": True,
        "user": _user_dict(user),
        "access_token": token,
        "token_type": "bearer",
    }


@app.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: UserModel = Depends(get_current_user)) -> dict:
    """Return the authenticated user's profile."""
    return {"success": True, "user": _user_dict(current_user)}


@app.get("/users/locations")
async def list_user_locations(current_user: UserModel = Depends(get_current_user)) -> dict:
    """List users with home location set (for map)."""
    users = list_users_with_home_location()
    items = []
    for u in users:
        items.append({
            "id": u.id,
            "display_name": u.display_name,
            "username": u.username,
            "avatar_url": f"/auth/avatar?uid={u.id}" if getattr(u, "avatar_path", None) else None,
            "home_lat": u.home_lat,
            "home_lng": u.home_lng,
            "is_me": u.id == current_user.id,
        })
    return {"success": True, "users": items}

def _resolve_user_names(user_ids: set[str]) -> dict[str, str]:
    if not user_ids:
        return {}
    users = get_session().query(UserModel).filter(UserModel.id.in_(list(user_ids))).all()
    return {u.id: (u.display_name or u.username) for u in users}


@app.get("/map/trips")
async def list_map_trips(limit: int = 100, current_user: UserModel = Depends(get_current_user)) -> dict:
    """List trips for start-page map layer (readable by authenticated users).

    Pre-MVP: any authenticated user can read. Limit is capped to reduce geo-data exposure.
    TODO(role-model): restrict by visibility/roles.
    """
    safe_limit = max(1, min(int(limit), 200))
    session = get_session()
    rows = session.query(TripModel).order_by(TripModel.created_at.desc()).limit(safe_limit).all()
    user_ids = list({t.user_id for t in rows})
    names = {}
    if user_ids:
        users = session.query(UserModel).filter(UserModel.id.in_(user_ids)).all()
        names = {u.id: (u.display_name or u.username) for u in users}
    items = []
    for t in rows:
        pts = []
        try:
            parsed = json.loads(t.route_json or "[]")
            if isinstance(parsed, list):
                # downsample for map payload
                if len(parsed) > 300:
                    step = max(1, len(parsed)//300)
                    parsed = parsed[::step]
                for p in parsed:
                    lat = p.get("lat"); lng = p.get("lng")
                    if lat is None or lng is None:
                        continue
                    lat=float(lat); lng=float(lng)
                    if -90 <= lat <= 90 and -180 <= lng <= 180:
                        pts.append({"lat": lat, "lng": lng})
        except Exception:
            pts = []
        items.append({
            "id": t.id,
            "name": t.name,
            "user_id": t.user_id,
            "owner_name": names.get(t.user_id, "Пользователь"),
            "is_owner": t.user_id == current_user.id,
            "route_points": pts,
        })
    return {"success": True, "trips": items}


@app.patch("/auth/me", response_model=UserResponse)
async def update_me(
    payload: UserUpdateRequest,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """Update current user's profile (display_name, home coordinates)."""
    updated = update_user_profile(
        user_id=current_user.id,
        display_name=payload.display_name if "display_name" in payload.model_fields_set else None,
        home_lat=payload.home_lat if "home_lat" in payload.model_fields_set else ...,
        home_lng=payload.home_lng if "home_lng" in payload.model_fields_set else ...,
    )
    if updated is None:
        raise NotFoundError("User", current_user.id)
    return {"success": True, "user": _user_dict(updated)}


@app.post("/auth/me/avatar", response_model=UserResponse)
async def upload_avatar(
    file: UploadFile = File(...),
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """Upload and set current user's avatar (image only)."""
    filename = file.filename or ""
    media_type = infer_media_type(filename, file.content_type)
    if media_type != "photo":
        raise TravelError(code=ErrorCodes.FORMAT_UNSUPPORTED, message="Аватар должен быть изображением", status=400)
    limit = get_max_upload_bytes()
    try:
        content = await file.read(limit + 1)
    finally:
        await file.close()
    if not content:
        raise TravelError(code=ErrorCodes.UPLOAD_FAILED, message="Пустой файл", status=400)
    if len(content) > limit:
        raise TravelError(code=ErrorCodes.UPLOAD_FAILED, message="Файл слишком большой", status=413)
    validate_image_magic_bytes(content)
    old_path = current_user.avatar_path
    stored_path = save_upload(content, filename)
    updated = update_user_profile(user_id=current_user.id, avatar_path=stored_path)
    if old_path and old_path != stored_path:
        try:
            delete_stored_file(old_path)
        except Exception as e:
            logger.warning("Failed to delete old avatar for user_id=%s: %s", current_user.id, e)
    if updated is None:
        raise NotFoundError("User", current_user.id)
    return {"success": True, "user": _user_dict(updated)}


@app.get("/auth/me/avatar")
async def get_my_avatar(
    current_user: UserModel = Depends(get_current_user),
):
    """Return current user's avatar image."""
    if not current_user.avatar_path:
        raise NotFoundError("Avatar", current_user.id)
    path = resolve_stored_path(current_user.avatar_path)
    if path is None or not path.is_file():
        raise NotFoundError("AvatarFile", current_user.id)
    media_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "private, max-age=60"})


@app.get("/auth/avatar")
async def get_avatar_by_uid(
    uid: str = Query(...),
    token: Optional[str] = Query(default=None),
):
    """Return avatar by user id (requires auth; only own avatar allowed)."""
    if token:
        try:
            payload = decode_access_token(token)
            requester = get_user_by_id(payload["sub"])
        except Exception:
            raise UnauthorizedError("Требуется авторизация")
    else:
        raise UnauthorizedError("Требуется авторизация")
    if requester is None:
        raise UnauthorizedError("Требуется авторизация")
    if requester.id != uid:
        raise ForbiddenError("Нет доступа к этому аватару")
    user = get_user_by_id(uid)
    if user is None or not user.avatar_path:
        raise NotFoundError("Avatar", uid)
    path = resolve_stored_path(user.avatar_path)
    if path is None or not path.is_file():
        raise NotFoundError("AvatarFile", uid)
    media_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "private, max-age=60"})


# ============ TRIP ROUTES ============

@app.post("/trips", response_model=TripResponse)
async def create_trip(
    payload: TripCreateRequest,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """Create a new trip owned by the authenticated user."""
    route_points = [
        point.model_dump(mode="json", exclude_none=True)
        for point in payload.route_points
    ]
    trip = db_create_trip(
        user_id=current_user.id,
        name=payload.name,
        description=payload.description,
        route_points=route_points,
        route_format=payload.route_format,
    )
    try:
        create_trip_event(
            trip_id=trip.id,
            user_id=current_user.id,
            event_type="created",
            trip_name=trip.name,
            message=f"добавил(а) новую поездку «{trip.name}»! Кто с нами? 🚀",
        )
    except Exception:
        pass
    return {"success": True, "trip": _trip_detail_dict(trip)}


@app.get("/trips", response_model=TripListResponse)
async def list_trips(
    current_user: UserModel = Depends(get_current_user),
    limit: int = 500,
    offset: int = 0,
) -> dict:
    """List all trips of the authenticated user (without route_json)."""
    if limit < 1:
        limit = 1
    if limit > 1000:
        limit = 1000
    if offset < 0:
        offset = 0
    trips = get_trips_by_user(user_id=current_user.id, limit=limit, offset=offset)
    return {
        "success": True,
        "trips": [_trip_summary_dict(trip) for trip in trips],
    }


@app.get("/trips/top")
async def get_top_trips(limit: int = 20, current_user: UserModel = Depends(get_current_user)) -> dict:
    """List top rated trips."""
    items = list_top_trips(limit=limit)
    # attach owner names
    user_cache = {}
    for it in items:
        uid = it["user_id"]
        if uid not in user_cache:
            u = get_user_by_id(uid)
            user_cache[uid] = (u.display_name or u.username) if u else "Пользователь"
        it["owner_name"] = user_cache[uid]
        it["is_owner"] = uid == current_user.id
    return {"success": True, "trips": items}


@app.get("/trips/{trip_id}", response_model=TripResponse)
async def get_trip(
    trip_id: str,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """Get a specific trip (readable by any authenticated user)."""
    trip = get_trip_by_id(trip_id=trip_id)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    data = _trip_detail_dict(trip)
    data["is_owner"] = trip.user_id == current_user.id
    owner = get_user_by_id(trip.user_id)
    data["owner_name"] = (owner.display_name or owner.username) if owner else None
    return {"success": True, "trip": data}


@app.get("/trips/{trip_id}/rating")
async def get_trip_rating(trip_id: str, current_user: UserModel = Depends(get_current_user)) -> dict:
    trip = get_trip_by_id(trip_id)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    summary = get_trip_rating_summary(trip_id, user_id=current_user.id)
    return {"success": True, **summary}


class TripRatingRequest(StrictModel):
    rating: float

    @field_validator("rating")
    @classmethod
    def validate_rating(cls, v: float) -> float:
        allowed = {1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0}
        if v not in allowed:
            raise ValueError("Рейтинг должен быть от 1 до 5 с шагом 0.5")
        return v


@app.post("/trips/{trip_id}/rating")
async def post_trip_rating(trip_id: str, payload: TripRatingRequest, current_user: UserModel = Depends(get_current_user)) -> dict:
    trip = get_trip_by_id(trip_id)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    upsert_trip_rating(trip_id=trip_id, user_id=current_user.id, rating=float(payload.rating))
    summary = get_trip_rating_summary(trip_id, user_id=current_user.id)
    return {"success": True, **summary}


@app.put("/trips/{trip_id}", response_model=TripResponse)
async def update_trip_endpoint(
    trip_id: str,
    payload: TripUpdateRequest,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """Update a trip (name/description/route) if owned by the current user."""
    trip = get_trip_by_id(trip_id=trip_id)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    if trip.user_id != current_user.id:
        raise ForbiddenError("У вас нет доступа к этому путешествию")
    route_points = None
    if payload.route_points is not None:
        route_points = []
        for p in payload.route_points:
            t = p.time
            if hasattr(t, "isoformat"):
                t = t.isoformat()
            route_points.append({"lat": p.lat, "lng": p.lng, "elevation": p.elevation, "time": t})
    try:
        updated = db_update_trip(
            trip_id=trip_id,
            name=payload.name,
            description=payload.description,
            route_points=route_points,
            route_format=payload.route_format,
        )
    except ValidationError as e:
        raise TravelError(code=ErrorCodes.VALIDATION_ERROR, message=str(e.message), status=422, metadata=e.metadata)
    if updated is None:
        raise NotFoundError("Trip", trip_id)
    try:
        changed = []
        if payload.name is not None and payload.name != trip.name:
            changed.append("название")
        if payload.route_points is not None:
            changed.append("маршрут")
        if payload.description is not None and payload.description != (trip.description or ""):
            changed.append("описание")
        if "маршрут" in changed:
            msg = f"обновил(а) маршрут в «{updated.name}» — зацените, что получилось! 🗺️"
        elif "название" in changed:
            msg = f"переименовал(а) поездку в «{updated.name}». Звучит бодро! ✨"
        else:
            msg = f"подкрутил(а) детали поездки «{updated.name}». Загляните! 👀"
        create_trip_event(
            trip_id=updated.id,
            user_id=current_user.id,
            event_type="updated",
            trip_name=updated.name,
            message=msg,
        )
    except Exception:
        pass
    return {"success": True, "trip": _trip_detail_dict(updated)}


@app.get("/chat/general", response_model=GeneralChatListResponse)
async def list_general_chat(
    limit: int = 100,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    msgs = list_general_chat_messages(limit=limit)
    authors = _resolve_user_names({m.user_id for m in msgs})
    result = []
    for m in msgs:
        result.append({
            "id": m.id,
            "user_id": m.user_id,
            "text": m.text,
            "created_at": m.created_at,
            "author_name": authors.get(m.user_id, "Пользователь"),
        })
    return {"success": True, "messages": result}


@app.post("/chat/general", response_model=GeneralChatListResponse)
async def post_general_chat(
    payload: TripChatMessageCreate,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    # TODO(role-model): restrict/allow by role (guest/user/admin) when RBAC is added
    create_general_chat_message(user_id=current_user.id, text=payload.text)
    msgs = list_general_chat_messages()
    authors = _resolve_user_names({m.user_id for m in msgs})
    result = []
    for m in msgs:
        result.append({
            "id": m.id,
            "user_id": m.user_id,
            "text": m.text,
            "created_at": m.created_at,
            "author_name": authors.get(m.user_id, "Пользователь"),
        })
    return {"success": True, "messages": result}


@app.get("/events/trips")
async def get_trip_events(
    q: str | None = None,
    limit: int = 50,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """List trip activity events (creation/updates), collapsing bursts."""
    raw = list_trip_events(limit=max(limit, 50), q=q)
    # collapse same user+trip+type within 15 minutes
    collapsed = []
    window_sec = 15 * 60
    for e in raw:
        if collapsed:
            last, count = collapsed[-1]
            same = (
                last.user_id == e.user_id
                and last.trip_id == e.trip_id
                and last.event_type == e.event_type
                and last.created_at is not None
                and e.created_at is not None
                and abs((last.created_at - e.created_at).total_seconds()) <= window_sec
            )
            if same:
                collapsed[-1] = (last, count + 1)
                continue
        collapsed.append((e, 1))

    user_cache: dict[str, str] = {}
    items = []
    for e, count in collapsed[:limit]:
        uid = e.user_id
        if uid not in user_cache:
            u = get_user_by_id(uid)
            user_cache[uid] = (u.display_name or u.username) if u else "Пользователь"
        msg = e.message or ""
        if count > 1:
            if e.event_type == "media_added":
                msg = f"добавил(а) новые фото в «{e.trip_name}» ({count} обновления) — зацените! 📸"
            elif e.event_type == "updated":
                msg = f"обновил(а) поездку «{e.trip_name}» несколько раз ({count}) — там явно что-то интересное! ✨"
            elif e.event_type == "created":
                msg = f"добавил(а) новую поездку «{e.trip_name}»!"
            else:
                msg = (msg or f"обновил(а) «{e.trip_name}»") + f" (x{count})"
        items.append({
            "id": e.id,
            "trip_id": e.trip_id,
            "user_id": e.user_id,
            "user_name": user_cache[uid],
            "event_type": e.event_type,
            "trip_name": e.trip_name,
            "message": msg,
            "created_at": e.created_at.isoformat() if e.created_at else None,
            "is_mine": uid == current_user.id,
        })
    return {"success": True, "events": items}


# ============ ROUTE PARSING ROUTES ============

@app.post("/routes/parse", response_model=RouteParseResponse)
async def parse_route_file(
    file: UploadFile = File(...),
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """Upload and parse a GPX/TCX/KML route file into a list of points."""
    filename = file.filename or ""
    fmt = detect_route_format(filename)
    if fmt is None:
        raise TravelError(
            code=ErrorCodes.FORMAT_UNSUPPORTED,
            message="Не удалось определить формат маршрута (ожидается .gpx, .tcx или .kml)",
            status=400,
            metadata={"filename": filename},
        )

    try:
        content = await file.read(MAX_ROUTE_FILE_BYTES + 1)
    finally:
        await file.close()

    if not content:
        raise ValidationError("Файл маршрута пуст", field="file")
    if len(content) > MAX_ROUTE_FILE_BYTES:
        raise TravelError(
            code=ErrorCodes.VALIDATION_ERROR,
            message="Файл маршрута слишком большой",
            status=413,
            metadata={"limit": MAX_ROUTE_FILE_BYTES},
        )

    points = parse_route(content, fmt)
    total_m = 0.0
    for i in range(1, len(points)):
        total_m += haversine(
            points[i - 1]["lat"], points[i - 1]["lng"],
            points[i]["lat"], points[i]["lng"],
        )
    return {
        "success": True,
        "format": fmt,
        "count": len(points),
        "total_distance_km": round(total_m / 1000.0, 3),
        "points": points,
    }


# ============ MEDIA ROUTES ============

@app.get("/trips/{trip_id}/chat", response_model=TripChatListResponse)
async def list_trip_chat(
    trip_id: str,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    trip = get_trip_by_id(trip_id)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    msgs = list_trip_chat_messages(trip_id)
    user_ids = {m.user_id for m in msgs}
    authors = {}
    if user_ids:
        users = get_session().query(UserModel).filter(UserModel.id.in_(list(user_ids))).all()
        authors = {u.id: u.display_name for u in users}
    result = []
    for m in msgs:
        result.append({
            "id": m.id,
            "trip_id": m.trip_id,
            "user_id": m.user_id,
            "text": m.text,
            "created_at": m.created_at,
            "author_name": authors.get(m.user_id, "Пользователь"),
        })
    logger.info("trip.chat.list user_id=%s trip_id=%s count=%d", current_user.id, trip_id, len(result))
    return {"success": True, "messages": result}


@app.post("/trips/{trip_id}/chat", response_model=TripChatListResponse)
async def post_trip_chat(
    trip_id: str,
    payload: TripChatMessageCreate,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    _require_owned_trip(trip_id, current_user)
    create_trip_chat_message(trip_id=trip_id, user_id=current_user.id, text=payload.text)
    msgs = list_trip_chat_messages(trip_id)
    user_ids = {m.user_id for m in msgs}
    authors = {}
    if user_ids:
        users = get_session().query(UserModel).filter(UserModel.id.in_(list(user_ids))).all()
        authors = {u.id: u.display_name for u in users}
    result = []
    for m in msgs:
        result.append({
            "id": m.id,
            "trip_id": m.trip_id,
            "user_id": m.user_id,
            "text": m.text,
            "created_at": m.created_at,
            "author_name": authors.get(m.user_id, "Пользователь"),
        })
    logger.info("trip.chat.post user_id=%s trip_id=%s", current_user.id, trip_id)
    return {"success": True, "messages": result}


@app.post("/media", response_model=MediaResponse)
async def create_media_entry(
    payload: MediaCreateRequest,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """Create a metadata-only media entry owned by the authenticated user."""
    if payload.trip_id is not None:
        _require_owned_trip(payload.trip_id, current_user)
    media = db_create_media(
        trip_id=payload.trip_id,
        user_id=current_user.id,
        file_name=payload.file_name,
        media_type=payload.media_type,
        lat=payload.lat,
        lng=payload.lng,
        altitude=payload.altitude,
        taken_at=payload.taken_at,
    )
    return {"success": True, "media": _media_dict(media)}


@app.post("/media/upload", response_model=MediaResponse)
async def upload_media(
    file: UploadFile = File(...),
    trip_id: Optional[str] = Form(None),
    media_type: Optional[str] = Form(None),
    lat: Annotated[Optional[float], Form(ge=-90, le=90)] = None,
    lng: Annotated[Optional[float], Form(ge=-180, le=180)] = None,
    altitude: Optional[float] = Form(None),
    taken_at: Optional[datetime] = Form(None),
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """Upload a media file and persist its metadata."""
    logger.info("ACTION media.upload user_id=%s trip_id=%s filename=%r", current_user.id, trip_id, file.filename)
    if trip_id:
        _require_owned_trip(trip_id, current_user)

    filename = file.filename or ""
    resolved_media_type = (
        validate_media_type(media_type)
        if media_type
        else infer_media_type(filename, file.content_type)
    )
    safe_name = sanitize_filename(filename)

    limit = get_max_upload_bytes()
    try:
        content = await file.read(limit + 1)
    finally:
        await file.close()
    if not content:
        raise TravelError(
            code=ErrorCodes.UPLOAD_FAILED,
            message="Пустой файл",
            status=400,
        )
    if len(content) > limit:
        raise TravelError(
            code=ErrorCodes.UPLOAD_FAILED,
            message=f"Файл слишком большой (максимум {limit} байт)",
            status=413,
            metadata={"limit": limit},
        )

    if resolved_media_type == "photo":
        validate_image_magic_bytes(content)
        exif = extract_exif_metadata(content)
        if lat is None:
            lat = exif.get("lat")
        if lng is None:
            lng = exif.get("lng")
        if altitude is None:
            altitude = exif.get("altitude")
        if taken_at is None:
            taken_at = exif.get("taken_at")

    stored_path = save_upload(content, filename)
    try:
        media = db_create_media(
            trip_id=trip_id or None,
            user_id=current_user.id,
            file_name=safe_name,
            media_type=resolved_media_type,
            lat=lat,
            lng=lng,
            altitude=altitude,
            taken_at=taken_at,
            file_path=stored_path,
        )
    except Exception:
        delete_stored_file(stored_path)
        raise
    logger.info("RESULT media.upload ok user_id=%s media_id=%s trip_id=%s", current_user.id, media.id, media.trip_id)
    if trip_id:
        try:
            t = get_trip_by_id(trip_id)
            if t:
                if resolved_media_type == "photo":
                    msg = f"добавил(а) новые фото в «{t.name}» — зацените! 📸"
                else:
                    msg = f"добавил(а) новые файлы в «{t.name}» — загляните! 🎬"
                create_trip_event(trip_id=trip_id, user_id=current_user.id, event_type="media_added", trip_name=t.name, message=msg)
        except Exception:
            pass
    return {"success": True, "media": _media_dict(media)}


@app.get("/trips/{trip_id}/media", response_model=MediaListResponse)
async def list_trip_media(
    trip_id: str,
    current_user: UserModel = Depends(get_current_user),
    limit: int = 500,
    offset: int = 0,
) -> dict:
    """List media attached to a trip (readable by any authenticated user)."""
    trip = get_trip_by_id(trip_id)
    if trip is None:
        raise NotFoundError("Trip", trip_id)
    if limit < 1:
        limit = 1
    if limit > 1000:
        limit = 1000
    if offset < 0:
        offset = 0
    items = get_media_by_trip(trip_id, limit=limit, offset=offset)
    return {"success": True, "media": [_media_dict(item) for item in items]}


@app.get("/media/{media_id}/file")
async def download_media_file(
    media_id: str,
    request: Request,
    token: Optional[str] = Query(default=None),
):
    """Download the stored file of a media entry owned by the current user."""
    # Allow token via query param for <img>/<video> tags
    if token:
        try:
            payload = decode_access_token(token)
            user = get_user_by_id(payload["sub"])
        except Exception:
            user = None
        if user is None:
            raise UnauthorizedError("Требуется авторизация")
        current_user = user
    else:
        # Fallback to Bearer header
        auth = request.headers.get("authorization") or request.headers.get("Authorization")
        if not auth or not auth.lower().startswith("bearer "):
            raise UnauthorizedError("Требуется авторизация")
        try:
            payload = decode_access_token(auth.split(" ", 1)[1].strip())
            user = get_user_by_id(payload["sub"])
        except Exception:
            raise UnauthorizedError("Требуется авторизация")
        if user is None:
            raise UnauthorizedError("Требуется авторизация")
        current_user = user
    media = get_media_by_id(media_id)
    if media is None:
        raise NotFoundError("Media", media_id)
    if media.user_id != current_user.id:
        if not media.trip_id:
            raise ForbiddenError("У вас нет доступа к этому файлу")
        trip = get_trip_by_id(media.trip_id)
        if trip is None:
            raise ForbiddenError("У вас нет доступа к этому файлу")
    path = resolve_stored_path(media.file_path)
    if path is None or not path.is_file():
        raise NotFoundError("MediaFile", media_id)
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    safe_name = media.file_name.replace("\r", "_").replace("\n", "_").replace('"', "_")
    # Basic ASCII fallback; keep it simple
    try:
        safe_name.encode("ascii")
        cd = f'inline; filename="{safe_name}"'
    except UnicodeEncodeError:
        import urllib.parse
        cd = f"inline; filename=\"file\"; filename*=UTF-8''{urllib.parse.quote(media.file_name)}"
    return FileResponse(
        path,
        media_type=media_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": cd,
        },
    )


@app.get("/media/{media_id}/thumb")
async def download_media_thumb(
    media_id: str,
    request: Request,
    token: Optional[str] = Query(default=None),
):
    """Return a JPEG thumbnail for a photo owned by the current user."""
    if token:
        try:
            payload = decode_access_token(token)
            user = get_user_by_id(payload["sub"])
        except Exception:
            user = None
        if user is None:
            raise UnauthorizedError("Требуется авторизация")
        current_user = user
    else:
        auth = request.headers.get("authorization") or request.headers.get("Authorization")
        if not auth or not auth.lower().startswith("bearer "):
            raise UnauthorizedError("Требуется авторизация")
        try:
            payload = decode_access_token(auth.split(" ", 1)[1].strip())
            user = get_user_by_id(payload["sub"])
        except Exception:
            raise UnauthorizedError("Требуется авторизация")
        if user is None:
            raise UnauthorizedError("Требуется авторизация")
        current_user = user
    media = get_media_by_id(media_id)
    if media is None:
        raise NotFoundError("Media", media_id)
    if media.user_id != current_user.id:
        if not media.trip_id:
            raise ForbiddenError("У вас нет доступа к этому файлу")
        trip = get_trip_by_id(media.trip_id)
        if trip is None:
            raise ForbiddenError("У вас нет доступа к этому файлу")
    if (media.media_type or "").lower() != "photo":
        raise NotFoundError("MediaThumb", media_id)
    path = resolve_stored_path(media.file_path)
    if path is None or not path.is_file():
        raise NotFoundError("MediaFile", media_id)
    try:
        data = path.read_bytes()
    except OSError:
        raise NotFoundError("MediaFile", media_id)
    thumb = make_thumbnail_bytes(data, max_size=320, quality=75)
    if thumb is None:
        raise NotFoundError("MediaThumb", media_id)
    return Response(
        content=thumb,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "private, max-age=60",
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.patch("/media/{media_id}", response_model=MediaResponse)
async def update_media(
    media_id: str,
    payload: MediaUpdateRequest,
    current_user: UserModel = Depends(get_current_user),
) -> dict:
    """Обновить координаты (геометки) для медиа, принадлежащего текущему пользователю."""
    logger.info(
        "ACTION media.update user_id=%s media_id=%s clear=%s lat=%s lng=%s",
        current_user.id,
        media_id,
        payload.clear_coordinates,
        payload.lat,
        payload.lng,
    )
    media = get_media_by_id(media_id)
    if media is None:
        raise NotFoundError("Media", media_id)
    if media.user_id != current_user.id:
        raise ForbiddenError("У вас нет доступа к этому файлу")

    if payload.clear_coordinates:
        updated = clear_media_coordinates(media_id)
    else:
        if payload.lat is None or payload.lng is None:
            raise TravelError(
                code=ErrorCodes.VALIDATION_ERROR,
                message="Нужно указать и lat, и lng, либо установить clear_coordinates=true",
                status=422,
                metadata={"field": "lat/lng"},
            )
        updated = update_media_coordinates(
            media_id,
            lat=payload.lat,
            lng=payload.lng,
            altitude=payload.altitude,
        )
    if updated is None:
        raise NotFoundError("Media", media_id)
    logger.info("RESULT media.update ok user_id=%s media_id=%s", current_user.id, media_id)
    return {"success": True, "media": _media_dict(updated)}


@app.delete("/media/{media_id}")
async def delete_media(
    media_id: str,
    current_user: UserModel = Depends(get_current_user),
):
    """Переместить файл медиа в корзину (uploads/trash) и удалить запись БД."""
    logger.info("ACTION media.delete user_id=%s media_id=%s", current_user.id, media_id)
    media = get_media_by_id(media_id)
    if media is None:
        raise NotFoundError("Media", media_id)
    if media.user_id != current_user.id:
        raise ForbiddenError("У вас нет доступа к этому файлу")
    try:
        moved_ok = move_to_trash(media.file_path)
    except Exception as e:
        logger.error("media.delete move_to_trash failed media_id=%s err=%s", media_id, e)
        raise TravelError(
            code=ErrorCodes.STORAGE_FAILED,
            message="Не удалось переместить файл в корзину; удаление отменено",
            status=500,
        )
    if moved_ok is False:
        logger.error("media.delete move_to_trash returned False media_id=%s file_path=%s", media_id, media.file_path)
        raise TravelError(
            code=ErrorCodes.STORAGE_FAILED,
            message="Не удалось переместить файл в корзину; удаление отменено",
            status=500,
        )
    from core.database import Repository
    repo = Repository(type(media))
    try:
        repo.delete(media)
    except IntegrityError as exc:
        logger.error("RESULT media.delete failed user_id=%s media_id=%s detail=%s", current_user.id, media_id, exc)
        raise TravelError(code=ErrorCodes.STORAGE_FAILED, message="Не удалось удалить медиа", status=500)
    logger.info("RESULT media.delete ok user_id=%s media_id=%s", current_user.id, media_id)
    return {"success": True, "deleted_id": media_id}

def get_error_response(error: TravelError) -> dict:
    """Convert TravelError to standardized API response."""
    return {
        "success": False,
        "error": {
            "code": error.code,
            "message": error.message,
            "status": error.status,
            "metadata": error.metadata,
        },
    }


# Catch-all route for unmatched paths - returns standardized 404
@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"], include_in_schema=False)
async def catch_all_route(path: str, request: Request):
    """Handle unmatched routes with standardized error format."""
    method = request.method
    return JSONResponse(
        status_code=404,
        content={
            "success": False,
            "error": {
                "code": ErrorCodes.NOT_FOUND,
                "message": f"Маршрут {method} {path} не найден",
                "status": 404,
                "metadata": None,
            },
        },
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
