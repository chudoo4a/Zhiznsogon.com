# Architecture

## Стек
- **Backend:** Python, FastAPI, SQLAlchemy + raw SQLite DDL (MVP), JWT auth.
- **Frontend:** React + TypeScript + Vite, MUI, React Router, Leaflet/react-leaflet.
- **Tests:** pytest (backend/API/unit/integration), Vitest + React Testing Library (frontend).

## Основные модули

### Backend
- `api/main.py` — HTTP API, auth, trips/media/chat/events endpoints, проверки доступа.
- `api/schemas.py` — Pydantic-схемы запросов/ответов.
- `core/database.py` — модели, инициализация БД (DDL + SQLAlchemy session), CRUD/queries.
- `core/auth.py` — пароль/JWT.
- `core/routes/*` — парсинг маршрутов (GPX/KML/TCX и др.).
- `core/media/*` — хранение/обработка медиа.

### Frontend
- `frontend/src/App.tsx` — роутинг и layout.
- `frontend/src/contexts/AuthContext.tsx` — auth state/token/user.
- `frontend/src/api/client.ts` — API client (`apiFetch`, token/base URL).
- `frontend/src/pages/StartPage.tsx` — стартовая карта профилей + лента событий.
- `frontend/src/pages/HomePage.tsx` — мои поездки + карта предпросмотра маршрута.
- `frontend/src/pages/TripDetailPage.tsx` — детали поездки, карта, маршрут, медиа, чат.
- `frontend/src/pages/ProfilePage.tsx` — профиль.
- `frontend/src/utils/geo.ts`, `frontend/src/utils/routeEditor.ts` — чистые утилиты (тестируемые).

## Ключевые сущности
- **User** — пользователь, профиль, home location, avatar.
- **Trip** — поездка (owner, route_json/format, name/description).
- **Media** — файл/фото, привязка к trip и координатам.
- **TripChatMessage** — сообщение в чате поездки.
- **TripEvent** — событие ленты (created/updated/media_added).

## Доступ (текущий)
- Read (trip/media/chat/files): авторизованный пользователь.
- Write/mutate: только владелец поездки/медиа.
- Ответ trip содержит `is_owner`, `owner_name` для UI.

## Потоки
1. Пользователь создаёт/обновляет поездку или загружает фото → backend пишет `trip_events`.
2. StartPage запрашивает `/events/trips` → показывает ленту (схлопывание burst событий при чтении).
3. Клик по событию → `/trips/:id` (read-only для чужого, editable для владельца).
