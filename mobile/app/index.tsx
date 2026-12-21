import { Redirect } from "expo-router";
import { ActivityIndicator, View } from "react-native";
import { useAuth } from "../src/auth/AuthContext";

export default function Index() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <View style={{ flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: "#E5F0FA" }}>
        <ActivityIndicator />
      </View>
    );
  }
  return <Redirect href={user ? "/trips" : "/login"} />;
}
