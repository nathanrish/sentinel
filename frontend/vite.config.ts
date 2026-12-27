import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const proxy = { "/api": process.env.SENTINEL_API_URL ?? "http://127.0.0.1:8000" };

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // The content security policy refuses data: addresses, so small files are not put in the CSS.
  build: { assetsInlineLimit: 0, chunkSizeWarningLimit: 700 },
  server: { proxy },
  preview: { proxy },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"],
    setupFiles: ["src/test/setup.ts"],
    restoreMocks: true,
    unstubGlobals: true,
  },
});
