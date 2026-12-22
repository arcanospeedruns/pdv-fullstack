import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    // No desenvolvimento o Vite faz o papel do nginx: tela e API na mesma origem, sem CORS.
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
      "/receipts-api": {
        target: "http://127.0.0.1:8001",
        rewrite: (path) => path.replace(/^\/receipts-api/, ""),
      },
    },
  },
  build: {
    // Arquivo pequeno viraria `data:` dentro do CSS, e a política de segurança do nginx recusa.
    assetsInlineLimit: 0,
  },
  test: {
    environment: "jsdom",
    setupFiles: "./src/test-setup.ts",
  },
});
