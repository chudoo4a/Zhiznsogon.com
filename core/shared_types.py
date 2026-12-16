"""Shared Type Definitions for Travel Website Modular Architecture.

This package defines the canonical data models that all modules depend on.
By centralizing these types, we enable module replaceability and
consistent interface contracts across the codebase.

Usage:
    from core.shared_types import RouteModel, MediaMetadata, AppError
"""

from __future__ import annotations
from datetime import datetime
from typing import List, Optional, Literal, TypedDict, LiteralString
from enum import Enum


class MediaType(str, Enum):
    """Supported media types for photos and videos."""
    PHOTO = "photo"
    VIDEO = "video"
    GO_PRO = "gopro"


class RouteFormat(str, Enum):
    """Supported route data formats."""
    GPX = "gpx"
    TCX = "tcx"
    KTM = "ktm"
    KML = "kml"


class Coordinate(TypedDict):
    """Geographic coordinate in decimal degrees."""
    lat: float
    lng: float


class Point(TypedDict):
    """A point on a route with elevation and time."""
    coordinate: Coordinate
    elevation: Optional[float]
    time: Optional[datetime]


class RouteModel(TypedDict):
    """Canonical route model shared across all modules.
    
    This is the normalized representation that all route parsers
    (GPX, TCX, KTM) convert to and all consumers use.
    """
    id: str
    name: str
    description: str
    points: List[Point]
    total_distance_km: float
    total_elevation_gain_m: float
    total_duration_seconds: Optional[int]
    format: RouteFormat
    created_at: datetime
    user_id: str


class MediaMetadata(TypedDict):
    """Metadata extracted from media files (photos/videos)."""
    id: str
    file_path: str
    media_type: MediaType
    taken_at: datetime
    coordinate: Coordinate
    altitude: Optional[float]
    heading: Optional[float]
    camera_make: Optional[str]
    camera_model: Optional[str]


class AppError(TypedDict):
    """Standardized error type used across all modules."""
    code: str
    message: str
    status: int
    metadata: Optional[dict]


class TripModel(TypedDict):
    """Trip model representing a user's journey."""
    id: str
    user_id: str
    name: str
    description: str
    route: RouteModel
    media_ids: List[str]
    created_at: datetime
    updated_at: datetime


# Map provider configuration abstraction
class MapProviderConfig(TypedDict):
    """Abstract map provider configuration."""
    name: Literal["mapbox", "leaflet", "google"]
    api_key: str
    style_url: str
    clustering_enabled: bool


# Event types for pipeline communication
class MediaEvent(TypedDict):
    """Event in the media processing pipeline."""
    type: Literal["uploaded", "processing", "stored", "error"]
    media_id: str
    payload: Optional[dict]
    occurred_at: datetime


class RouteEvent(TypedDict):
    """Event in the route processing pipeline."""
    type: Literal["parsed", "validated", "processed", "error"]
    route_id: str
    payload: Optional[dict]
    occurred_at: datetime