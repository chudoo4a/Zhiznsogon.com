import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { AuthProvider } from "../src/auth/AuthContext";

export default function RootLayout() {
  return (
    <AuthProvider>
      <StatusBar style="dark" />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: "#E5F0FA" },
          headerTintColor: "#000",
          contentStyle: { backgroundColor: "#E5F0FA" },
        }}
      />
    </AuthProvider>
  );
}
