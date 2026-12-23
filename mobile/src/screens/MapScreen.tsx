import React from "react";
import { StyleSheet, Text, View } from "react-native";

export function MapScreen() {
  return (
    <View style={styles.container}>
      <Text style={styles.title}>Карта</Text>
      <Text style={styles.text}>Здесь будет карта (read-only) и блок GPS-статуса/ручной отметки.</Text>
      <Text style={styles.hint}>GPS по умолчанию OFF. Передача только пакетами (manual/periodic).</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 20, backgroundColor: "#E5F0FA" },
  title: { fontSize: 22, fontWeight: "700", color: "#1a2b3c", marginBottom: 8 },
  text: { fontSize: 16, color: "#445566", lineHeight: 22 },
  hint: { marginTop: 12, fontSize: 14, color: "#5b6a75", lineHeight: 20 },
});
