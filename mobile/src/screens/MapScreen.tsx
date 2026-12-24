import React, { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Alert, Pressable, StyleSheet, Text, View } from "react-native";
import { useAuth } from "../auth/AuthContext";
import { getMyLatestLocation, type LocationPoint } from "../api/location";
import { getPendingPoints } from "../location/queue";
import { flushQueue, markAndSyncNow } from "../location/sync";

export function MapScreen() {
  const { user } = useAuth();
  const userId = user?.id;
  const [point, setPoint] = useState<LocationPoint | null>(null);
  const [sharingEnabled, setSharingEnabled] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [pendingCount, setPendingCount] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const refreshPending = useCallback(async () => {
    if (!userId) {
      setPendingCount(0);
      return;
    }
    try {
      setPendingCount((await getPendingPoints(userId)).length);
    } catch {
      // keep previous count
    }
  }, [userId]);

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
      await refreshPending();
    }
  }, [refreshPending]);

  useEffect(() => {
    void load();
  }, [load]);

  async function onMarkNow() {
    if (!userId) return;
    try {
      setBusy(true);
      const r = await markAndSyncNow(userId);
      Alert.alert(
        "Геопозиция",
        `Отправлено: ${r.accepted}, дубликаты: ${r.duplicates}, отклонено: ${r.rejected}, в очереди: ${r.queued}`,
      );
      await load();
    } catch (e: any) {
      await refreshPending();
      Alert.alert("Не удалось отправить", e.message || "Точка сохранится в очередь при следующей попытке");
    } finally {
      setBusy(false);
    }
  }

  async function onFlush() {
    if (!userId) return;
    try {
      setBusy(true);
      const r = await flushQueue(userId);
      Alert.alert(
        "Синхронизация",
        `Отправлено: ${r.accepted}, дубликаты: ${r.duplicates}, отклонено: ${r.rejected}, в очереди: ${r.queued}`,
      );
      await load();
    } catch (e: any) {
      await refreshPending();
      Alert.alert("Ошибка синхронизации", e.message || "Проверьте сеть и попробуйте снова");
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={styles.container}>
      <Text style={styles.title}>Карта / Геопозиция</Text>
      <View style={styles.card}>
        <Text style={styles.section}>Статус</Text>
        <Text style={styles.meta}>Передача геопозиции: {sharingEnabled ? "включена" : "выключена (по умолчанию)"}</Text>
        <Text style={styles.meta}>Режим MVP: ручная пакетная отправка (без постоянного трекинга).</Text>
        <Text style={styles.meta}>В очереди: {pendingCount}</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.section}>Последняя точка</Text>
        {loading ? (
          <ActivityIndicator />
        ) : error ? (
          <Text style={styles.error}>{error}</Text>
        ) : point ? (
          <>
            <Text style={styles.meta}>Lat: {point.lat.toFixed(6)} / Lng: {point.lng.toFixed(6)}</Text>
            <Text style={styles.meta}>Возраст: {Math.round(point.age_seconds / 60)} мин {point.is_stale ? "(устарело)" : "(актуально)"}</Text>
            <Text style={styles.meta}>Источник: {point.source || "—"}</Text>
          </>
        ) : (
          <Text style={styles.meta}>Точек пока нет.</Text>
        )}
      </View>

      <Pressable style={[styles.button, busy && styles.buttonDisabled]} onPress={() => { void onMarkNow(); }} disabled={busy || !userId}>
        <Text style={styles.buttonText}>{busy ? "Работаем..." : "Отметиться сейчас"}</Text>
      </Pressable>
      <Pressable style={[styles.secondaryButton, busy && styles.buttonDisabled]} onPress={() => { void onFlush(); }} disabled={busy || !userId}>
        <Text style={styles.secondaryButtonText}>Отправить очередь</Text>
      </Pressable>
      <Pressable style={[styles.secondaryButton, busy && styles.buttonDisabled]} onPress={() => { void load(); }} disabled={busy}>
        <Text style={styles.secondaryButtonText}>Обновить статус</Text>
      </Pressable>

      <Text style={styles.hint}>Если сети нет, точка останется в локальной очереди и отправится позже.</Text>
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
  buttonDisabled: { opacity: 0.6 },
  buttonText: { color: "#000", fontSize: 16, fontWeight: "600" },
  secondaryButton: { minHeight: 48, borderRadius: 10, backgroundColor: "#fff", borderWidth: 1, borderColor: "#9bbad1", alignItems: "center", justifyContent: "center" },
  secondaryButtonText: { color: "#1a2b3c", fontSize: 15, fontWeight: "600" },
  hint: { fontSize: 13, color: "#5b6a75", lineHeight: 18 },
  error: { color: "#a33", fontSize: 14 },
});
