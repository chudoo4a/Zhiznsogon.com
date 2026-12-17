# Zhiznsogon.com (Travel Website v2)

Веб-приложение для путешествий: личные поездки с маршрутами на карте, фото/медиа с геопривязкой, чат поездки и лента обновлений.

> Текущая активная ветка: `v2`

## Возможности

- **Авторизация**: регистрация и вход (JWT).
- **Профиль**: имя, аватар, домашняя точка на карте.
- **Стартовая страница**: карта профилей + лента обновлений поездок (поиск, скролл, переход к поездке).
- **Мои поездки**: список поездок, предпросмотр маршрута/точек на карте, быстрый переход к деталям.
- **Страница поездки**:
  - карта с переключением слоёв (OpenStreetMap / Esri World Imagery / CyclOSM);
  - загрузка маршрута (GPX/KML/TCX) и отображение линии/старт/финиш;
  - рисование/редактирование маршрута на карте (точки, перетаскивание, отмена, расчёт длины, сохранение);
  - фото/медиа: загрузка, привязка к карте, перетаскивание маркеров, удаление (для владельца);
  - чат поездки.
- **Доступ**: просмотр поездок/медиа/чата для авторизованных пользователей; изменения — только владелец поездки.

## Стек технологий

### Backend
- Python 3.12+
- FastAPI
- SQLAlchemy + SQLite (MVP)
- JWT (аутентификация)
- pytest (тесты)

### Frontend
- React 18 + TypeScript
- Vite
- MUI (Material UI)
- React Router
- Leaflet / react-leaflet
- Vitest + React Testing Library

## Структура проекта (основное)

```text
api/                 # FastAPI приложение, схемы, HTTP endpoints
core/                # бизнес-логика/инфраструктура (auth, db, routes, media)
frontend/            # React + Vite клиент
tests/               # pytest (api/core/db/media/routes/integration/...)
docs/wiki/           # wiki-документация в репозитории
scripts/             # служебные скрипты (restart/smoke и т.п.)
```

## Быстрый запуск (локально)

### 1) Backend
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

API: `http://localhost:8000` (health: `/health`)

### 2) Frontend
```bash
cd frontend
npm install
npm run dev
```

UI: `http://localhost:5173`

## Тесты

```bash
# Backend
pytest -q

# Frontend
cd frontend && npm test -- --run
```

Текущее состояние (на момент обновления README): **248 pytest + 15 Vitest** тестов.

## Документация

- Wiki в репозитории: [`docs/wiki/Home.md`](docs/wiki/Home.md)
- Архитектура: [`docs/wiki/Architecture.md`](docs/wiki/Architecture.md)
- Тестирование: [`docs/wiki/Testing.md`](docs/wiki/Testing.md)
- Запуск/Runbook: [`docs/wiki/Runbook.md`](docs/wiki/Runbook.md)
- E2E чек-лист новых фич: [`docs/e2e_checklist_new_features.md`](docs/e2e_checklist_new_features.md)

## Основные проектные решения

- **MVP-хранилище**: SQLite + простая схема/инициализация, чтобы быстро развивать функционал.
- **Карта/маршруты**: Leaflet с переключаемыми tile-слоями; маршруты хранятся как точки (JSON) и могут импортироваться из GPX/KML/TCX.
- **Read-only просмотр**: поездки можно открыть из ленты (для авторизованных), но мутации защищены проверкой владельца.
- **Лента событий**: события поездок пишутся в БД; при чтении схлопываются burst-однотипные действия.
- **Тестопригодность**: чистая гео/route-логика вынесена в утилиты с unit-тестами; API покрыт pytest.

## Безопасность и локальные данные

Не коммитить:
- `.env`, ключи/секреты
- локальные БД (`*.db`)
- `uploads/`
- `logs/`
- `frontend/node_modules/`
