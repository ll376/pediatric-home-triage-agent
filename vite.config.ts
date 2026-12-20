import { defineConfig } from "vite";
import tailwindcss from "@tailwindcss/vite";
export default defineConfig({
  build: { outDir: "dist-v31" },
  plugins: [tailwindcss()],
  server: { proxy: { "/api": "http://127.0.0.1:8774" } },
});
