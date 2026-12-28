import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

// Vite: تطوير على 5173 (مطابق CORS_ALLOWED_ORIGINS الافتراضي في الخلفية).
// لا أسرار هنا — عنوان الـ API يأتي من VITE_API_BASE_URL فقط.
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  server: {
    port: 5173,
    host: true,
    allowedHosts: [".manus.computer"],
    proxy: { "/api": { target: "http://127.0.0.1:8000", changeOrigin: true } },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/tests/setup/vitest.setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
