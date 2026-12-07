/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    setupFiles: "./src/test/setup.ts",
    // `web/e2e/*.spec.ts` sont des tests Playwright (voir `playwright.config.ts`), pas des
    // tests Vitest — leur pattern `*.spec.ts` correspondrait sinon aux deux runners.
    exclude: ["**/node_modules/**", "e2e/**"],
  },
});
