# Runbook (локальный запуск)

## Backend
Из корня проекта:

```bash
python3 -m uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

Полезные скрипты (если используются в окружении):
- `scripts/restart_backend.sh`

Логи (локально): `/tmp/backend_v2.log` (в текущей среде).

## Frontend
```bash
cd frontend
npm install
npm run dev
```

Обычно: http://localhost:5173

## Проверки
```bash
pytest -q tests/api
pytest -q
cd frontend && npm test -- --run
```

## Примечания
- Не коммитить `.env`, локальные БД, `uploads/`, `logs/`, `frontend/node_modules/`.
- Для изображений/аватаров используются защищённые URL; в UI токен может передаваться query-параметром где это необходимо.
