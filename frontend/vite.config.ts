import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
const api = ["/accounts", "/chat", "/usage", "/memory", "/documents", "/projects", "/conversations"];
export default defineConfig({
  plugins: [react()], base: "./",
  build: { outDir: "../unified_ai/static/app", emptyOutDir: true },
  server: { proxy: Object.fromEntries(api.map(p => [p, "http://127.0.0.1:8765"])) },
});
