"""Password hashing and JWT access-token helpers.

Security notes:
- Passwords are hashed with bcrypt (random per-password salt).
- The JWT signing secret is read from ``TRAVEL_JWT_SECRET``. When the
  variable is not set (local dev/tests), an ephemeral random secret is
  generated for the lifetime of the process, so restarts invalidate
  existing tokens (a safe default for development).
- Tokens are signed with HS256 and carry the user id in ``sub``.
"""

from __future__ import annotations

import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import bcrypt
import jwt

from core.error_handling import ErrorCodes, TravelError, UnauthorizedError, ValidationError

JWT_ALGORITHM = "HS256"
DEFAULT_TOKEN_TTL_HOURS = 24
BCRYPT_MAX_PASSWORD_BYTES = 72
_SECRET_FILE_NAME = ".jwt_secret"

# Ephemeral fallback secret by default; set TRAVEL_JWT_SECRET in production.
_EPHEMERAL_SECRET = secrets.token_urlsafe(48)

# Remember-me uses a longer TTL (refresh-token mechanism can replace this later).


def _load_or_create_secret() -> str:
    """Return a JWT signing secret that survives backend restarts.

    Priority:
    1. ``TRAVEL_JWT_SECRET`` environment variable;
    2. a private ``.jwt_secret`` file (path override: ``TRAVEL_JWT_SECRET_FILE``),
       created with 0600 permissions on first run;
    3. an ephemeral per-process random secret if the filesystem is unavailable.
    """
    env_secret = os.getenv("TRAVEL_JWT_SECRET")
    if env_secret:
        return env_secret

    default_path = Path(__file__).resolve().parent.parent / _SECRET_FILE_NAME
    secret_path = Path(os.getenv("TRAVEL_JWT_SECRET_FILE") or default_path)
    try:
        if secret_path.is_file():
            stored = secret_path.read_text(encoding="utf-8").strip()
            if stored:
                return stored
        secret_path.parent.mkdir(parents=True, exist_ok=True)
        new_secret = secrets.token_urlsafe(48)
        try:
            fd = os.open(secret_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            stored = secret_path.read_text(encoding="utf-8").strip()
            return stored or _EPHEMERAL_SECRET
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(new_secret)
        return new_secret
    except OSError:
        return _EPHEMERAL_SECRET


JWT_SECRET = _load_or_create_secret()
if os.getenv("TRAVEL_ENV", "").lower() in ("prod", "production"):
    if not os.getenv("TRAVEL_JWT_SECRET"):
        raise RuntimeError(
            "TRAVEL_JWT_SECRET must be set in production (TRAVEL_ENV=production)."
        )


def _token_ttl(*, remember: bool = False) -> timedelta:
    if remember:
        raw = os.getenv("TRAVEL_TOKEN_TTL_REMEMBER_HOURS", "720")  # 30 days
    else:
        raw = os.getenv("TRAVEL_TOKEN_TTL_HOURS", str(DEFAULT_TOKEN_TTL_HOURS))
    try:
        hours = float(raw)
    except ValueError:
        hours = 720.0 if remember else float(DEFAULT_TOKEN_TTL_HOURS)
    return timedelta(hours=max(1.0, hours))


def hash_password(password: str) -> str:
    """Hash a plaintext password with bcrypt.

    Raises ``ValidationError`` for empty passwords or passwords longer
    than bcrypt's 72-byte limit.
    """
    if not isinstance(password, str) or not password:
        raise ValidationError("Пароль не может быть пустым", field="password")
    encoded = password.encode("utf-8")
    if len(encoded) > BCRYPT_MAX_PASSWORD_BYTES:
        raise ValidationError(
            f"Пароль не должен превышать {BCRYPT_MAX_PASSWORD_BYTES} байт",
            field="password",
        )
    return bcrypt.hashpw(encoded, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Check a plaintext password against a stored bcrypt hash.

    Returns ``False`` for malformed hashes / too-long passwords instead
    of raising, so login failures are indistinguishable.
    """
    if not password or not password_hash:
        return False
    encoded = password.encode("utf-8")
    if len(encoded) > BCRYPT_MAX_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(encoded, password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def password_fingerprint(password_hash: str) -> str:
    """Short stable fingerprint used to invalidate tokens after password change."""
    if not password_hash:
        return ""
    return password_hash[-12:]


def create_access_token(
    user_id: str,
    username: str,
    expires_delta: Optional[timedelta] = None,
    *,
    remember: bool = False,
    password_hash: str | None = None,
) -> str:
    """Create a signed JWT access token for the given user.

    Tokens always expire (P0 security fix). Regular tokens use
    ``TRAVEL_TOKEN_TTL_HOURS`` (24h default). Remembered tokens use
    ``TRAVEL_TOKEN_TTL_REMEMBER_HOURS`` (30 days default).
    """
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": user_id,
        "username": username,
        "iat": now,
    }
    if remember:
        payload["remember"] = True
    if password_hash is not None:
        payload["ph"] = password_fingerprint(password_hash)
    ttl = expires_delta if expires_delta is not None else _token_ttl(remember=remember)
    payload["exp"] = now + ttl
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Validate and decode a JWT access token.

    Tokens with an ``exp`` claim are checked for expiry; remembered tokens
    issued without ``exp`` stay valid until logout.

    Raises ``UnauthorizedError`` (HTTP 401) for missing, malformed,
    expired or otherwise invalid tokens.
    """
    if not token:
        raise UnauthorizedError("Требуется авторизация")
    try:
        payload = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub"]},
        )
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Срок действия токена истёк")
    except jwt.InvalidTokenError:
        raise UnauthorizedError("Неверный токен авторизации")
    if not payload.get("sub"):
        raise UnauthorizedError("Неверный токен авторизации")
    return payload
