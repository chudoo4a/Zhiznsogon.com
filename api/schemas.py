"""Pydantic request/response schemas for the HTTP API.

All incoming payloads are validated (types, ranges, lengths, formats).
``user_id`` is deliberately absent from request schemas: it always comes
from the authenticated JWT token.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_serializer, field_validator

RouteFormatLiteral = Literal["gpx", "tcx", "kml", "ktm"]
MediaTypeLiteral = Literal["photo", "video", "gopro"]


class StrictModel(BaseModel):
    """Base schema: reject unknown fields and trim strings."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ============ Auth ============

class RegisterRequest(StrictModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=72)
    display_name: str = Field(min_length=1, max_length=100)

    @field_validator("password")
    @classmethod
    def _password_byte_length(cls, value: str) -> str:
        # bcrypt only uses the first 72 bytes; reject longer passwords
        # instead of silently truncating them.
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Пароль не должен превышать 72 байта")
        return value


class LoginRequest(StrictModel):
    # Accepts either username or email in the ``username`` field.
    username: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=72)
    remember_me: bool = False


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    username: str
    display_name: str
    created_at: datetime
    avatar_url: Optional[str] = None
    home_lat: Optional[float] = None
    home_lng: Optional[float] = None
    location_hidden: bool = False


class AuthResponse(BaseModel):
    success: bool = True
    user: UserPublic
    access_token: str
    token_type: str = "bearer"


class UserUpdateRequest(StrictModel):
    display_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    home_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    home_lng: Optional[float] = Field(default=None, ge=-180, le=180)
    location_hidden: Optional[bool] = None


class UserResponse(BaseModel):
    success: bool = True
    user: UserPublic


# ============ Trips / routes ============

class RoutePoint(StrictModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    elevation: Optional[float] = None
    time: Optional[datetime] = None
    label: Optional[str] = Field(default=None, max_length=200)
    manual: Optional[bool] = None



import re as _re

_ALLOWED_EMOJI_URL_PREFIXES = ("https://fonts.gstatic.com/s/e/notoemoji/",)
_EMOJI_TOKEN_RE = _re.compile(r"!\[emoji:([^\]]+)\]")
_EMOJI_KEY_RE = _re.compile(r"^[a-z0-9_-]+:[a-z0-9_-]+$")

def _validate_emoji_markers(text: str) -> str:
    for m in _EMOJI_TOKEN_RE.finditer(text or ""):
        token = m.group(1)
        if _EMOJI_KEY_RE.match(token):
            continue
        if token.startswith("https://") and any(token.startswith(p) for p in _ALLOWED_EMOJI_URL_PREFIXES):
            continue
        raise ValueError("Недопустимый emoji-маркер в описании")
    return text
class TripCreateRequest(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    route_points: List[RoutePoint] = Field(default_factory=list, max_length=100_000)
    route_format: RouteFormatLiteral = "gpx"

    @field_validator("description")
    @classmethod
    def validate_description_emoji(cls, v: str) -> str:
        return _validate_emoji_markers(v)


class TripUpdateRequest(StrictModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)

    @field_validator("description")
    @classmethod
    def validate_description_emoji(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        return _validate_emoji_markers(v)
    route_points: Optional[List[RoutePoint]] = None
    route_format: Optional[RouteFormatLiteral] = None
    visibility: Optional[Literal["private", "public"]] = None
    expected_updated_at: Optional[datetime] = None


class TripSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    name: str
    description: Optional[str] = None
    route_format: str
    cover_media_id: Optional[str] = None
    wall_size: Optional[str] = None
    wall_opacity: Optional[float] = None
    wall_order: Optional[float] = None
    wall_w: Optional[float] = None
    wall_h: Optional[float] = None
    wall_x: Optional[float] = None
    wall_y: Optional[float] = None
    wall_bg: Optional[str] = None
    route_distance_km: Optional[float] = None
    visibility: Optional[str] = "private"
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class TripDetail(TripSummary):
    route_json: str
    original_route_json: Optional[str] = None
    updated_at: Optional[datetime] = None
    is_owner: bool = False
    owner_name: Optional[str] = None


class TripResponse(BaseModel):
    success: bool = True
    trip: TripDetail


class TripSummaryResponse(BaseModel):
    success: bool = True
    trip: TripSummary


class TripListResponse(BaseModel):
    success: bool = True
    trips: List[TripSummary]


class RouteParseResponse(BaseModel):
    success: bool = True
    format: str
    count: int
    total_distance_km: float
    points: List[RoutePoint]


class MediaCreateRequest(StrictModel):
    file_name: str = Field(min_length=1, max_length=255)
    media_type: MediaTypeLiteral = "photo"
    trip_id: Optional[str] = None
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    altitude: Optional[float] = None
    taken_at: Optional[datetime] = None


class MediaUpdateRequest(StrictModel):
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    altitude: Optional[float] = None
    clear_coordinates: bool = False


class MediaPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    trip_id: Optional[str] = None
    user_id: str
    file_name: str
    media_type: str
    coordinate_lat: Optional[float] = None
    coordinate_lng: Optional[float] = None
    altitude: Optional[float] = None
    taken_at: Optional[datetime] = None
    file_url: Optional[str] = None
    thumb_url: Optional[str] = None


class MediaResponse(BaseModel):
    success: bool = True
    media: MediaPublic


class MediaListResponse(BaseModel):
    success: bool = True
    media: List[MediaPublic]


# ============ Chat ============

class TripChatMessagePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    trip_id: str
    user_id: str
    text: str
    created_at: Optional[datetime] = None
    author_name: Optional[str] = None


class TripChatMessageCreate(StrictModel):
    text: str = Field(min_length=1, max_length=5000)


class TripChatListResponse(BaseModel):
    success: bool = True
    messages: List[TripChatMessagePublic]


class GeneralChatMessagePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    text: str
    created_at: Optional[datetime] = None
    author_name: Optional[str] = None


class GeneralChatListResponse(BaseModel):
    success: bool = True
    messages: List[GeneralChatMessagePublic]


# ============ Location sharing ============

def _iso_utc_z(value: datetime | None) -> str | None:
    """Serialize naive-UTC datetimes with an explicit Z suffix (JS-safe)."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.isoformat().replace("+00:00", "Z")


class LocationPointIn(StrictModel):
    client_point_id: str = Field(min_length=1, max_length=128)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accuracy_m: Optional[float] = Field(default=None, ge=0, le=100000)
    recorded_at: datetime
    source: Optional[str] = Field(default=None, max_length=50)
    mode: Optional[Literal["off", "manual", "periodic"]] = None


class LocationBatchRequest(StrictModel):
    device_id: str = Field(default="", max_length=128)
    points: List[LocationPointIn] = Field(min_length=1, max_length=100)


class LocationBatchResponse(BaseModel):
    success: bool = True
    accepted: int = 0
    duplicates: int = 0
    rejected: int = 0
    rejected_ids: List[str] = Field(default_factory=list)
    last_received_at: Optional[datetime] = None

    @field_serializer("last_received_at")
    def _ser_last_received_at(self, value: Optional[datetime]) -> Optional[str]:
        return _iso_utc_z(value)


class LocationSettingsUpdateRequest(StrictModel):
    sharing_enabled: Optional[bool] = None
    mode: Optional[Literal["off", "manual", "periodic"]] = None
    interval_minutes: Optional[int] = Field(default=None, ge=1, le=24 * 60)
    visibility: Optional[Literal["private", "public"]] = None


class LocationSettingsPublic(BaseModel):
    sharing_enabled: bool = False
    mode: str = "manual"
    interval_minutes: Optional[int] = None
    visibility: str = "private"
    updated_at: Optional[datetime] = None

    @field_serializer("updated_at")
    def _ser_updated_at(self, value: Optional[datetime]) -> Optional[str]:
        return _iso_utc_z(value)


class LocationSettingsResponse(BaseModel):
    success: bool = True
    settings: LocationSettingsPublic


class LocationPointPublic(BaseModel):
    lat: float
    lng: float
    accuracy_m: Optional[float] = None
    recorded_at: datetime
    received_at: datetime
    age_seconds: int
    is_stale: bool
    source: Optional[str] = None

    @field_serializer("recorded_at", "received_at")
    def _ser_times(self, value: datetime) -> str:
        return _iso_utc_z(value)


class LocationLatestResponse(BaseModel):
    success: bool = True
    point: Optional[LocationPointPublic] = None
    sharing_enabled: bool = False


class LocationLiveItem(BaseModel):
    user_id: str
    display_name: str
    avatar_url: Optional[str] = None
    lat: float
    lng: float
    accuracy_m: Optional[float] = None
    recorded_at: datetime
    received_at: datetime
    age_seconds: int
    is_stale: bool

    @field_serializer("recorded_at", "received_at")
    def _ser_times(self, value: datetime) -> str:
        return _iso_utc_z(value)


class LocationLiveResponse(BaseModel):
    success: bool = True
    items: List[LocationLiveItem]


# ============ Errors ============

class ErrorDetail(BaseModel):
    code: str
    message: str
    status: int
    metadata: Optional[dict] = None


class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorDetail
