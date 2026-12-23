import React, { useCallback, useEffect, useState } from "react";
import { Alert, Pressable, StyleSheet, Text, View } from "react-native";
import { useAuth } from "../auth/AuthContext";
import { getLocationSettings, updateLocationSettings, type LocationSettings } from "../api/location";

export function ProfileScreen() {
  const { user, logout } = useAuth();
  const [settings, setSettings] = useState<LocationSettings | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setSettings(await getLocationSettings());
    } catch (e: any) {
      Alert.alert("Ошибка", e.message || "Не удалось загрузить настройки");
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function patch(patchData: Partial<LocationSettings>) {
    try {
      setBusy(true);
      const next = await updateLocationSettings(patchData);
      setSettings(next);
    } catch (e: any) {
      Alert.alert("Ошибка", e.message || "Не удалось сохранить настройки");
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={styles.container}>
      <Text style={styles.title}>Профиль</Text>
      <View style={styles.card}>
        <Text style={styles.name}>{user?.display_name || user?.username}</Text>
        <Text style={styles.meta}>@{user?.username}</Text>
        <Text style={styles.meta}>{user?.email}</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.section}>GPS (MVP)</Text>
        <Text style={styles.meta}>Передача: {settings?.sharing_enabled ? "включена" : "выключена"}</Text>
        <Text style={styles.meta}>Режим: {settings?.mode || "manual"}</Text>
        <Text style={styles.meta}>Видимость: {settings?.visibility === "public" ? "public" : "private"}</Text>

        <View style={styles.row}>
          <Pressable style={[styles.smallBtn, busy && styles.disabled]} disabled={busy} onPress={() => { void patch({ sharing_enabled: !(settings?.sharing_enabled), mode: !settings?.sharing_enabled ? "manual" : "off" }); }}>
            <Text style={styles.smallBtnText}>{settings?.sharing_enabled ? "Выключить" : "Включить"}</Text>
          </Pressable>
          <Pressable style={[styles.smallBtn, busy && styles.disabled]} disabled={busy} onPress={() => { void patch({ mode: "manual", sharing_enabled: true }); }}>
            <Text style={styles.smallBtnText}>Manual</Text>
          </Pressable>
          <Pressable style={[styles.smallBtn, busy && styles.disabled]} disabled={busy} onPress={() => { void patch({ mode: "periodic", sharing_enabled: true, interval_minutes: 15 }); }}>
            <Text style={styles.smallBtnText}>Periodic 15m</Text>
          </Pressable>
        </View>
        <View style={styles.row}>
          <Pressable style={[styles.smallBtn, busy && styles.disabled]} disabled={busy} onPress={() => { void patch({ visibility: "private" }); }}>
            <Text style={styles.smallBtnText}>Private</Text>
          </Pressable>
          <Pressable style={[styles.smallBtn, busy && styles.disabled]} disabled={busy} onPress={() => { void patch({ visibility: "public" }); }}>
            <Text style={styles.smallBtnText}>Public</Text>
          </Pressable>
        </View>
        <Text style={styles.hint}>По умолчанию OFF. Постоянный трекинг не используется.</Text>
      </View>

      <Pressable style={styles.logoutBtn} onPress={() => { void logout().catch((e: any) => Alert.alert("Ошибка", e.message || "Не удалось выйти")); }}>
        <Text style={styles.logoutText}>Выйти</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 20, backgroundColor: "#E5F0FA", gap: 12 },
  title: { fontSize: 22, fontWeight: "700", color: "#1a2b3c" },
  card: { backgroundColor: "#fff", borderRadius: 12, padding: 14, borderWidth: 1, borderColor: "#cfe1ef", gap: 8 },
  name: { fontSize: 18, fontWeight: "700", color: "#1a2b3c" },
  section: { fontSize: 16, fontWeight: "700", color: "#1a2b3c" },
  meta: { fontSize: 14, color: "#445566", lineHeight: 20 },
  row: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  smallBtn: { minHeight: 44, paddingHorizontal: 12, borderRadius: 10, backgroundColor: "#b7d7ef", alignItems: "center", justifyContent: "center" },
  smallBtnText: { color: "#000", fontSize: 14, fontWeight: "600" },
  disabled: { opacity: 0.6 },
  hint: { fontSize: 12, color: "#5b6a75", lineHeight: 18 },
  logoutBtn: { minHeight: 48, borderRadius: 10, backgroundColor: "#fff", borderWidth: 1, borderColor: "#9bbad1", alignItems: "center", justifyContent: "center", marginTop: 8 },
  logoutText: { color: "#1a2b3c", fontSize: 16, fontWeight: "600" },
});
