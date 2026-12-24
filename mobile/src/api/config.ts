import Constants from "expo-constants";

const extra = (Constants.expoConfig?.extra ?? {}) as { apiBaseUrl?: string };
const envUrl = (process.env.EXPO_PUBLIC_API_BASE_URL || "").trim();

export const API_BASE_URL = (envUrl || extra.apiBaseUrl || "http://10.0.2.2:8000").replace(/\/+$/, "");
