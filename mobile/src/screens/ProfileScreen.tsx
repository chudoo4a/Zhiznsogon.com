import React from "react";
import { Alert, Pressable, StyleSheet, Text, View } from "react-native";
import { useAuth } from "../auth/AuthContext";

export function ProfileScreen() {
  const { user, logout } = useAuth();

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
        <Text style={styles.meta}>Передача геопозиции: OFF (по умолчанию)</Text>
        <Text style={styles.meta}>Режим: Manual / Periodic (будет подключён на этапе 5.x)</Text>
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
  card: { backgroundColor: "#fff", borderRadius: 12, padding: 14, borderWidth: 1, borderColor: "#cfe1ef", gap: 4 },
  name: { fontSize: 18, fontWeight: "700", color: "#1a2b3c" },
  section: { fontSize: 16, fontWeight: "700", color: "#1a2b3c", marginBottom: 4 },
  meta: { fontSize: 14, color: "#445566", lineHeight: 20 },
  logoutBtn: { minHeight: 48, borderRadius: 10, backgroundColor: "#b7d7ef", alignItems: "center", justifyContent: "center", marginTop: 8 },
  logoutText: { color: "#000", fontSize: 16, fontWeight: "600" },
});
