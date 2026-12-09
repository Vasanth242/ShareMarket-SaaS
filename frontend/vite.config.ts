import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev proxy to the Django API so the SPA can call /api and /health without CORS.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/health": { target: "http://127.0.0.1:8000", changeOrigin: true },
    },
  },
});
