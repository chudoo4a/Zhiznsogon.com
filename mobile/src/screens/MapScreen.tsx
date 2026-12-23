import React, { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { getMyLatestLocation, type LocationPoint } from "../api/location";

export function MapScreen() {
  const [point, setPoint] = useState<LocationPoint | null>(null);
  const [sharingEnabled, setSharingEnabled] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const r = await getMyLatestLocation();
      setPoint(r.point);
      setSharingEnabled(r.sharing_enabled);
    } catch (e: any) {
      setError(e.message || "Не удалось загрузить геоданные");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  return (
    <View style={styles.container}>
      <Text style={styles.title}>Карта / Геопозиция</Text>
      <View style={styles.card}>
        <Text style={styles.section}>Статус</Text>
        <Text style={styles.meta}>Передача геопозиции: {sharingEnabled ? "включена" : "выключена (по умолчанию)"}</Text>
        <Text style={styles.meta}>Режим MVP: ручная/пакетная отправка (без постоянного трекинга).</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.section}>Последняя точка</Text>
        {loading ? <ActivityIndicator /> : error ? <Text style={styles.error}>{error}</Text> : point ? (
          <>
            <Text style={styles.meta}>Lat: {point.lat.toFixed(6)} / Lng: {point.lng.toFixed(6)}</Text>
            <Text style={styles.meta}>Возраст: {Math.round(point.age_seconds / 60)} мин {point.is_stale ? "(устарело)" : "(актуально)"}</Text>
            <Text style={styles.meta}>Источник: {point.source || "—"}</Text>
          </>
        ) : (
          <Text style={styles.meta}>Точек пока нет.</Text>
        )}
      </View>

      <Pressable style={styles.button} onPress={() => { void load(); }}>
        <Text style={styles.buttonText}>Обновить</Text>
      </Pressable>

      <Text style={styles.hint}>Следующий шаг (5.x): кнопка «Отметиться сейчас», локальная очередь и batch sync.</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 16, backgroundColor: "#E5F0FA", gap: 12 },
  title: { fontSize: 22, fontWeight: "700", color: "#1a2b3c" },
  card: { backgroundColor: "#fff", borderRadius: 12, padding: 14, borderWidth: 1, borderColor: "#cfe1ef", gap: 6 },
  section: { fontSize: 16, fontWeight: "700", color: "#1a2b3c" },
  meta: { fontSize: 14, color: "#445566", lineHeight: 20 },
  button: { minHeight: 48, borderRadius: 10, backgroundColor: "#b7d7ef", alignItems: "center", justifyContent: "center" },
  buttonText: { color: "#000", fontSize: 16, fontWeight: "600" },
  hint: { fontSize: 13, color: "#5b6a75", lineHeight: 18 },
  error: { color: "#a33", fontSize: 14 },
});
