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


class TripExpenseParticipantModel(Base):
    """Expense participant within a trip (can be non-registered person)."""
    __tablename__ = "trip_expense_participants"
    id = Column(String, primary_key=True)
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String, nullable=False)
    user_id = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)


class TripExpenseModel(Base):
    """A shared expense in a trip."""
    __tablename__ = "trip_expenses"
    id = Column(String, primary_key=True)
    trip_id = Column(String, ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True)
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

Index("ix_trip_expense_participants_trip_id", TripExpenseParticipantModel.trip_id)
Index("ix_trip_expenses_trip_id", TripExpenseModel.trip_id)
Index("ix_trip_expense_shares_expense_id", TripExpenseShareModel.expense_id)
Index("ix_trip_expense_shares_participant_id", TripExpenseShareModel.participant_id)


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


def init_engine(database_url: str = "sqlite:///travel_website.db") -> None:
    """Initialize engine/session without schema migrations."""
    global _engine, _session_factory
    if database_url.startswith("sqlite"):
        _engine = create_engine(database_url, connect_args={"check_same_thread": False}, poolclass=NullPool)
    else:
        _engine = create_engine(database_url, poolclass=QueuePool, pool_size=5, max_overflow=10, pool_pre_ping=True)
    _session_factory = sessionmaker(bind=_engine)


def init_db(
    database_url: str = "sqlite:///travel_website.db",
    reset: bool = False,
) -> None:
    """Initialize DB engine/session and bootstrap schema (legacy/dev path).

    Canonical schema changes MUST go through Alembic migrations
    (``alembic upgrade head``). Runtime bootstrap is for local dev/tests and is
    gated by TRAVEL_AUTO_INIT_DB in app startup.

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
    global _engine, _session_factory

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
            original_route_json TEXT,
            route_format VARCHAR NOT NULL,
            route_distance_km REAL,
            visibility TEXT NOT NULL DEFAULT 'private',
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
        "ALTER TABLE trips ADD COLUMN original_route_json TEXT",
        "ALTER TABLE trips ADD COLUMN route_distance_km REAL",
        "ALTER TABLE trips ADD COLUMN visibility TEXT NOT NULL DEFAULT 'private'",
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

    cursor.execute(
        "CREATE TABLE IF NOT EXISTS trip_expense_participants ("
        "id VARCHAR NOT NULL PRIMARY KEY, "
        "trip_id VARCHAR NOT NULL, "
        "name VARCHAR NOT NULL, "
        "user_id VARCHAR, "
        "created_at DATETIME NOT NULL, "
        "FOREIGN KEY (trip_id) REFERENCES trips(id) ON DELETE CASCADE, "
        "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL)"
    )
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_trip_expense_participants_trip_id ON trip_expense_participants (trip_id)")
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS trip_expenses ("
        "id VARCHAR NOT NULL PRIMARY KEY, "
        "trip_id VARCHAR NOT NULL, "
        "title VARCHAR NOT NULL, "
        "amount FLOAT NOT NULL, "
        "currency VARCHAR NOT NULL DEFAULT 'RUB', "
        "paid_by_participant_id VARCHAR, "
        "created_by VARCHAR, "
        "created_at DATETIME NOT NULL, "
        "FOREIGN KEY (trip_id) REFERENCES trips(id) ON DELETE CASCADE, "
        "FOREIGN KEY (paid_by_participant_id) REFERENCES trip_expense_participants(id) ON DELETE SET NULL, "
        "FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL)"
    )
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_trip_expenses_trip_id ON trip_expenses (trip_id)")
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS trip_expense_shares ("
        "id VARCHAR NOT NULL PRIMARY KEY, "
        "expense_id VARCHAR NOT NULL, "
        "participant_id VARCHAR NOT NULL, "
        "share_amount FLOAT NOT NULL, "
        "FOREIGN KEY (expense_id) REFERENCES trip_expenses(id) ON DELETE CASCADE, "
        "FOREIGN KEY (participant_id) REFERENCES trip_expense_participants(id) ON DELETE CASCADE)"
    )
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_trip_expense_shares_expense_id ON trip_expense_shares (expense_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_trip_expense_shares_participant_id ON trip_expense_shares (participant_id)")

    conn.commit()
    conn.close()


# === Session helpers ===

import weakref
from contextlib import contextmanager

@contextmanager
def _managed_session(db: Session | None = None):
    """Borrow request session or create an owned session.

    Owned sessions auto-commit on success. Request-scoped sessions flush on
    success (request lifecycle owns final commit/rollback).
    """
    if db is not None:
        try:
            yield db
            db.flush()
        except Exception:
            db.rollback()
            raise
        return
    session = SessionLocal()
    session.expire_on_commit = False
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _commit(db: Session | None, session: Session) -> None:
    # Compat shim during migration: explicit flush for callers that still call it.
    session.flush()


def SessionLocal() -> Session:
    """Create a raw DB session (caller must close)."""
    if _session_factory is None:
        raise TravelError(code=ErrorCodes.INTERNAL_ERROR, message="Database not initialized. Call init_db() first.", status=500)
    return _session_factory()


def get_session() -> Session:
    """Compat helper for scripts/tests. Prefer get_db()/SessionLocal()."""
    return SessionLocal()


def remove_session() -> None:
    """No-op compat (scoped sessions removed)."""
    return None


def get_db():
    """FastAPI dependency: request-scoped session (P0 #2 migration path)."""
    if _session_factory is None:
        raise TravelError(
            code=ErrorCodes.INTERNAL_ERROR,
            message="Database not initialized. Call init_db() first.",
            status=500,
        )
    db = _session_factory()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()



# === Repository Pattern ===

T = TypeVar("T")


def _haversine_km(lat1, lon1, lat2, lon2):
    from math import radians, sin, cos, asin, sqrt
    r = 6371.0
    dlat = radians(lat2-lat1)
    dlon = radians(lon2-lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1))*cos(radians(lat2))*sin(dlon/2)**2
    return 2*r*asin(sqrt(a))

def _compute_route_distance_km(route_points: list | None) -> float | None:
    if not route_points or len(route_points) < 2:
        return 0.0 if route_points else None
    dist = 0.0
    prev = None
    for p in route_points:
        try:
            lat = float(p.get('lat')); lng = float(p.get('lng'))
        except Exception:
            continue
        if prev is not None:
            try:
                dist += _haversine_km(prev[0], prev[1], lat, lng)
            except Exception:
                pass
        prev = (lat, lng)
    return round(dist, 3)
# === Convenience Functions ===

def create_user(
    email: str,
    username: str,
    password_hash: str,
    display_name: str,
    user_id: Optional[str] = None,
    db: Session | None = None,
) -> UserModel:
    """Create a new user.

    ``password_hash`` must already contain a bcrypt hash (see
    ``core.auth.hash_password``); hashing at the DB layer is not repeated
    here so internal callers/tests can pass a stored hash directly.
    """
    if not email or not username or not password_hash or not display_name:
        raise ValidationError("email, username, password_hash и display_name обязательны")
    kwargs: dict[str, Any] = {
        "email": email,
        "username": username,
        "password_hash": password_hash,
        "display_name": display_name,
    }
    if user_id is not None:
        kwargs["id"] = user_id
    if db is not None:
        session = db
        obj = UserModel(id=kwargs.get("id", str(uuid.uuid4())), **{k:v for k,v in kwargs.items() if k!='id'})
        session.add(obj)
        session.flush()
        return obj
    session = SessionLocal()
    try:
        obj = UserModel(id=kwargs.get("id", str(uuid.uuid4())), **{k:v for k,v in kwargs.items() if k!='id'})
        session.add(obj)
        session.commit()
        session.refresh(obj)
        session.expunge(obj)
        return obj
    finally:
        session.close()


def get_user_by_id(user_id: str, db: Session | None = None) -> Optional[UserModel]:
    if db is not None:
        return db.query(UserModel).filter_by(id=user_id).first()
    session = SessionLocal()
    try:
        return session.query(UserModel).filter_by(id=user_id).first()
    finally:
        session.close()


def get_user_by_username(username: str, db: Session | None = None) -> Optional[UserModel]:
    if db is not None:
        return db.query(UserModel).filter_by(username=username).first()
    session = SessionLocal()
    try:
        return session.query(UserModel).filter_by(username=username).first()
    finally:
        session.close()


def get_user_by_email(email: str, db: Session | None = None) -> Optional[UserModel]:
    if db is not None:
        return db.query(UserModel).filter_by(email=email).first()
    session = SessionLocal()
    try:
        return session.query(UserModel).filter_by(email=email).first()
    finally:
        session.close()


def list_users_with_home_location(db: Session | None = None) -> list[UserModel]:
    with _managed_session(db) as session:
        from sqlalchemy import and_
        return session.query(UserModel).filter(and_(UserModel.home_lat.isnot(None), UserModel.home_lng.isnot(None))).all()


def update_user_profile(
    user_id: str,
    display_name: Optional[str] = None,
    home_lat: object = ...,  # sentinel
    home_lng: object = ...,
    avatar_path: Optional[str] = None,
    db: Session | None = None,
) -> Optional[UserModel]:
    with _managed_session(db) as session:
        user = session.query(UserModel).filter_by(id=user_id).first() if db is not None else get_user_by_id(user_id)
        if not user:
            return None
        changed = False
        if display_name is not None:
            user.display_name = display_name; changed = True
        if home_lat is not ...:
            user.home_lat = home_lat; changed = True
        if home_lng is not ...:
            user.home_lng = home_lng; changed = True
        if avatar_path is not None:
            user.avatar_path = avatar_path; changed = True
        if not changed:
            return user
        user.updated_at = _utcnow()
        session.add(user)
        _commit(db, session)
        if db is None:
            session.refresh(user)
        return user


def create_trip(
    user_id: str,
    name: str,
    description: str,
    route_points: list,
    route_format: str = "gpx",
    db: Session | None = None,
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
    if get_user_by_id(user_id, db=db) is None:
        raise NotFoundError("User", user_id)
    route_json = json.dumps(route_points, ensure_ascii=False)
    route_distance_km = _compute_route_distance_km(route_points)
    with _managed_session(db) as session:
        trip = TripModel(id=str(uuid.uuid4()), user_id=user_id, name=name, description=description, route_json=route_json, original_route_json=route_json, route_format=route_format, route_distance_km=route_distance_km, created_at=_utcnow(), updated_at=_utcnow())
        session.add(trip)
        _commit(db, session)
        if db is None:
            session.refresh(trip)
        return trip


def get_trip_by_id(trip_id: str, db: Session | None = None) -> Optional[TripModel]:
    if db is not None:
        return db.query(TripModel).filter_by(id=trip_id).first()
    session = SessionLocal()
    try:
        return session.query(TripModel).filter_by(id=trip_id).first()
    finally:
        session.close()


def get_trips_by_user(user_id: str, limit: int = 500, offset: int = 0, db: Session | None = None) -> list[TripModel]:
    with _managed_session(db) as session:
        return (
            session.query(TripModel)
            .filter_by(user_id=user_id)
            .order_by(TripModel.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )



def get_trip_wall_item(trip_id: str, db: Session | None = None) -> Optional[TripWallItemModel]:
    with _managed_session(db) as session:
        return session.query(TripWallItemModel).filter_by(trip_id=trip_id).first()


def get_trip_wall_items(trip_ids: list[str], db: Session | None = None) -> dict[str, TripWallItemModel]:
    if not trip_ids:
        return {}
    with _managed_session(db) as session:
        rows = session.query(TripWallItemModel).filter(TripWallItemModel.trip_id.in_(trip_ids)).all()
        return {r.trip_id: r for r in rows}


def upsert_trip_wall_item(trip_id: str, *, commit: bool = True, db: Session | None = None, **fields: Any) -> TripWallItemModel:
    with _managed_session(db) as session:
        item = session.query(TripWallItemModel).filter_by(trip_id=trip_id).first()
        if item is None:
            item = TripWallItemModel(trip_id=trip_id, updated_at=_utcnow())
            session.add(item)
        for k, v in fields.items():
            if hasattr(item, k):
                setattr(item, k, v)
        item.updated_at = _utcnow()
        if commit:
            session.commit()
            session.refresh(item)
        else:
            session.flush()
        return item


def upsert_trip_wall_items_batch(items: list[dict[str, Any]], db: Session | None = None) -> list[TripWallItemModel]:
    """Upsert multiple wall items atomically (single commit)."""
    with _managed_session(db) as session:
        result: list[TripWallItemModel] = []
        try:
            for item in items:
                trip_id = str(item["trip_id"])
                fields = {k: v for k, v in item.items() if k != "trip_id"}
                result.append(upsert_trip_wall_item(trip_id, commit=False, db=session, **fields))
            _commit(db, session)
            if db is None:
                for r in result:
                    session.refresh(r)
            return result
        except Exception:
            if db is None:
                session.rollback()
            raise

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
    visibility: Optional[str] = None,
    db: Session | None = None,
) -> Optional[TripModel]:
    trip = get_trip_by_id(trip_id, db=db)
    if trip is None:
        return None
    with _managed_session(db) as session:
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
        if visibility is not None:
            if visibility not in {"private", "public"}:
                raise ValidationError(f"Недопустимое значение visibility: {visibility}")
            updates["visibility"] = visibility
        if route_points is not None:
            # Preserve original imported route once (safety net against destructive edits).
            if not getattr(trip, "original_route_json", None):
                updates["original_route_json"] = trip.route_json
            updates["route_json"] = json.dumps(route_points, ensure_ascii=False)
            updates["route_distance_km"] = _compute_route_distance_km(route_points)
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
            upsert_trip_wall_item(trip_id, db=session, commit=False, **wall_updates)

        if not updates and not wall_updates:
            return trip
        if updates:
            for k, v in updates.items():
                setattr(trip, k, v)
            trip.updated_at = _utcnow()
            session.add(trip)
            _commit(db, session)
            if db is None:
                session.refresh(trip)
            return trip
        _commit(db, session)
        if db is None:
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
    db: Session | None = None,
) -> MediaModel:
    """Create a new media entry.

    The owner (and trip, when supplied) must exist; a trip can only be
    attached by its owner.
    """
    if not file_name or not media_type:
        raise ValidationError("file_name и media_type обязательны")
    if get_user_by_id(user_id, db=db) is None:
        raise NotFoundError("User", user_id)
    if trip_id is not None:
        trip = get_trip_by_id(trip_id, db=db)
        if trip is None:
            raise NotFoundError("Trip", trip_id)
        if trip.user_id != user_id:
            raise ForbiddenError("Нельзя привязать медиа к чужой поездке")
    with _managed_session(db) as session:
        meta = {"lat": lat, "lng": lng, "altitude": altitude}
        media = MediaModel(
            id=str(uuid.uuid4()), trip_id=trip_id, user_id=user_id,
            file_name=file_name, media_type=media_type,
            file_path=file_path or f"uploads/{file_name}",
            metadata_json=json.dumps(meta),
            taken_at=taken_at or _utcnow(),
            coordinate_lat=lat, coordinate_lng=lng, altitude=altitude,
            created_at=_utcnow(), updated_at=_utcnow(),
        )
        session.add(media)
        _commit(db, session)
        if db is None:
            session.refresh(media)
        return media


def get_media_by_id(media_id: str, db: Session | None = None) -> Optional[MediaModel]:
    if db is not None:
        return db.query(MediaModel).filter_by(id=media_id).first()
    session = SessionLocal()
    try:
        return session.query(MediaModel).filter_by(id=media_id).first()
    finally:
        session.close()


def update_media_coordinates(
    media_id: str,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    altitude: Optional[float] = None,
    db: Session | None = None,
) -> Optional[MediaModel]:
    """Update media coordinates (sets both lat and lng together)."""
    with _managed_session(db) as session:
        media = session.query(MediaModel).filter_by(id=media_id).first() if db is not None else get_media_by_id(media_id)
        if media is None:
            return None
        meta = {}
        try:
            meta = json.loads(media.metadata_json) if media.metadata_json else {}
        except Exception:
            meta = {}
        meta["lat"] = lat
        meta["lng"] = lng
        meta["altitude"] = altitude
        media.coordinate_lat = lat
        media.coordinate_lng = lng
        media.altitude = altitude
        media.metadata_json = json.dumps(meta)
        media.updated_at = _utcnow()
        session.add(media)
        _commit(db, session)
        if db is None:
            session.refresh(media)
        return media


def clear_media_coordinates(media_id: str, db: Session | None = None) -> Optional[MediaModel]:
    """Clear media coordinates (remove geotags)."""
    with _managed_session(db) as session:
        media = session.query(MediaModel).filter_by(id=media_id).first() if db is not None else get_media_by_id(media_id)
        if media is None:
            return None
        meta = {}
        try:
            meta = json.loads(media.metadata_json) if media.metadata_json else {}
        except Exception:
            meta = {}
        meta["lat"] = None
        meta["lng"] = None
        meta["altitude"] = None
        media.coordinate_lat = None
        media.coordinate_lng = None
        media.altitude = None
        media.metadata_json = json.dumps(meta)
        media.updated_at = _utcnow()
        session.add(media)
        _commit(db, session)
        if db is None:
            session.refresh(media)
        return media

def get_media_by_trip(trip_id: str, limit: int = 500, offset: int = 0, db: Session | None = None) -> list[MediaModel]:
    with _managed_session(db) as session:
        return (
            session.query(MediaModel)
            .filter_by(trip_id=trip_id)
            .order_by(MediaModel.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )


def create_trip_chat_message(trip_id: str, user_id: str, text: str, db: Session | None = None) -> TripChatMessageModel:
    if not text or not text.strip():
        raise ValidationError("Текст сообщения не может быть пустым", field="text")
    with _managed_session(db) as session:
        msg = TripChatMessageModel(id=str(uuid.uuid4()), trip_id=trip_id, user_id=user_id, text=text.strip()[:5000], created_at=_utcnow())
        session.add(msg)
        _commit(db, session)
        if db is None:
            session.refresh(msg)
        return msg


def list_trip_chat_messages(trip_id: str, limit: int = 100, offset: int = 0, db: Session | None = None) -> list[TripChatMessageModel]:
    with _managed_session(db) as session:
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

def create_trip_event(trip_id: str, user_id: str, event_type: str, trip_name: str, message: str | None = None, db: Session | None = None) -> TripEventModel:
    with _managed_session(db) as session:
        ev = TripEventModel(id=str(uuid.uuid4()), trip_id=trip_id, user_id=user_id, event_type=event_type, trip_name=trip_name, message=(message or "")[:500] or None, created_at=_utcnow())
        session.add(ev)
        _commit(db, session)
        if db is None:
            session.refresh(ev)
        return ev


def list_trip_events(limit: int = 50, q: str | None = None, db: Session | None = None) -> list[TripEventModel]:
    with _managed_session(db) as session:
        limit = max(1, min(int(limit), 200))
        query = session.query(TripEventModel)
        if q and q.strip():
            like = f"%{q.strip()}%"
            from sqlalchemy import or_
            query = query.filter(or_(TripEventModel.trip_name.ilike(like), TripEventModel.message.ilike(like), TripEventModel.event_type.ilike(like)))
        return query.order_by(TripEventModel.created_at.desc()).limit(limit).all()

def create_general_chat_message(user_id: str, text: str, db: Session | None = None) -> GeneralChatMessageModel:
    if not text or not text.strip():
        raise ValidationError("Текст сообщения не может быть пустым", field="text")
    with _managed_session(db) as session:
        msg = GeneralChatMessageModel(id=str(uuid.uuid4()), user_id=user_id, text=text.strip()[:5000], created_at=_utcnow())
        session.add(msg)
        _commit(db, session)
        if db is None:
            session.refresh(msg)
        return msg


def list_general_chat_messages(limit: int = 100, offset: int = 0, db: Session | None = None) -> list[GeneralChatMessageModel]:
    with _managed_session(db) as session:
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

def upsert_trip_rating(trip_id: str, user_id: str, rating: float, db: Session | None = None) -> TripRatingModel:
    """Create or update a user's rating for a trip (one rating per user/trip)."""
    allowed = {1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0}
    if rating not in allowed:
        raise ValidationError("Рейтинг должен быть от 1 до 5 с шагом 0.5", field="rating")
    with _managed_session(db) as session:
        existing = session.query(TripRatingModel).filter_by(trip_id=trip_id, user_id=user_id).first()
        if existing:
            try:
                existing.rating = rating
                _commit(db, session)
                if db is None:
                    session.refresh(existing)
                return existing
            except SQLAlchemyError:
                if db is None:
                    session.rollback()
                raise
        obj = TripRatingModel(id=str(uuid.uuid4()), trip_id=trip_id, user_id=user_id, rating=rating, created_at=_utcnow())
        try:
            session.add(obj)
            _commit(db, session)
            if db is None:
                session.refresh(obj)
            return obj
        except IntegrityError:
            if db is None:
                session.rollback()
            else:
                session.rollback()
            # Race: another request inserted first — update instead.
            existing = session.query(TripRatingModel).filter_by(trip_id=trip_id, user_id=user_id).first()
            if existing is None:
                raise
            existing.rating = rating
            _commit(db, session)
            if db is None:
                session.refresh(existing)
            return existing


def get_trip_rating_summary(trip_id: str, user_id: str | None = None, db: Session | None = None) -> dict:
    with _managed_session(db) as session:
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


def list_top_trips(limit: int = 20, db: Session | None = None, current_user_id: str | None = None) -> list[dict]:
    with _managed_session(db) as session:
        from sqlalchemy import func, or_
        q = (
            session.query(
                TripModel,
                func.avg(TripRatingModel.rating).label("avg_rating"),
                func.count(TripRatingModel.id).label("ratings_count"),
            )
            .join(TripRatingModel, TripRatingModel.trip_id == TripModel.id)
        )
        if current_user_id:
            q = q.filter(or_(TripModel.user_id == current_user_id, TripModel.visibility == "public"))
        else:
            q = q.filter(TripModel.visibility == "public")
        rows = (
            q.group_by(TripModel.id)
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



def list_trip_expense_participants(trip_id: str, db: Session | None = None) -> list[TripExpenseParticipantModel]:
    if db is not None:
        return db.query(TripExpenseParticipantModel).filter_by(trip_id=trip_id).order_by(TripExpenseParticipantModel.created_at.asc()).all()
    session = SessionLocal()
    try:
        return session.query(TripExpenseParticipantModel).filter_by(trip_id=trip_id).order_by(TripExpenseParticipantModel.created_at.asc()).all()
    finally:
        session.close()


def add_trip_expense_participant(trip_id: str, name: str, user_id: str | None = None, db: Session | None = None) -> TripExpenseParticipantModel:
    with _managed_session(db) as session:
        name = (name or "").strip()
        if not name:
            raise ValidationError("Имя участника не может быть пустым", field="name")
        existing = session.query(TripExpenseParticipantModel).filter_by(trip_id=trip_id).all()
        if any((p.name or "").strip().lower() == name.lower() for p in existing):
            raise ValidationError("Участник с таким именем уже есть", field="name")
        p = TripExpenseParticipantModel(id=str(uuid.uuid4()), trip_id=trip_id, name=name, user_id=user_id, created_at=_utcnow())
        session.add(p)
        _commit(db, session)
        if db is None:
            session.refresh(p)
        else:
            session.flush()
        return p


def delete_trip_expense_participant(trip_id: str, participant_id: str, db: Session | None = None) -> None:
    with _managed_session(db) as session:
        p = session.query(TripExpenseParticipantModel).filter_by(trip_id=trip_id, id=participant_id).first()
        if p is None:
            raise NotFoundError("Participant", participant_id)
        # block delete if used
        used = session.query(TripExpenseModel).filter_by(trip_id=trip_id, paid_by_participant_id=participant_id).first()
        if not used:
            used = session.query(TripExpenseShareModel).filter_by(participant_id=participant_id).first()
        if used:
            raise ValidationError("Нельзя удалить участника: он используется в расходах", field="participant_id")
        session.delete(p)
        _commit(db, session)


def list_trip_expenses(trip_id: str, db: Session | None = None) -> list[dict]:
    with _managed_session(db) as session:
        expenses = session.query(TripExpenseModel).filter_by(trip_id=trip_id).order_by(TripExpenseModel.created_at.desc()).all()
        result = []
        for e in expenses:
            shares = session.query(TripExpenseShareModel).filter_by(expense_id=e.id).all()
            result.append({
                "id": e.id,
                "trip_id": e.trip_id,
                "title": e.title,
                "amount": float(e.amount),
                "currency": e.currency or "RUB",
                "paid_by_participant_id": e.paid_by_participant_id,
                "created_by": e.created_by,
                "created_at": e.created_at,
                "shares": [{"participant_id": s.participant_id, "share_amount": float(s.share_amount)} for s in shares],
            })
        return result


def create_trip_expense(
    *,
    trip_id: str,
    title: str,
    amount: float,
    currency: str,
    paid_by_participant_id: str,
    participant_ids: list[str],
    created_by: str | None,
    db: Session | None = None,
) -> dict:
    with _managed_session(db) as session:
        title = (title or "").strip()
        if not title:
            raise ValidationError("Название расхода не может быть пустым", field="title")
        if amount is None or float(amount) <= 0:
            raise ValidationError("Сумма должна быть больше 0", field="amount")
        currency = (currency or "RUB").strip().upper() or "RUB"
        if len(currency) > 8:
            raise ValidationError("Некорректная валюта", field="currency")
        participants = session.query(TripExpenseParticipantModel).filter_by(trip_id=trip_id).all()
        ids = {p.id for p in participants}
        if paid_by_participant_id not in ids:
            raise ValidationError("Плательщик не найден среди участников поездки", field="paid_by_participant_id")
        clean_ids = []
        seen = set()
        for pid in participant_ids or []:
            if pid in ids and pid not in seen:
                clean_ids.append(pid); seen.add(pid)
        if not clean_ids:
            raise ValidationError("Нужно выбрать хотя бы одного участника для разделения", field="participant_ids")
        share = round(float(amount) / len(clean_ids), 2)
        # adjust last to keep sum exact
        shares = [share for _ in clean_ids]
        diff = round(float(amount) - sum(shares), 2)
        shares[-1] = round(shares[-1] + diff, 2)

        expense = TripExpenseModel(
            id=str(uuid.uuid4()), trip_id=trip_id, title=title, amount=float(amount), currency=currency,
            paid_by_participant_id=paid_by_participant_id, created_by=created_by, created_at=_utcnow(),
        )
        session.add(expense)
        session.flush()
        for pid, sa in zip(clean_ids, shares):
            session.add(TripExpenseShareModel(id=str(uuid.uuid4()), expense_id=expense.id, participant_id=pid, share_amount=float(sa)))
        _commit(db, session)
        return {
            "id": expense.id,
            "trip_id": trip_id,
            "title": title,
            "amount": float(amount),
            "currency": currency,
            "paid_by_participant_id": paid_by_participant_id,
            "created_by": created_by,
            "created_at": expense.created_at,
            "shares": [{"participant_id": pid, "share_amount": float(sa)} for pid, sa in zip(clean_ids, shares)],
        }


def update_trip_expense(
    *,
    trip_id: str,
    expense_id: str,
    title: str,
    amount: float,
    currency: str,
    paid_by_participant_id: str,
    participant_ids: list[str],
    db: Session | None = None,
) -> dict:
    with _managed_session(db) as session:
        e = session.query(TripExpenseModel).filter_by(trip_id=trip_id, id=expense_id).first()
        if e is None:
            raise NotFoundError("Expense", expense_id)
        title = (title or "").strip()
        if not title:
            raise ValidationError("Название расхода не может быть пустым", field="title")
        if amount is None or float(amount) <= 0:
            raise ValidationError("Сумма должна быть больше 0", field="amount")
        currency = (currency or "RUB").strip().upper() or "RUB"
        if len(currency) > 8:
            raise ValidationError("Некорректная валюта", field="currency")
        participants = session.query(TripExpenseParticipantModel).filter_by(trip_id=trip_id).all()
        ids = {p.id for p in participants}
        if paid_by_participant_id not in ids:
            raise ValidationError("Плательщик не найден среди участников поездки", field="paid_by_participant_id")
        clean_ids = []
        seen = set()
        for pid in participant_ids or []:
            if pid in ids and pid not in seen:
                clean_ids.append(pid); seen.add(pid)
        if not clean_ids:
            raise ValidationError("Нужно выбрать хотя бы одного участника для разделения", field="participant_ids")
        share = round(float(amount) / len(clean_ids), 2)
        shares = [share for _ in clean_ids]
        diff = round(float(amount) - sum(shares), 2)
        shares[-1] = round(shares[-1] + diff, 2)

        e.title = title
        e.amount = float(amount)
        e.currency = currency
        e.paid_by_participant_id = paid_by_participant_id
        session.query(TripExpenseShareModel).filter_by(expense_id=expense_id).delete()
        for pid, sa in zip(clean_ids, shares):
            session.add(TripExpenseShareModel(id=str(uuid.uuid4()), expense_id=expense_id, participant_id=pid, share_amount=float(sa)))
        _commit(db, session)
        if db is None:
            session.refresh(e)
        return {
            "id": e.id,
            "trip_id": trip_id,
            "title": title,
            "amount": float(amount),
            "currency": currency,
            "paid_by_participant_id": paid_by_participant_id,
            "created_by": e.created_by,
            "created_at": e.created_at,
            "shares": [{"participant_id": pid, "share_amount": float(sa)} for pid, sa in zip(clean_ids, shares)],
        }


def delete_trip_expense(trip_id: str, expense_id: str, db: Session | None = None) -> None:
    with _managed_session(db) as session:
        e = session.query(TripExpenseModel).filter_by(trip_id=trip_id, id=expense_id).first()
        if e is None:
            raise NotFoundError("Expense", expense_id)
        session.query(TripExpenseShareModel).filter_by(expense_id=expense_id).delete()
        session.delete(e)
        _commit(db, session)


def clear_cover_media_references(media_id: str, db: Session | None = None) -> None:
    """Clear cover references when a media is deleted."""
    with _managed_session(db) as session:
        session.query(TripModel).filter(TripModel.cover_media_id == media_id).update({TripModel.cover_media_id: None})
        session.query(TripWallItemModel).filter(TripWallItemModel.cover_media_id == media_id).update({TripWallItemModel.cover_media_id: None})
        _commit(db, session)
