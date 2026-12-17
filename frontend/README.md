# Frontend (V2, Vite + React + TypeScript)

Каркас миграции с Streamlit. Бэкенд: FastAPI (см. корень репозитория).

## Запуск (dev)

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Откройте http://localhost:5173. API по умолчанию: `VITE_API_BASE_URL=http://localhost:8000` (CORS разрешён на бэкенде для localhost:5173).

## P0 (зафиксировано в коде/плане)

- CORS: на бэкенде включён `CORSMiddleware` (dev: localhost:5173), настраивается через `TRAVEL_CORS_ORIGINS`.
- Auth (MVP): токен хранится в `sessionStorage` после логина (`/auth/login`). Целевое решение см. в ревью: предпочтительно httpOnly cookie + refresh; текущий Bearer в памяти/sessionStorage — временный компромисс (риск XSS).
- Контракты: пока используются пути без `/api/v1` как в текущем API; планируется введение версионирования (`/api/v1/...`) и полей `url`/`thumb_url` для медиа.

## Дальше

См. план миграции в обсуждении задачи (этапы 0–7: trips, карта react-leaflet, галерея, bind mode, upload/delete).
