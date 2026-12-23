import React, { useState } from "react";
import { Alert, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useAuth } from "../auth/AuthContext";

export function RegisterScreen() {
  const { register } = useAuth();
  const [form, setForm] = useState({ email: "", username: "", password: "", display_name: "" });
  const [busy, setBusy] = useState(false);

  async function onSubmit() {
    try {
      setBusy(true);
      await register(form);
    } catch (e: any) {
      Alert.alert("Ошибка регистрации", e.message || "Не удалось создать аккаунт");
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={styles.container}>
      <TextInput style={styles.input} placeholder="Email" autoCapitalize="none" keyboardType="email-address" value={form.email} onChangeText={(v) => setForm({ ...form, email: v })} />
      <TextInput style={styles.input} placeholder="Логин" autoCapitalize="none" value={form.username} onChangeText={(v) => setForm({ ...form, username: v })} />
      <TextInput style={styles.input} placeholder="Имя" value={form.display_name} onChangeText={(v) => setForm({ ...form, display_name: v })} />
      <TextInput style={styles.input} placeholder="Пароль" secureTextEntry value={form.password} onChangeText={(v) => setForm({ ...form, password: v })} />
      <Pressable style={[styles.button, busy && styles.buttonDisabled]} onPress={onSubmit} disabled={busy}>
        <Text style={styles.buttonText}>{busy ? "Создаём..." : "Создать аккаунт"}</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 20, justifyContent: "center", backgroundColor: "#E5F0FA", gap: 12 },
  input: { minHeight: 48, borderWidth: 1, borderColor: "#9bbad1", borderRadius: 10, paddingHorizontal: 14, backgroundColor: "#fff" },
  button: { minHeight: 48, borderRadius: 10, backgroundColor: "#b7d7ef", alignItems: "center", justifyContent: "center", marginTop: 8 },
  buttonDisabled: { opacity: 0.6 },
  buttonText: { color: "#000", fontSize: 16, fontWeight: "600" },
});
