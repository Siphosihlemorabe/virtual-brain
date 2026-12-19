import { createApiClient } from "@vb/api-client";

// The backend address. Override with VITE_API_URL (e.g. in apps/web/.env.local).
export const API_URL: string = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
export const api = createApiClient(API_URL);

/** Where a screenshot's image is (F21): shown as the evidence for an image-based question. */
export function screenshotUrl(screenshotId: string): string {
  return `${API_URL}/v1/screenshots/${screenshotId}/image`;
}
