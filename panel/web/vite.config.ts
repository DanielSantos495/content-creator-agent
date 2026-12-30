import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En desarrollo, «npm run dev» reenvía /api al panel de Python (python -m panel).
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://127.0.0.1:8600" } },
});
