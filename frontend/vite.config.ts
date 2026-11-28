import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// Dev server proxy /api (kể cả WebSocket) sang backend FastAPI
// -> frontend gọi đường dẫn tương đối, không lo CORS.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const backend = env.VITE_BACKEND_URL || "http://127.0.0.1:8000";
  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: {
        "/api": { target: backend, changeOrigin: true, ws: true },
      },
    },
  };
});
