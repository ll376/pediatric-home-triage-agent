import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  workers: 1,
  webServer: process.env.LIVE_V3 ? undefined : {
    command: process.env.CI
      ? "python -m uvicorn backend.main:app --host 127.0.0.1 --port 8766 --no-access-log"
      : ".venv\\Scripts\\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8766 --no-access-log",
    url: "http://127.0.0.1:8766/api/v1/status",
    env: {
      TRIAGE_DB: ".runtime/e2e-v3-" + process.pid + ".db",
      MODEL_URL: "http://127.0.0.1:1/v1",
    },
    reuseExistingServer: false,
  },
  timeout: 60000,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:8766",
    channel: process.env.PW_CHANNEL || "msedge",
    // Keep the test browser independent of the GPU used by the local model.
    launchOptions: { args: ["--disable-gpu"] },
    screenshot: "off",
  },
});
