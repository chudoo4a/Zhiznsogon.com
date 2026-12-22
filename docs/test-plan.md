# Test Plan (актуальный)

Обновлено: 2026-12-22 (ветка `design/ui-unification`).

## Уже есть (база)
- Pytest: **283+** тестов (API/core/db/routes/media/features/frontend-python helpers).
- Vitest: **43** теста (страницы/панели/route editor/utils, включая `tripMapMarkers` utils).
- CI: `pytest -q` (SQLite job), `alembic upgrade head` на чистой SQLite, `alembic upgrade head` + `pytest -q` на Postgres, frontend `tsc --noEmit` + `vitest`.

## P0 — стабильность данных (сделать следующим)

### Backend / API (pytest)
- [ ] `map_markers`: attach того же media повторно к тому же marker (idempotent, без дублей) — частично покрыто для album; добавить для photo-marker и повторный POST.
- [ ] `map_markers`: detach из album-маркера не удаляет marker (пустой album допустим по политике A).
- [ ] `map_markers`: attach к photo-маркеру с заменой фото (старое фото отвязывается, новое привязывается, coords обновлены).
- [ ] `map_markers`: move media между photo->photo и album->album/photo — проверка cleaned empty photo marker и сохранения album marker.
- [ ] `map_markers`: reorder пустой список / дубли / неизвестные id / частичный список (частично есть) — закрепить контракт.
- [ ] `map_markers`: create/update с невалидными coords/sort_order (NaN/inf/границы) на уровне schema.
- [ ] `map_markers`: доступ к public trip (anonymous read, если включён public read flag) — поведение согласовать с policy.
- [ ] Cascade: удаление media, привязанного к marker, не ломает list markers (FK/ответ API).
- [ ] Cascade: удаление user/trip с markers+expenses+media links (интеграционный smoke).

### Alembic/schema (CI/pytest smoke)
- [ ] Smoke: `alembic upgrade head` на чистой SQLite БД (уже в CI) + проверка наличия ключевых таблиц/индексов/unique constraints.
- [ ] Smoke: `alembic upgrade head` на чистой Postgres БД (уже в CI) + `pytest -q` (уже в CI) — оставить обязательным.
- [ ] Тест на соответствие ORM metadata и migration/bootstrap для `trip_map_markers`/`trip_map_marker_media` (уникальности/колонки).

### Frontend (vitest)
- [ ] `tripMapMarkers` utils: нормализация пустых/битых payload (`null media_items`, отсутствующий type, строковый sort_order).
- [ ] `tripMapMarkers` migration helper: идемпотентность по `doneFlag`/mapping, формирование payload для note/photo/album, фильтрация нестроковых mediaIds.
- [ ] Hook/flow тест (RTL): загрузка маркеров из API + отображение popup/focus при клике из нижнего меню (минимальный smoke).
- [ ] Hook/flow тест: ошибка reorder показывает actionError, локальное состояние не ломается.
- [ ] Hook/flow тест: attach фото к маркеру вызывает API attach и обновляет состояние после reload.

## P1 — регрессии и UX-поведение
- [ ] API: единый контракт ошибок для map-markers (404/403/400/422) — snapshot-like проверки.
- [ ] API: audit log events для marker mutations (создание/обновление/удаление/attach/detach/reorder) — smoke через caplog.
- [ ] Frontend: busy/disabled на delete/reorder/note-save (защита от double-submit) — RTL.
- [ ] Frontend: migration partial failure оставляет локальные записи и показывает понятную ошибку.
- [ ] Frontend: альбомный picker/preview (AppModal) — smoke рендер/закрытие/выбор.

## P2 — e2e / интеграция (когда стабилизируем P0-P1)
- [ ] E2E: drag-drop note/photo/album marker на карту -> marker появляется -> popup открывается.
- [ ] E2E: привязка фото к photo marker -> фото отображается в маркере/popup.
- [ ] E2E: привязка нескольких фото к album marker -> preview grid -> полноэкранный просмотр.
- [ ] E2E: клик по расходу в нижнем калькуляторе -> карта фокусится и popup калькулятора открывается.
- [ ] E2E: удаление marker/expense с подтверждением и корректным обновлением UI.

## P3 — производительность/надёжность (позже)
- [ ] Нагрузочный smoke: много markers/media на trip (пределы/пагинация, когда будем делать п.3 оптимизации).
- [ ] Offline/unstable network: повторная миграция localStorage после частичного сбоя.
- [ ] Postgres-specific: конкурентные attach/reorder на одном trip (unique/conflict поведение).

## Примечания
- Политика A (текущая): координаты media следуют marker coords при attach/move; original EXIF coords не восстанавливаются.
- Пустой `photo` marker авто-удаляется; пустой `album` marker допустим.
- `window.confirm` и fullscreen viewer — легаси/исключение, отдельные задачи если будем унифицировать.
