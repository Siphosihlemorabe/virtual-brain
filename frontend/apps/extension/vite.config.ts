import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { loadEnv, type Plugin } from "vite";
import { defineConfig } from "vitest/config";

import { buildManifest, LOCAL_API_URL } from "./src/manifest";

// Builds the extension into dist/: load that folder in chrome://extensions ("Load unpacked").
// Three entry points: the side panel, the offscreen recorder, and the background worker.
// The API address comes from VITE_API_URL (see src/config.ts); the manifest is written with it.

/** Writes dist/manifest.json: manifest.json plus the API's site. A bad address stops the build. */
function manifest(apiUrl: string): Plugin {
  return {
    name: "vb-manifest",
    generateBundle() {
      const base = JSON.parse(readFileSync(new URL("./manifest.json", import.meta.url), "utf8"));
      const source = JSON.stringify(buildManifest(base, apiUrl), null, 2);
      this.emitFile({ type: "asset", fileName: "manifest.json", source });
    },
  };
}

export default defineConfig(({ mode }) => {
  // The same .env files Vite reads for the app's code, so the manifest and the code can't disagree.
  const env = loadEnv(mode, fileURLToPath(new URL(".", import.meta.url)), "VITE_");
  return {
    plugins: [react(), tailwindcss(), manifest(env.VITE_API_URL || LOCAL_API_URL)],
    build: {
      rollupOptions: {
        input: { sidepanel: "sidepanel.html", offscreen: "offscreen.html", background: "src/background.ts" },
        output: {
          // The manifest names "background.js", so that file must keep a fixed name.
          entryFileNames: (chunk) => (chunk.name === "background" ? "background.js" : "assets/[name]-[hash].js"),
        },
      },
    },
    // jsdom: a simulated browser page for the side panel tests (the manifest test reads files, which works too).
    test: { environment: "jsdom", setupFiles: ["./src/test-setup.ts"], testTimeout: 15_000 },
  };
});
