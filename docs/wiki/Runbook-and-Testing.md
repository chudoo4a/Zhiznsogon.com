# Runbook and Testing

## Локальный запуск

### Backend
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Тесты

### Backend / API
```bash
pytest -q
pytest -q tests/api
```

### Frontend
```bash
cd frontend && npm test -- --run
```

## Текущее покрытие (срез)
- Pytest: **248** тестов
- Vitest: **15** тестов
- Итого: **263**

## Что важно проверять вручную (smoke)
- Стартовая: карта профилей, лента, поиск, переход в поездку, возврат на стартовую.
- Чужая поездка: открывается, но без редактирования/удаления/загрузки.
- Своя поездка: редактирование маршрута, загрузка фото, привязка маркеров, чат.
- Карта: переключение OSM/Esri/CyclOSM, fullscreen, масштабирование фото-маркеров.
