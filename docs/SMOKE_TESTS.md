# Smoke tests (post-migration V2)

Quick manual checks after deploy or local run.

## Prerequisites
- Backend running (e.g. `uvicorn api.main:app --host 0.0.0.0 --port 8000`), DB migrated/init as needed.
- Frontend dev: `cd frontend && npm run dev` (http://localhost:5173), `VITE_API_BASE_URL=http://localhost:8000`.
- Or prod: frontend built and served by Nginx (see `deploy/nginx.conf.example`), API proxied.

## Checks
1. **Health**: `GET /health` returns 200 and `{"status":"healthy",...}`.
2. **Register/Login (API or UI)**: create user / log in; UI stores token in `sessionStorage`, header shows user name.
3. **Auth guard**: opening `/` without login redirects to `/login`.
4. **Trips list**: empty state or list loads (`GET /trips`); create a trip (name required).
5. **Trip detail**: open trip → page loads (`GET /trips/:id`), route section shown (if `route_json` present).
6. **Media upload**: upload an image (JPEG/PNG/WebP) to the trip → appears in gallery with thumbnail (`thumb_url`).
7. **Map markers**: if media has coordinates, markers appear; click marker shows popup with thumb.
8. **Bind by map click**: select “Привязать на карте” on a photo → click map → coordinates saved (`PATCH /media/:id`), marker appears.
9. **Drag marker**: drag a marked photo marker → new coordinates saved, list/map update.
10. **Unbind**: “Отвязать” clears coordinates.
11. **Delete media**: inline confirm “Да, удалить” → `DELETE /media/:id`, item removed (file moved to trash on server per backend behavior).
12. **File/Thumb headers (optional)**: open file URL → response has `X-Content-Type-Options: nosniff` and `Content-Disposition`; thumb URL returns JPEG with same header.
13. **Logout**: logout clears token and redirects to login when accessing protected routes.

## Notes
- Magic bytes: uploading a non-image file with image extension should be rejected for photos (400/validation error).
- CORS: browser devtools should not show CORS errors when using allowed origins.
