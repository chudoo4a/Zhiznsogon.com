from __future__ import annotations

import logging
import mimetypes
import os

from fastapi.responses import FileResponse

from core.auth import create_access_token, decode_access_token, hash_password, password_fingerprint, verify_password
from core.database import create_user, get_user_by_email, get_user_by_id, get_user_by_username, update_user_profile
from core.db.session import run_after_commit
from core.error_handling import ErrorCodes, ForbiddenError, NotFoundError, TravelError, UnauthorizedError
from media.storage import default_storage, get_max_upload_bytes, infer_media_type, validate_image_magic_bytes

logger = logging.getLogger("travel_website.api")


def set_auth_cookie(response, token: str, remember: bool = False) -> None:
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


def resolve_user_from_token(*, token: str | None, db):
    if not token:
        raise UnauthorizedError("Требуется авторизация")
    payload = decode_access_token(token)
    try:
        user = get_user_by_id(payload["sub"], db=db)
    except Exception:
        logger.exception("auth.resolve_user.db_error")
        raise
    token_ph = payload.get("ph")
    if user is not None and (not token_ph or token_ph != password_fingerprint(user.password_hash)):
        user = None
    if user is None:
        raise UnauthorizedError("Требуется авторизация")
    return user


def resolve_user_from_request(request, db):
    auth = request.headers.get("authorization") or request.headers.get("Authorization")
    raw = None
    if auth and auth.lower().startswith("bearer "):
        raw = auth.split(" ", 1)[1].strip()
    if not raw:
        raw = request.cookies.get("access_token")
    if not raw:
        # <img> requests cannot send headers; frontend appends ?token= for them.
        raw = (request.query_params.get("token") or "").strip() or None
    return resolve_user_from_token(token=raw, db=db)


def resolve_optional_user_from_request(request, db):
    auth = request.headers.get("authorization") or request.headers.get("Authorization")
    raw = None
    if auth and auth.lower().startswith("bearer "):
        raw = auth.split(" ", 1)[1].strip()
    if not raw:
        raw = request.cookies.get("access_token")
    if not raw:
        raw = (request.query_params.get("token") or "").strip() or None
    if not raw:
        return None
    return resolve_user_from_token(token=raw, db=db)


def register_user(*, db, email: str, username: str, password: str, display_name: str | None):
    from sqlalchemy.exc import IntegrityError
    try:
        user = create_user(
            email=email.lower(),
            username=username,
            password_hash=hash_password(password),
            display_name=display_name,
            db=db,
        )
    except IntegrityError:
        raise TravelError(
            code=ErrorCodes.DUPLICATE_RESOURCE,
            message="Пользователь с таким email или именем уже существует",
            status=409,
        )
    token = create_access_token(user_id=user.id, username=user.username, password_hash=user.password_hash)
    return user, token


def authenticate_user(*, db, login_name: str, password: str, remember_me: bool = False):
    user = get_user_by_username(login_name, db=db)
    if user is None:
        user = get_user_by_email(login_name.lower(), db=db) or get_user_by_email(login_name, db=db)
    if user is None or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Неверный логин или пароль")
    token = create_access_token(
        user_id=user.id,
        username=user.username,
        remember=remember_me,
        password_hash=user.password_hash,
    )
    return user, token


def update_profile(*, db, user_id: str, display_name=..., home_lat=..., home_lng=..., location_hidden=...):
    updated = update_user_profile(
        user_id=user_id,
        display_name=display_name,
        home_lat=home_lat,
        home_lng=home_lng,
        location_hidden=location_hidden,
        db=db,
    )
    if updated is None:
        raise NotFoundError("User", user_id)
    return updated


def upload_avatar_for_user(*, db, user, content: bytes, filename: str, content_type: str | None):
    media_type = infer_media_type(filename, content_type)
    if media_type != "photo":
        raise TravelError(code=ErrorCodes.FORMAT_UNSUPPORTED, message="Аватар должен быть изображением", status=400)
    limit = get_max_upload_bytes()
    if not content:
        raise TravelError(code=ErrorCodes.UPLOAD_FAILED, message="Пустой файл", status=400)
    if len(content) > limit:
        raise TravelError(code=ErrorCodes.UPLOAD_FAILED, message="Файл слишком большой", status=413)
    validate_image_magic_bytes(content)
    old_path = user.avatar_path
    stored_path = default_storage.save(content, filename)
    try:
        updated = update_user_profile(user_id=user.id, avatar_path=stored_path, db=db)
    except Exception:
        default_storage.delete(stored_path)
        raise
    if updated is None:
        default_storage.delete(stored_path)
        raise NotFoundError("User", user.id)
    if old_path and old_path != stored_path:
        def _cleanup_old_avatar(path: str) -> None:
            try:
                default_storage.delete(path)
            except Exception as e:
                logger.warning("Failed to delete old avatar path=%s err=%s", path, e)
        run_after_commit(db, _cleanup_old_avatar, old_path)
    return updated


def get_avatar_file_response(*, path_value: str | None, owner_id: str):
    if not path_value:
        raise NotFoundError("Avatar", owner_id)
    path = default_storage.resolve(path_value)
    if path is None or not path.is_file():
        raise NotFoundError("AvatarFile", owner_id)
    media_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "private, max-age=60"})
