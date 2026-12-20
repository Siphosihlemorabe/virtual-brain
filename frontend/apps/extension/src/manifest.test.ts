// @vitest-environment node
// Guards the privacy promises in the manifest (research §7, spec F2): we never read course pages, and the
// extension can reach only our own API, over HTTPS once it leaves this computer.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import { buildManifest, LOCAL_API_URL } from "./manifest";

const base = JSON.parse(readFileSync(new URL("../manifest.json", import.meta.url), "utf8"));

// Each permission is here only with the feature that needs it. tabCapture: the audio of the tab you choose, after
// you click Start (F2). offscreen: a hidden page to record it in, since a service worker can't (Chrome MV3).
const ALLOWED_PERMISSIONS = ["sidePanel", "storage", "tabCapture", "offscreen"];

describe("extension manifest (F2)", () => {
  it("has no content scripts, so it never reads or changes a web page", () => {
    expect(base.content_scripts).toBeUndefined();
  });

  it("asks only for allow-listed permissions", () => {
    for (const permission of base.permissions) expect(ALLOWED_PERMISSIONS).toContain(permission);
  });

  it("can't see the tabs' addresses or pages ('tabs', 'scripting', '<all_urls>' are never requested)", () => {
    expect(base.permissions).not.toContain("tabs");
    expect(base.permissions).not.toContain("scripting");
    expect(JSON.stringify(base)).not.toContain("<all_urls>");
  });

  it("has a shortcut that invokes it on a tab, without any new permission (F30)", () => {
    // Pressing it counts as invoking the extension on that tab, like clicking the icon (Chrome's activeTab).
    expect(base.commands?._execute_action?.suggested_key?.default).toBe("Alt+Shift+V");
    expect(base.permissions).not.toContain("tabs"); // a switch is noticed, but never which page or site
  });

  it("names no site by itself: the build adds the API's address", () => {
    expect(base.host_permissions).toBeUndefined();
  });
});

describe("buildManifest (F2): the one site the extension may call is the API", () => {
  it("uses the local API when no address is set", () => {
    expect(buildManifest(base, LOCAL_API_URL).host_permissions).toEqual(["http://localhost:8000/*"]);
  });

  it("allows the API's whole site, whatever path the address names", () => {
    expect(buildManifest(base, "https://api.example.com/v1").host_permissions).toEqual(["https://api.example.com/*"]);
  });

  it("keeps everything else in the manifest as it is", () => {
    const { host_permissions, ...rest } = buildManifest(base, "https://api.example.com");
    expect(host_permissions).toHaveLength(1);
    expect(rest).toEqual(base);
  });

  it("refuses plain http away from this computer: audio would travel unencrypted", () => {
    expect(() => buildManifest(base, "http://api.example.com")).toThrow(/https/);
  });

  it("refuses an address that isn't a web address", () => {
    expect(() => buildManifest(base, "api.example.com")).toThrow(/VITE_API_URL/);
    expect(() => buildManifest(base, "ftp://api.example.com")).toThrow(/https/);
  });
});
