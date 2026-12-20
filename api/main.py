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
from logging.handlers import RotatingFileHandler
import time
import uuid
import mimetypes
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Optional

from sqlalchemy.orm import Session
from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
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
from core.db.session import run_after_commit
from core.database import (
    UserModel,
    create_user,
    get_db,
    get_db_tx,
    get_user_by_email,
    get_user_by_id,
    get_user_by_username,
    init_db,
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
    default_storage,
    get_max_upload_bytes,
    infer_media_type,
    move_to_trash,
    sanitize_filename,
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
        _fh = RotatingFileHandler(_log_dir / "api_actions.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
        _fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(_fh)
        _ok = True
    except Exception:
        pass
    if not _ok:
        try:
            _fh2 = RotatingFileHandler("/tmp/travel_api_actions.log", maxBytes=2_000_000, backupCount=2, encoding="utf-8")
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
    auto_init = os.getenv("TRAVEL_AUTO_INIT_DB", "1").lower() in ("1", "true", "yes")
    if auto_init:
        init_db(
            database_url=os.getenv("TRAVEL_DATABASE_URL", DEFAULT_DATABASE_URL),
            reset=os.getenv("TRAVEL_DB_RESET", "").lower() in ("1", "true", "yes"),
        )
    else:
        # Production mode: expect Alembic migrations applied.
        from core.database import init_engine
        init_engine(os.getenv("TRAVEL_DATABASE_URL", DEFAULT_DATABASE_URL))
    yield


app = FastAPI(
    title="Travel Website API",
    description="Modular architecture for personal travel adventures",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan,
)

# Routers (modular monolith)
from api.routers.ratings import router as ratings_router
from api.routers.chat import router as chat_router
from api.routers.events import router as events_router
from api.routers.wall import router as wall_router
from api.routers.map import router as map_router
from api.routers.media import router as media_router
from api.routers.trips import router as trips_router
from api.routers.expenses import router as expenses_router
app.include_router(ratings_router)
app.include_router(chat_router)
app.include_router(events_router)
app.include_router(wall_router)
app.include_router(map_router)
app.include_router(trips_router)
app.include_router(media_router)
app.include_router(expenses_router)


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
async def request_id_middleware(request: Request, call_next):
    req_id = request.headers.get("x-request-id") or str(uuid.uuid4())
    request.state.request_id = req_id
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        duration_ms = int((time.perf_counter() - start) * 1000)
        logger.exception("request_failed method=%s path=%s duration_ms=%s request_id=%s", request.method, request.url.path, duration_ms, req_id)
        raise
    duration_ms = int((time.perf_counter() - start) * 1000)
    response.headers["X-Request-ID"] = req_id
    logger.info("request method=%s path=%s status=%s duration_ms=%s request_id=%s", request.method, request.url.path, response.status_code, duration_ms, req_id)
    return response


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
    rid = getattr(getattr(request, "state", None), "request_id", None)
    metadata = dict(exc.metadata or {})
    if rid:
        metadata.setdefault("request_id", rid)
    return JSONResponse(
        status_code=exc.status,
        content={
            "success": False,
            "error": {
                "code": exc.code,
                "message": exc.message,
                "status": exc.status,
                "metadata": metadata,
            },
        },
        headers={"X-Request-ID": rid} if rid else None,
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


from api.deps import get_current_user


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


from api.trip_utils import trip_summary_dict as _trip_summary_dict, trip_detail_dict as _trip_detail_dict, media_dict as _media_dict, require_trip_exists as _require_trip_exists, require_owned_trip as _require_owned_trip


# ============ Health check ============

@app.get("/health")
def health_check(db: Session = Depends(get_db_tx)):
    """Health check for deployment monitoring."""
    try:
        db.execute(text("SELECT 1"))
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

def _set_auth_cookie(response: JSONResponse, token: str, remember: bool = False) -> None:
    max_age = 60 * 60 * 24 * 30 if remember else 60 * 60 * 24
    response.set_cookie(
        "access_token",
        token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=os.getenv("TRAVEL_COOKIE_SECURE", "").lower() in ("1", "true", "yes"),
        path="/",
    )


@app.post("/auth/register", response_model=AuthResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db_tx)):
    """Register a new user and return an access token."""
    try:
        user = create_user(
            email=payload.email.lower(),
            username=payload.username,
            password_hash=hash_password(payload.password),
            display_name=payload.display_name,
            db=db,
        )
    except IntegrityError:
        raise TravelError(
            code=ErrorCodes.DUPLICATE_RESOURCE,
            message="Пользователь с таким email или именем уже существует",
            status=409,
        )

    token = create_access_token(user_id=user.id, username=user.username, password_hash=user.password_hash)
    resp = JSONResponse(jsonable_encoder({
        "success": True,
        "user": _user_dict(user),
        "access_token": token,
        "token_type": "bearer",
    }))
    _set_auth_cookie(resp, token, remember=False)
    return resp


@app.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db_tx)):
    """Login with username or email + password and return an access token."""
    login_name = payload.username
    user = get_user_by_username(login_name, db=db)
    if user is None:
        user = get_user_by_email(login_name.lower(), db=db) or get_user_by_email(login_name, db=db)
    if user is None or not verify_password(payload.password, user.password_hash):
        # Same generic error for unknown user and wrong password.
        raise UnauthorizedError("Неверный логин или пароль")

    token = create_access_token(
        user_id=user.id,
        username=user.username,
        remember=payload.remember_me,
        password_hash=user.password_hash,
    )
    resp = JSONResponse(jsonable_encoder({
        "success": True,
        "user": _user_dict(user),
        "access_token": token,
        "token_type": "bearer",
    }))
    _set_auth_cookie(resp, token, remember=bool(payload.remember_me))
    return resp


@app.post("/auth/logout")
def logout():
    resp = JSONResponse({"success": True})
    resp.delete_cookie("access_token", path="/")
    return resp


@app.get("/auth/me", response_model=UserResponse)
def get_me(current_user: UserModel = Depends(get_current_user)) -> dict:
    """Return the authenticated user's profile."""
    return {"success": True, "user": _user_dict(current_user)}


@app.patch("/auth/me", response_model=UserResponse)
def update_me(
    payload: UserUpdateRequest,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
) -> dict:
    """Update current user's profile (display_name, home coordinates)."""
    updated = update_user_profile(
        user_id=current_user.id,
        display_name=payload.display_name if "display_name" in payload.model_fields_set else None,
        home_lat=payload.home_lat if "home_lat" in payload.model_fields_set else ...,
        home_lng=payload.home_lng if "home_lng" in payload.model_fields_set else ...,
        db=db,
    )
    if updated is None:
        raise NotFoundError("User", current_user.id)
    return {"success": True, "user": _user_dict(updated)}


@app.post("/auth/me/avatar", response_model=UserResponse)
async def upload_avatar(
    file: UploadFile = File(...),
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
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
    stored_path = default_storage.save(content, filename)
    try:
        updated = update_user_profile(user_id=current_user.id, avatar_path=stored_path, db=db)
    except Exception:
        default_storage.delete(stored_path)
        raise
    if updated is None:
        default_storage.delete(stored_path)
        raise NotFoundError("User", current_user.id)
    # Delete old avatar only after DB commit succeeds.
    if old_path and old_path != stored_path:
        def _cleanup_old_avatar(path: str) -> None:
            try:
                default_storage.delete(path)
            except Exception as e:
                logger.warning("Failed to delete old avatar path=%s err=%s", path, e)
        run_after_commit(db, _cleanup_old_avatar, old_path)
    return {"success": True, "user": _user_dict(updated)}


@app.get("/auth/me/avatar")
def get_my_avatar(
    current_user: UserModel = Depends(get_current_user),
):
    """Return current user's avatar image."""
    if not current_user.avatar_path:
        raise NotFoundError("Avatar", current_user.id)
    path = default_storage.resolve(current_user.avatar_path)
    if path is None or not path.is_file():
        raise NotFoundError("AvatarFile", current_user.id)
    media_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "private, max-age=60"})


@app.get("/auth/avatar")
def get_avatar_by_uid(
    request: Request,
    uid: str = Query(...),
    db: Session = Depends(get_db_tx),
):
    """Return avatar by user id (requires auth; only own avatar allowed)."""
    auth = request.headers.get("authorization") or request.headers.get("Authorization")
    raw = None
    if auth and auth.lower().startswith("bearer "):
        raw = auth.split(" ", 1)[1].strip()
    if not raw:
        raw = request.cookies.get("access_token")
    if not raw:
        raise UnauthorizedError("Требуется авторизация")
    try:
        payload = decode_access_token(raw)
        requester = get_user_by_id(payload["sub"], db=db)
    except Exception:
        requester = None
    if requester is None:
        raise UnauthorizedError("Требуется авторизация")
    if requester.id != uid:
        raise ForbiddenError("Нет доступа к этому аватару")
    user = get_user_by_id(uid, db=db)
    if user is None or not user.avatar_path:
        raise NotFoundError("Avatar", uid)
    path = default_storage.resolve(user.avatar_path)
    if path is None or not path.is_file():
        raise NotFoundError("AvatarFile", uid)
    media_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "private, max-age=60"})


# ============ TRIP ROUTES ============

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

@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"], include_in_schema=False)
def catch_all_route(path: str, request: Request):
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
