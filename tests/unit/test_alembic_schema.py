from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text

from core.db.models import Base

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _alembic_config(monkeypatch, db_path: Path):
    pytest.importorskip("alembic.command")
    from alembic.config import Config

    monkeypatch.setenv("TRAVEL_DATABASE_URL", f"sqlite:///{db_path}")
    cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    return cfg


def test_alembic_upgrade_matches_orm_metadata(tmp_path, monkeypatch):
    from alembic import command

    db_path = tmp_path / "alembic_schema.db"
    cfg = _alembic_config(monkeypatch, db_path)
    command.upgrade(cfg, "head")

    eng = create_engine(f"sqlite:///{db_path}")
    insp = inspect(eng)
    orm_tables = set(Base.metadata.tables)
    db_tables = set(insp.get_table_names()) - {"alembic_version"}
    assert orm_tables == db_tables

    for tname in sorted(orm_tables):
        orm_t = Base.metadata.tables[tname]
        db_cols = {c["name"]: c for c in insp.get_columns(tname)}
        orm_cols = {c.name: c for c in orm_t.columns}
        assert set(orm_cols) == set(db_cols), f"columns mismatch in {tname}"
        for cname, ocol in orm_cols.items():
            assert bool(ocol.nullable) == bool(db_cols[cname]["nullable"]), f"nullability mismatch {tname}.{cname}"

        orm_idx = {i.name: (tuple(c.name for c in i.columns), bool(i.unique)) for i in orm_t.indexes if i.name}
        db_idx = {i["name"]: (tuple(i["column_names"]), bool(i["unique"])) for i in insp.get_indexes(tname) if i["name"]}
        assert orm_idx == db_idx, f"indexes mismatch in {tname}"

        orm_uq = {tuple(c.name for c in con.columns) for con in orm_t.constraints if con.__class__.__name__ == "UniqueConstraint"}
        db_uq = {tuple(u["column_names"]) for u in insp.get_unique_constraints(tname)}
        assert orm_uq == db_uq, f"unique constraints mismatch in {tname}"


def test_0008_hides_existing_home_locations(tmp_path, monkeypatch):
    from alembic import command

    db_path = tmp_path / "alembic_0008.db"
    cfg = _alembic_config(monkeypatch, db_path)
    command.upgrade(cfg, "0007_trip_map_markers")

    eng = create_engine(f"sqlite:///{db_path}")
    with eng.begin() as conn:
        conn.execute(text(
            "INSERT INTO users (id, email, username, password_hash, display_name, home_lat, home_lng, location_hidden, created_at, updated_at) "
            "VALUES ('u-with-home', 'a@example.com', 'a', 'h', 'A', 10.0, 20.0, 0, '2026-01-01', '2026-01-01')"
        ))
        conn.execute(text(
            "INSERT INTO users (id, email, username, password_hash, display_name, home_lat, home_lng, location_hidden, created_at, updated_at) "
            "VALUES ('u-no-home', 'b@example.com', 'b', 'h', 'B', NULL, NULL, 0, '2026-01-01', '2026-01-01')"
        ))

    command.upgrade(cfg, "head")
    with eng.connect() as conn:
        with_home = conn.execute(text("SELECT location_hidden FROM users WHERE id = 'u-with-home'")).scalar_one()
        no_home = conn.execute(text("SELECT location_hidden FROM users WHERE id = 'u-no-home'")).scalar_one()
    assert bool(with_home) is True
    assert bool(no_home) is False
