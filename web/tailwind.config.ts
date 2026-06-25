import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: {
          950: "#03070d",
          900: "#07111b",
          800: "#0b1622",
          700: "#122130",
        },
        accent: {
          400: "#39d6c8",
          500: "#24c7bb",
          600: "#1699b0",
        },
        info: {
          400: "#4a8cff",
          500: "#2f6fff",
        },
      },
      boxShadow: {
        soft: "0 20px 60px rgba(0, 0, 0, 0.35)",
        glow: "0 0 0 1px rgba(57, 214, 200, 0.18), 0 20px 60px rgba(10, 25, 32, 0.45)",
      },
      borderRadius: {
        "2xl": "1.25rem",
        "3xl": "1.75rem",
      },
      backgroundImage: {
        "uriel-radial":
          "radial-gradient(circle at top left, rgba(57, 214, 200, 0.18), transparent 34%), radial-gradient(circle at bottom right, rgba(74, 140, 255, 0.18), transparent 30%)",
      },
    },
  },
  plugins: [],
};

export default config;
