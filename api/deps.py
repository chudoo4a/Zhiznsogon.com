from typing import Optional

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from core.auth import decode_access_token
from core.database import UserModel, get_user_by_id
from core.error_handling import UnauthorizedError

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> UserModel:
    """Resolve the authenticated user from the Bearer JWT token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Требуется авторизация")
    payload = decode_access_token(credentials.credentials)
    user = get_user_by_id(payload["sub"])
    if user is None:
        raise UnauthorizedError("Пользователь не найден")
    return user
