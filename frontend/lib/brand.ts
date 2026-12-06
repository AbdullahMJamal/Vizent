/** Central VIZENT brand config — do not hardcode these elsewhere. */
export const brand = {
  name: "VIZENT",
  description: "Intelligent Business Operations Platform",
  tagline: "See clearly. Operate intelligently.",
  colors: {
    navy: "#0B1F3A",
    teal: "#0F9D9A",
    cyan: "#22C3E6",
    graphite: "#1F2937",
    background: "#F6F8FA",
    surface: "#FFFFFF",
    border: "#E2E8F0",
    text: "#0F172A",
    textMuted: "#475569",
    textSubtle: "#64748B",
    success: "#16A34A",
    warning: "#D97706",
    error: "#DC2626",
    info: "#2563EB",
  },
} as const;

export type Brand = typeof brand;
