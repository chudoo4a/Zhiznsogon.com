import React, { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, FlatList, Pressable, RefreshControl, StyleSheet, Text, View } from "react-native";
import { listTrips, type Trip } from "../api/trips";

export function TripsScreen({ navigation }: any) {
  const [items, setItems] = useState<Trip[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (silent = false) => {
    try {
      if (!silent) setLoading(true);
      setError(null);
      setItems(await listTrips());
    } catch (e: any) {
      setError(e.message || "Не удалось загрузить поездки");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  if (loading) return <View style={styles.center}><ActivityIndicator size="large" /></View>;

  return (
    <View style={styles.container}>
      {error ? <Text style={styles.error}>{error}</Text> : null}
      <FlatList
        data={items}
        keyExtractor={(it) => it.id}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => { setRefreshing(true); void load(true); }} />}
        contentContainerStyle={{ gap: 10, paddingBottom: 24 }}
        ListEmptyComponent={<Text style={styles.empty}>Поездок пока нет.</Text>}
        renderItem={({ item }) => (
          <Pressable style={styles.card} onPress={() => navigation.navigate("TripDetail", { tripId: item.id })}>
            <Text style={styles.name}>{item.name}</Text>
            <Text style={styles.meta}>{item.visibility === "public" ? "Публичная" : "Приватная"}{typeof item.route_distance_km === "number" ? ` · ${item.route_distance_km.toFixed(1)} км` : ""}</Text>
            {!!item.description && <Text numberOfLines={2} style={styles.desc}>{item.description}</Text>}
          </Pressable>
        )}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 16, backgroundColor: "#E5F0FA" },
  center: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: "#E5F0FA" },
  card: { backgroundColor: "#fff", borderRadius: 12, padding: 14, borderWidth: 1, borderColor: "#cfe1ef", gap: 4, minHeight: 48 },
  name: { fontSize: 17, fontWeight: "700", color: "#1a2b3c" },
  meta: { fontSize: 13, color: "#5b6a75" },
  desc: { fontSize: 14, color: "#445566", lineHeight: 20 },
  empty: { color: "#556677", fontSize: 15, paddingTop: 20, textAlign: "center" },
  error: { color: "#a33", marginBottom: 8 },
});
