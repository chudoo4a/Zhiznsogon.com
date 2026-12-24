import pytest
from sqlalchemy import create_engine, text

from core.database import _preflight_schema
from core.db.models import Base


def _engine(tmp_path):
    return create_engine(f"sqlite:///{tmp_path / 'preflight.db'}")


def test_preflight_requires_alembic_version(tmp_path):
    engine = _engine(tmp_path)
    Base.metadata.create_all(bind=engine)
    with pytest.raises(RuntimeError, match="alembic_version"):
        _preflight_schema(engine)


def test_preflight_passes_for_complete_alembic_managed_db(tmp_path):
    engine = _engine(tmp_path)
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)"))
        conn.execute(text("INSERT INTO alembic_version (version_num) VALUES ('0009_location_sharing')"))
    _preflight_schema(engine)


def test_preflight_reports_missing_location_tables(tmp_path):
    engine = _engine(tmp_path)
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE user_last_locations"))
        conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)"))
        conn.execute(text("INSERT INTO alembic_version (version_num) VALUES ('0008_hide_existing_home_locations')"))
    with pytest.raises(RuntimeError, match="user_last_locations"):
        _preflight_schema(engine)
