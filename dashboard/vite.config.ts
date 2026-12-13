import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Im Dev-Modus (npm run dev) laufen die API-Aufrufe zum Server aus `node server.mjs --no-open --port 5174`.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://127.0.0.1:5174" } },
});
