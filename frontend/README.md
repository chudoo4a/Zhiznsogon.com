# Frontend (V2, Vite + React + TypeScript)

Миграция с Streamlit на SPA. Бэкенд: FastAPI (корень репозитория).

## Запуск (dev)

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Откройте http://localhost:5173. API по умолчанию: `VITE_API_BASE_URL=http://localhost:8000` (CORS разрешён для localhost:5173).

## Сборка (prod)

```bash
cd frontend
npm ci
npm run build
```

Статика в `frontend/dist`. Раздача через Nginx (см. `deploy/nginx.conf.example` и `DEPLOY_P3.md`).

## Реализовано (P2/P4)

- Авторизация: логин, `GET /auth/me`, выход, защищённые маршруты (токен в `sessionStorage`, MVP).
- Поездки: список и создание, страница деталей `/trips/:id`.
- Карта (react-leaflet): маршрут (из `route_json`), маркеры фото с координатами, превью в popup; **drag маркера** обновляет координаты (`PATCH /media/{id}`).
- Медиа: загрузка (`POST /media/upload`), мини-галерея с превью (`thumb_url`), открытие файла, **привязка по клику на карте** (режим «Привязать на карте» → клик по карте → PATCH), отвязка, **удаление** (`DELETE /media/{id}`, файл переносится в корзину на сервере).
- Тесты: `npm test` (Vitest) — есть тесты LoginPage, HomePage (нужен Node/npm).

## Заметки

- Контракты API сейчас без `/api/v1`; на бэкенде есть CORS и заголовки безопасности для файлов/thumb (см. `DEPLOY_P3.md`).
- Дальнейшие улучшения: тосты/подтверждения, кластеры карты, E2E-тесты, выкатка по схеме A (Nginx + proxy API).
