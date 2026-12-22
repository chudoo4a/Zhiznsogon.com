# Architecture

## Обзор
Монолитный pre-MVP:
- **Backend**: FastAPI (`api/main.py`) + SQLAlchemy модели/функции (`core/database.py`).
- **Frontend**: React SPA (`frontend/src`) с роутингом и Leaflet-картами.
- **Хранилище**: SQLite (`travel.db` по умолчанию), файлы медиа — в `uploads/`.

## Backend

### Слои
- `api/main.py` — app composition, middleware, общие endpoints.
- `api/routers/*` — модульные роутеры по доменам (`ratings`, `chat`; далее trips/media/events).
- `api/deps.py` — auth dependencies.
- `api/helpers.py` — общие helper-функции API.
- `api/schemas.py` — Pydantic-схемы запросов/ответов.
- `core/services/*` — service layer (тонкая доменная оркестрация, точка роста перед выделением сервисов).
- `core/database.py` — SQLAlchemy модели, инициализация БД, CRUD/запросы.
- `core/auth.py` — JWT/пароли/токены.
- `core/routes/*` — парсинг маршрутов (GPX/KML/TCX).
- `core/media/*` — обработка медиа.

### Основные сущности
- `users` — пользователь, профиль, домашняя точка.
- `trips` — поездка (name/description/route_json/route_format/owner).
- `trip_wall_items` — настройки стены/карточки поездки (one-to-one: cover/wall_size/wall_opacity/wall_order/wall_w/h/wall_x/y/wall_bg).
- `media` — фото/видео, привязка к поездке и координатам.
- `trip_chat_messages` — чат поездки.
- `general_chat_messages` — общий чат.
- `trip_ratings` — оценка поездки пользователем (уникально `user_id + trip_id`, upsert).
- `trip_events` — лента событий (создание/обновление поездки, добавление медиа и т.п.).

### Доступ (pre-MVP)
- Чтение поездок/медиа/чата/карты маршрутов — для авторизованных пользователей.
- Мутации поездки/медиа/маршрута — только владелец (`owner-only`).
- Рейтинг/общий чат — авторизованные пользователи.
- Backend — источник истины; frontend скрывает недоступные действия.

### Ключевые эндпоинты
- Auth: `/auth/register`, `/auth/login`, `/auth/me`
- Trips: `/trips`, `/trips/{id}`, `/trips/top`, `/trips/{id}/rating` (включая wall-поля: cover/wall_size/wall_opacity/wall_order/wall_w/h/x/y/bg)
- Wall: `PATCH /wall/layout` (batch layout), `PUT /wall/items/{trip_id}` (настройки карточки)
- Chat: `/trips/{id}/chat`, `/chat/general`
- Events: `/events/trips`
- Map: `/map/trips` (список маршрутов для карты, лимит capped)
- Media: `/media/upload`, `/trips/{id}/media`, `/media/{id}`, `/media/file/{id}`, `/media/thumb/{id}`
- Routes parse: `/routes/parse` (GPX/KML/TCX)

## Frontend

### Роуты
- `/` — StartPage (лучшие поездки, карта, обновления, общий чат)
- `/my` — HomePage (мои поездки + карта предпросмотра)
- `/wall` — WallPage (Travel Journal: режимы Доска/Список/Сетка, drag/resize на доске, оформление, рейтинг)
- `/trips/:id` — TripDetailPage (маршрут/медиа/чат/рейтинг)
- `/profile` — профиль
- `/login` — вход

### Карта
- Leaflet + react-leaflet.
- Общие базовые слои: `components/map/BaseMapLayers.tsx` (OSM/Esri/CyclOSM).
- Стартовая: маршруты прогулок + маркеры пользователей, fullscreen.
- Поездка: маршрут, точки, медиа-маркеры, рисование/редактирование, fullscreen.

### UI
- `theme.ts` — единая тема/токены (цвета, кнопки, Paper/AppBar).
- `components/ui/*` — общие обёртки `AppButton`, `AppCard`, `AppModal`.

### Утилиты
- `utils/geo.ts` — расстояние, snap к маршруту, операции с точками.
- `utils/routeEditor.ts` — чистая логика редактирования маршрута.
- `utils/date.ts` — парсинг серверных UTC-дат и отображение в локальном timezone браузера.

## Известные технические долги
- `TripDetailPage.tsx` ещё перегружен (рейтинг/чат вынесены, но карта/медиа/route-editor остаются крупным блоком).
- Часть API-логики использует прямые session/query в handlers (нужна унификация слоя доступа).
- Нет полноценной RBAC/visibility policy (см. Role Model).
- DDL-инициализация через raw SQL (`ensure_db_schema`) без версионированных миграций.
