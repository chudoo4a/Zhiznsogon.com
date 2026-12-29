import { FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Box,
  TextField,
  Typography,
  Alert,
  Stack,
  Avatar,
  Checkbox,
  FormControlLabel,
} from "@mui/material";
import { AppButton, AppCard } from "../components/ui";
import { MapContainer, Marker, TileLayer, useMapEvents } from "react-leaflet";
import L from "leaflet";
import { apiFetch, getApiBase } from "../api/client";
import { useAuth } from "../contexts/AuthContext";
import { authedImgUrl } from "../utils/mediaUrl";

import markerIcon2x from "leaflet/dist/images/marker-icon-2x.png";
import markerIcon from "leaflet/dist/images/marker-icon.png";
import markerShadow from "leaflet/dist/images/marker-shadow.png";
delete (L.Icon.Default.prototype as unknown as { _getIconUrl?: unknown })._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
});

function ClickPicker({ onPick }: { onPick: (lat: number, lng: number) => void }) {
  useMapEvents({
    click(e) {
      onPick(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

export default function ProfilePage() {
  const { user, refreshMe } = useAuth();
  const navigate = useNavigate();
  const [displayName, setDisplayName] = useState("");
  const [homeLat, setHomeLat] = useState<number | null>(null);
  const [homeLng, setHomeLng] = useState<number | null>(null);
  const [locationHidden, setLocationHidden] = useState(false);
  const [showMap, setShowMap] = useState(false);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);

  useEffect(() => {
    if (user) {
      setDisplayName(user.display_name || "");
      setHomeLat(typeof user.home_lat === "number" ? user.home_lat : null);
      setHomeLng(typeof user.home_lng === "number" ? user.home_lng : null);
      setLocationHidden(Boolean(user.location_hidden));
    }
  }, [user]);

  if (!user) return null;

  const avatarSrc = user.avatar_url
    ? authedImgUrl(getApiBase(), user.avatar_url)
    : null;

  async function onSave(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setOk(null);
    setSaving(true);
    try {
      const body: Record<string, unknown> = { display_name: displayName.trim() };
      body.home_lat = homeLat;
      body.home_lng = homeLng;
      body.location_hidden = locationHidden;
      await apiFetch("/auth/me", {
        method: "PATCH",
        body: JSON.stringify(body),
      });
      await refreshMe();
      setOk("Сохранено");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка сохранения");
    } finally {
      setSaving(false);
    }
  }

  async function onAvatarChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setOk(null);
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      await apiFetch("/auth/me/avatar", { method: "POST", body: form });
      await refreshMe();
      setOk("Аватар обновлён");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки аватара");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  function onPickOnMap(lat: number, lng: number) {
    setHomeLat(Number(lat.toFixed(6)));
    setHomeLng(Number(lng.toFixed(6)));
  }

  function clearHomePoint() {
    setHomeLat(null);
    setHomeLng(null);
  }

  const mapCenter: [number, number] =
    homeLat != null && homeLng != null ? [homeLat, homeLng] : [55.751244, 37.618423];

  return (
    <Box data-ui-module="Profile: профиль пользователя" data-ui-note="Профиль, аватар, домашняя точка, настройки приватности" sx={{ maxWidth: 600 }}>
      <Typography variant="h4" gutterBottom>
        Профиль
      </Typography>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {ok && <Alert severity="success" sx={{ mb: 2 }}>{ok}</Alert>}
      <AppCard sx={{ p: 3 }}>
        <Stack spacing={2}>
          <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
            <Avatar src={avatarSrc || undefined} sx={{ width: 72, height: 72 }}>
              {(user.display_name || user.username || "?").slice(0, 1).toUpperCase()}
            </Avatar>
            <Box>
              <Typography variant="subtitle2">Аватар</Typography>
              <AppButton component="label" variant="outlined" size="small" disabled={uploading}>
                {uploading ? "Загрузка..." : "Выбрать изображение"}
                <input type="file" hidden accept="image/*" onChange={onAvatarChange} />
              </AppButton>
            </Box>
          </Box>
          <Box component="form" onSubmit={onSave}>
            <Stack spacing={2}>
              <TextField label="Имя (отображаемое)" value={displayName} onChange={(e) => setDisplayName(e.target.value)} fullWidth />
              <TextField label="Email" value={user.email} fullWidth disabled helperText="Email пока нельзя изменить" />
              <TextField label="Логин" value={user.username} fullWidth disabled />
              <Typography variant="subtitle1">Точка по умолчанию (для карты)</Typography>
              <Box>
                {homeLat != null && homeLng != null ? (
                  <Typography variant="body2" sx={{ mb: 1 }}>
                    Выбрано: {homeLat.toFixed(6)}, {homeLng.toFixed(6)}
                  </Typography>
                ) : (
                  <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
                    Не задано
                  </Typography>
                )}
                <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap" }}>
                  <AppButton variant="outlined" onClick={() => setShowMap((v) => !v)}>
                    {showMap ? "Закрыть карту" : "Указать на карте"}
                  </AppButton>
                  {(homeLat != null || homeLng != null) && (
                    <AppButton variant="outlined" color="error" onClick={clearHomePoint}>
                      Очистить точку
                    </AppButton>
                  )}
                </Box>
              </Box>
              <FormControlLabel
                control={<Checkbox checked={locationHidden} onChange={(e) => setLocationHidden(e.target.checked)} />}
                label="Скрывать моё местоположение на карте от других пользователей"
              />
              {showMap && (
                <Box sx={{ height: 300, width: "100%", border: "1px solid #9bbad1", borderRadius: 1, overflow: "hidden" }}>
                  <MapContainer center={mapCenter} zoom={12} style={{ height: "100%", width: "100%" }}>
                    <TileLayer
                      attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                      url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                    />
                    <ClickPicker onPick={onPickOnMap} />
                    {homeLat != null && homeLng != null && <Marker position={[homeLat, homeLng]} />}
                  </MapContainer>
                </Box>
              )}
              <Box sx={{ display: "flex", gap: 2 }}>
                <AppButton type="submit" variant="contained" disabled={saving}>{saving ? "Сохранение..." : "Сохранить"}</AppButton>
                <AppButton variant="outlined" onClick={() => navigate("/")}>На главную</AppButton>
              </Box>
            </Stack>
          </Box>
        </Stack>
      </AppCard>
    </Box>
  );
}
