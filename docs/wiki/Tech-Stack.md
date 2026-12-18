# Tech Stack

## Backend
- **Python 3.12+**
- **FastAPI** — HTTP API.
- **SQLAlchemy** — ORM/доступ к БД.
- **SQLite** — pre-MVP хранилище.
- **JWT** (`core/auth.py`) — аутентификация.
- **Pytest** — тесты.

## Frontend
- **React 18 + TypeScript** — SPA.
- **Vite** — dev/build.
- **MUI** — UI-компоненты.
- **React Router** — маршрутизация.
- **Leaflet / react-leaflet** — карта и гео-интеракции.
- **Vitest + React Testing Library** — тесты.

## Карта/гео
- Tile layers: OpenStreetMap, Esri World Imagery, CyclOSM.
- Маршруты: GPX/KML/TCX импорт + ручное редактирование точек.
- Гео-утилиты: Haversine distance, route length, snap-to-route.

## Данные
- Основная БД: `travel.db` (или путь из env).
- Медиа: файловое хранилище `uploads/`.
- Временные файлы/логи: локально (`/tmp`, `logs/`), не коммитить.
