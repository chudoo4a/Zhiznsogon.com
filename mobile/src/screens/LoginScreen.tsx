import React, { useState } from "react";
import { Alert, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useAuth } from "../auth/AuthContext";

export function LoginScreen({ navigation }: any) {
  const { login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit() {
    try {
      setBusy(true);
      await login(username.trim(), password);
    } catch (e: any) {
      Alert.alert("Ошибка входа", e.message || "Не удалось войти");
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={styles.container}>
      <Text style={styles.title}>ZhiznSoGonom</Text>
      <TextInput style={styles.input} placeholder="Логин или email" autoCapitalize="none" value={username} onChangeText={setUsername} />
      <TextInput style={styles.input} placeholder="Пароль" secureTextEntry value={password} onChangeText={setPassword} />
      <Pressable style={[styles.button, busy && styles.buttonDisabled]} onPress={onSubmit} disabled={busy}>
        <Text style={styles.buttonText}>{busy ? "Входим..." : "Войти"}</Text>
      </Pressable>
      <Pressable style={styles.linkBtn} onPress={() => navigation.navigate("Register")}>
        <Text style={styles.linkText}>Создать аккаунт</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 20, justifyContent: "center", backgroundColor: "#E5F0FA", gap: 12 },
  title: { fontSize: 28, fontWeight: "700", color: "#1a2b3c", marginBottom: 12, textAlign: "center" },
  input: { minHeight: 48, borderWidth: 1, borderColor: "#9bbad1", borderRadius: 10, paddingHorizontal: 14, backgroundColor: "#fff" },
  button: { minHeight: 48, borderRadius: 10, backgroundColor: "#b7d7ef", alignItems: "center", justifyContent: "center", marginTop: 8 },
  buttonDisabled: { opacity: 0.6 },
  buttonText: { color: "#000", fontSize: 16, fontWeight: "600" },
  linkBtn: { minHeight: 44, alignItems: "center", justifyContent: "center" },
  linkText: { color: "#1a2b3c", fontSize: 15, textDecorationLine: "underline" },
});
