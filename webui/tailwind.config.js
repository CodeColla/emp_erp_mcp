/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: ["selector", '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        // Sutra tokens → CSS variables (flip by [data-theme]).
        primary: "var(--primary)",
        "primary-hover": "var(--primary-hover)",
        "primary-tint": "var(--primary-tint)",
        ink: "var(--ink)",
        muted: "var(--muted)",
        faint: "var(--faint)",
        page: "var(--page)",
        surface: "var(--surface)",
        "surface-2": "var(--surface-2)",
        line: "var(--line)",
        "line-2": "var(--line-2)",
        "success-fg": "var(--success-fg)", "success-bg": "var(--success-bg)",
        "warning-fg": "var(--warning-fg)", "warning-bg": "var(--warning-bg)",
        "danger-fg": "var(--danger-fg)",   "danger-bg": "var(--danger-bg)",
        "info-fg": "var(--info-fg)",       "info-bg": "var(--info-bg)",
        "accent-fg": "var(--accent-fg)",   "accent-bg": "var(--accent-bg)",
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', "system-ui", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "monospace"],
      },
      borderRadius: { card: "12px", modal: "16px" },
      boxShadow: {
        modal: "0 24px 60px rgba(16,20,30,.30)",
        pop: "0 14px 40px rgba(16,20,30,.16)",
      },
    },
  },
  plugins: [require("@tailwindcss/typography")],
};
