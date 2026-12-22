# Zhiznsogon.com (Travel Website v2)

Веб-приложение для путешествий: личные поездки с маршрутами на карте, фото/медиа с геопривязкой, чат поездки, общий чат и лента обновлений.

> Текущая активная ветка: `main` (pre-MVP)

## Поддерживаемый клиент

- **Поддерживаемый UI:** `frontend/` (React + Vite + MUI).
- **Legacy (не поддерживается):** `simple_frontend.py` / `legacy/streamlit_app.py` и `requirements-legacy.txt` (Streamlit). Возможны расхождения с текущим API/auth/policy.

## Возможности

- **Авторизация**: регистрация и вход (JWT).
- **Профиль**: имя, аватар, домашняя точка на карте.
- **Стартовая страница** (`/`):
  - блок **«Лучшие поездки»** (по среднему рейтингу);
  - карта профилей + слой маршрутов прогулок (вкл/выкл), fullscreen-режим карты;
  - блок **«Обновления поездок»** (лента событий, поиск, переход к поездке);
  - общий чат пользователей;
  - клик по поездке в «Лучших поездках»: 1-й клик — показать на карте (скрыть остальные), 2-й — открыть поездку.
- **Мои поездки** (`/my`): список поездок, предпросмотр маршрута/точек на карте, слой прогулок, быстрый переход к деталям.
- **Стена поездок / Travel Journal** (`/wall`):
  - режимы отображения: **Доска / Список / Сетка** (переключение иконками);
  - **Доска**: свободное размещение карточек на холсте, drag/resize, «расталкивание» и частичное наложение;
  - **Список/Сетка**: компактный просмотр поездок (в сетке — фиксированные карточки);
  - редактирование карточки (во всех режимах, по замку): название, заметка, фон, прозрачность, аватар (файл/альбом поездки), GPS-маршрут (GPX/KML/TCX), emoji/стикеры (пак travel animated);
  - создание новой карточки-поездки из формы поверх журнала;
  - клик по карточке открывает поездку; возврат «К стене» восстанавливает выбранный режим просмотра;
  - рейтинг поездки на карточке (звёзды + средняя оценка + число голосов).
- **Страница поездки** (`/trips/:id`):
  - рейтинг поездки (1–5, шаг 0.5, можно изменить свою оценку);
  - карта с переключением слоёв (OpenStreetMap / Esri World Imagery / CyclOSM), fullscreen-режим;
  - загрузка маршрута (GPX/KML/TCX) и отображение линии/старт/финиш;
  - рисование/редактирование маршрута на карте (точки, перетаскивание, отмена, расчёт длины); при завершении редактирования запрашивается сохранение изменений;
  - фото/медиа: загрузка, привязка к карте, перетаскивание маркеров, удаление (для владельца);
  - визуальное «прилипание» фото-маркера к линии маршрута (координаты в БД сохраняются исходные);
  - чат поездки (перетаскиваемая/ресайз-панель).
- **Доступ (pre-MVP)**: просмотр поездок/медиа/чата/карты маршрутов для авторизованных пользователей; изменения поездки/медиа — только владелец.

## Стек технологий

### Backend
- Python 3.12+
- FastAPI
- SQLAlchemy + SQLite (pre-MVP)
- JWT (аутентификация)
- pytest

### Frontend
- React 18 + TypeScript
- Vite
- MUI (Material UI)
- React Router
- Leaflet / react-leaflet
- Vitest + React Testing Library

## Структура проекта (основное)

```text
api/                 # FastAPI приложение, схемы, HTTP endpoints
  routers/           # модульные роутеры (ratings, chat, ...)
  deps.py            # auth/dependencies
  helpers.py         # общие API helpers
core/                # бизнес-логика/инфраструктура (auth, db, routes, media)
  services/          # service layer (ratings/chat/...) для модульного монолита
frontend/            # React + Vite клиент
  src/components/ui  # общие UI-обёртки (AppButton/AppCard/AppModal)
  src/components/map # общие map-компоненты (BaseMapLayers)
  src/components/trip# компоненты поездки (TripRating, TripChatPanel, TripMediaSection)
  src/pages/WallPage.tsx # стена/журнал поездок (Travel Journal)
  src/theme.ts       # единая тема/токены UI
  src/utils          # geo/route/date утилиты
tests/               # pytest (api/core/db/media/routes/integration/...)
docs/wiki/           # wiki-документация в репозитории
scripts/             # служебные скрипты (restart/smoke и т.п.)
```

## Быстрый запуск (локально)

### 1) Backend
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

API: `http://localhost:8000` (health: `/health`)

### 2) Frontend
```bash
cd frontend
npm install
npm run dev
```

UI: `http://localhost:5173`

## Тесты

```bash
# Backend
pytest -q

# Frontend
cd frontend && npm test -- --run
```

Текущее состояние (на момент обновления): **107+ API tests passed** (в полном наборе pytest может быть больше) + **27 Vitest**.

## API (ключевые эндпоинты)

- `POST /auth/register`, `POST /auth/login`, `GET /auth/me`
- `GET/POST /trips`, `GET/PUT /trips/{id}`
- `GET/POST /trips/{id}/rating`, `GET /trips/top`
- `GET/POST /trips/{id}/chat`
- `GET/POST /chat/general`
- `GET /events/trips`
- `GET /map/trips` (маршруты для карты, лимит ограничен)
- `POST /media/upload`, `GET /trips/{id}/media`, `PATCH /media/{id}`, `DELETE /media/{id}`

## Документация

- Wiki в репозитории: [`docs/wiki/Home.md`](docs/wiki/Home.md)
- Архитектура: [`docs/wiki/Architecture.md`](docs/wiki/Architecture.md)
- Тестирование: [`docs/wiki/Testing.md`](docs/wiki/Testing.md)
- Запуск/Runbook: [`docs/wiki/Runbook.md`](docs/wiki/Runbook.md)
- Стек/решения: [`docs/wiki/Tech-Stack.md`](docs/wiki/Tech-Stack.md), [`docs/wiki/Key-Decisions.md`](docs/wiki/Key-Decisions.md)
- Ролевая модель: [`docs/wiki/Role-Model.md`](docs/wiki/Role-Model.md)
- E2E чек-лист: [`docs/e2e_checklist_new_features.md`](docs/e2e_checklist_new_features.md)
- UI-гайд (стандарты компонентов): [`docs/ui-guidelines.md`](docs/ui-guidelines.md)
- Миграции БД (Alembic, канон): [`docs/migrations.md`](docs/migrations.md)
- RFC: геопозиция с мобильного (периодический ping, будущее): [`docs/rfc-location-sharing.md`](docs/rfc-location-sharing.md)

## Основные проектные решения

- **MVP-хранилище**: SQLite + простая схема/инициализация.
- **Карта/маршруты**: Leaflet со слоями OSM/Esri/CyclOSM; маршруты хранятся как точки (JSON), импорт из GPX/KML/TCX.
- **Доступ**: pre-MVP read для авторизованных, мутации только владельца (backend — источник истины).
- **Рейтинги**: одна оценка пользователя на поездку, можно изменить (upsert).
- **Лента событий**: события пишутся в БД; при чтении схлопываются burst-однотипные действия.
- **Тестопригодность**: гео/route-логика вынесена в утилиты с unit-тестами; API покрыт pytest.

## Безопасность и локальные данные

Не коммитить:
- `.env`, ключи/секреты
- локальные БД (`*.db`)
- `uploads/`
- `logs/`
- `frontend/node_modules/`


## Runtime/env notes (current)

- `TRAVEL_JWT_SECRET` is required (no default secret in run scripts).
- `TRAVEL_AUTO_INIT_DB=1` (default) keeps legacy auto-init for dev/tests; set `0` in prod and run Alembic migrations.
- Alembic is the canonical schema migration path: `alembic upgrade head`.
- Для существующей БД, созданной старым bootstrap/init_db (без alembic_version): сначала сделать backup, проверить схему, затем выполнить `alembic stamp 0001_baseline` и `alembic upgrade head` (не запускать на неизвестной/непроверенной БД).
- Перед применением миграций на проде: `./scripts/check_migrations.sh` (на чистой БД) и backup файла/тома БД.

### Очистка orphan uploads (P1 ops)
- Dry-run: `python3 scripts/cleanup_orphan_uploads.py --db sqlite:///./data/travel.db --uploads-dir ./uploads`
- Реальный перенос в `uploads/trash` (только после проверки): `python3 scripts/cleanup_orphan_uploads.py --db sqlite:///./data/travel.db --uploads-dir ./uploads --apply --yes`
- Для cron/systemd timer использовать dry-run/отчёт или запуск с явными `--db/--uploads-dir`; не запускать без backup-политики.
- Existing DB (legacy): `alembic stamp 0001_baseline` once, then `alembic upgrade head`.
- Legacy `scripts/run_migrations.py` / `migrations/*.sql` are kept for compatibility only; do not add new schema changes there.
- Auth: HttpOnly cookie + Authorization header; media/avatar do not accept JWT in URL.
- Trip visibility: `private|public` (public is readable by authenticated users).
- API returns `X-Request-ID` (accepts incoming header) and includes request_id in error metadata.
- Wall layout batch supports optimistic conflict guard (`expected_updated_at`); UI shows conflict hint.
- Media cleanup: `python3 scripts/cleanup_orphan_uploads.py --dry-run` (then run without `--dry-run`).
