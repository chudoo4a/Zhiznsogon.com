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

API URL берётся из `EXPO_PUBLIC_API_BASE_URL`, иначе из `app.json -> expo.extra.apiBaseUrl` (по умолчанию `http://10.0.2.2:8000` — только для Android-эмулятора).

Для реального телефона задайте URL backend (LAN IP или HTTPS-туннель):
```bash
EXPO_PUBLIC_API_BASE_URL=http://192.168.x.x:8000 npx expo start
```
В preview-сборку значение попадает из env на момент `eas build` (или пропишите его в `eas.json -> build.preview.env`).

Cleartext HTTP включён через `expo-build-properties` (`android.usesCleartextTraffic: true`) — нужно для локального LAN-теста; для production используйте HTTPS.

## Сборка APK (preview, вручную)
1. Установить EAS CLI: `npm i -g eas-cli`
2. `eas login`
3. `cd mobile && EXPO_PUBLIC_API_BASE_URL=https://your-api.example eas build -p android --profile preview`
4. Скачать APK и установить вручную на устройство (разрешить установку из неизвестного источника)

`eas.json` уже содержит профиль `preview` (android `apk`, internal distribution).
