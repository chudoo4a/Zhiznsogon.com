# Runbook

## Локальный запуск

### Backend
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

Проверка: `http://localhost:8000/health`

### Frontend
```bash
cd frontend
npm install
npm run dev
```

UI: `http://localhost:5173`

## Перезапуск backend (скрипт)
```bash
bash scripts/restart_backend.sh
```

Лог по умолчанию: `/tmp/backend_v2.log`

## Проверки

### API тесты
```bash
pytest -q
```

### Frontend тесты
```bash
cd frontend
npm test -- --run
```

## Типичные проблемы

### `GET /chat/general` / новые эндпоинты возвращают 404
- Запущен старый backend-процесс. Перезапустить backend после изменений.

### Ошибки 401 после действий
- Токен истёк/невалиден. Перелогиниться.

### Маршрут/фото не отображаются
- Проверить, что маршрут сохранён (`route_json`) и у фото есть координаты.
- Для фото рядом с маршрутом включён визуальный snap к линии (координаты в БД не меняются автоматически).

### Порт 8000 занят
```bash
ss -tlnp | grep 8000
```
Остановить лишний процесс и запустить backend снова.
