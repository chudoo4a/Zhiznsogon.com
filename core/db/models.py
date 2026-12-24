"""ORM models (Stage 3.1)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, MetaData, String, Text, UniqueConstraint, text as sa_text
from sqlalchemy.orm import declarative_base

Base = declarative_base(metadata=MetaData())


def _utcnow() -> datetime:
    """Naive UTC timestamp (stored as SQLite DATETIME)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class UserModel(Base):
    """User model - core identity entity."""
    __tablename__ = "users"
    id = Column(String, primary_key=True)
    email = Column(String, unique=True, nullable=False, index=True)
    username = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    display_name = Column(String, nullable=False)
    # Profile extras (may be extended later)
    avatar_path = Column(String, nullable=True)
    home_lat = Column(Float, nullable=True)
    home_lng = Column(Float, nullable=True)
    location_hidden = Column(Boolean, nullable=False, default=True, server_default="1")
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)


class TripModel(Base):
    """Trip model representing a user's journey with route and media."""
    __tablename__ = "trips"
    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    route_json = Column(Text, nullable=False)
    original_route_json = Column(Text, nullable=True)
    route_format = Column(String, nullable=False)  # gpx, tcx, ktm, kml
    route_distance_km = Column(Float, nullable=True)
    visibility = Column(String, nullable=False, default="private")
    cover_media_id = Column(String, nullable=True)
    wall_size = Column(String, nullable=True, default="m")  # s|m|l
    wall_opacity = Column(Float, nullable=True, default=1.0)
    wall_order = Column(Float, nullable=True)  # for wall drag-drop ordering
    wall_w = Column(Float, nullable=True)  # grid columns span
    wall_h = Column(Float, nullable=True)  # grid rows span
    wall_x = Column(Float, nullable=True)
    wall_y = Column(Float, nullable=True)
    wall_bg = Column(String, nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)


class MediaModel(Base):
    """Media file model with geotagging metadata."""
    __tablename__ = "media"
    id = Column(String, primary_key=True)
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    file_path = Column(String, nullable=False)
    file_name = Column(String, nullable=False)
    media_type = Column(String, nullable=False)  # photo, video, gopro
    metadata_json = Column(Text, nullable=False)
    taken_at = Column(DateTime, nullable=False)
    coordinate_lat = Column(Float, nullable=True)
    coordinate_lng = Column(Float, nullable=True)
    altitude = Column(Float, nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)


class TripChatMessageModel(Base):
    """Chat message attached to a trip (group chat for now)."""
    __tablename__ = "trip_chat_messages"
    id = Column(String, primary_key=True)
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    text = Column(Text, nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False)


class TripWallItemModel(Base):
    """Wall/layout presentation for a trip (one-to-one)."""
    __tablename__ = "trip_wall_items"
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), primary_key=True)
    cover_media_id = Column(String, nullable=True)
    wall_size = Column(String, nullable=True, default="m")
    wall_opacity = Column(Float, nullable=True, default=1.0)
    wall_order = Column(Float, nullable=True)
    wall_w = Column(Float, nullable=True)
    wall_h = Column(Float, nullable=True)
    wall_x = Column(Float, nullable=True)
    wall_y = Column(Float, nullable=True)
    wall_bg = Column(String, nullable=True)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)


class TripEventModel(Base):
    """Activity/event log for trips (shown on start page)."""
    __tablename__ = "trip_events"
    id = Column(String, primary_key=True)
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(String, nullable=False)  # created, updated
    trip_name = Column(String, nullable=False)
    message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)

class TripRouteVersionModel(Base):
    """Lightweight route snapshots for debugging/audit of route edits."""
    __tablename__ = "trip_route_versions"
    id = Column(String, primary_key=True)
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    source = Column(String, nullable=False, default="update")  # update|import|draw|clear
    route_format = Column(String, nullable=True)
    points_count = Column(Integer, nullable=False, default=0)
    manual_count = Column(Integer, nullable=False, default=0)
    labeled_count = Column(Integer, nullable=False, default=0)
    distance_km = Column(Float, nullable=True)
    route_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False)

class TripRouteSegmentModel(Base):
    """User-defined route segment with comment/metadata (extensible)."""
    __tablename__ = "trip_route_segments"
    id = Column(String, primary_key=True)
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    point_idxs_json = Column(Text, nullable=False, default="[]")
    color = Column(String, nullable=False, default="#ff3b30")
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)


class GeneralChatMessageModel(Base):
    """General chat message (all authenticated users)."""
    __tablename__ = "general_chat_messages"
    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    text = Column(Text, nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False)


class TripRatingModel(Base):
    """One rating per user per trip."""
    __tablename__ = "trip_ratings"
    id = Column(String, primary_key=True)
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    rating = Column(Float, nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False)


class TripExpenseParticipantModel(Base):
    """Expense participant within a trip (can be non-registered person)."""
    __tablename__ = "trip_expense_participants"
    id = Column(String, primary_key=True)
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String, nullable=False)
    user_id = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)


class TripCalculatorPointModel(Base):
    """Map-bound calculator point for a trip."""
    __tablename__ = "trip_calculator_points"
    id = Column(String, primary_key=True)
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True)
    lat = Column(Float, nullable=False)
    lng = Column(Float, nullable=False)
    name = Column(String, nullable=True)
    created_by = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)


class TripExpenseModel(Base):
    """A shared expense in a trip."""
    __tablename__ = "trip_expenses"
    id = Column(String, primary_key=True)
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True)
    calculator_point_id = Column(String, ForeignKey("trip_calculator_points.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    currency = Column(String, nullable=False, default="RUB")
    paid_by_participant_id = Column(String, ForeignKey("trip_expense_participants.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)


class TripExpenseShareModel(Base):
    """Equal/manual share of an expense for a participant."""
    __tablename__ = "trip_expense_shares"
    id = Column(String, primary_key=True)
    expense_id = Column(String, ForeignKey("trip_expenses.id", ondelete="CASCADE"), nullable=False, index=True)
    participant_id = Column(String, ForeignKey("trip_expense_participants.id", ondelete="CASCADE"), nullable=False, index=True)
    share_amount = Column(Float, nullable=False)


class TripMapMarkerModel(Base):
    """Map marker/note/photo/album entity attached to a trip."""
    __tablename__ = "trip_map_markers"
    id = Column(String, primary_key=True)
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True)
    type = Column(String, nullable=False)  # note|photo|album
    lat = Column(Float, nullable=False)
    lng = Column(Float, nullable=False)
    text = Column(Text, nullable=True)
    sort_order = Column(Float, nullable=False, default=0.0, server_default="0")
    created_by = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)


class TripMapMarkerMediaModel(Base):
    """Photo attached to a map marker (album/photo marker)."""
    __tablename__ = "trip_map_marker_media"
    __table_args__ = (
        UniqueConstraint("media_id", name="uq_trip_map_marker_media_media_id"),
        UniqueConstraint("marker_id", "media_id", name="uq_trip_map_marker_media_marker_media"),
    )
    id = Column(String, primary_key=True)
    marker_id = Column(String, ForeignKey("trip_map_markers.id", ondelete="CASCADE"), nullable=False, index=True)
    media_id = Column(String, ForeignKey("media.id", ondelete="CASCADE"), nullable=False, index=True)
    sort_order = Column(Float, nullable=False, default=0.0, server_default="0")
    created_at = Column(DateTime, default=_utcnow, nullable=False)


class UserLocationSettingsModel(Base):
    """Per-user location sharing settings (mobile GPS batch sharing)."""
    __tablename__ = "user_location_settings"
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    sharing_enabled = Column(Boolean, nullable=False, default=False, server_default=sa_text("false"))
    mode = Column(String, nullable=False, default="manual", server_default="manual")  # off|manual|periodic
    interval_minutes = Column(Integer, nullable=True)
    visibility = Column(String, nullable=False, default="private", server_default="private")  # private|public
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)


class UserLocationPointModel(Base):
    """Location point received from mobile client (batch/store-and-forward)."""
    __tablename__ = "user_location_points"
    __table_args__ = (
        UniqueConstraint("user_id", "device_id", "client_point_id", name="uq_user_location_points_client_id"),
    )
    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    device_id = Column(String, nullable=False, default="", server_default="")
    client_point_id = Column(String, nullable=False)
    lat = Column(Float, nullable=False)
    lng = Column(Float, nullable=False)
    accuracy_m = Column(Float, nullable=True)
    recorded_at = Column(DateTime, nullable=False)
    received_at = Column(DateTime, nullable=False, default=_utcnow)
    source = Column(String, nullable=True)
    mode = Column(String, nullable=True)


class UserLastLocationModel(Base):
    """Latest known user location for fast map reads."""
    __tablename__ = "user_last_locations"
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    point_id = Column(String, ForeignKey("user_location_points.id", ondelete="SET NULL"), nullable=True, index=True)
    lat = Column(Float, nullable=False)
    lng = Column(Float, nullable=False)
    accuracy_m = Column(Float, nullable=True)
    recorded_at = Column(DateTime, nullable=False)
    received_at = Column(DateTime, nullable=False)
    source = Column(String, nullable=True)


# Composite/non-redundant indexes only. Single-column indexes are declared on columns.
Index("ix_trip_ratings_user_trip", TripRatingModel.user_id, TripRatingModel.trip_id, unique=True)
Index("ix_trip_map_markers_trip_type", TripMapMarkerModel.trip_id, TripMapMarkerModel.type)
Index("ix_trip_map_markers_trip_order", TripMapMarkerModel.trip_id, TripMapMarkerModel.sort_order)
Index("ix_user_location_points_user_recorded_at", UserLocationPointModel.user_id, UserLocationPointModel.recorded_at)
