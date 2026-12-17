# P3 (деплой) — краткие заметки (вариант A)

Цель: единый origin — Nginx отдаёт `frontend/dist`, проксирует API на uvicorn/gunicorn.

## Dev

- Backend: `uvicorn api.main:app --host 0.0.0.0 --port 8000` (CORS разрешён для `http://localhost:5173`).
- Frontend: `cd frontend && npm run dev` (порт 5173), `VITE_API_BASE_URL=http://localhost:8000`.

## Prod (идея)

- Собрать фронт: `cd frontend && npm ci && npm run build` → папка `frontend/dist`.
- Nginx:
  - `location /` → `root .../frontend/dist`, `try_files $uri $uri/ /index.html;`
  - `location /api/` или прокси на конкретные пути (`/auth`, `/trips`, `/media`, `/routes`, `/health`) → `proxy_pass http://127.0.0.1:8000;` + заголовки `X-Forwarded-*`.
- Установить `TRAVEL_CORS_ORIGINS` в прод-домен(ы) если API вызывается с другого origin (в варианте A обычно не нужно).
- Заголовки безопасности (рекомендация): `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` (или по необходимости), CSP по минимуму.
- Медиа: сейчас отдача через FastAPI (`FileResponse`) — временно ок; позже рассмотреть X-Accel-Redirect или object storage.

## Переменные окружения (backend)

- `TRAVEL_DATABASE_URL` (опц.), `TRAVEL_JWT_SECRET`, `TRAVEL_CORS_ORIGINS`, лимиты загрузки и т.д. (см. код).

Это черновик; детали уточнять под сервер/CI.
