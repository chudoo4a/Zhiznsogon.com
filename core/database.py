"""Database Abstraction Layer for Travel Website.

Provides SQLAlchemy ORM interface that all modules depend on.
Implements Dependency Inversion: high-level modules depend on this
abstraction, not on raw SQL.

SQLite is used for the MVP. Tables are created with raw SQL
(``CREATE TABLE IF NOT EXISTS``) for reliability, while all runtime
queries go through SQLAlchemy. Foreign-key enforcement is enabled on
every SQLAlchemy SQLite connection via a ``connect`` event listener.
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Generic, List, Optional, TypeVar

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    MetaData,
    String,
    Text,
    create_engine,
    event,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import (
    declarative_base,
    scoped_session,
    sessionmaker,
)

from core.error_handling import (
    ErrorCodes,
    ForbiddenError,
    NotFoundError,
    TravelError,
    ValidationError,
)


# === SQLAlchemy Base & Models (at module level) ===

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
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=_utcnow,
        onupdate=_utcnow, nullable=False
    )


class TripModel(Base):
    """Trip model representing a user's journey with route and media."""
    __tablename__ = "trips"
    id = Column(String, primary_key=True)
    user_id = Column(
        String, ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    route_json = Column(Text, nullable=False)
    route_format = Column(String, nullable=False)  # gpx, tcx, ktm, kml

    created_at = Column(DateTime, default=_utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=_utcnow,
        onupdate=_utcnow, nullable=False
    )


class MediaModel(Base):
    """Media file model with geotagging metadata."""
    __tablename__ = "media"
    id = Column(String, primary_key=True)
    trip_id = Column(
        String, ForeignKey("trips.id", ondelete="CASCADE"),
        nullable=True, index=True
    )
    user_id = Column(
        String, ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    file_path = Column(String, nullable=False)
    file_name = Column(String, nullable=False)
    media_type = Column(String, nullable=False)  # photo, video, gopro
    metadata_json = Column(Text, nullable=False)
    taken_at = Column(DateTime, nullable=False)
    coordinate_lat = Column(Float, nullable=True)
    coordinate_lng = Column(Float, nullable=True)
    altitude = Column(Float, nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=_utcnow,
        onupdate=_utcnow, nullable=False
    )


# Create indexes after model definitions
Index("ix_users_email", UserModel.email, unique=True)
Index("ix_users_username", UserModel.username, unique=True)
Index("ix_trips_user_id", TripModel.user_id)
Index("ix_media_trip_id", MediaModel.trip_id)
Index("ix_media_user_id", MediaModel.user_id)


# === Engine & Session Management ===

_engine = None
_session_factory = None
_session = None

SUPPORTED_ROUTE_FORMATS = ("gpx", "tcx", "kml", "ktm")


def _gen_id() -> str:
    """Generate a short UUID-like ID."""
    return str(uuid.uuid4())[:24]


def _get_db_path(database_url: str) -> str:
    """Get the database file path from the URL."""
    if database_url.startswith("sqlite:///"):
        return database_url.replace("sqlite:///", "")
    return ":memory:"


def _enable_sqlite_foreign_keys(dbapi_connection, connection_record) -> None:
    """SQLite requires PRAGMA foreign_keys=ON per connection."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


def init_db(
    database_url: str = "sqlite:///travel_website.db",
    reset: bool = False,
) -> None:
    """Initialize database connection and create tables if missing.

    Args:
        database_url: SQLAlchemy database URL.
                     Default: sqlite:///travel_website.db (file-based SQLite)
                     For production: postgresql://user:pass@host/dbname
        reset: when True, delete an existing SQLite file before creating
               tables (destructive; intended for tests/development only).

    Note:
    - Existing data is preserved by default: tables are created with
      ``IF NOT EXISTS``, so restarts are non-destructive.
    - Foreign keys are enforced on every SQLite SQLAlchemy connection.
    """
    global _engine, _session_factory, _session

    # Parse database URL to get file path
    db_path = _get_db_path(database_url)

    # Release any engine/session from a previous init (tests re-init).
    if _session is not None:
        try:
            _session.remove()
        except Exception:
            pass
    if _engine is not None:
        try:
            _engine.dispose()
        except Exception:
            pass

    # Destructive clean start is opt-in only
    if reset and database_url.startswith("sqlite:///") and db_path != ":memory:":
        if os.path.exists(db_path):
            os.remove(db_path)
            print(f"Removed existing DB: {db_path}")

    engine_kwargs: dict[str, Any] = {"echo": False}
    if database_url.startswith("sqlite"):
        engine_kwargs["connect_args"] = {"check_same_thread": False}

    _engine = create_engine(database_url, **engine_kwargs)
    if database_url.startswith("sqlite"):
        event.listen(_engine, "connect", _enable_sqlite_foreign_keys)

    _session_factory = sessionmaker(bind=_engine)
    _session = scoped_session(_session_factory)

    # Create tables using raw SQL for SQLite reliability
    try:
        _create_tables_raw(db_path)
        print(f"Database initialized: {database_url}")
    except Exception as e:
        print(f"Database initialization note: {e}")


def _create_tables_raw(db_path: str) -> None:
    """Create all tables using raw SQL for SQLite reliability."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Enable foreign keys
    cursor.execute("PRAGMA foreign_keys=ON")

    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id VARCHAR NOT NULL PRIMARY KEY,
            email VARCHAR NOT NULL,
            username VARCHAR NOT NULL UNIQUE,
            password_hash VARCHAR NOT NULL,
            display_name VARCHAR NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        )
    ''')

    # Create trips table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS trips (
            id VARCHAR NOT NULL PRIMARY KEY,
            user_id VARCHAR NOT NULL,
            name VARCHAR NOT NULL,
            description TEXT,
            route_json TEXT NOT NULL,
            route_format VARCHAR NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    ''')

    # Create media table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS media (
            id VARCHAR NOT NULL PRIMARY KEY,
            trip_id VARCHAR,
            user_id VARCHAR NOT NULL,
            file_path VARCHAR NOT NULL,
            file_name VARCHAR NOT NULL,
            media_type VARCHAR NOT NULL,
            metadata_json TEXT NOT NULL,
            taken_at DATETIME NOT NULL,
            coordinate_lat FLOAT,
            coordinate_lng FLOAT,
            altitude FLOAT,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL,
            FOREIGN KEY (trip_id) REFERENCES trips(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    ''')

    # Create indexes
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users (email)")
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_username ON users (username)")
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_trips_user_id ON trips (user_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_media_trip_id ON media (trip_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_media_user_id ON media (user_id)")

    conn.commit()
    conn.close()


# === Session Accessor ===

def get_session() -> Any:
    """Get current database session."""
    if _session is None:
        raise TravelError(
            code=ErrorCodes.INTERNAL_ERROR,
            message="Database not initialized. Call init_db() first.",
            status=500,
        )
    return _session


def remove_session() -> None:
    """Close the scoped session, returning its connection to the pool.

    Must be called after each request/unit of work; otherwise read-only
    transactions stay open and exhaust the connection pool.
    """
    global _session
    if _session is not None:
        _session.remove()


# === Repository Pattern ===

T = TypeVar("T")


class Repository(Generic[T]):
    """Generic repository for database operations.

    Modules should use this instead of direct SQLAlchemy queries.
    Enables future ORM replacement.
    """

    def __init__(self, model_class):
        self.model_class = model_class

    def get(self, id: str) -> Optional[T]:
        session = get_session()
        return session.get(self.model_class, id)

    def get_all(self) -> List[T]:
        session = get_session()
        return session.query(self.model_class).all()

    def create(self, **kwargs) -> T:
        # Generate id if not provided
        if "id" not in kwargs or kwargs["id"] is None:
            kwargs["id"] = str(uuid.uuid4())[:24]
        session = get_session()
        instance = self.model_class(**kwargs)
        session.add(instance)
        try:
            session.commit()
            session.refresh(instance)
            return instance
        except SQLAlchemyError:
            session.rollback()
            raise

    def update(self, instance: T, **kwargs) -> T:
        session = get_session()
        for key, value in kwargs.items():
            setattr(instance, key, value)
        try:
            session.commit()
            session.refresh(instance)
            return instance
        except SQLAlchemyError:
            session.rollback()
            raise

    def delete(self, instance: T) -> None:
        session = get_session()
        try:
            session.delete(instance)
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            raise

    def filter(self, **kwargs) -> List[T]:
        session = get_session()
        return session.query(self.model_class).filter_by(**kwargs).all()


# === Convenience Functions ===

def create_user(
    email: str,
    username: str,
    password_hash: str,
    display_name: str,
    user_id: Optional[str] = None,
) -> UserModel:
    """Create a new user.

    ``password_hash`` must already contain a bcrypt hash (see
    ``core.auth.hash_password``); hashing at the DB layer is not repeated
    here so internal callers/tests can pass a stored hash directly.
    """
    if not email or not username or not password_hash or not display_name:
        raise ValidationError("email, username, password_hash и display_name обязательны")
    repo = Repository(UserModel)
    kwargs: dict[str, Any] = {
        "email": email,
        "username": username,
        "password_hash": password_hash,
        "display_name": display_name,
    }
    if user_id is not None:
        kwargs["id"] = user_id
    return repo.create(**kwargs)


def get_user_by_id(user_id: str) -> Optional[UserModel]:
    repo = Repository(UserModel)
    return repo.get(user_id)


def get_user_by_username(username: str) -> Optional[UserModel]:
    repo = Repository(UserModel)
    matches = repo.filter(username=username)
    return matches[0] if matches else None


def get_user_by_email(email: str) -> Optional[UserModel]:
    repo = Repository(UserModel)
    matches = repo.filter(email=email)
    return matches[0] if matches else None


def create_trip(
    user_id: str,
    name: str,
    description: str,
    route_points: list,
    route_format: str = "gpx",
) -> TripModel:
    """Create a new trip.

    The owner must exist (foreign-key integrity) and the format/name must
    be non-empty.
    """
    if not name or not name.strip():
        raise ValidationError("Название поездки не может быть пустым", field="name")
    if route_format not in SUPPORTED_ROUTE_FORMATS:
        raise ValidationError(
            f"Неподдерживаемый формат маршрута: {route_format!r}", field="route_format"
        )
    if get_user_by_id(user_id) is None:
        raise NotFoundError("User", user_id)
    repo = Repository(TripModel)
    return repo.create(
        user_id=user_id, name=name, description=description,
        route_json=json.dumps(route_points, ensure_ascii=False), route_format=route_format
    )


def get_trip_by_id(trip_id: str) -> Optional[TripModel]:
    repo = Repository(TripModel)
    return repo.get(trip_id)


def get_trips_by_user(user_id: str, limit: int = 500, offset: int = 0) -> list[TripModel]:
    repo = Repository(TripModel)
    try:
        return (
            repo.session.query(TripModel)
            .filter_by(user_id=user_id)
            .order_by(TripModel.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
    except Exception:
        return repo.filter(user_id=user_id)


def create_media(
    trip_id: Optional[str],
    user_id: str,
    file_name: str,
    media_type: str,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    altitude: Optional[float] = None,
    taken_at: Optional[datetime] = None,
    file_path: Optional[str] = None,
) -> MediaModel:
    """Create a new media entry.

    The owner (and trip, when supplied) must exist; a trip can only be
    attached by its owner.
    """
    if not file_name or not media_type:
        raise ValidationError("file_name и media_type обязательны")
    if get_user_by_id(user_id) is None:
        raise NotFoundError("User", user_id)
    if trip_id is not None:
        trip = get_trip_by_id(trip_id)
        if trip is None:
            raise NotFoundError("Trip", trip_id)
        if trip.user_id != user_id:
            raise ForbiddenError("Нельзя привязать медиа к чужой поездке")
    repo = Repository(MediaModel)
    meta = {"lat": lat, "lng": lng, "altitude": altitude}
    return repo.create(
        trip_id=trip_id, user_id=user_id,
        file_name=file_name, media_type=media_type,
        file_path=file_path or f"/uploads/{file_name}",
        metadata_json=json.dumps(meta),
        taken_at=taken_at or _utcnow(),
        coordinate_lat=lat, coordinate_lng=lng, altitude=altitude,
    )


def get_media_by_id(media_id: str) -> Optional[MediaModel]:
    repo = Repository(MediaModel)
    return repo.get(media_id)


def update_media_coordinates(
    media_id: str,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    altitude: Optional[float] = None,
) -> Optional[MediaModel]:
    """Update media coordinates (sets both lat and lng together)."""
    media = get_media_by_id(media_id)
    if media is None:
        return None
    repo = Repository(MediaModel)
    meta = {}
    try:
        meta = json.loads(media.metadata_json) if media.metadata_json else {}
    except Exception:
        meta = {}
    meta["lat"] = lat
    meta["lng"] = lng
    meta["altitude"] = altitude
    return repo.update(
        media,
        coordinate_lat=lat,
        coordinate_lng=lng,
        altitude=altitude,
        metadata_json=json.dumps(meta),
    )


def clear_media_coordinates(media_id: str) -> Optional[MediaModel]:
    """Clear media coordinates (remove geotags)."""
    media = get_media_by_id(media_id)
    if media is None:
        return None
    repo = Repository(MediaModel)
    meta = {}
    try:
        meta = json.loads(media.metadata_json) if media.metadata_json else {}
    except Exception:
        meta = {}
    meta["lat"] = None
    meta["lng"] = None
    meta["altitude"] = None
    return repo.update(
        media,
        coordinate_lat=None,
        coordinate_lng=None,
        altitude=None,
        metadata_json=json.dumps(meta),
    )

def get_media_by_trip(trip_id: str, limit: int = 500, offset: int = 0) -> list[MediaModel]:
    repo = Repository(MediaModel)
    try:
        rows = repo.session.query(MediaModel).filter_by(trip_id=trip_id).offset(offset).limit(limit).all()
        return rows
    except Exception:
        return repo.filter(trip_id=trip_id)
