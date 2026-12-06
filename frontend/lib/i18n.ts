export type Locale = "en" | "ur";

const strings = {
  en: {
    overview: "Overview",
    settings: "Settings",
    tagline: "See clearly. Operate intelligently.",
    demoBanner: "Demo data — seeded for evaluation, not a live store.",
    healthOk: "API connected",
    healthFail: "API unreachable",
    phaseNote: "Phase 0 setup shell. Core supermarket workflows arrive in later phases.",
    language: "Language",
    english: "English",
    urdu: "Urdu",
  },
  ur: {
    overview: "جائزہ",
    settings: "ترتیبات",
    tagline: "صاف دیکھیے۔ ذہانت سے چلائیں۔",
    demoBanner: "ڈیمو ڈیٹا — جائزے کے لیے، حقیقی دکان نہیں۔",
    healthOk: "API جڑ گیا",
    healthFail: "API دستیاب نہیں",
    phaseNote: "مرحلہ 0 سیٹ اپ۔ سپر مارکیٹ ورک فلو بعد میں آئیں گے۔",
    language: "زبان",
    english: "انگریزی",
    urdu: "اردو",
  },
} as const;

export function t(locale: Locale, key: keyof (typeof strings)["en"]): string {
  return strings[locale][key] ?? strings.en[key];
}
