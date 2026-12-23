import React from "react";
import { StyleSheet, Text, View } from "react-native";

export function FeedScreen() {
  return (
    <View style={styles.container}>
      <Text style={styles.title}>Лента</Text>
      <Text style={styles.text}>Здесь будет лента публичных поездок/событий (MVP read-only).</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 20, backgroundColor: "#E5F0FA" },
  title: { fontSize: 22, fontWeight: "700", color: "#1a2b3c", marginBottom: 8 },
  text: { fontSize: 16, color: "#445566", lineHeight: 22 },
});
