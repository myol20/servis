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
        surface: {
          DEFAULT: "#ffffff",
          muted: "#f4f6f9",
          border: "#d5dbe3",
        },
        ink: {
          DEFAULT: "#16202c",
          muted: "#4f5d6e",
        },
        danger: { DEFAULT: "#b42318", soft: "#fef3f2", border: "#f4a9a3" },
        success: { DEFAULT: "#067647", soft: "#ecfdf3", border: "#8fdcb5" },
        warning: { DEFAULT: "#93400d", soft: "#fffaeb", border: "#f5cf7a" },
        info: { DEFAULT: "#1547de", soft: "#eef6ff", border: "#bcd9ff" },
      },
      fontFamily: {
        sans: ["system-ui", "-apple-system", "Segoe UI", "Roboto", "Arial", "sans-serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Consolas", "monospace"],
      },
      fontSize: {
        caption: ["0.8125rem", { lineHeight: "1.125rem" }],
        body: ["1rem", { lineHeight: "1.5rem" }],
        title: ["1.25rem", { lineHeight: "1.75rem", fontWeight: "600" }],
        heading: ["1.75rem", { lineHeight: "2.25rem", fontWeight: "700" }],
        display: ["2.25rem", { lineHeight: "2.75rem", fontWeight: "700" }],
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
