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
    # Profile extras (may be extended later)
    avatar_path = Column(String, nullable=True)
    home_lat = Column(Float, nullable=True)
    home_lng = Column(Float, nullable=True)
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



# Create indexes after model definitions
Index("ix_users_email", UserModel.email, unique=True)
Index("ix_users_username", UserModel.username, unique=True)
Index("ix_trips_user_id", TripModel.user_id)
Index("ix_media_trip_id", MediaModel.trip_id)
Index("ix_media_user_id", MediaModel.user_id)
Index("ix_trip_chat_trip_id", TripChatMessageModel.trip_id)
Index("ix_trip_chat_created_at", TripChatMessageModel.created_at)

Index("ix_general_chat_created_at", GeneralChatMessageModel.created_at)
Index("ix_trip_ratings_trip_id", TripRatingModel.trip_id)
Index("ix_trip_ratings_user_trip", TripRatingModel.user_id, TripRatingModel.trip_id, unique=True)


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
            avatar_path VARCHAR,
            home_lat FLOAT,
            home_lng FLOAT,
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
            cover_media_id VARCHAR,
            wall_size VARCHAR DEFAULT 'm',
            wall_opacity FLOAT DEFAULT 1.0,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    ''')
    for stmt in [
        "ALTER TABLE trips ADD COLUMN cover_media_id VARCHAR",
        "ALTER TABLE trips ADD COLUMN wall_size VARCHAR DEFAULT 'm'",
        "ALTER TABLE trips ADD COLUMN wall_opacity FLOAT DEFAULT 1.0",
        "ALTER TABLE trips ADD COLUMN wall_order FLOAT",
        "ALTER TABLE trips ADD COLUMN wall_w FLOAT",
        "ALTER TABLE trips ADD COLUMN wall_h FLOAT",
        "ALTER TABLE trips ADD COLUMN wall_x FLOAT",
        "ALTER TABLE trips ADD COLUMN wall_y FLOAT",
        "ALTER TABLE trips ADD COLUMN wall_bg VARCHAR",
    ]:
        try:
            cursor.execute(stmt)
        except Exception as e:
            # SQLite: "duplicate column name" is expected on existing DBs; others should be visible.
            if "duplicate column name" not in str(e).lower():
                import logging
                logging.getLogger(__name__).warning("Schema ALTER skipped/failed: %s (%s)", stmt, e)

    # Wall/layout entity (one-to-one per trip)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS trip_wall_items (
            trip_id VARCHAR NOT NULL PRIMARY KEY,
            cover_media_id VARCHAR,
            wall_size VARCHAR DEFAULT 'm',
            wall_opacity FLOAT DEFAULT 1.0,
            wall_order FLOAT,
            wall_w FLOAT,
            wall_h FLOAT,
            wall_x FLOAT,
            wall_y FLOAT,
            wall_bg VARCHAR,
            updated_at DATETIME NOT NULL,
            FOREIGN KEY (trip_id) REFERENCES trips(id) ON DELETE CASCADE
        )
    ''')
    # Backfill from legacy trip columns (idempotent)
    cursor.execute('''
        INSERT OR IGNORE INTO trip_wall_items (
            trip_id, cover_media_id, wall_size, wall_opacity, wall_order, wall_w, wall_h, wall_x, wall_y, wall_bg, updated_at
        )
        SELECT
            id, cover_media_id, COALESCE(wall_size, 'm'), COALESCE(wall_opacity, 1.0), wall_order, wall_w, wall_h, wall_x, wall_y, wall_bg,
            COALESCE(updated_at, CURRENT_TIMESTAMP)
        FROM trips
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

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS trip_chat_messages (
            id VARCHAR NOT NULL PRIMARY KEY,
            trip_id VARCHAR NOT NULL,
            user_id VARCHAR NOT NULL,
            text TEXT NOT NULL,
            created_at DATETIME NOT NULL,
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
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_trip_chat_trip_id ON trip_chat_messages (trip_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_trip_chat_created_at ON trip_chat_messages (created_at)")
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS trip_events ("
        "id VARCHAR NOT NULL PRIMARY KEY, "
        "trip_id VARCHAR NOT NULL, "
        "user_id VARCHAR NOT NULL, "
        "event_type VARCHAR NOT NULL, "
        "trip_name VARCHAR NOT NULL, "
        "message TEXT, "
        "created_at DATETIME NOT NULL, "
        "FOREIGN KEY (trip_id) REFERENCES trips(id) ON DELETE CASCADE, "
        "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)"
    )
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_trip_events_created_at ON trip_events (created_at)")
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS general_chat_messages ("
        "id VARCHAR NOT NULL PRIMARY KEY, "
        "user_id VARCHAR NOT NULL, "
        "text TEXT NOT NULL, "
        "created_at DATETIME NOT NULL, "
        "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)"
    )
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_general_chat_created_at ON general_chat_messages (created_at)")
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS trip_ratings ("
        "id VARCHAR NOT NULL PRIMARY KEY, "
        "trip_id VARCHAR NOT NULL, "
        "user_id VARCHAR NOT NULL, "
        "rating FLOAT NOT NULL, "
        "created_at DATETIME NOT NULL, "
        "FOREIGN KEY (trip_id) REFERENCES trips(id) ON DELETE CASCADE, "
        "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE, "
        "UNIQUE(user_id, trip_id))"
    )
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_trip_ratings_trip_id ON trip_ratings (trip_id)")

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


def list_users_with_home_location() -> list[UserModel]:
    session = get_session()
    from sqlalchemy import and_
    return session.query(UserModel).filter(and_(UserModel.home_lat.isnot(None), UserModel.home_lng.isnot(None))).all()


def update_user_profile(
    user_id: str,
    display_name: Optional[str] = None,
    home_lat: object = ...,  # sentinel
    home_lng: object = ...,
    avatar_path: Optional[str] = None,
) -> Optional[UserModel]:
    repo = Repository(UserModel)
    user = repo.get(user_id)
    if not user:
        return None
    kwargs = {}
    if display_name is not None:
        kwargs["display_name"] = display_name
    if home_lat is not ...:
        kwargs["home_lat"] = home_lat
    if home_lng is not ...:
        kwargs["home_lng"] = home_lng
    if avatar_path is not None:
        kwargs["avatar_path"] = avatar_path
    if not kwargs:
        return user
    return repo.update(user, **kwargs)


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
    session = get_session()
    return (
        session.query(TripModel)
        .filter_by(user_id=user_id)
        .order_by(TripModel.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )



def get_trip_wall_item(trip_id: str) -> Optional[TripWallItemModel]:
    return get_session().query(TripWallItemModel).filter_by(trip_id=trip_id).first()


def get_trip_wall_items(trip_ids: list[str]) -> dict[str, TripWallItemModel]:
    if not trip_ids:
        return {}
    rows = get_session().query(TripWallItemModel).filter(TripWallItemModel.trip_id.in_(trip_ids)).all()
    return {r.trip_id: r for r in rows}


def upsert_trip_wall_item(trip_id: str, **fields: Any) -> TripWallItemModel:
    session = get_session()
    item = session.query(TripWallItemModel).filter_by(trip_id=trip_id).first()
    if item is None:
        item = TripWallItemModel(trip_id=trip_id, updated_at=_utcnow())
        session.add(item)
    for k, v in fields.items():
        if hasattr(item, k):
            setattr(item, k, v)
    item.updated_at = _utcnow()
    session.commit()
    session.refresh(item)
    return item

def update_trip(
    trip_id: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    route_points: Optional[list] = None,
    route_format: Optional[str] = None,
    cover_media_id: Optional[str] = ...,  # type: ignore[assignment]
    wall_size: Optional[str] = None,
    wall_opacity: Optional[float] = None,
    wall_order: Optional[float] = ...,  # type: ignore[assignment]
    wall_w: Optional[float] = ...,  # type: ignore[assignment]
    wall_h: Optional[float] = ...,  # type: ignore[assignment]
    wall_x: Optional[float] = ...,  # type: ignore[assignment]
    wall_y: Optional[float] = ...,  # type: ignore[assignment]
    wall_bg: Optional[str] = ...,  # type: ignore[assignment]
) -> Optional[TripModel]:
    trip = get_trip_by_id(trip_id)
    if trip is None:
        return None
    repo = Repository(TripModel)
    updates: dict[str, Any] = {}
    if name is not None:
        if not name.strip():
            raise ValidationError("Название поездки не может быть пустым", field="name")
        updates["name"] = name
    if description is not None:
        updates["description"] = description
    if route_format is not None:
        if route_format not in SUPPORTED_ROUTE_FORMATS:
            raise ValidationError(f"Неподдерживаемый формат маршрута: {route_format!r}", field="route_format")
        updates["route_format"] = route_format
    if route_points is not None:
        updates["route_json"] = json.dumps(route_points, ensure_ascii=False)
    wall_updates: dict[str, Any] = {}
    if wall_size is not None:
        if wall_size not in ("s", "m", "l"):
            raise ValidationError("wall_size должен быть s, m или l", field="wall_size")
        wall_updates["wall_size"] = wall_size
    if wall_opacity is not None:
        if not (0.05 <= float(wall_opacity) <= 1.0):
            raise ValidationError("wall_opacity должен быть от 0.05 до 1.0", field="wall_opacity")
        wall_updates["wall_opacity"] = float(wall_opacity)
    if wall_order is not ...:  # type: ignore[comparison-overlap]
        wall_updates["wall_order"] = wall_order
    if wall_w is not ...:  # type: ignore[comparison-overlap]
        if wall_w is not None and not (1 <= float(wall_w) <= 2000):
            raise ValidationError("wall_w должен быть от 1 до 2000", field="wall_w")
        wall_updates["wall_w"] = float(wall_w) if wall_w is not None else None
    if wall_h is not ...:  # type: ignore[comparison-overlap]
        if wall_h is not None and not (1 <= float(wall_h) <= 1200):
            raise ValidationError("wall_h должен быть от 1 до 1200", field="wall_h")
        wall_updates["wall_h"] = float(wall_h) if wall_h is not None else None
    if wall_x is not ...:  # type: ignore[comparison-overlap]
        wall_updates["wall_x"] = float(wall_x) if wall_x is not None else None
    if wall_y is not ...:  # type: ignore[comparison-overlap]
        wall_updates["wall_y"] = float(wall_y) if wall_y is not None else None
    if wall_bg is not ...:  # type: ignore[comparison-overlap]
        wall_updates["wall_bg"] = wall_bg
    if cover_media_id is not ...:  # type: ignore[comparison-overlap]
        wall_updates["cover_media_id"] = cover_media_id

    if wall_updates:
        upsert_trip_wall_item(trip_id, **wall_updates)

    if not updates and not wall_updates:
        return trip
    if updates:
        return repo.update(trip, **updates)
    session = get_session()
    session.refresh(trip)
    return trip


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
        file_path=file_path or f"uploads/{file_name}",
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
    session = get_session()
    return (
        session.query(MediaModel)
        .filter_by(trip_id=trip_id)
        .order_by(MediaModel.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


def create_trip_chat_message(trip_id: str, user_id: str, text: str) -> TripChatMessageModel:
    if not text or not text.strip():
        raise ValidationError("Текст сообщения не может быть пустым", field="text")
    repo = Repository(TripChatMessageModel)
    return repo.create(trip_id=trip_id, user_id=user_id, text=text.strip()[:5000])


def list_trip_chat_messages(trip_id: str, limit: int = 100, offset: int = 0) -> list[TripChatMessageModel]:
    session = get_session()
    limit = max(1, min(int(limit), 200))
    offset = max(0, int(offset))
    # fetch latest messages, then return in chronological order
    rows = (
        session.query(TripChatMessageModel)
        .filter_by(trip_id=trip_id)
        .order_by(TripChatMessageModel.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    rows.reverse()
    return rows

def create_trip_event(trip_id: str, user_id: str, event_type: str, trip_name: str, message: str | None = None) -> TripEventModel:
    repo = Repository(TripEventModel)
    return repo.create(
        trip_id=trip_id,
        user_id=user_id,
        event_type=event_type,
        trip_name=trip_name,
        message=(message or "")[:500] or None,
    )


def list_trip_events(limit: int = 50, q: str | None = None) -> list[TripEventModel]:
    session = get_session()
    limit = max(1, min(int(limit), 200))
    query = session.query(TripEventModel)
    if q and q.strip():
        like = f"%{q.strip()}%"
        from sqlalchemy import or_
        query = query.filter(or_(TripEventModel.trip_name.ilike(like), TripEventModel.message.ilike(like), TripEventModel.event_type.ilike(like)))
    return query.order_by(TripEventModel.created_at.desc()).limit(limit).all()

def create_general_chat_message(user_id: str, text: str) -> GeneralChatMessageModel:
    if not text or not text.strip():
        raise ValidationError("Текст сообщения не может быть пустым", field="text")
    repo = Repository(GeneralChatMessageModel)
    return repo.create(user_id=user_id, text=text.strip()[:5000])


def list_general_chat_messages(limit: int = 100, offset: int = 0) -> list[GeneralChatMessageModel]:
    session = get_session()
    limit = max(1, min(int(limit), 200))
    offset = max(0, int(offset))
    rows = (
        session.query(GeneralChatMessageModel)
        .order_by(GeneralChatMessageModel.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    rows.reverse()
    return rows

def upsert_trip_rating(trip_id: str, user_id: str, rating: float) -> TripRatingModel:
    """Create or update a user's rating for a trip (one rating per user/trip)."""
    allowed = {1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0}
    if rating not in allowed:
        raise ValidationError("Рейтинг должен быть от 1 до 5 с шагом 0.5", field="rating")
    session = get_session()
    existing = session.query(TripRatingModel).filter_by(trip_id=trip_id, user_id=user_id).first()
    if existing:
        try:
            existing.rating = rating
            session.commit()
            session.refresh(existing)
            return existing
        except SQLAlchemyError:
            session.rollback()
            raise
    repo = Repository(TripRatingModel)
    try:
        return repo.create(trip_id=trip_id, user_id=user_id, rating=rating)
    except IntegrityError:
        session.rollback()
        # Race: another request inserted first — update instead.
        existing = session.query(TripRatingModel).filter_by(trip_id=trip_id, user_id=user_id).first()
        if existing is None:
            raise
        try:
            existing.rating = rating
            session.commit()
            session.refresh(existing)
            return existing
        except SQLAlchemyError:
            session.rollback()
            raise


def get_trip_rating_summary(trip_id: str, user_id: str | None = None) -> dict:
    session = get_session()
    from sqlalchemy import func
    row = session.query(func.avg(TripRatingModel.rating), func.count(TripRatingModel.id)).filter_by(trip_id=trip_id).first()
    avg = float(row[0]) if row and row[0] is not None else None
    count = int(row[1]) if row else 0
    my = None
    if user_id:
        mine = session.query(TripRatingModel).filter_by(trip_id=trip_id, user_id=user_id).first()
        if mine:
            my = float(mine.rating)
    return {"avg_rating": avg, "ratings_count": count, "my_rating": my}


def list_top_trips(limit: int = 20) -> list[dict]:
    session = get_session()
    from sqlalchemy import func
    rows = (
        session.query(
            TripModel,
            func.avg(TripRatingModel.rating).label("avg_rating"),
            func.count(TripRatingModel.id).label("ratings_count"),
        )
        .join(TripRatingModel, TripRatingModel.trip_id == TripModel.id)
        .group_by(TripModel.id)
        .order_by(func.avg(TripRatingModel.rating).desc(), func.count(TripRatingModel.id).desc(), TripModel.created_at.desc())
        .limit(max(1, min(int(limit), 100)))
        .all()
    )
    result = []
    for trip, avg_rating, ratings_count in rows:
        result.append({
            "id": trip.id,
            "name": trip.name,
            "user_id": trip.user_id,
            "avg_rating": float(avg_rating) if avg_rating is not None else None,
            "ratings_count": int(ratings_count),
        })
    return result
