# Migrations (plan)

Pre-MVP currently uses `core/database.py:init_db()` + raw SQL `ensure_db_schema()`.

## Next step (before production/PostgreSQL)
- Introduce Alembic (or versioned SQL migrations).
- Move schema changes from ad-hoc `CREATE TABLE IF NOT EXISTS` to migrations.
- Keep ORM models and migrations in sync.
- Add CI check for migration up/down on SQLite + PostgreSQL.

## Rules
- No manual schema edits in production without migration.
- Backward-compatible migrations first (add columns/tables, then backfill, then enforce constraints).
