# P3 (деплой) — краткие заметки (вариант A)

Цель: единый origin — Nginx отдаёт `frontend/dist`, проксирует API на uvicorn/gunicorn.

## Dev

- Backend: `uvicorn api.main:app --host 0.0.0.0 --port 8000` (CORS разрешён для `http://localhost:5173`).
- Frontend: `cd frontend && npm run dev` (порт 5173), `VITE_API_BASE_URL=http://localhost:8000`.

## Prod (идея)

- Собрать фронт: `cd frontend && npm ci && npm run build` → папка `frontend/dist`.
- Nginx:
  - `location /` → `root .../frontend/dist`, `try_files $uri $uri/ /index.html;`
  - Проксировать API пути (`/auth`, `/trips`, `/media`, `/routes`, `/health`, `/api/*` если появится) → `proxy_pass http://127.0.0.1:8000;` с `X-Forwarded-For/Proto/Host`.
- Установить `TRAVEL_CORS_ORIGINS` в прод-домен(ы) если API вызывается с другого origin (в варианте A обычно не нужно).
- Заголовки безопасности (рекомендация, на Nginx/app): `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` (или по необходимости), `Referrer-Policy`, CSP по минимуму. В API уже добавлен `X-Content-Type-Options` для отдачи файлов/thumb.
- Медиа: сейчас отдача через FastAPI (`FileResponse`). Временно ок; при росте — X-Accel-Redirect или object storage.
- Rate limit: рекомендован на Nginx (или отдельном слое) для `/auth/*` и `/media/upload`.
- Логи: сейчас файлы в `logs/` + stdout; в проде — ротация и централизованный сбор, healthchecks (`/health`).

## Реализовано в коде (P3-частично)

- Валидация magic bytes для изображений при загрузке (JPEG/PNG/GIF/WebP).
- Заголовки `X-Content-Type-Options: nosniff` и `Content-Disposition` при скачивании файлов; `X-Content-Type-Options` для thumb.
- CORS настраивается через `TRAVEL_CORS_ORIGINS`.

## Чеклист выкатки (минимум)

1. Бэкенд: настроить env (`TRAVEL_JWT_SECRET`, `TRAVEL_CORS_ORIGINS`, БД/пути), запустить uvicorn/gunicorn за Nginx.
2. Фронт: `cd frontend && npm ci && npm run build`, раздать `frontend/dist` через Nginx (см. `deploy/nginx.conf.example`).
3. Проверить: логин, список/создание поездок, детали, карта, загрузка фото, привязка/drag/отвязка, удаление, отдача thumb/file.
4. Отключить/архивировать Streamlit после стабилизации.

## Переменные окружения (backend)

- `TRAVEL_ENV=production` — включает fail-fast: требуется `TRAVEL_JWT_SECRET` (иначе запуск падает).
- `TRAVEL_JWT_SECRET` — обязательна в production (длинный случайный секрет). Опционально `TRAVEL_JWT_SECRET_FILE`.
- `TRAVEL_CORS_ORIGINS` — явно задайте список origin для продакшена (через запятую).
- `TRAVEL_DATABASE_URL`, `TRAVEL_MAX_UPLOAD_BYTES`, `TRAVEL_MAX_ROUTE_FILE_BYTES` и др. (см. код).

Остальное (WAF/rate limit на edge, централизованные логи/метрики, миграции БД/хранилища в прод-процессе) — инфраструктура/ops.
