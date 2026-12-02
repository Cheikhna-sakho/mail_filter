import path from "path";
import { defineConfig } from "@playwright/test";

/**
 * Portfolio screenshots: `npm run captures`. Not a test suite.
 *
 * Starts its own backend and its own frontend, on ports the app does not use (API :8100,
 * front :3200), on the demo database rebuilt at each run (backend/captures): fictional
 * mails on `.example` domains, no mail server, no system keychain. The database of the
 * app (backend/data/app.db, or the Docker volume) is never opened.
 */
const API_PORT = 8100;
const FRONT_PORT = 3200;
const API_URL = `http://localhost:${API_PORT}`;
const FRONT_URL = `http://localhost:${FRONT_PORT}`;

// The demo mailboxes were "last read" today at 17:40 UTC (early evening in Paris): the seed
// counts every date back from it and the browser clock is set to it, so the images show the
// same hours whatever the time the script runs at.
const today = new Date();
export const DEMO_NOW = new Date(
  Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), today.getUTCDate(), 17, 40),
).toISOString();

export default defineConfig({
  testDir: __dirname,
  testMatch: /.*\.capture\.ts/,
  outputDir: path.join(__dirname, "test-results"),
  workers: 1,
  fullyParallel: false,
  timeout: 120_000,
  expect: { timeout: 20_000 },
  reporter: [["list"]],
  use: { baseURL: FRONT_URL, locale: "fr-FR", timezoneId: "Europe/Paris" },
  webServer: [
    {
      // Rebuilds the demo database, THEN starts the API on it.
      command: `uv run python -m captures.seed && uv run uvicorn captures.demo_app:app --port ${API_PORT}`,
      cwd: path.join(__dirname, "..", "..", "backend"),
      url: `${API_URL}/accounts`,
      timeout: 120_000,
      // Never an already running server: it could be the real app.
      reuseExistingServer: false,
      stdout: "pipe",
      stderr: "pipe",
      env: { MAILFILTER_CORS_ORIGINS: FRONT_URL, MAILFILTER_DEMO_NOW: DEMO_NOW },
    },
    {
      command: `npx next dev -p ${FRONT_PORT}`,
      cwd: path.join(__dirname, ".."),
      url: FRONT_URL,
      timeout: 240_000,
      reuseExistingServer: false,
      stdout: "pipe",
      stderr: "pipe",
      env: { NEXT_PUBLIC_API_URL: API_URL },
    },
  ],
});
