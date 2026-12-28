/** @type {import('tailwindcss').Config} */
// Tokens مركزية فقط (docs/11 §3) — ممنوع قيم لونية متناثرة في المكونات.
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: { DEFAULT: "#0f766e", dark: "#115e59", light: "#ccfbf1" },
        surface: "#ffffff",
        muted: "#64748b",
        danger: "#b91c1c",
        success: "#15803d",
        warning: "#b45309",
        ink: "#0f172a",
      },
      fontFamily: {
        sans: ["system-ui", "Segoe UI", "Tahoma", "Arial", "sans-serif"],
      },
      spacing: { 18: "4.5rem", 22: "5.5rem" },
    },
  },
  plugins: [],
};
