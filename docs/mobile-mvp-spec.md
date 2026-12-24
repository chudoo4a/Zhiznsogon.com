# Mobile MVP Spec (Android APK, manual install)

Статус: черновик для реализации (не опубликовано в сторах).  
Дата: 2026-03-17

## 1. Цели и ограничения

### Цели MVP
- Android-приложение (APK), установка вручную (без Google Play).
- Единый аккаунт с текущим web (тот же backend, те же пользователи/пароли).
- Передача GPS **пакетами** (store-and-forward), без постоянного онлайн-трекинга.
- Отдельный mobile UI (touch-first), а не сжатая версия web.

### Не входит в MVP
- Публикация в Google Play / App Store.
- Постоянный live-tracking (WebSocket/SSE как основной канал).
- Полный web-функционал 1:1 (сложный wall drag/resize, полный desktop route-editor).
- Фоновый трекинг «всегда включён» по умолчанию.

## 2. Рекомендуемый стек

- **Клиент:** React Native + Expo (TypeScript).
- **Сборка APK:** EAS Build (`preview` profile, internal distribution) или локальный Gradle build.
- **Навигация:** React Navigation (bottom tabs + native stack).
- **Сеть/API:** единый FastAPI backend.
- **Хранение токена:** SecureStore (не cookie).
- **Локальная очередь GPS:** SQLite (expo-sqlite) или AsyncStorage для MVP (лучше SQLite).
- **Карты:** `react-native-maps` (MVP) / MapLibre (если позже нужен кастом стиля/слои).
- **Геолокация:** `expo-location` (foreground first).

Причина выбора: быстрый путь до APK, нативные permissions/GPS, общий язык (TS) с web, отдельный UI.

## 3. Mobile IA / Экраны (MVP)

### Навигация (нижние вкладки)
1. **Лента** (Start)
2. **Поездки** (My/Trips list)
3. **Карта**
4. **Профиль**

Детали открываются поверх вкладок (stack screens).

### Экраны и назначение

#### A. Auth
- **LoginScreen**
  - поля: логин/email, пароль, remember me (опц.)
  - действия: Войти, Перейти к регистрации
- **RegisterScreen**
  - email, username, password, display_name
  - действия: Создать аккаунт

#### B. Лента (Start)
- Список последних публичных событий/поездок (упрощённый)
- Переход в детали поездки
- Pull-to-refresh

#### C. Поездки
- Список моих поездок (карточки)
- Фильтр: мои / публичные (опц. MVP+)
- Переход в детали поездки
- (MVP+) создать поездку (минимальная форма)

#### D. Детали поездки (read-first)
- Название, автор, описание
- Маршрут на карте (просмотр)
- Фото/медиа (просмотр)
- Базовые метаданные (дата, дистанция и т.д.)
- Действия (owner): редактировать позже (не MVP)

#### E. Карта
- Карта с последней известной позицией пользователя (если включено)
- Публичные поездки/точки (только то, что разрешено backend policy)
- Кнопка «Обновить»
- Индикатор свежести (`обновлено 5 мин назад` / `давно`)

#### F. Профиль / Настройки
- Профиль пользователя (display name, avatar)
- Приватность/видимость
- Блок GPS:
  - переключатель «Передавать геопозицию» (OFF по умолчанию)
  - режим: `Manual` / `Periodic (15 мин)` (MVP)
  - кнопка «Отметиться сейчас»
  - статус очереди (`в очереди N точек`, `последняя отправка`)
  - кнопка «Отправить сейчас»
- Выход из аккаунта

### Состояния экранов (обязательно)
Для каждого экрана: `loading`, `empty`, `error`, `offline` (если применимо), `no-permission` (для GPS/карты).

## 4. Touch-first UX (палец, не мышь)

### Базовые правила
- Touch target: **минимум 44x44dp** (лучше 48dp), отступы между кнопками.
- Никаких hover-зависимостей (всё доступно по tap).
- Основные действия в нижней зоне экрана (one-hand).
- Частые действия: bottom tab / FAB / нижняя action bar.
- Текст и иконки с подписями для критичных действий.

### Паттерны взаимодействия
- **Tap** — открыть/выбрать.
- **Long press** (опц.) — контекстное меню (только если есть дублирующий явный способ).
- **Swipe вниз** — pull-to-refresh в списках.
- **Bottom sheet** — быстрые действия/фильтры/подтверждения (вместо мелких web-модалок).
- **Full-screen screen** — формы/детали/редактирование (вместо перегруженных диалогов).

### Карта (touch)
- Жесты: pan, pinch-zoom, double-tap zoom.
- Кнопки зума/геопозиции/обновления — крупные, не перекрывают системные жесты.
- Маркеры и hit-area крупнее визуальной иконки.
- Не использовать мелкие hover tooltip; информация по маркеру — через bottom sheet/card.

### Опасные действия
- Подтверждение явным диалогом/листом: «Удалить» / «Отмена».
- Кнопка удаления не должна быть мелкой иконкой без текста в критичных сценариях.

### Клавиатура и формы
- Корректный keyboard type (email, number).
- Кнопка submit доступна при открытой клавиатуре.
- Валидация ошибок — текстом под полем, не только цветом.

### Доступность/система
- Safe area (status bar, gesture navigation).
- Поддержка крупного шрифта (без обрезания критичного текста).
- Контраст и читаемость на солнце (карта/кнопки).

## 5. Backend: что уже есть и что добавить

### Уже есть (можно использовать сразу)
- `POST /auth/register` — возвращает `user`, `access_token`, `token_type` (+ cookie для web).
- `POST /auth/login` — логин по username/email + password, возвращает `access_token`.
- `POST /auth/logout`
- `GET /auth/me`, `PATCH /auth/me`
- Загрузка/получение аватара: `POST /auth/me/avatar`, `GET /auth/me/avatar`, `GET /auth/avatar`

Это позволяет сделать **единый аккаунт** для web и mobile без отдельной системы пользователей.

### 5.1 Auth (mobile bearer flow) — фактический контракт

- Mobile использует **Bearer token из JSON** (`access_token`) из `POST /auth/register` или `POST /auth/login`.
- Cookie не нужны для mobile-клиента.
- Заголовок: `Authorization: Bearer <access_token>`.
- Текущий MVP: отдельного refresh-token endpoint нет; при истечении/401 клиент делает повторный login.
- `POST /auth/logout` для mobile можно вызывать опционально (клиент всё равно удаляет токен локально).

Пример:
```http
POST /auth/login
{"username":"alice","password":"***","remember_me":true}

-> 200 {"success":true,"user":{...},"access_token":"...","token_type":"bearer"}
```

### 5.2 Location API (реализовано в backend MVP)

См. также `docs/rfc-location-sharing.md`.

Реализованные endpoints:
- `GET /location/settings`
- `PATCH /location/settings`
- `POST /location/batch`
- `GET /location/me/latest`
- `GET /location/live`

Правила (MVP):
- `POST /location/batch` идемпотентен по `(user_id, device_id, client_point_id)`.
- Точки сохраняются store-and-forward; `last location` обновляется только если точка новее (`recorded_at`).
- Некорректные точки (например `recorded_at` более чем на 10 минут в будущем) отклоняются поштучно: ответ содержит `rejected` и `rejected_ids`, валидные точки батча принимаются.
- Размер batch <= 100; клиент режет очередь на чанки <= 100.
- `GET /location/me/latest` возвращает последнюю точку владельца (и `sharing_enabled`).
- `GET /location/live` возвращает только self или пользователей с `sharing_enabled=true` и `visibility=public`; точки старше `TRAVEL_LIVE_MAX_AGE_SECONDS` (по умолчанию 24 ч) не отдаются, ответ ограничен `TRAVEL_LIVE_MAX_ITEMS` (по умолчанию 500).
- `POST /location/batch` имеет per-user rate limit (`TRAVEL_LOCATION_RATE_LIMIT_PER_MINUTE`, по умолчанию 60; 0 — выключить), при превышении — 429.
- Даты в location-ответах сериализуются в UTC с суффиксом `Z`.
- Retention: `scripts/cleanup_location_history.py` (dry-run по умолчанию; `--apply --yes`, `--days`, env `TRAVEL_LOCATION_RETENTION_DAYS` по умолчанию 30) чистит старые точки и `user_last_locations`.

### 5.3 Контракт Location API (фактический)

#### `POST /location/batch` (auth required)
Принимает пакет точек (store-and-forward).

Request:
```json
{
  "device_id": "android-uuid",
  "points": [
    {
      "client_point_id": "uuid-1",
      "lat": 55.751244,
      "lng": 37.618423,
      "accuracy_m": 18.5,
      "recorded_at": "2026-03-17T10:00:00Z",
      "source": "android",
      "mode": "manual"
    }
  ]
}
```

Response:
```json
{
  "success": true,
  "accepted": 1,
  "duplicates": 0,
  "rejected": 0,
  "last_received_at": "2026-03-17T10:00:03Z"
}
```

Правила:
- Идемпотентность по `(user_id, device_id, client_point_id)` или `(user_id, recorded_at, lat, lng)` (лучше `client_point_id`).
- Валидация: lat/lng диапазоны, timestamp не из далёкого будущего, лимит размера батча (напр. 100).
- Rate limit на endpoint.

#### `GET /location/me/latest` (auth required)
Возвращает последнюю точку текущего пользователя и статус.

Response:
```json
{
  "success": true,
  "point": {
    "lat": 55.751244,
    "lng": 37.618423,
    "accuracy_m": 18.5,
    "recorded_at": "2026-03-17T10:00:00Z",
    "received_at": "2026-03-17T10:00:03Z",
    "age_seconds": 120,
    "is_stale": false
  },
  "sharing_enabled": true
}
```

#### `GET /location/live` (auth required, для карты)
Возвращает видимые пользователю last-known точки (с учётом privacy policy).

Response:
```json
{
  "success": true,
  "items": [
    {
      "user_id": "u1",
      "display_name": "User",
      "avatar_url": "/auth/avatar?uid=u1",
      "lat": 55.75,
      "lng": 37.61,
      "accuracy_m": 35.0,
      "recorded_at": "2026-03-17T10:00:00Z",
      "received_at": "2026-03-17T10:00:03Z",
      "age_seconds": 120,
      "is_stale": false
    }
  ]
}
```

#### `PATCH /location/settings` (auth required)
Настройки sharing для mobile.

Request:
```json
{
  "sharing_enabled": true,
  "mode": "manual",
  "interval_minutes": 15,
  "visibility": "private"
}
```

(Можно начать с подмножества: `sharing_enabled`, `mode`.)

## 6. Модель данных (предложение)

### Server (Postgres/SQLite через Alembic)
- `user_location_settings`
  - `user_id` PK/FK
  - `sharing_enabled` bool (default false)
  - `mode` (`off|manual|periodic`)
  - `interval_minutes` int (nullable)
  - `visibility` (`private|public`/и т.п.)
  - `updated_at`
- `user_location_points` (или last + history)
  - `id` PK
  - `user_id` FK
  - `device_id` text
  - `client_point_id` text (unique with user/device)
  - `lat`, `lng`, `accuracy_m`
  - `recorded_at`, `received_at`
  - `source`, `mode`
- `user_last_locations` (опц. денормализация для быстрого чтения карты)
  - `user_id` PK/FK
  - `last_point_id` / или дублированные поля lat/lng/recorded_at/received_at

MVP можно без history table, но с `client_point_id` для идемпотентности и отдельной last-location записью.

### Mobile local (очередь)
`pending_location_points` (SQLite):
- `client_point_id` (uuid, PK)
- `lat`, `lng`, `accuracy_m`
- `recorded_at`
- `mode` (`manual|periodic`)
- `status` (`pending|sending|failed|sent`)
- `attempts`, `last_error`, `created_at`

## 7. Политика GPS (пакетами, battery-safe)

- По умолчанию **OFF**.
- Режимы MVP:
  - `Manual` — только по кнопке.
  - `Periodic` — целевой режим «раз в 15 минут» (настройка сохраняется на сервере); автоматический планировщик в MVP-клиенте пока не реализован — отправка выполняется вручную.
- Если `sharing_enabled=false`, клиент не снимает и не отправляет точки (кнопки «Отметиться сейчас»/«Отправить очередь» вернут ошибку с просьбой включить передачу в Профиле).
- Локальная очередь привязана к `user_id`; при logout/401 очередь пользователя очищается; лимит очереди 500 точек (старые вытесняются).
- Не отправлять точку, если:
  - нет разрешения,
  - sharing выключен,
  - координата некорректна,
  - (опц.) смещение < 100м и прошло мало времени.
- Сеть недоступна -> точка в локальную очередь.
- Сеть появилась / пользователь нажал «Отправить» / периодический flush -> batch upload.
- Повтор отправки с backoff; успешные точки помечать `sent`.
- На сервере дедупликация по `client_point_id`.

## 8. Безопасность и приватность

- Тот же пользовательский аккаунт и backend policy.
- Токен хранить только в SecureStore.
- Все location endpoints — только auth.
- Sharing opt-in (выключено по умолчанию).
- Не писать точные координаты в обычные логи.
- Ограничить размер batch и частоту запросов.
- На карте показывать только данные, разрешённые политикой видимости.

## 9. Ручная сборка APK (шаги)

### Вариант A — EAS (рекомендуется для MVP)
1. Установить EAS CLI и залогиниться.
2. Настроить `eas.json` профиль `preview` (android `buildType: apk`).
3. Заполнить `app.config.ts/app.json`: `android.package`, имя, версия, permissions (`ACCESS_COARSE_LOCATION`, `ACCESS_FINE_LOCATION`, интернет).
4. `eas build -p android --profile preview`
5. Скачать APK из EAS, передать на телефон.
6. На телефоне разрешить установку из неизвестного источника и установить.

### Вариант B — локально
1. `npx expo prebuild -p android`
2. Настроить keystore (release).
3. `cd android && ./gradlew assembleRelease`
4. Забрать APK из `android/app/build/outputs/apk/release/`.

## 10. Smoke-test чеклист (перед раздачей APK)

- Логин/регистрация тем же аккаунтом, что и на web.
- Токен переживает перезапуск приложения (если remember/session policy).
- GPS OFF: ничего не отправляется.
- Manual ping: точка создаётся локально и уходит на сервер.
- Offline: точки копятся в очередь, после сети уходят батчем.
- Дубликаты не создаются при повторной отправке.
- Нет permission -> понятный экран/инструкция.
- Web и mobile видят один и тот же аккаунт/данные профиля.

## 11. Рекомендуемый порядок реализации (коротко)

1. Backend: location settings + batch endpoint + latest/live (Alembic).
2. Mobile skeleton: Expo + auth + tabs.
3. GPS queue + settings screen.
4. Trips/map read screens.
5. APK preview build + smoke tests.
