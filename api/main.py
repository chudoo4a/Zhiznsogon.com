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
from core.observability import ContextFilter, clear_context, log_event, set_request_id, set_user_id
import time
import uuid
import mimetypes
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, List, Optional

from sqlalchemy.orm import Session
from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from pydantic import Field, field_validator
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
    _fmt = logging.Formatter("%(asctime)s %(levelname)s [rid=%(request_id)s uid=%(user_id)s] %(message)s")
    _f = ContextFilter()
    _log_dir = Path(__file__).resolve().parent.parent / "logs"
    _log_dir.mkdir(parents=True, exist_ok=True)
    try:
        _fh = RotatingFileHandler(_log_dir / "api_actions.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
        _fh.setFormatter(_fmt); _fh.addFilter(_f); logger.addHandler(_fh)
    except Exception:
        try:
            _fh2 = RotatingFileHandler("/tmp/travel_api_actions.log", maxBytes=2_000_000, backupCount=2, encoding="utf-8")
            _fh2.setFormatter(_fmt); _fh2.addFilter(_f); logger.addHandler(_fh2)
        except Exception:
            pass
    _sh = logging.StreamHandler(); _sh.setFormatter(_fmt); _sh.addFilter(_f); logger.addHandler(_sh)
    logger.addFilter(_f)
    # Ensure all module loggers inherit request context fields in formatting.
    logging.getLogger().setLevel(logging.INFO)
    if not any(isinstance(h, logging.StreamHandler) for h in logging.getLogger().handlers):
        _rsh = logging.StreamHandler(); _rsh.setFormatter(_fmt); _rsh.addFilter(_f); logging.getLogger().addHandler(_rsh)
    if not any(isinstance(f, ContextFilter) for f in logging.getLogger().filters):
        logging.getLogger().addFilter(_f)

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
    if auto_init and os.getenv("TRAVEL_ENV", "").lower() in ("prod", "production"):
        raise RuntimeError(
            "TRAVEL_ENV=production requires TRAVEL_AUTO_INIT_DB=0 and `alembic upgrade head` before startup."
        )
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
from api.routers.map_markers import router as map_markers_router
from api.routers.location import router as location_router
app.include_router(ratings_router)
app.include_router(chat_router)
app.include_router(events_router)
app.include_router(wall_router)
app.include_router(map_router)
app.include_router(trips_router)
app.include_router(media_router)
app.include_router(expenses_router)
app.include_router(map_markers_router)
app.include_router(location_router)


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




# --- Simple in-memory rate limit (Stage 5, best-effort/single-process) ---
from core.config import rate_limit_enabled, rate_limit_per_minute
import time as _time
import threading as _threading

_rl_lock = _threading.Lock()
_rl_buckets: dict[str, tuple[int, int]] = {}


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if not rate_limit_enabled():
        return await call_next(request)
    path = request.url.path or ""
    # Skip health and read-only asset/content endpoints (thumbnails/avatars/map tiles are loaded as GETs).
    if path == "/health" or request.method in ("GET", "HEAD", "OPTIONS"):
        return await call_next(request)
    ip = (request.client.host if request.client else "unknown") or "unknown"
    window = int(_time.time() // 60)
    key = f"{ip}:{window}"
    limit = rate_limit_per_minute()
    with _rl_lock:
        if len(_rl_buckets) > 10000:
            _rl_buckets.clear()
        count, _ = _rl_buckets.get(key, (0, window))
        count += 1
        _rl_buckets[key] = (count, window)
    if count > limit:
        return JSONResponse(
            status_code=429,
            content={
                "success": False,
                "error": {
                    "code": ErrorCodes.RATE_LIMITED,
                    "message": "Слишком много запросов. Попробуйте позже.",
                    "status": 429,
                    "metadata": {"limit_per_minute": limit},
                },
            },
        )
    response = await call_next(request)
    response.headers.setdefault("X-RateLimit-Limit", str(limit))
    return response


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    req_id = request.headers.get("x-request-id") or str(uuid.uuid4())
    request.state.request_id = req_id
    set_request_id(req_id)
    set_user_id(None)
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        duration_ms = int((time.perf_counter() - start) * 1000)
        logger.exception("request_failed method=%s path=%s status=500 duration_ms=%s request_id=%s user_id=%s", request.method, request.url.path, duration_ms, req_id, getattr(request.state, "user_id", "-"))
        clear_context()
        raise
    duration_ms = int((time.perf_counter() - start) * 1000)
    response.headers["X-Request-ID"] = req_id
    uid = getattr(request.state, "user_id", "-")
    logger.info("request method=%s path=%s status=%s duration_ms=%s request_id=%s user_id=%s", request.method, request.url.path, response.status_code, duration_ms, req_id, uid)
    clear_context()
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


from api.deps import get_current_user, get_optional_current_user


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
        "location_hidden": bool(getattr(user, "location_hidden", False)),
    }


from api.trip_utils import trip_summary_dict as _trip_summary_dict, trip_detail_dict as _trip_detail_dict, media_dict as _media_dict, require_trip_exists as _require_trip_exists, require_owned_trip as _require_owned_trip


# ============ Health check ============

@app.get("/health")
def health_check(db: Session = Depends(get_db)):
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

from core.services.auth_service import (
    authenticate_user,
    get_avatar_file_response,
    register_user as svc_register_user,
    resolve_user_from_request,
    set_auth_cookie,
    update_profile as svc_update_profile,
    upload_avatar_for_user,
)


@app.post("/auth/register", response_model=AuthResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db_tx)):
    """Register a new user and return an access token."""
    user, token = svc_register_user(
        db=db,
        email=payload.email,
        username=payload.username,
        password=payload.password,
        display_name=payload.display_name,
    )
    resp = JSONResponse(jsonable_encoder({
        "success": True,
        "user": _user_dict(user),
        "access_token": token,
        "token_type": "bearer",
    }))
    set_auth_cookie(resp, token, remember=False)
    set_user_id(user.id)
    log_event(logger, logging.INFO, "auth.register.ok", user_id=user.id, username=user.username)
    return resp


@app.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db_tx)):
    """Login with username or email + password and return an access token."""
    user, token = authenticate_user(
        db=db,
        login_name=payload.username,
        password=payload.password,
        remember_me=bool(payload.remember_me),
    )
    resp = JSONResponse(jsonable_encoder({
        "success": True,
        "user": _user_dict(user),
        "access_token": token,
        "token_type": "bearer",
    }))
    set_auth_cookie(resp, token, remember=bool(payload.remember_me))
    set_user_id(user.id)
    log_event(logger, logging.INFO, "auth.login.ok", user_id=user.id, username=user.username, remember_me=bool(payload.remember_me))
    return resp


@app.post("/auth/logout")
def logout(request: Request):
    uid = getattr(request.state, "user_id", None)
    resp = JSONResponse({"success": True})
    resp.delete_cookie("access_token", path="/")
    log_event(logger, logging.INFO, "auth.logout.ok", user_id=uid)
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
    updated = svc_update_profile(
        db=db,
        user_id=current_user.id,
        display_name=payload.display_name if "display_name" in payload.model_fields_set else None,
        home_lat=payload.home_lat if "home_lat" in payload.model_fields_set else ...,
        home_lng=payload.home_lng if "home_lng" in payload.model_fields_set else ...,
        location_hidden=payload.location_hidden if "location_hidden" in payload.model_fields_set else ...,
    )
    return {"success": True, "user": _user_dict(updated)}


@app.post("/auth/me/avatar", response_model=UserResponse)
async def upload_avatar(
    file: UploadFile = File(...),
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db_tx),
) -> dict:
    """Upload and set current user's avatar (image only)."""
    limit = get_max_upload_bytes()
    try:
        content = await file.read(limit + 1)
    finally:
        await file.close()
    updated = upload_avatar_for_user(
        db=db,
        user=current_user,
        content=content,
        filename=file.filename or "",
        content_type=file.content_type,
    )
    return {"success": True, "user": _user_dict(updated)}


@app.get("/auth/me/avatar")
def get_my_avatar(current_user: UserModel = Depends(get_current_user)):
    """Return current user's avatar image."""
    return get_avatar_file_response(path_value=current_user.avatar_path, owner_id=current_user.id)


@app.get("/auth/avatar")
def get_avatar_by_uid(
    request: Request,
    uid: str = Query(...),
    db: Session = Depends(get_db),
):
    """Return avatar by user id (requires auth). Avatars are visible to authorized users."""
    _requester = resolve_user_from_request(request, db)
    user = get_user_by_id(uid, db=db)
    if user is None:
        raise NotFoundError("Avatar", uid)
    return get_avatar_file_response(path_value=user.avatar_path, owner_id=uid)


# ============ TRIP ROUTES ============

# ============ CLIENT LOGS (lightweight) ============

class ClientLogItem(StrictModel):
    level: str = Field(default="info", max_length=20)
    event: str = Field(min_length=1, max_length=100)
    message: Optional[str] = Field(default=None, max_length=500)
    trip_id: Optional[str] = Field(default=None, max_length=100)
    context: Optional[dict] = None

class ClientLogRequest(StrictModel):
    items: List[ClientLogItem] = Field(default_factory=list, max_length=50)


@app.post("/client-logs")
def post_client_logs(
    payload: ClientLogRequest,
    request: Request,
    current_user: UserModel | None = Depends(get_optional_current_user),
):
    uid = getattr(current_user, "id", None) or getattr(request.state, "user_id", None)
    for item in payload.items[:50]:
        level = str(item.level).lower()
        lvl = logging.ERROR if level == "error" else logging.WARNING if level == "warn" else logging.INFO
        ctx = item.context or {}
        # keep context compact/safe
        safe_ctx = {}
        for k, v in list(ctx.items())[:20]:
            if isinstance(v, (str, int, float, bool)) or v is None:
                safe_ctx[str(k)[:40]] = v
        log_event(logger, lvl, f"client.{item.event}", user_id=uid, trip_id=item.trip_id, message=item.message, **safe_ctx)
    return {"success": True, "accepted": min(len(payload.items), 50)}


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

    points = await run_in_threadpool(parse_route, content, fmt)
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
