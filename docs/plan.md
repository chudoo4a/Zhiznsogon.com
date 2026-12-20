# План доработок (backlog)

Основание: `PROJECT_REVIEW.md` (20.12.2026) + текущее состояние репозитория.
Статус: активный pre-MVP. Оценки: **S** (до 0.5 дня), **M** (1–2 дня), **L** (3+ дней).

## Правила выполнения
- Каждый пункт = отдельный PR/коммит с тестами.
- Сначала корректность данных и контрактов API, потом рефакторинг.
- Не ломать существующие API без миграционного слоя.

## PR-порядок (ближайший)
- [ ] **PR-1 (P1 #6 + #7, S/M)** — контракты trip + события медиа/ленты
- [x] **PR-2 (P1 #5, S/M)** — атомарный batch layout стены
- [~] **PR-3 (P0 #1, M/L)** — защита исходного GPS-трека от потери (частично: original_route_json + фронт не теряет точки/формат)
- [~] **PR-4 (P0 #3, M)** — JWT/секреты/TTL/убрать токен из URL (в основном сделано)
- [~] **PR-5 (P0 #2, L)** — per-request DB sessions (unit of work) (основной путь мигрирован)
- [ ] **PR-6+** — P1/P2 хвост по ревью

---

## Этап 0 — P0 (блокеры)

### P0 #1 Потеря исходного GPS-маршрута (L) — частично
- [~] Разделить `original_route` / `display_route` / `editable_route` (добавлен `original_route_json`, сохранение оригинала при первом изменении).
- [x] Не перезаписывать исходный трек упрощёнными точками при edit в UI (TripDetail использует полный маршрут).
- [x] Сохранять `elevation/time` при преобразованиях (frontend parse/save).
- [x] Не форсить `gpx` для импортов KML/TCX (в т.ч. WallPage).
- [x] Тест: update сохраняет original_route_json и метаданные.
Файлы: `frontend/src/pages/TripDetailPage.tsx`, `frontend/src/pages/WallPage.tsx`, `api/routers/trips.py`, `core/database.py`, `routes/*`.

### P0 #2 SQLAlchemy session на async API (L) — в основном сделано
- [x] Добавлен `get_db()` (request-scoped SessionLocal) в `core/database.py`.
- [x] Пилотная миграция модулей `expenses`, `ratings`, `chat`, `events`, `map`, `wall`, `trips`, `media`, `auth/main` + `api/deps` (router/service/DB функции принимают `db`, commit/flush через `_commit`).
- [~] Добить хвостовые endpoints/legacy DB вызовы и убрать shared `scoped_session`/middleware `remove_session()` после полной миграции.
- [x] Убрать shared `_session`/`remove_session()` side-effect из middleware.
- [ ] Проверка конкурентных запросов.
Файлы: `core/database.py`, `api/deps.py`, `api/main.py`, роутеры/сервисы.

### P0 #3 JWT/секреты (M) — в основном сделано
- [x] Удалить дефолтный secret из `scripts/run_backend.sh` (требуется env / local secret file в restart).
- [x] Добавить TTL для всех access token; remember-me = длинный TTL (refresh-механизм позже).
- [x] Убрать JWT из URL медиа/аватаров (фронт не кладёт JWT в URL; backend принимает cookie/header).
- [x] Не логировать чувствительные query params (не логируются).
Файлы: `core/auth.py`, `scripts/run_backend.sh`, `api/routers/media.py`, `api/main.py`, `frontend/*`.

---

## Этап 1 — P1 (корректность/данные)

### P1 #5 Batch wall layout неатомарен (S/M) — **PR-2**
- [x] Проверить права на все `trip_id` до записи.
- [x] Одна транзакция / один commit на batch.
- [x] Убрать commit-per-item из upsert пути для batch.
- [x] Тест: частичный сбой => нет частичных изменений.
Файлы: `core/services/wall.py`, `core/database.py`, `api/routers/wall.py`.

### P1 #6 Контракт `is_owner` (S) — **PR-1**
- [x] Единый trip detail serializer/ответ для GET/POST/PUT (включая `is_owner`, `owner_name`).
- [x] Контрактный тест: create/read/update возвращают корректный `is_owner`.
Файлы: `api/routers/trips.py`, `api/trip_utils.py`, `api/schemas.py`, `tests/api/*`.

### P1 #7 События медиа/ленты (S) — **PR-1**
- [x] Добавить импорт `create_trip_event` в `api/routers/media.py`.
- [x] Не глушить ошибки silently; логировать.
- [x] Сравнение до/после мутации; не создавать шумные события для wall/layout-only изменений.
- [x] Тест: реальная загрузка файла создаёт `media_added`.
Файлы: `api/routers/media.py`, `api/routers/trips.py`, `tests/api/*`.

### P1 #8 Целостность файлов/БД (M) — частично
- [x] Очистка `cover_media_id`/wall cover refs при удалении media.
- [x] DB delete выполняется до перемещения файла в trash (безопаснее для отката БД); trash — best-effort.
- [x] Не 500 при удалении записи, если физический файл уже отсутствует (DB cleanup).
- [x] Добавлен dry-run скрипт `scripts/cleanup_orphan_uploads.py`.
- [ ] Полные компенсации upload/delete (outbox/фоновые задачи).
- [ ] Безопасный порядок удаления/компенсации.
- [ ] Очищать `cover_media_id` при удалении cover media.
- [ ] Не 500 на удаление записи без физического файла.
- [ ] Cleanup orphan/trash job.

### P1 #9 Блокирующие операции в async (M) — частично
- [x] Основные API handlers переведены на request-scoped `get_db`.
- [x] Sync-only handlers в мигрированных роутерах переведены на `def` (threadpool FastAPI).
- [x] Sync-only handlers в `main.py` (health/auth/me/avatar-get/logout) переведены на `def`; upload/parse оставлены async (await file.read).
- [x] Thumbnail генерится один раз и кэшируется на диск (`.thumb.jpg`).
- [ ] Остаток: вынести тяжёлые CPU/IO части upload/parse в threadpool при необходимости.

### P1 #10 Миграции БД (M) — частично
- [x] Минимальный versioned migration runner: `scripts/run_migrations.py` + `migrations/` (SessionLocal).
- [x] Добавлен `scripts/backfill_route_distance.py` для backfill предрасчёта маршрута.
- [ ] Полноценный Alembic workflow/autogenerate.
- [ ] Явный bootstrap, не скрытая auto-миграция в runtime (оставлено для совместимости pre-MVP).

### P1 #11 Приватность геоданных (M) — частично
- [x] `/map/trips` ограничен поездками текущего пользователя.
- [x] `/users/locations` возвращает только текущего пользователя (privacy hardening).
- [ ] Полная политика видимости/шаринга и настройка (опциональная публикация).

### P1 #12 Потеря layout изменений (S/M) — частично (MVP)
- [x] Фронт: retry (1 повтор) при сохранении layout + статус saveStatus в hook.
- [x] Бэк: batch + одна транзакция (PR-2).
- [x] UI индикатор сохранения макета на стене.
- [x] Добавлен optimistic guard для trip update (`expected_updated_at` -> 409 conflict).
- [ ] Очередь/offline retry при долгом отсутствии сети.
- [ ] Optimistic guard для wall layout/items (updated_at).

### P1 #4 Деплой-конфиг (S/M) — частично
- [x] `run_backend.sh` не содержит дефолтный JWT secret.
- [x] `restart_backend.sh` поддерживает `.env`/локальный dev secret.
- [ ] Согласовать `deploy/*`, CORS, `VITE_API_BASE`, nginx/systemd.

---

## Этап 2 — P2 (архитектура/UX/производительность)

- [ ] #13 Границы модулей: routers HTTP / services use-cases / db repos (M/L)
- [ ] #14 Убрать дублирование wall-модели, один источник правды (M)
- [ ] #15 N+1 рейтингов в списках/карте, batch/join (S/M)
- [ ] #16 Кэш/предрасчёт геометрии маршрутов (M)
- [ ] #17 Кэш миниатюр на диск (S/M)
- [ ] #18 Пагинация/фильтры API (S/M)
- [ ] #19 Единый контракт аватаров/медиа URL (S)
- [ ] #20 Разбить `TripDetailPage`/`WallPage` на hooks/components (M/L)
- [ ] #21 Единая обработка ошибок/reauth на фронте (S/M)
- [ ] #22 Интеграционные сценарии (route save, media event, wall atomicity) (M)

## Этап 3 — P3

- [ ] #23 Удалить/изолировать Streamlit legacy (S) — не выполнял удаление без подтверждения
- [ ] #24 Наблюдаемость: structured logs/request-id/timing/health/Sentry (M)
- [~] #25 Синхронизировать docs/зависимости (S) — добавлен plan, README ещё нужно обновить под security/env изменения

## Product backlog (после стабилизации)

- [ ] Расходы: неравные доли, мультивалюта, экспорт, привязка к users (M/L)
- [ ] Telegram-бот для расходов (webhook, привязка чата к поездке, парсер) (M/L)
- [ ] Управляемые UI-ассеты (компас/фон) через админку/профиль (M)
