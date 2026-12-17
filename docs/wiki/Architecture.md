# Architecture

## Общая схема
- **Frontend (React SPA)** общается с **FastAPI** по HTTP/JSON.
- **Backend** хранит данные в SQLite через SQLAlchemy/DDL.
- Медиафайлы хранятся локально (uploads), метаданные — в БД.

## Backend модули
- `api/main.py` — эндпоинты (auth, users/profile, trips, media, chat, events), проверки доступа.
- `api/schemas.py` — контракты API.
- `core/database.py` — модели (`User`, `Trip`, `Media`, `TripChatMessage`, `TripEvent`), init/CRUD.
- `core/auth.py` — хеширование паролей, JWT.
- `core/routes/*` — парсинг маршрутов.
- `core/media/*` — хранение/обработка медиа.

## Frontend модули
- `src/App.tsx` — роутинг/layout.
- `src/contexts/AuthContext.tsx` — состояние авторизации.
- `src/api/client.ts` — API клиент.
- `src/pages/StartPage.tsx` — стартовая карта + лента событий.
- `src/pages/HomePage.tsx` — мои поездки + предпросмотр маршрута.
- `src/pages/TripDetailPage.tsx` — детали поездки, карта, медиа, чат.
- `src/pages/ProfilePage.tsx` — профиль.
- `src/utils/geo.ts`, `src/utils/routeEditor.ts` — чистая логика (тестируемая).

## Модель данных (упрощённо)
- **User**: учётка + профиль + home_lat/home_lng.
- **Trip**: owner, name/description, route_json/route_format.
- **Media**: trip/user, файл, координаты, время.
- **TripChatMessage**: trip/user/text/time.
- **TripEvent**: trip/user/type/message/time (лента).

## API-направления
- `/auth/*` — регистрация/логин/профиль
- `/trips/*` — CRUD поездок, маршрут, медиа, чат
- `/media/*` — файлы/thumb/привязка
- `/events/trips` — лента обновлений
- `/users/locations` — точки профилей для стартовой карты
