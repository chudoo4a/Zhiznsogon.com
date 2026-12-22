# Testing

## Backend (pytest)
Основные наборы:
- `tests/api/` — HTTP API контракты и права доступа.
- `tests/core/` — бизнес-логика/утилиты.
- `tests/db/` — работа с БД.
- `tests/media/`, `tests/routes/` — медиа и парсинг маршрутов.

### Запуск
```bash
pytest -q
# или только API
pytest -q tests/api
```

### Важные тесты для новых фич
- `tests/api/test_trip_events_and_permissions.py` — события, права доступа, общий чат, рейтинг (upsert), top trips.
- `tests/api/test_trip_route_api.py` — trip detail/chat/contracts.
- `tests/api/test_media_api.py` — медиа.

## Frontend (Vitest)
- `frontend/src/utils/geo.test.ts` — гео-утилиты и `snapToRoute`.
- `frontend/src/utils/routeEditor.test.ts` — логика редактирования маршрута.
- UI smoke-тесты страниц (`HomePage`, `LoginPage`).
- Тесты route editor/panel (`useTripRouteEditor.test.tsx`, `TripRoutePanel.test.tsx`).

### Запуск
```bash
cd frontend
npm test -- --run
```

## Ручной smoke / E2E чек-лист
См. [`docs/e2e_checklist_new_features.md`](../e2e_checklist_new_features.md).

Рекомендуется проверять после изменений:
- стартовая: лучшие поездки / обновления / общий чат / карта / fullscreen;
- поездка: рейтинг, маршрут, медиа, чат, fullscreen;
- права доступа: владелец vs не-владелец.

### Wall (Travel Journal) smoke
- `/wall`: создать карточку, drag/resize, сохранить позицию после reload.
- Переключение режимов Доска/Список/Сетка; возврат в выбранный режим после открытия поездки.
- Редактирование: фон/прозрачность/аватар (файл и альбом)/GPS-маршрут/emoji-стикеры.
- Рейтинг на карточке отображается при наличии оценок.
- Кнопка назад из поездки возвращает на `/wall` при переходе со стены.
- Автотестов WallPage пока нет (TODO).
