import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// الوكيل يوجّه /api إلى خدمة FastAPI المحلية. الواجهة لا تعرف منفذ الخدمة،
// ولا تحتاج CORS في التطوير — وهذا يمنع تفريق الإعداد بين بيئتين.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/api/, ""),
      },
    },
  },
  build: {
    outDir: "dist",
    sourcemap: true,
  },
});
