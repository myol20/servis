import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#eef6ff",
          100: "#d9eaff",
          200: "#bcd9ff",
          300: "#8ec1ff",
          400: "#599eff",
          500: "#337bfc",
          600: "#1d5cf1",
          700: "#1547de",
          800: "#183bb4",
          900: "#19368e",
        },
        // base: page, muted: inset areas and controls, DEFAULT: cards, raised: hover/secondary.
        surface: {
          base: "#0b0f17",
          muted: "#111827",
          DEFAULT: "#161f2e",
          raised: "#1f2a3d",
          border: "rgba(255, 255, 255, 0.08)",
          control: "#64748b",
        },
        ink: {
          DEFAULT: "#e6ebf2",
          muted: "#9aa8bc",
        },
        // DEFAULT: text on dark, solid: background for white text.
        danger: { DEFAULT: "#fca5a5", solid: "#dc2626", soft: "#2a1519", border: "#7f2d33" },
        urgent: { DEFAULT: "#fdba74", solid: "#c2410c", soft: "#2c1a0e", border: "#9a4d14" },
        warning: { DEFAULT: "#fbbf24", soft: "#2a210e", border: "#7a5a12" },
        success: { DEFAULT: "#4ade80", soft: "#0f2a1e", border: "#1f6b45" },
        info: { DEFAULT: "#93c5fd", soft: "#12233f", border: "#274b80" },
      },
      fontFamily: {
        sans: ["system-ui", "-apple-system", "Segoe UI", "Roboto", "Arial", "sans-serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Consolas", "monospace"],
      },
      fontSize: {
        caption: ["0.8125rem", { lineHeight: "1.125rem" }],
        body: ["1rem", { lineHeight: "1.5rem" }],
        title: ["1.125rem", { lineHeight: "1.625rem", fontWeight: "600" }],
        heading: ["1.625rem", { lineHeight: "2.125rem", fontWeight: "700" }],
        display: ["2.5rem", { lineHeight: "3rem", fontWeight: "700" }],
      },
      spacing: {
        "space-2xs": "0.25rem",
        "space-xs": "0.5rem",
        "space-sm": "0.75rem",
        "space-md": "1rem",
        "space-lg": "1.5rem",
        "space-xl": "2rem",
        "space-2xl": "3rem",
        "space-3xl": "4rem",
      },
      borderRadius: {
        control: "0.5rem",
        card: "0.75rem",
      },
    },
  },
};

export default config;
