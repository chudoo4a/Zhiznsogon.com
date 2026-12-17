# Tech Stack

## Backend
- **Python 3.12+**
- **FastAPI** — HTTP API
- **Pydantic** — схемы запросов/ответов
- **SQLAlchemy + SQLite** — хранение данных (MVP)
- **JWT** — аутентификация
- **pytest** — тесты

## Frontend
- **React 18 + TypeScript**
- **Vite** — сборка/dev server
- **MUI (Material UI)** — UI-компоненты
- **React Router** — маршрутизация
- **Leaflet / react-leaflet** — карта, маркеры, линии, слои
- **Vitest + React Testing Library** — тесты

## Карты и геоданные
- Базовые слои: **OpenStreetMap**, **Esri World Imagery**, **CyclOSM**
- Форматы маршрутов: **GPX / KML / TCX** (импорт/парсинг)
- Геометрия: haversine для расстояний, downsampling опорных точек

## Инфраструктура/локальная разработка
- Linux/WSL-friendly dev
- Скрипты запуска/перезапуска backend
- Локальные артефакты (БД, uploads, logs) не коммитятся

## Почему такой стек
- Быстрый MVP с понятной поддержкой.
- FastAPI + Pydantic дают прозрачный API-контракт.
- Leaflet удобен для маршрутов/маркеров и кастомных слоёв.
- SQLite снижает порог входа для локальной разработки.
