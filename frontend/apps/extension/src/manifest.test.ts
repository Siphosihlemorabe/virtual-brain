// @vitest-environment node
// Guards the privacy promises in the manifest (research §7, spec F2): we never read course pages.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const manifest = JSON.parse(readFileSync(new URL("../public/manifest.json", import.meta.url), "utf8"));

// Each permission is here only with the feature that needs it. tabCapture: the audio of the tab you choose, after
// you click Start (F2). offscreen: a hidden page to record it in, since a service worker can't (Chrome MV3).
const ALLOWED_PERMISSIONS = ["sidePanel", "storage", "tabCapture", "offscreen"];

describe("extension manifest", () => {
  it("has no content scripts, so it never reads or changes a web page", () => {
    expect(manifest.content_scripts).toBeUndefined();
  });

  it("asks only for allow-listed permissions", () => {
    for (const permission of manifest.permissions) expect(ALLOWED_PERMISSIONS).toContain(permission);
  });

  it("can't see the tabs' addresses or pages ('tabs', 'scripting', '<all_urls>' are never requested)", () => {
    expect(manifest.permissions).not.toContain("tabs");
    expect(manifest.permissions).not.toContain("scripting");
    expect(JSON.stringify(manifest)).not.toContain("<all_urls>");
  });

  it("can only reach our own API", () => {
    expect(manifest.host_permissions).toEqual(["http://localhost:8000/*"]);
  });
});
