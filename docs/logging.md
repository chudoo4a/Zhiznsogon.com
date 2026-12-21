# Сквозное логирование

## Цели
- Проследить цепочку: действие пользователя (UI) -> HTTP запрос -> роутер/сервис/БД/файлы -> ответ/ошибка.
- Быстро находить сбои по `request_id`, `trip_id`, `user_id`, `event`.

## Backend (FastAPI)
- Middleware логирует каждый запрос: `method`, `path`, `status`, `duration_ms`, `request_id`, `user_id`.
- Контекст `request_id`/`user_id` хранится в `contextvars` (`core/observability.py`) и автоматически добавляется в формат логов.
- Мутации/ключевые действия логируются через `log_event(...)` с полями:
  - `event` (например `trip.update.start/ok`, `media.upload`, `expenses.create.ok`)
  - `user_id`, `trip_id`/`media_id`/`expense_id`/`wall_item_id`
  - бизнес-метрики без чувствительных данных (например `route_points_count`, `route_manual_count`, `route_labeled_count`, `amount`, `rating`)
- Ошибки: middleware пишет stacktrace (`request_failed`), доменные ошибки логируются с `warning/error`.
- Не логировать: пароли, токены, cookie, Authorization, полные тела запросов с персональными данными, бинарные файлы.

## Frontend
- `frontend/src/utils/logger.ts` — единый JSON-лог в console (`[app] ...`).
- `apiFetch` логирует `api.ok/api.error/api.network_error` с `method`, `path`, `status`, `durationMs`, `requestId`.
- Ключевые UX-действия логируются отдельно (например `route.save.start/ok/error` с количеством точек/ручных/именованных).
- Глобальные ошибки: `window.error` и `unhandledrejection`.

## Правило для дальнейших работ
Любая новая фича/эндпоинт/фоновая операция должна добавлять:
1. Лог старта действия (входные идентификаторы + безопасные параметры).
2. Лог успеха (результирующие идентификаторы/счётчики).
3. Лог ошибки/конфликта/валидации (код/причина без секретов).
4. Корреляцию по `request_id` (backend) и `requestId` (frontend).

## Состояние объектов (lightweight)

- `POST /client-logs` — принимает небольшие клиентские события (ошибки/действия UI) и пишет их в backend-лог с `request_id/user_id`.
- `trip_route_versions` (миграция `0003_trip_route_versions`) — снимки маршрута при изменении (`route_json` + счётчики точек/manual/labeled + distance/format/source/user/time). Позволяет понять, что было сохранено при конкретном действии.
- `GET /trips/{trip_id}/route-versions` (owner) — просмотр истории версий маршрута.
