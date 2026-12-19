import { defineConfig } from "vite";
import tailwindcss from "@tailwindcss/vite";
export default defineConfig({
  build: { outDir: "dist-v3" },
  plugins: [tailwindcss()],
  server: { proxy: { "/api": "http://127.0.0.1:8773" } },
});
