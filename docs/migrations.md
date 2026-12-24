# Миграции БД (Alembic) — канон

## Статус
- Alembic настроен (`alembic.ini`, `alembic/env.py`, `alembic/versions/*`).
- CI проверяет `alembic upgrade head` на **чистой SQLite** и на **Postgres**.
- Runtime-автоинициализация схемы (`init_db()` / raw SQL bootstrap) — **только для dev/test** и контролируется `TRAVEL_AUTO_INIT_DB`.

## Принцип (канон)
1. Изменения схемы вносятся **только через Alembic revision**.
2. ORM-модели (`core/db/models.py`) и миграции должны соответствовать друг другу.
3. В production/staging: `TRAVEL_AUTO_INIT_DB=0` + перед запуском приложения выполнить миграции.
4. В dev можно использовать `TRAVEL_AUTO_INIT_DB=1` для быстрого локального старта, но перед релизом всё равно нужна Alembic-миграция.

## Команды

### Применить миграции (локально / prod)
```bash
# указать БД явно (рекомендуется)
TRAVEL_DATABASE_URL=sqlite:////path/to/travel.db alembic -c alembic.ini upgrade head

# Postgres
TRAVEL_DATABASE_URL=postgresql+psycopg://user:pass@host:5432/db alembic -c alembic.ini upgrade head
```

### Проверить текущую версию
```bash
TRAVEL_DATABASE_URL=sqlite:////path/to/travel.db alembic -c alembic.ini current
TRAVEL_DATABASE_URL=sqlite:////path/to/travel.db alembic -c alembic.ini heads
```

### Создать новую миграцию
```bash
# Ручная миграция (предпочтительно для SQLite/аккуратных изменений)
TRAVEL_DATABASE_URL=sqlite:////tmp/schema.db alembic -c alembic.ini revision -m "describe_change"

# Autogenerate (только как черновик, обязательно ревьюить)
TRAVEL_DATABASE_URL=sqlite:////tmp/schema.db alembic -c alembic.ini revision --autogenerate -m "describe_change"
```

## Существующая БД (stamp)

Если БД уже создана старым bootstrap-кодом и таблицы соответствуют текущей схеме, но `alembic_version` отсутствует:

```bash
# если схема уже соответствует baseline+всем текущим ревизиям
TRAVEL_DATABASE_URL=sqlite:////path/to/travel.db alembic -c alembic.ini stamp head
```

Если БД старая и соответствует только части истории — сначала сверить схему вручную, затем `stamp` нужной ревизии и `upgrade head`. Для SQLite сложные изменения могут требовать batch-миграций.

## Правила для изменений схемы
- Не добавлять ручные `ALTER TABLE` в runtime-код (`core/database.py`) для новых фич.
- Для новой колонки/таблицы/индекса: изменить ORM-модель + создать Alembic revision.
- Для SQLite учитывать ограничения `ALTER TABLE` (часто нужен `batch_alter_table`).
- Data backfill делать отдельным шагом (миграция или отдельный скрипт) с идемпотентностью.
- Перед merge: `alembic upgrade head` на чистой БД проходит в CI.

## Production запуск (рекомендуемый порядок)
1. Сделать backup БД.
2. `TRAVEL_AUTO_INIT_DB=0 TRAVEL_DATABASE_URL=... alembic -c alembic.ini upgrade head`
3. Запустить backend с `TRAVEL_AUTO_INIT_DB=0` (при `TRAVEL_ENV=production` авто-инициализация запрещена: старт с `TRAVEL_AUTO_INIT_DB=1` завершится ошибкой).

При старте с `TRAVEL_AUTO_INIT_DB=0` выполняется preflight: проверяется наличие таблицы `alembic_version` и обязательных таблиц/колонок (включая location-таблицы `user_location_settings`, `user_location_points`, `user_last_locations`). При несоответствии приложение не стартует и просит выполнить `alembic upgrade head`.

`init_db()` (dev/test bootstrap) больше не глотает ошибки: если `create_all` падает, старт завершается ошибкой. Maintenance-скрипты (`scripts/cleanup_orphan_uploads.py`, `scripts/backfill_route_distance.py`) вызывают `init_engine(..., preflight=False)`, чтобы работать на старой БД без preflight.

## Ограничения / примечания
- `0001_baseline` создаёт таблицы из **замороженного снапшота** `alembic/baseline_schema.py` (не из живых ORM-моделей). Следующие ревизии (`0002+`) — инкрементальные и реально выполняются на чистой БД.
- Тест `tests/unit/test_alembic_schema.py` поднимает чистую БД через `alembic upgrade head`, сверяет таблицы/колонки/индексы/unique с ORM-моделями и проверяет data-fix `0008` на реальных данных.
- Legacy SQL-миграции в `migrations/` и `scripts/run_migrations.py` остаются как исторический артефакт pre-MVP; канон для схемы — Alembic.
