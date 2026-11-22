import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    environment: "jsdom", // a simulated browser page, so components can render in tests
    setupFiles: ["./src/test-setup.ts"],
    // The first test in a file also pays for loading React and jsdom; on a busy machine that passed the 5 s default.
    testTimeout: 15_000,
  },
});
