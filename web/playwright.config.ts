import { defineConfig, devices } from "@playwright/test";
import { API_PORT, DB_URL, WEB_PORT } from "./e2e/constantes.js";

// Tests end-to-end sur les parcours manager critiques (voir
// docs/phase/phase-36-app-web-parite-manager.md, "Definition of Done") — API + web réels,
// aucun mock, contre une base Postgres dédiée réamorcée à chaque exécution (voir
// `e2e/global-setup.ts`). Distinct des tests composants (`web/src/**/*.test.tsx`, mocks,
// exécutés par `vitest`) qui couvrent les cas fins page par page.
export default defineConfig({
  testDir: "./e2e",
  globalSetup: "./e2e/global-setup.ts",
  // Les specs partagent la même base réamorcée une seule fois (pas de fixture par test) — les
  // exécuter en parallèle risquerait des interférences (ex. un compte créé par un test visible
  // dans un autre pendant qu'il tourne).
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: "list",
  use: {
    baseURL: `http://localhost:${WEB_PORT}`,
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: `CUBIQQ_DATABASE_URL=${DB_URL} uv run uvicorn api.main:app --port ${API_PORT}`,
      cwd: "..",
      url: `http://localhost:${API_PORT}/docs`,
      reuseExistingServer: false,
      timeout: 30_000,
    },
    {
      command: `npm run dev -- --port ${WEB_PORT}`,
      url: `http://localhost:${WEB_PORT}`,
      reuseExistingServer: false,
      timeout: 30_000,
      env: { VITE_API_BASE_URL: `http://localhost:${API_PORT}` },
    },
  ],
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
