import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000",
    },
  },
  build: {
    outDir: "dist",
    target: "es2022",
  },
  test: {
    environment: "jsdom",
    setupFiles: ["src/test/setup.tsx"],
    coverage: {
      // NFR-8: 80% строк. Исключены точка входа (роутер, только побочные
      // эффекты) и клиент API (тонкая обёртка над сгенерированным
      // openapi-fetch; его типы проверяет CI-сверка schema.d.ts)
      thresholds: { lines: 80 },
      exclude: ["src/main.tsx", "src/api/client.ts", "src/api/schema.d.ts", "src/test/**"],
      reporter: ["text"],
    },
  },
});
