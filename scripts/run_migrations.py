#!/usr/bin/env python3
"""Legacy minimal SQL migration runner (pre-Alembic).

Canonical migrations: Alembic (`scripts/db_migrate.sh` / `alembic upgrade head`).
This script is kept only for compatibility with old local SQL files.

Applies SQL files from migrations/ in lexical order and records them in
schema_migrations. Safe to run multiple times.
"""
from __future__ import annotations

from pathlib import Path
from sqlalchemy import text

from core.database import init_db, SessionLocal


def main() -> int:
    init_db()
    session = SessionLocal()
    try:
        session.execute(text("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """))
        session.commit()

        migrations_dir = Path(__file__).resolve().parents[1] / "migrations"
        files = sorted(migrations_dir.glob("*.sql"))
        for path in files:
            version = path.name
            exists = session.execute(text("SELECT 1 FROM schema_migrations WHERE version=:v"), {"v": version}).first()
            if exists:
                continue
            sql = path.read_text(encoding="utf-8")
            # Very small runner: execute statements split by ';'
            for stmt in [s.strip() for s in sql.split(';') if s.strip() and not s.strip().startswith('--')]:
                session.execute(text(stmt))
            session.execute(text("INSERT INTO schema_migrations(version) VALUES (:v)"), {"v": version})
            session.commit()
            print(f"Applied {version}")
        print("Migrations up to date")
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
