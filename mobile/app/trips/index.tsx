import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, FlatList, Pressable, RefreshControl, StyleSheet, Text, View } from "react-native";
import { Stack, useRouter } from "expo-router";
import { apiFetch } from "../../src/api/client";
import { useAuth } from "../../src/auth/AuthContext";
import type { TripSummary } from "../../src/types";

export default function TripsScreen() {
  const { user, logout } = useAuth();
  const router = useRouter();
  const [trips, setTrips] = useState<TripSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      setError(null);
      const data = await apiFetch<{ trips: TripSummary[] }>("/trips");
      setTrips(data.trips || []);
    } catch (e: any) {
      setError(e?.message || "Ошибка загрузки");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  return (
    <View style={styles.container}>
      <Stack.Screen
        options={{
          title: "Мои поездки",
          headerRight: () => (
            <Pressable onPress={async () => { await logout(); router.replace("/login"); }}>
              <Text style={{ color: "#000" }}>Выйти</Text>
            </Pressable>
          ),
        }}
      />
      <Text style={styles.hello}>Привет, {user?.display_name || user?.username || "путешественник"}</Text>
      {loading ? (
        <ActivityIndicator />
      ) : error ? (
        <Text style={styles.error}>{error}</Text>
      ) : (
        <FlatList
          data={trips}
          keyExtractor={(item) => item.id}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => { setRefreshing(true); void load(); }} />}
          ListEmptyComponent={<Text style={styles.empty}>Пока нет поездок</Text>}
          renderItem={({ item }) => (
            <Pressable style={styles.card} onPress={() => router.push(`/trips/${item.id}`)}>
              <Text style={styles.cardTitle}>{item.name}</Text>
              {!!item.description && <Text style={styles.cardDesc} numberOfLines={2}>{item.description}</Text>}
              <Text style={styles.cardMeta}>
                {item.route_distance_km ? `${item.route_distance_km.toFixed(1)} км` : "Маршрут"}
                {item.visibility === "public" ? " · публичная" : ""}
              </Text>
            </Pressable>
          )}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 16, backgroundColor: "#E5F0FA" },
  hello: { fontSize: 16, marginBottom: 12, color: "#000" },
  card: { backgroundColor: "#fff", borderRadius: 12, padding: 14, marginBottom: 10, borderWidth: 1, borderColor: "#b7d7ef" },
  cardTitle: { fontSize: 17, fontWeight: "600", color: "#000", marginBottom: 4 },
  cardDesc: { color: "#333", marginBottom: 6 },
  cardMeta: { color: "#555", fontSize: 12 },
  error: { color: "#b00020" },
  empty: { color: "#333", marginTop: 20, textAlign: "center" },
});
