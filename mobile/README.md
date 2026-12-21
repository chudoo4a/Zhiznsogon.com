# Mobile (M0 prototype, Expo / React Native)

Отдельный мобильный клиент (Plan B) поверх существующего FastAPI backend.

## Что входит в M0
- Логин / регистрация
- Список моих поездок
- Просмотр поездки (маршрут на карте + фото)

## Запуск (dev)
```bash
cd mobile
npm install
npx expo start
```

По умолчанию API: `http://10.0.2.2:8000` (Android emulator -> localhost хоста).
Для реального устройства задайте:

```bash
EXPO_PUBLIC_API_BASE_URL="http://<LAN-IP>:8000" npx expo start
```

## Сборка APK (EAS)
```bash
cd mobile
npm install
npx eas build -p android --profile preview
```

## Примечания
- Auth: Bearer token (`/auth/login`, `/auth/me`), токен хранится в SecureStore.
- Web (`frontend/`) и backend контракты не менялись.
- Для загрузки карты/фото на устройстве backend должен быть доступен по сети.
