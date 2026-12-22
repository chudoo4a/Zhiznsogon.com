# UI Guidelines (Travel Website)

Короткий рабочий стандарт для доработок интерфейса. Основан на текущем коде ветки `design/ui-unification`.

## 1. Базовые принципы
- Не ломать карту/Leaflet, маршруты, drag-resize, чат, стену.
- Сначала визуальная консистентность, потом рефакторинг.
- Новый UI делать через тему и общие обёртки, а не через разовые hex-стили.
- Любые рискованные изменения — маленькими коммитами.

## 2. Токены (source of truth)
Файл: `frontend/src/theme.ts` (`uiTokens` + `appTheme`).

- Фон страницы/поверхностей: `#E5F0FA`
- Primary кнопка: `#b7d7ef` (hover `#9cc7e8`), текст `#000000`
- Граница: `#9bbad1`
- Текст основной: `#1a2b3c`
- Текст вторичный: `#5b6a75`
- Ошибка: `#b00020` / `color="error"`
- Радиусы: sm 4 / md 8 / lg 12 / pill 999

Правило: в обычных React/MUI-компонентах не добавлять новые hex-цвета без причины. Использовать `theme`/`sx` токены (`background.default`, `text.primary`, `text.secondary`, `divider`, `error`).

Исключения (не трогать без отдельной задачи): Leaflet-маркеры/popups/иконки, route/segment цвета данных, drag-resize логика.

## 3. Кнопки
Использовать `frontend/src/components/ui/AppButton.tsx`.

- Основное действие: `variant="contained"` (primary).
- Второстепенное/нейтральное: `variant="outlined"` или `variant="text"` по контексту.
- Опасное действие: `color="error"` (обычно `outlined`/`text`).
- Для ссылок-навигации: `component={Link}` / `to=...`.
- Не использовать сырой `<button>` для UI-кнопок, если нет технической причины.
- Не задавать ad-hoc цвета кнопок (`bgcolor: "#..."`) кроме обоснованных overlay-сценариев.

Do:
```tsx
<AppButton variant="contained" onClick={save}>Сохранить</AppButton>
<AppButton variant="outlined" color="error" onClick={remove}>Удалить</AppButton>
```

Don't:
```tsx
<button style={{ background: '#1976d2', color: '#fff' }}>Сохранить</button>
```

## 4. Карточки / панели
Использовать `frontend/src/components/ui/AppCard.tsx` для обычных панелей/контейнеров.

- Карточка по умолчанию: светлый фон темы, граница `#9bbad1`, без тяжёлой тени.
- Внутренние отступы обычно `p: 2` (или 1.5/2.5 по контексту).
- Заголовок панели: `Typography variant="h6"`.

Не превращать drag/layout-объекты (wall card с абсолютным позиционированием) в рефакторинг ради красоты.

## 5. Поля и формы
- `TextField`/`Select` — через MUI, подписи на русском.
- Ошибки показывать явно (`error`, `helperText` или `Alert`/`Typography color="error"`).
- Для submit-форм использовать `onSubmit` + `type="submit"`.
- Состояние загрузки/отправки: `disabled` + текст «Сохранение…/Загрузка…».

Шаблон:
```tsx
<Box component="form" onSubmit={onSubmit} sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
  <TextField label="Название" value={name} onChange={...} required fullWidth />
  {error && <Alert severity="error">{error}</Alert>}
  <AppButton type="submit" variant="contained" disabled={saving}>
    {saving ? "Сохранение..." : "Сохранить"}
  </AppButton>
</Box>
```

## 6. Состояния UI
Обязательные состояния для новых фич:
- Loading: `CircularProgress` или явный текст.
- Empty: понятный текст («Пока нет…») с `color="text.secondary"`.
- Error: читаемое сообщение (`Alert` или `Typography color="error"`), не только console.
- Disabled/busy: кнопки блокируются при асинхронной операции.

Минимальный паттерн:
```tsx
{loading && <CircularProgress size={24} />}
{error && <Alert severity="error">{error}</Alert>}
{!loading && items.length === 0 && <Typography color="text.secondary">Пока нет данных</Typography>}
```

## 7. Модалки
Использовать `frontend/src/components/ui/AppModal.tsx` для новых модалок.
Уже используется в: `TripExpensesModal`, модалка комментария отрезка (`TripDetailPage`).

Правила:
- overlay затемняет фон; клик по overlay закрывает, клик внутри — нет.
- контейнер по центру, `maxHeight` + `overflowY: auto`.
- фон панели в теме, граница `#9bbad1`.
- кнопки действий/закрытия — `AppButton`.
- для нестандартного заголовка передавать `title` как ReactNode; для fullscreen-карты/особых случаев возможна локальная модалка, но стиль держать тот же.

## 8. Типографика и отступы
- Заголовок страницы: `h4/h5` (по текущему экрану).
- Заголовок панели/карточки: `h6`.
- Вторичный текст: `color="text.secondary"`.
- Базовые отступы: 4/8/12/16px (`gap: 1/2`, `p: 1/2`).

## 9. Карта / Leaflet / оверлеи
- Не менять логику `MapContainer`, `useMapEvents`, fitBounds, route drawing, bind-media flow.
- `BaseMapLayers` и `CompassOverlay` использовать как есть.
- Для кнопок поверх карты важна читаемость (допустим полупрозрачный фон).
- Не ломать fullscreen/resize/drag поведения.
- Цвета маршрутов/сегментов (данные, не UI-тема): `frontend/src/utils/routeColors.ts` (`SEGMENT_COLORS`, `DEFAULT_SEGMENT_COLOR`, `assignRouteColors`).

### Кнопки поверх карты (обязательно)
Все кнопки, наложенные **на саму карту** (overlay controls поверх `MapContainer`/карты), использовать в едином стиле:
- компонент: `AppButton` + `variant="outlined"` + `sx={MAP_OVERLAY_BUTTON_SX}` (или `sx={{ ...MAP_OVERLAY_BUTTON_SX, ... }}` для точечных переопределений);
- константа: `frontend/src/components/ui/mapOverlaySx.ts` (экспорт через `frontend/src/components/ui/index.ts`);
- стиль: полупрозрачный светлый фон, чёткий контур, читаемый тёмный текст (`#1a2b3c`), blur, без тяжёлой тени — в одном визуальном ряду с кнопками `+/-` и слоями карты.

Не применять этот стиль к кнопкам вне карты (панели, модалки, формы) — там обычные варианты `AppButton`. 

## 10. Исключения (не унифицировать вслепую)
- `TripRating.tsx` — кастомные звёзды (half-star логика).
- Emoji-пикеры / выбор фона/обложки (маленькие tile-кнопки) — можно оставлять кастомными, но в палитре.
- Leaflet popup/marker HTML-строки — не переписывать в MUI-компоненты.
- Fullscreen map overlays — спец-кейсы, не обязаны использовать `AppModal`.

## 11. Чеклист перед коммитом UI
- [ ] Кнопки выглядят одинаково на обычном фоне и поверх карты.
- [ ] Нет новых «случайных» hex-цветов в обычных компонентах.
- [ ] Ошибки/disabled/loading состояния видимы.
- [ ] Не затронута логика маршрута/карты/чата/стены.
- [ ] `cd frontend && npx tsc --noEmit` (без новых ошибок).
- [ ] Точечные тесты/ручной smoke для затронутого экрана.
