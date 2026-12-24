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
  webServer: [
    {
      command: "uv run python -m tests.e2e_server",
      cwd: "../backend",
      url: "http://127.0.0.1:8000/api/v1/ready",
      gracefulShutdown: { signal: "SIGTERM", timeout: 5000 },
    },
    { command: "npm run preview -- --host 127.0.0.1", url: "http://127.0.0.1:4173" },
  ],
});
