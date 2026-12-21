import { useEffect, useMemo, useState } from "react";
import { ActivityIndicator, Dimensions, FlatList, Image, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { Stack, useLocalSearchParams } from "expo-router";
import MapView, { Marker, Polyline } from "react-native-maps";
import { apiFetch, absoluteUrl } from "../../src/api/client";
import type { MediaItem, RoutePoint, TripDetail } from "../../src/types";

function parseRoute(routeJson?: string | null): RoutePoint[] {
  if (!routeJson) return [];
  try {
    const parsed = JSON.parse(routeJson);
    const arr = Array.isArray(parsed) ? parsed : Array.isArray(parsed?.points) ? parsed.points : [];
    return arr
      .map((p: any) => ({ lat: Number(p.lat ?? p.latitude), lng: Number(p.lng ?? p.lon ?? p.longitude) }))
      .filter((p: RoutePoint) => Number.isFinite(p.lat) && Number.isFinite(p.lng));
  } catch {
    return [];
  }
}

function regionFromPoints(points: RoutePoint[]) {
  if (points.length === 0) {
    return { latitude: 55.7558, longitude: 37.6173, latitudeDelta: 5, longitudeDelta: 5 };
  }
  const lats = points.map((p) => p.lat);
  const lngs = points.map((p) => p.lng);
  const minLat = Math.min(...lats);
  const maxLat = Math.max(...lats);
  const minLng = Math.min(...lngs);
  const maxLng = Math.max(...lngs);
  const latDelta = Math.max((maxLat - minLat) * 1.4, 0.01);
  const lngDelta = Math.max((maxLng - minLng) * 1.4, 0.01);
  return {
    latitude: (minLat + maxLat) / 2,
    longitude: (minLng + maxLng) / 2,
    latitudeDelta: latDelta,
    longitudeDelta: lngDelta,
  };
}

export default function TripDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const [trip, setTrip] = useState<TripDetail | null>(null);
  const [media, setMedia] = useState<MediaItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<MediaItem | null>(null);

  useEffect(() => {
    if (!id) return;
    (async () => {
      try {
        setLoading(true);
        setError(null);
        const [t, m] = await Promise.all([
          apiFetch<{ trip: TripDetail }>(`/trips/${id}`),
          apiFetch<{ media: MediaItem[] }>(`/trips/${id}/media`),
        ]);
        setTrip(t.trip);
        setMedia((m.media || []).filter((x) => x.media_type === "photo"));
      } catch (e: any) {
        setError(e?.message || "Ошибка загрузки");
      } finally {
        setLoading(false);
      }
    })();
  }, [id]);

  const points = useMemo(() => parseRoute(trip?.route_json), [trip?.route_json]);
  const region = useMemo(() => regionFromPoints(points), [points]);
  const selectedUrl = absoluteUrl(selected?.file_url || selected?.thumb_url);

  return (
    <ScrollView style={styles.container} contentContainerStyle={{ paddingBottom: 24 }}>
      <Stack.Screen options={{ title: trip?.name || "Поездка" }} />
      {loading ? (
        <ActivityIndicator style={{ marginTop: 24 }} />
      ) : error ? (
        <Text style={styles.error}>{error}</Text>
      ) : !trip ? (
        <Text style={styles.error}>Поездка не найдена</Text>
      ) : (
        <>
          <Text style={styles.title}>{trip.name}</Text>
          {!!trip.description && <Text style={styles.desc}>{trip.description}</Text>}
          <Text style={styles.meta}>
            {points.length > 0 ? `Точек маршрута: ${points.length}` : "Маршрут не задан"}
            {trip.route_distance_km ? ` · ${trip.route_distance_km.toFixed(1)} км` : ""}
          </Text>

          <View style={styles.mapWrap}>
            <MapView style={styles.map} initialRegion={region}>
              {points.length > 1 && (
                <Polyline coordinates={points.map((p) => ({ latitude: p.lat, longitude: p.lng }))} strokeWidth={4} strokeColor="#1976d2" />
              )}
              {points.length > 0 && <Marker coordinate={{ latitude: points[0].lat, longitude: points[0].lng }} title="Старт" pinColor="green" />}
              {points.length > 1 && (
                <Marker coordinate={{ latitude: points[points.length - 1].lat, longitude: points[points.length - 1].lng }} title="Финиш" pinColor="red" />
              )}
              {media
                .filter((m) => typeof m.coordinate_lat === "number" && typeof m.coordinate_lng === "number")
                .map((m) => (
                  <Marker
                    key={m.id}
                    coordinate={{ latitude: m.coordinate_lat as number, longitude: m.coordinate_lng as number }}
                    title={m.file_name}
                    pinColor="#8e24aa"
                    onPress={() => setSelected(m)}
                  />
                ))}
            </MapView>
          </View>

          <Text style={styles.section}>Фото ({media.length})</Text>
          {selectedUrl && (
            <View style={styles.previewWrap}>
              <Image source={{ uri: selectedUrl }} style={styles.preview} resizeMode="contain" />
              <Text style={styles.previewName}>{selected?.file_name}</Text>
              <Pressable onPress={() => setSelected(null)} style={styles.closeBtn}><Text style={styles.closeBtnText}>Закрыть</Text></Pressable>
            </View>
          )}
          <FlatList
            data={media}
            keyExtractor={(item) => item.id}
            horizontal
            scrollEnabled
            showsHorizontalScrollIndicator={false}
            contentContainerStyle={{ gap: 10 }}
            ListEmptyComponent={<Text style={styles.empty}>Нет фото</Text>}
            renderItem={({ item }) => {
              const uri = absoluteUrl(item.thumb_url || item.file_url);
              return (
                <Pressable onPress={() => setSelected(item)} style={styles.thumbWrap}>
                  {uri ? <Image source={{ uri }} style={styles.thumb} /> : <View style={[styles.thumb, styles.thumbFallback]}><Text>Фото</Text></View>}
                </Pressable>
              );
            }}
          />
        </>
      )}
    </ScrollView>
  );
}

const width = Dimensions.get("window").width;
const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#E5F0FA", padding: 16 },
  title: { fontSize: 24, fontWeight: "700", color: "#000", marginBottom: 6 },
  desc: { color: "#333", marginBottom: 6 },
  meta: { color: "#555", marginBottom: 12 },
  mapWrap: { height: 320, borderRadius: 12, overflow: "hidden", borderWidth: 1, borderColor: "#b7d7ef", marginBottom: 16, backgroundColor: "#dbeaf7" },
  map: { flex: 1 },
  section: { fontSize: 18, fontWeight: "600", color: "#000", marginBottom: 10 },
  thumbWrap: { borderRadius: 8, overflow: "hidden", borderWidth: 1, borderColor: "#b7d7ef" },
  thumb: { width: 110, height: 110, backgroundColor: "#dbeaf7" },
  thumbFallback: { alignItems: "center", justifyContent: "center" },
  previewWrap: { backgroundColor: "#fff", borderRadius: 12, padding: 10, marginBottom: 12, borderWidth: 1, borderColor: "#b7d7ef" },
  preview: { width: width - 52, height: 260, backgroundColor: "#eef5fb" },
  previewName: { marginTop: 8, color: "#333" },
  closeBtn: { marginTop: 8, alignSelf: "flex-start", backgroundColor: "#b7d7ef", paddingHorizontal: 12, paddingVertical: 8, borderRadius: 8 },
  closeBtnText: { color: "#000" },
  error: { color: "#b00020", marginTop: 20 },
  empty: { color: "#555" },
});
