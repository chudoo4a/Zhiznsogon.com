export type EmojiItem = { key: string; label: string; char?: string; url?: string };
export type EmojiPack = { id: string; name: string; animated?: boolean; items: EmojiItem[] };

export const EMOJI_PACKS: EmojiPack[] = [
  { id: "travel-animated-noto", name: "Travel Animated (Noto)", animated: true, items: [
    { key: "world", label: "Мир", url: "https://fonts.gstatic.com/s/e/notoemoji/latest/1f30d/512.webp" },
    { key: "plane", label: "Самолёт", url: "https://fonts.gstatic.com/s/e/notoemoji/latest/2708_fe0f/512.webp" },
    { key: "luggage", label: "Чемодан", url: "https://fonts.gstatic.com/s/e/notoemoji/latest/1f9f3/512.webp" },
    { key: "beach", label: "Пляж", url: "https://fonts.gstatic.com/s/e/notoemoji/latest/1f3d6_fe0f/512.webp" },
    { key: "map", label: "Карта", url: "https://fonts.gstatic.com/s/e/notoemoji/latest/1f5fa_fe0f/512.webp" },
    { key: "car", label: "Дорога", url: "https://fonts.gstatic.com/s/e/notoemoji/latest/1f697/512.webp" },
    { key: "mountain", label: "Горы", url: "https://fonts.gstatic.com/s/e/notoemoji/latest/1f3d4_fe0f/512.webp" },
    { key: "camera", label: "Фото", url: "https://fonts.gstatic.com/s/e/notoemoji/latest/1f4f8/512.webp" },
    { key: "sunrise", label: "Рассвет", url: "https://fonts.gstatic.com/s/e/notoemoji/latest/1f305/512.webp" },
    { key: "compass", label: "Компас", url: "https://fonts.gstatic.com/s/e/notoemoji/latest/1f9ed/512.webp" },
    { key: "camping", label: "Кемпинг", url: "https://fonts.gstatic.com/s/e/notoemoji/latest/1f3d5_fe0f/512.webp" },
    { key: "ship", label: "Корабль", url: "https://fonts.gstatic.com/s/e/notoemoji/latest/1f6a2/512.webp" },
  ]},
  { id: "travel-plain", name: "Travel (обычные)", items: [
    { key: "p1", label: "Мир", char: "🌍" }, { key: "p2", label: "Самолёт", char: "✈️" }, { key: "p3", label: "Чемодан", char: "🧳" },
    { key: "p4", label: "Пляж", char: "🏖️" }, { key: "p5", label: "Карта", char: "🗺️" }, { key: "p6", label: "Горы", char: "⛰️" },
    { key: "p7", label: "Фото", char: "📸" }, { key: "p8", label: "Кемпинг", char: "🏕️" }, { key: "p9", label: "Компас", char: "🧭" },
    { key: "p10", label: "Поезд", char: "🚆" }, { key: "p11", label: "Закат", char: "🌅" }, { key: "p12", label: "Еда", char: "🍜" },
  ]},
];

const ALLOWED_EMOJI_URL_PREFIXES = ["https://fonts.gstatic.com/s/e/notoemoji/"];

export function resolveEmojiToken(token: string): string | null {
  // legacy format: full URL (allowlisted only)
  if (token.startsWith("https://") && ALLOWED_EMOJI_URL_PREFIXES.some(p => token.startsWith(p))) {
    return token;
  }
  // new format: packId:key
  const parts = token.split(":");
  if (parts.length === 2) {
    const [packId, key] = parts;
    const pack = EMOJI_PACKS.find(p => p.id === packId);
    const item = pack?.items.find(i => i.key === key);
    return item?.url || null;
  }
  return null;
}
