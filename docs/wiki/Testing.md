# Testing

## Текущее состояние
- **Pytest (backend/python):** 248 tests collected (`tests/`).
- **Vitest (frontend):** 15 tests / 4 files.

## Уровни тестов

### Frontend (Vitest + RTL, jsdom)
- `src/pages/LoginPage.test.tsx` — UI входа/submit.
- `src/pages/HomePage.test.tsx` — список поездок (с моками auth/router/leaflet).
- `src/utils/geo.test.ts` — unit: haversine/длина/мутации точек.
- `src/utils/routeEditor.test.ts` — unit: чистая логика редактирования маршрута.

Запуск:
```bash
cd frontend && npm test -- --run
```

### Backend (pytest)
- `tests/api/*` — API/контрактные тесты (auth, trips, routes, media, events/permissions).
- `tests/core/*` — unit (ошибки, shared types).
- `tests/database/*` — БД/модели.
- `tests/media/*`, `tests/storage/*` — медиа/хранилище.
- `tests/routes/*` — парсинг маршрутов.
- `tests/integration/*`, `tests/features/*`, `tests/frontend/*` — интеграционные/feature проверки.

Запуск:
```bash
pytest -q
# или только API
pytest -q tests/api
```

## Новые тесты этого этапа
- `tests/api/test_trip_events_and_permissions.py` — события, поиск, схлопывание burst, read-only доступ к чужой поездке/медиа и запрет мутаций.
- Обновлены контракты доступа в `tests/api/test_trip_route_api.py`, `tests/api/test_media_api.py`, `tests/api/test_api_endpoints.py`.

## Рекомендации (следующий этап)
- Компонентные тесты для `TripDetailPage` (режим рисования маршрута, fullscreen, read-only UI).
- E2E (Playwright) для сценариев: стартовая → лента → чужая поездка (read-only) / своя поездка (редактирование).
- Нагрузочные проверки ленты событий при большом числе записей.
