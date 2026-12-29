from typing import Optional

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from core.auth import decode_access_token, password_fingerprint
from core.database import UserModel, get_db, get_user_by_id
from core.error_handling import UnauthorizedError
from core.observability import set_user_id

_bearer_scheme = HTTPBearer(auto_error=False)
COOKIE_NAME = "access_token"


def _resolve_user_from_token(token: str, db: Session) -> UserModel:
    payload = decode_access_token(token)
    user = get_user_by_id(payload["sub"], db=db)
    if user is None:
        raise UnauthorizedError("Пользователь не найден")
    token_ph = payload.get("ph")
    if not token_ph or token_ph != password_fingerprint(user.password_hash):
        raise UnauthorizedError("Сессия недействительна. Войдите снова.")
    return user


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> UserModel:
    """Resolve the authenticated user from Bearer JWT or HttpOnly cookie."""
    token = None
    if credentials is not None and credentials.scheme.lower() == "bearer":
        token = credentials.credentials
    if not token:
        token = request.cookies.get(COOKIE_NAME)
    if not token:
        # <img> requests cannot send headers; frontend appends ?token= for them.
        token = (request.query_params.get("token") or "").strip() or None
    if not token:
        raise UnauthorizedError("Требуется авторизация")
    user = _resolve_user_from_token(token, db)
    request.state.user_id = str(user.id)
    set_user_id(user.id)
    return user


async def get_optional_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> UserModel | None:
    """Resolve authenticated user when present; allow anonymous when no token.

    Used only for public-read endpoints guarded by feature flag.
    """
    token = None
    if credentials is not None and credentials.scheme.lower() == "bearer":
        token = credentials.credentials
    if not token:
        token = request.cookies.get(COOKIE_NAME)
    if not token:
        token = (request.query_params.get("token") or "").strip() or None
    if not token:
        return None
    user = _resolve_user_from_token(token, db)
    request.state.user_id = str(user.id)
    set_user_id(user.id)
    return user
