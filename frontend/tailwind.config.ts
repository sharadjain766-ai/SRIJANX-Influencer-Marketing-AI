import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        display: ["Plus Jakarta Sans", "Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        canvas: "rgb(var(--canvas) / <alpha-value>)",
        surface: "rgb(var(--surface) / <alpha-value>)",
        "surface-subtle": "rgb(var(--surface-subtle) / <alpha-value>)",
        border: "rgb(var(--border) / <alpha-value>)",
        "border-strong": "rgb(var(--border-strong) / <alpha-value>)",
        ink: "rgb(var(--ink) / <alpha-value>)",
        "ink-muted": "rgb(var(--ink-muted) / <alpha-value>)",
        "ink-subtle": "rgb(var(--ink-subtle) / <alpha-value>)",
        trust: "rgb(var(--trust) / <alpha-value>)",
        "trust-soft": "rgb(var(--trust-soft) / <alpha-value>)",
        forecast: "rgb(var(--forecast) / <alpha-value>)",
        "forecast-soft": "rgb(var(--forecast-soft) / <alpha-value>)",
        indigo: "rgb(var(--indigo) / <alpha-value>)",
        "indigo-soft": "rgb(var(--indigo-soft) / <alpha-value>)",
        violet: "rgb(var(--violet) / <alpha-value>)",
        "violet-soft": "rgb(var(--violet-soft) / <alpha-value>)",
        amber: "rgb(var(--amber) / <alpha-value>)",
        "amber-soft": "rgb(var(--amber-soft) / <alpha-value>)",
        rose: "rgb(var(--rose) / <alpha-value>)",
        "rose-soft": "rgb(var(--rose-soft) / <alpha-value>)",
      },
      boxShadow: {
        card: "0 1px 2px rgba(15, 23, 42, 0.04), 0 4px 14px -4px rgba(15, 23, 42, 0.06)",
        "card-hover": "0 8px 24px -6px rgba(79, 70, 229, 0.12), 0 2px 6px rgba(15, 23, 42, 0.05)",
        elevated: "0 20px 50px -12px rgba(15, 23, 42, 0.14), 0 4px 12px rgba(15, 23, 42, 0.05)",
        glow: "0 8px 24px -6px rgba(79, 70, 229, 0.35)",
      },
      borderRadius: {
        xl: "0.95rem",
        "2xl": "1.25rem",
      },
    },
  },
  plugins: [],
};

export default config;
