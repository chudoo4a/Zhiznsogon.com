import { useState } from "react";
import { Alert, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { Stack, useRouter } from "expo-router";
import { useAuth } from "../src/auth/AuthContext";

export default function LoginScreen() {
  const { login, register } = useAuth();
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit() {
    try {
      setBusy(true);
      if (mode === "login") {
        await login(username.trim(), password);
      } else {
        await register(email.trim(), username.trim(), password, displayName.trim() || username.trim());
      }
      router.replace("/trips");
    } catch (e: any) {
      Alert.alert("Ошибка", e?.message || "Не удалось войти");
    } finally {
      setBusy(false);
    }
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <Stack.Screen options={{ title: mode === "login" ? "Вход" : "Регистрация" }} />
      <Text style={styles.title}>Жизнь с огоном</Text>
      <Text style={styles.subtitle}>Мобильный прототип (M0)</Text>

      {mode === "register" && (
        <>
          <TextInput style={styles.input} placeholder="Email" autoCapitalize="none" value={email} onChangeText={setEmail} />
          <TextInput style={styles.input} placeholder="Отображаемое имя" value={displayName} onChangeText={setDisplayName} />
        </>
      )}
      <TextInput style={styles.input} placeholder="Логин" autoCapitalize="none" value={username} onChangeText={setUsername} />
      <TextInput style={styles.input} placeholder="Пароль" secureTextEntry value={password} onChangeText={setPassword} />

      <Pressable style={[styles.button, busy && { opacity: 0.6 }]} onPress={onSubmit} disabled={busy}>
        <Text style={styles.buttonText}>{busy ? "..." : mode === "login" ? "Войти" : "Создать аккаунт"}</Text>
      </Pressable>

      <Pressable onPress={() => setMode(mode === "login" ? "register" : "login")}>
        <Text style={styles.link}>{mode === "login" ? "Нет аккаунта? Регистрация" : "Уже есть аккаунт? Войти"}</Text>
      </Pressable>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flexGrow: 1, padding: 20, justifyContent: "center", backgroundColor: "#E5F0FA" },
  title: { fontSize: 28, fontWeight: "700", color: "#000", marginBottom: 4 },
  subtitle: { fontSize: 14, color: "#333", marginBottom: 24 },
  input: { backgroundColor: "#fff", borderColor: "#b7d7ef", borderWidth: 1, borderRadius: 10, padding: 12, marginBottom: 12, color: "#000" },
  button: { backgroundColor: "#b7d7ef", padding: 14, borderRadius: 10, alignItems: "center", marginTop: 4 },
  buttonText: { color: "#000", fontWeight: "600" },
  link: { marginTop: 16, color: "#000", textAlign: "center", textDecorationLine: "underline" },
});
