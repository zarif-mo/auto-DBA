import { defineConfig } from "playwright/test";

export default defineConfig({
  testDir: "./tests/e2e",
  use: { baseURL: "http://127.0.0.1:4173", channel: "chromium" },
  webServer: {
    command: "node ./node_modules/vite/bin/vite.js preview --host 127.0.0.1",
    port: 4173,
    reuseExistingServer: true,
  },
});
