// The manifest Chrome reads, made at build time (vite.config.ts): manifest.json plus the one site the extension may
// call, our API. Plain code with no Chrome or Vite calls, so the build and the tests can both use it.

export const LOCAL_API_URL = "http://localhost:8000"; // the API when VITE_API_URL isn't set: local development

export type Manifest = { host_permissions?: string[] } & Record<string, unknown>;

/** The API's whole site, e.g. "https://api.example.com/*". Plain http only on this computer. */
function apiHostPermission(apiUrl: string): string {
  let url: URL;
  try {
    url = new URL(apiUrl);
  } catch {
    throw new Error(`VITE_API_URL is not a web address: "${apiUrl}"`);
  }
  const local = url.hostname === "localhost" || url.hostname === "127.0.0.1";
  if (url.protocol !== "https:" && !(url.protocol === "http:" && local)) {
    throw new Error(`VITE_API_URL must start with https:// (only localhost may use http): "${apiUrl}"`);
  }
  return `${url.origin}/*`;
}

export function buildManifest(base: Manifest, apiUrl: string): Manifest {
  return { ...base, host_permissions: [apiHostPermission(apiUrl)] };
}
