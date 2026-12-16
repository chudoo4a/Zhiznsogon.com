"""Database Abstraction Layer for Travel Website.

Provides SQLAlchemy ORM interface that all modules depend on.
Implements Dependency Inversion: high-level modules depend on this
abstraction, not on raw SQL.

Uses SQLite for MVP with raw SQL table creation (more reliable than
SQLAlchemy's create_all for SQLite).
Production: configure PostgreSQL connection URL.
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime
from typing import Generator, Optional, TypeVar, Generic, List

from sqlalchemy import (
    create_engine,
    MetaData,
    Column,
    Integer,
    String,
    Float,
    DateTime,
    Text,
    ForeignKey,
    Index,
)
from sqlalchemy.orm import (
    scoped_session,
    sessionmaker,
)
from sqlalchemy.exc import SQLAlchemyError

from core.error_handling import TravelError, NotFoundError, ErrorCodes


# === SQLAlchemy Base & Models (at module level) ===

from sqlalchemy.ext.declarative import declarative_base
Base = declarative_base(metadata=MetaData())


class UserModel(Base):
    """User model - core identity entity."""
    __tablename__ = "users"
    id = Column(String, primary_key=True)
    email = Column(String, unique=True, nullable=False, index=True)
    username = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    display_name = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=datetime.utcnow,
        onupdate=datetime.utcnow, nullable=False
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

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=datetime.utcnow,
        onupdate=datetime.utcnow, nullable=False
    )


class MediaModel(Base):
    """Media file model with geotagging metadata."""
    __tablename__ = "media"
    id = Column(String, primary_key=True)
    trip_id = Column(
        String, ForeignKey("trips.id", ondelete="CASCADE"),
        nullable=True, index=True
    )
    user_id = Column(String, nullable=False, index=True)
    file_path = Column(String, nullable=False)
    file_name = Column(String, nullable=False)
    media_type = Column(String, nullable=False)  # photo, video, gopro
    metadata_json = Column(Text, nullable=False)
    taken_at = Column(DateTime, nullable=False)
    coordinate_lat = Column(Float, nullable=True)
    coordinate_lng = Column(Float, nullable=True)
    altitude = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=datetime.utcnow,
        onupdate=datetime.utcnow, nullable=False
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


def _gen_id() -> str:
    """Generate a short UUID-like ID."""
    return str(uuid.uuid4())[:24]


def _get_db_path(database_url: str) -> str:
    """Get the database file path from the URL."""
    if database_url.startswith("sqlite:///"):
        return database_url.replace("sqlite:///", "")
    return ":memory:"


def init_db(database_url: str = "sqlite:///travel_website.db") -> None:
    """Initialize database connection and create tables.

    Args:
        database_url: SQLAlchemy database URL.
                     Default: sqlite:///travel_website.db (file-based SQLite)
                     For production: postgresql://user:pass@host/dbname

    Note:
    - For MVP: creates tables using raw SQL for SQLite reliability
    - For production: set PostgreSQL connection URL
    """
    global _engine, _session_factory, _session

    # Parse database URL to get file path
    db_path = _get_db_path(database_url)

    # Clean start: delete file if it exists (for file-based SQLite)
    if database_url.startswith("sqlite:///") and db_path != ":memory:":
        if os.path.exists(db_path):
            os.remove(db_path)
            print(f"Removed existing DB: {db_path}")

    _engine = create_engine(
        database_url,
        echo=False,
    )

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
            FOREIGN KEY (user_id) REFERENCES users(id)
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
            FOREIGN KEY (trip_id) REFERENCES trips(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    # Create indexes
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


from typing import Any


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
        return session.query(self.model_class).get(id)

    def get_all(self) -> List[T]:
        session = get_session()
        return session.query(self.model_class).all()

    def create(self, **kwargs) -> T:
        # Generate id if not provided
        import uuid
        if "id" not in kwargs:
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
) -> UserModel:
    """Create a new user."""
    repo = Repository(UserModel)
    return repo.create(
        email=email, username=username,
        password_hash=password_hash, display_name=display_name
    )


def get_user_by_id(user_id: str) -> Optional[UserModel]:
    repo = Repository(UserModel)
    return repo.get(user_id)


def create_trip(
    user_id: str,
    name: str,
    description: str,
    route_points: list,
    route_format: str = "gpx",
) -> TripModel:
    """Create a new trip."""
    import json
    repo = Repository(TripModel)
    return repo.create(
        user_id=user_id, name=name, description=description,
        route_json=json.dumps(route_points), route_format=route_format
    )


def get_trip_by_id(trip_id: str) -> Optional[TripModel]:
    repo = Repository(TripModel)
    return repo.get(trip_id)


def get_trips_by_user(user_id: str) -> list[TripModel]:
    repo = Repository(TripModel)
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
) -> MediaModel:
    """Create a new media entry."""
    repo = Repository(MediaModel)
    meta = {"lat": lat, "lng": lng, "altitude": altitude}
    return repo.create(
        trip_id=trip_id, user_id=user_id,
        file_name=file_name, media_type=media_type,
        file_path=f"/uploads/{file_name}",
        metadata_json=json.dumps(meta),
        taken_at=taken_at or datetime.utcnow(),
        coordinate_lat=lat, coordinate_lng=lng, altitude=altitude,
    )


def get_media_by_id(media_id: str) -> Optional[MediaModel]:
    repo = Repository(MediaModel)
    return repo.get(media_id)


def get_media_by_trip(trip_id: str) -> list[MediaModel]:
    repo = Repository(MediaModel)
    return repo.filter(trip_id=trip_id)
