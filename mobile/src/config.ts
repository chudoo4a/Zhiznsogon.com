import Constants from "expo-constants";

const fromExtra = (Constants.expoConfig?.extra?.apiBaseUrl as string | undefined) || "";
const fromEnv = process.env.EXPO_PUBLIC_API_BASE_URL || "";

export const API_BASE_URL = (fromEnv || fromExtra || "http://10.0.2.2:8000").replace(/\/$/, "");
