import { defineConfig } from "@playwright/test";

const baseURL = process.env.E2E_FRONTEND_URL;
if (!baseURL) {
  throw new Error("E2E_FRONTEND_URL must be set by the isolated E2E launcher.");
}

export default defineConfig({
  testDir: "./e2e",
  testMatch: "**/*.spec.js",
  fullyParallel: false,
  workers: 1,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: "line",
  outputDir: "test-results",
  use: {
    baseURL,
    browserName: "chromium",
    ...(process.env.E2E_BROWSER_CHANNEL ? { channel: process.env.E2E_BROWSER_CHANNEL } : {}),
    trace: "off",
    screenshot: "off",
    video: "off",
  },
});
