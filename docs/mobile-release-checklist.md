# Mobile Release Checklist (Android APK, manual)

Статус: MVP / ручная установка (без Google Play).

## 1. Перед сборкой

- [ ] Backend развёрнут и доступен по HTTPS/HTTP (для эмулятора `http://10.0.2.2:8000`).
- [ ] Применены Alembic миграции (`alembic upgrade head`), включая `0009_location_sharing`.
- [ ] Для сборки задан `EXPO_PUBLIC_API_BASE_URL` (или поправлен `mobile/app.json -> expo.extra.apiBaseUrl`); для реального телефона это не `10.0.2.2`/`localhost`. Для локального LAN-теста `expo-build-properties` разрешает cleartext HTTP, для production используйте HTTPS.
- [ ] В `mobile/app.json` корректны `android.package`, версия, permissions.
- [ ] Проверен login тем же аккаунтом, что и на web (backend `/auth/*`).

## 2. Сборка APK (preview)

```bash
cd mobile
npm install
npm i -g eas-cli
eas login
eas build -p android --profile preview
```

- [ ] Сборка завершилась успешно.
- [ ] APK скачан из EAS.

## 3. Установка на устройство

- [ ] APK передан на Android-устройство.
- [ ] Разрешена установка из неизвестного источника.
- [ ] Приложение устанавливается и запускается.

## 4. Smoke test (обязательный)

### Auth (единый аккаунт)
- [ ] Регистрация нового пользователя работает.
- [ ] Вход существующим web-аккаунтом работает.
- [ ] После перезапуска приложения сессия восстанавливается (если токен валиден).
- [ ] Logout очищает локальную сессию.

### Поездки (read-only)
- [ ] Список поездок загружается (`/trips`).
- [ ] Открывается экран деталей поездки.
- [ ] Pull-to-refresh работает.
- [ ] Ошибка сети отображается понятно.

### GPS / Location batch (MVP)
- [ ] По умолчанию sharing OFF.
- [ ] Настройки меняются (Manual/Periodic, Private/Public).
- [ ] «Отметиться сейчас» запрашивает permission.
- [ ] При разрешении точка создаётся и отправляется (accepted > 0).
- [ ] Повторная отправка той же точки не создаёт дубль (duplicates).
- [ ] При отсутствии сети точка остаётся в очереди.
- [ ] После восстановления сети «Отправить очередь» отправляет накопленные точки.
- [ ] `latest/live` отражают новую точку (с учётом privacy).

### Privacy
- [ ] Private пользователь не виден другим в `/location/live`.
- [ ] Public + sharing enabled виден (по policy backend).
- [ ] Self всегда видит свою последнюю точку в `/location/me/latest`.

## 5. Известные ограничения MVP

- Нет постоянного фонового трекинга (только ручная/batch отправка).
- Нет refresh-token flow (при 401 нужен повторный login).
- Карта пока read-only (без полного map UI/рендера маршрутов как в web).
- Нет публикации в Google Play (ручная установка APK).

## 6. Перед раздачей APK

- [ ] Зафиксирована версия (`mobile/app.json`, commit hash).
- [ ] Проверен API base URL (не локальный localhost для внешних устройств).
- [ ] Пройден smoke test на минимум 1 реальном Android устройстве.
- [ ] Известные проблемы записаны в issue/notes.
