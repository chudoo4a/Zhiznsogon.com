# Mobile (Expo / React Native)

MVP-скелет Android-приложения (ручная установка APK, без публикации в стор).

## Что уже есть
- Expo + TypeScript skeleton
- Auth flow (login/register/logout) через существующий backend (`/auth/*`, Bearer token)
- Нижние вкладки: Лента / Поездки / Карта / Профиль
- Поездки: список из `/trips` + экран деталей поездки
- Карта/Гео: чтение `/location/me/latest` (статус последней точки), без постоянного трекинга
- Заглушки/следующие этапы: GPS queue + batch sync (`/location/batch`), реальный map view

## Требования
- Node.js + npm
- Android Studio / Android SDK (для локальной сборки) или EAS CLI

## Запуск (dev)
```bash
cd mobile
npm install
npm run start
```

Для Android эмулятора API по умолчанию: `http://10.0.2.2:8000` (см. `app.json -> expo.extra.apiBaseUrl`).

## Сборка APK (preview, вручную)
1. Установить EAS CLI: `npm i -g eas-cli`
2. `eas login`
3. `cd mobile && eas build -p android --profile preview`
4. Скачать APK и установить вручную на устройство (разрешить установку из неизвестного источника)

`eas.json` уже содержит профиль `preview` (android `apk`, internal distribution).
