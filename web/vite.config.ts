import { fileURLToPath } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  // En local, /api va à uvicorn : front et API sur la même adresse, comme sur Vercel (cookie de
  // session et contrôle de l'Origin compris).
  server: {
    proxy: {
      // changeOrigin false : l'API voit l'hôte du navigateur (localhost:5173), égal à l'Origin.
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: false },
    },
  },
  test: {
    include: ["tests/**/*.test.{ts,mjs}"],
  },
});
