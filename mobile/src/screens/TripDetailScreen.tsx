import React, { useEffect, useState } from "react";
import { ActivityIndicator, ScrollView, StyleSheet, Text, View } from "react-native";
import { getTrip, type Trip } from "../api/trips";

export function TripDetailScreen({ route }: any) {
  const tripId = route.params?.tripId as string;
  const [trip, setTrip] = useState<Trip | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!tripId) {
      setLoading(false);
      setError("Поездка не найдена");
      return;
    }
    (async () => {
      try {
        setLoading(true);
        setError(null);
        const t = await getTrip(tripId);
        setTrip(t);
      } catch (e: any) {
        setError(e.message || "Не удалось загрузить поездку");
      } finally {
        setLoading(false);
      }
    })();
  }, [tripId]);

  if (loading) return <View style={styles.center}><ActivityIndicator size="large" /></View>;
  if (error) return <View style={styles.center}><Text style={styles.error}>{error}</Text></View>;
  if (!trip) return <View style={styles.center}><Text style={styles.error}>Поездка не найдена</Text></View>;

  return (
    <ScrollView style={styles.container} contentContainerStyle={{ gap: 12, paddingBottom: 24 }}>
      <Text style={styles.title}>{trip.name}</Text>
      <View style={styles.card}>
        <Text style={styles.meta}>Видимость: {trip.visibility === "public" ? "Публичная" : "Приватная"}</Text>
        {typeof trip.route_distance_km === "number" && <Text style={styles.meta}>Дистанция: {trip.route_distance_km.toFixed(2)} км</Text>}
      </View>
      <View style={styles.card}>
        <Text style={styles.section}>Описание</Text>
        <Text style={styles.body}>{trip.description?.trim() || "Описание пока пустое."}</Text>
      </View>
      <View style={styles.card}>
        <Text style={styles.section}>Карта/маршрут</Text>
        <Text style={styles.meta}>Read-only просмотр маршрута будет добавлен следующим шагом (mobile map component).</Text>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 16, backgroundColor: "#E5F0FA" },
  center: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: "#E5F0FA", padding: 20 },
  title: { fontSize: 24, fontWeight: "700", color: "#1a2b3c" },
  card: { backgroundColor: "#fff", borderRadius: 12, padding: 14, borderWidth: 1, borderColor: "#cfe1ef", gap: 6 },
  section: { fontSize: 16, fontWeight: "700", color: "#1a2b3c" },
  body: { fontSize: 15, color: "#334455", lineHeight: 22 },
  meta: { fontSize: 14, color: "#556677", lineHeight: 20 },
  error: { color: "#a33", fontSize: 15, textAlign: "center" },
});
