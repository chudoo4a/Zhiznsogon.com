# Mobile Implementation Plan (Android APK, manual)

Статус: план реализации (маленькие коммиты).  
Основа: `docs/mobile-mvp-spec.md`, `docs/rfc-location-sharing.md`.

## Принципы

- Backend first (контракт и данные), потом mobile skeleton.
- Alembic — канон схемы (`TRAVEL_AUTO_INIT_DB=0` в prod, миграции до старта).
- Маленькие коммиты, каждый коммит — проверяемое состояние.
- GPS only batch/store-and-forward (без постоянного live-tracking).
- UI mobile отдельный (touch-first), web не ломаем.

## Фаза 0 — Подготовка (1 коммит)

### Commit 0.1 — `docs: lock mobile API contracts and MVP scope`
**Файлы**
- `docs/mobile-mvp-spec.md` (уточнения по итогам ревью)
- `docs/mobile-implementation-plan.md` (этот план)
- (опц.) `docs/rfc-location-sharing.md` ссылка/синхронизация терминов

**Содержание**
- Зафиксировать MVP endpoints/поля (auth bearer, location batch/latest/live/settings).
- Зафиксировать naming: `client_point_id`, `sharing_enabled`, `mode`.
- Зафиксировать non-goals (no websocket live tracking, no background always-on).

**Проверка**
- Документы согласованы между собой (термины/endpoint names).

---

## Фаза 1 — Backend: модель и миграции (2-3 коммита)

### Commit 1.1 — `db: add location settings and points tables`
**Файлы**
- `core/db/models.py` (новые ORM модели)
- `alembic/versions/0009_location_sharing.py` (или следующий номер по истории)
- `core/database.py` (только если нужен импорт модели в metadata bootstrap; без raw SQL DDL)

**Схема (MVP)**
- `user_location_settings`
  - `user_id` PK/FK -> users.id (CASCADE)
  - `sharing_enabled` bool not null default false
  - `mode` varchar not null default `manual` (`off|manual|periodic`)
  - `interval_minutes` int null
  - `visibility` varchar not null default `private`
  - `updated_at` datetime not null
- `user_location_points`
  - `id` PK
  - `user_id` FK -> users.id (CASCADE)
  - `device_id` varchar null
  - `client_point_id` varchar not null
  - `lat` float not null
  - `lng` float not null
  - `accuracy_m` float null
  - `recorded_at` datetime not null
  - `received_at` datetime not null
  - `source` varchar null (`android`)
  - `mode` varchar null
  - Unique: `(user_id, device_id, client_point_id)` (или fallback unique с NULL-safe стратегией)
- `user_last_locations` (для быстрого чтения карты)
  - `user_id` PK/FK
  - `point_id` FK/null
  - `lat/lng/accuracy_m/recorded_at/received_at/source` (денормализация для MVP)

**Проверка**
- `alembic upgrade head` на SQLite.
- `alembic upgrade head` на Postgres (CI/локально при наличии).

### Commit 1.2 — `api: add location schemas and repository/service layer`
**Файлы**
- `api/schemas.py` (request/response модели)
- `core/repos/location.py` (новый)
- `core/services/location_service.py` (новый)
- (опц.) `core/database.py` реэкспорт convenience-функций не добавлять (предпочесть repo/service)

**Контракты (MVP)**
- `LocationBatchRequest` (`device_id`, `points[]`)
- `LocationPointIn` (`client_point_id`, `lat`, `lng`, `accuracy_m?`, `recorded_at`, `source?`, `mode?`)
- `LocationBatchResponse` (`accepted/duplicates/rejected/last_received_at`)
- `LocationLatestResponse`, `LocationLiveResponse`, `LocationSettings*`

**Бизнес-правила**
- Валидация координат/времени.
- Идемпотентность по `client_point_id`.
- Batch принимает частично валидные наборы? (MVP: проще reject whole batch на schema error; duplicates считать отдельно).
- Upsert `user_last_locations` только если точка новее.

**Проверка**
- unit/service tests на дедуп и "новее/старее".

### Commit 1.3 — `tests: cover location repo/service rules`
**Файлы**
- `tests/unit/test_location_service.py` (новый)
- (опц.) `tests/api/test_location_api.py` (скелет)

**Тесты**
- дедупликация `client_point_id`
- старый пакет не перетирает last location
- sharing disabled -> batch/store поведение по принятому правилу (лучше хранить можно, но не публиковать; финально зафиксировать в spec)

---

## Фаза 2 — Backend: API endpoints (2-3 коммита)

### Commit 2.1 — `api: add location settings and batch endpoints`
**Файлы**
- `api/routers/location.py` (новый)
- `api/main.py` (include_router)
- `api/schemas.py` (при необходимости)

**Endpoints**
- `GET /api/location/settings`
- `PATCH /api/location/settings`
- `POST /api/location/batch`

**Auth**
- Только `Depends(get_current_user)`.
- Использовать Bearer token (совместимо с текущим web auth).

**Проверка**
- API tests: unauthorized/authorized/validation/duplicate batch.

### Commit 2.2 — `api: add latest/live location read endpoints`
**Файлы**
- `api/routers/location.py`
- `core/services/location_service.py`
- `core/repos/location.py`

**Endpoints**
- `GET /api/location/me/latest`
- `GET /api/location/live`

**Правила выдачи**
- `me/latest` возвращает только текущего пользователя.
- `live` фильтрует по privacy policy (`sharing_enabled`, `visibility`, self rules).
- Добавить `age_seconds`, `is_stale` (порог из config).

**Проверка**
- API tests: privacy filtering, stale flag, empty state.

### Commit 2.3 — `api: harden location endpoint limits`
**Файлы**
- `api/routers/location.py`
- `core/config.py` (лимиты/порог stale)
- `tests/api/test_location_api.py`

**Содержание**
- лимит точек в batch (например 100)
- ограничение частоты (минимум базовый rate limit / policy)
- аккуратные ошибки валидации

**Проверка**
- tests на oversized batch / invalid coords / future timestamp.

---

## Фаза 3 — Backend: совместимость и наблюдаемость (1-2 коммита)

### Commit 3.1 — `auth/docs: document mobile bearer flow`
**Файлы**
- `docs/mobile-mvp-spec.md` (уточнить фактический контракт)
- (опц.) `README.md` краткая ссылка на mobile docs

**Содержание**
- Явно описать: mobile использует `access_token` из login/register JSON.
- Описать сценарий истечения токена (MVP: повторный login).

### Commit 3.2 — `tests: regression for web auth + location`
**Файлы**
- `tests/api/test_auth.py` (доп. кейсы при необходимости)
- `tests/api/test_location_api.py`

**Проверка**
- существующие auth сценарии не сломаны
- location endpoints проходят на SQLite (и в CI на Postgres через Alembic migration flow)

---

## Фаза 4 — Mobile skeleton (Expo) (2-3 коммита)

> Отдельная папка/проект (рекомендуется `mobile/` в этом repo или отдельный repo). Ниже — вариант `mobile/` в монорепо.

### Commit 4.1 — `mobile: bootstrap expo ts app`
**Файлы**
- `mobile/` (Expo scaffold)
- `mobile/app.json` / `mobile/app.config.ts`
- `mobile/package.json`, `mobile/tsconfig.json`

**Содержание**
- Expo + TypeScript scaffold
- базовая навигация (tabs + stack)
- env config для API base URL

**Проверка**
- локальный запуск dev server
- сборка TypeScript

### Commit 4.2 — `mobile: implement auth session (shared account)`
**Файлы**
- `mobile/src/api/client.ts`
- `mobile/src/auth/*`
- `mobile/src/screens/LoginScreen.tsx`
- `mobile/src/screens/RegisterScreen.tsx`
- `mobile/src/screens/ProfileScreen.tsx`

**Содержание**
- login/register против существующего backend
- хранение `access_token` в SecureStore
- загрузка `/auth/me`
- logout

**Проверка**
- логин тем же аккаунтом, что и web
- restart app -> сессия восстанавливается (если токен валиден)

### Commit 4.3 — `mobile: add trips/map read screens (MVP)`
**Файлы**
- `mobile/src/screens/TripsScreen.tsx`
- `mobile/src/screens/TripDetailScreen.tsx`
- `mobile/src/screens/MapScreen.tsx`
- `mobile/src/api/trips.ts`

**Содержание**
- список поездок/детали (read-first)
- карта с просмотром маршрута/точек
- pull-to-refresh, empty/error states

**Проверка**
- smoke на реальном API

---

## Фаза 5 — Mobile GPS batch (2-4 коммита)

### Commit 5.1 — `mobile: location permissions and settings UI`
**Файлы**
- `mobile/src/screens/LocationSettingsScreen.tsx` (или секция в Profile)
- `mobile/src/location/settings.ts`

**Содержание**
- переключатель sharing (OFF default)
- режим Manual/Periodic
- статус permission

### Commit 5.2 — `mobile: local queue for GPS points`
**Файлы**
- `mobile/src/location/queue.ts`
- `mobile/src/location/types.ts`
- `mobile/src/storage/*`

**Содержание**
- capture point -> save pending
- status counts (`pending/sent/failed`)
- dedup local by `client_point_id`

### Commit 5.3 — `mobile: batch sync to backend`
**Файлы**
- `mobile/src/location/sync.ts`
- `mobile/src/api/location.ts`

**Содержание**
- flush batch to `POST /api/location/batch`
- retry/backoff
- mark sent / keep failed

### Commit 5.4 — `mobile: map/latest location integration`
**Файлы**
- `mobile/src/screens/MapScreen.tsx`
- `mobile/src/api/location.ts`

**Содержание**
- manual "Отметиться сейчас"
- "Отправить сейчас"
- отображение latest/live + stale status

**Проверка**
- offline -> queue grows -> online -> batch delivered
- duplicates не плодятся

---

## Фаза 6 — APK сборка и ручная раздача (1-2 коммита)

### Commit 6.1 — `mobile: configure eas preview apk build`
**Файлы**
- `mobile/eas.json`
- `mobile/app.config.ts`
- `docs/mobile-mvp-spec.md` (обновить фактические команды)

**Содержание**
- профиль `preview` (android apk)
- package name/versioning
- icons/splash (минимум)

### Commit 6.2 — `docs: add APK smoke test checklist`
**Файлы**
- `docs/mobile-release-checklist.md` (новый)

**Содержание**
- установка APK вручную
- auth/GPS/offline/privacy smoke
- rollback/known issues

---

## Порядок реализации (строго рекомендованный)

1. Commit 1.1 (миграции/модели)
2. Commit 1.2 (schemas + repo/service)
3. Commit 1.3 (unit tests)
4. Commit 2.1-2.3 (API endpoints + API tests)
5. Commit 3.1-3.2 (docs + regression)
6. Commit 4.1-4.3 (Expo skeleton + auth + read screens)
7. Commit 5.1-5.4 (GPS queue/sync)
8. Commit 6.1-6.2 (APK build + checklist)

## Минимальный Definition of Done (mobile MVP)

- Пользователь входит в mobile тем же аккаунтом, что и в web.
- На mobile можно включить/выключить передачу геопозиции (OFF по умолчанию).
- В Manual режиме точка ставится и отправляется (или попадает в очередь offline).
- Batch upload идемпотентен (без дублей).
- Web/backend не сломаны (auth + существующие API тесты зелёные).
- Собран APK (preview) и установлен вручную на Android.

## Риски и как резать объём

- **Риск:** фоновые ограничения Android съедят время.  
  **Срез:** в MVP только Manual + foreground Periodic (без background service).
- **Риск:** конфликт token/cookie модели.  
  **Срез:** только Bearer token для mobile, cookie оставить web-only как есть.
- **Риск:** сложная карта на мобильном.  
  **Срез:** read-only карта + latest/live точки, без редактора маршрута.
