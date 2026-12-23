# Mobile (Expo / React Native)

MVP-скелет Android-приложения (ручная установка APK, без публикации в стор).

## Что уже есть
- Expo + TypeScript skeleton
- Auth flow (login/register/logout) через существующий backend (`/auth/*`, Bearer token)
- Нижние вкладки: Лента / Поездки / Карта / Профиль
- Заглушки экранов для следующих этапов (GPS queue/sync, trips/map data)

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
3. `eas build -p android --profile preview`
4. Скачать APK и установить вручную на устройство

(Профиль EAS нужно добавить в `eas.json` на этапе 6.1.)
