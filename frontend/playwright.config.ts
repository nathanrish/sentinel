import { defineConfig, devices } from "@playwright/test";

// Lets a machine use a browser it already has instead of the one Playwright downloads.
const executablePath = process.env.PLAYWRIGHT_CHROMIUM_PATH;

export default defineConfig({
  testDir: "e2e",
  forbidOnly: Boolean(process.env.CI),
  use: {
    ...devices["Desktop Chrome"],
    baseURL: "http://127.0.0.1:4173",
    trace: "retain-on-failure",
    launchOptions: { executablePath },
  },
  projects: [
    { name: "normal", testIgnore: "outage.spec.ts" },
    {
      name: "outage",
      testMatch: "outage.spec.ts",
      use: { baseURL: "http://127.0.0.1:4174" },
    },
  ],
  webServer: [
    {
      command: "uv run python -m tests.e2e_server",
      cwd: "../backend",
      url: "http://127.0.0.1:8000/api/v1/ready",
      gracefulShutdown: { signal: "SIGTERM", timeout: 5000 },
    },
    { command: "npm run preview -- --host 127.0.0.1", url: "http://127.0.0.1:4173" },
    {
      command: "uv run python -m tests.e2e_server outage",
      cwd: "../backend",
      url: "http://127.0.0.1:8001/api/v1/ready",
      gracefulShutdown: { signal: "SIGTERM", timeout: 5000 },
    },
    {
      // Vite allows one preview for each project unless told otherwise. This is a second on purpose.
      command: "npx vite preview --port 4174 --strictPort --host 127.0.0.1 --bypass-lock",
      env: { SENTINEL_API_URL: "http://127.0.0.1:8001" },
      url: "http://127.0.0.1:4174",
    },
  ],
});
