import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// base: "./" 让打包出的资源用相对路径，方便 pywebview 以 file:// 加载
export default defineConfig({
  plugins: [react()],
  base: "./",
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
  server: {
    // 用一个不常见的专用端口，避免和其它 vite 项目（如 5173）冲突
    port: 5273,
    strictPort: true,
  },
});
