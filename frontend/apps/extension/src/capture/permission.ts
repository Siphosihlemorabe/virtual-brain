// What the learner reads when Chrome won't hand over a tab's audio (F2).

/** Chrome captures a tab only after the icon is clicked on it; reloading or leaving the page cancels that. */
export const NOT_INVOKED = "Click the Virtual Brain icon while you're on the lecture's tab, then press Start.";

/** Chrome's reason, as an instruction when we know what to do about it; otherwise unchanged, so nothing is hidden. */
export function captureErrorMessage(chromeMessage: string): string {
  return chromeMessage.includes("has not been invoked") ? NOT_INVOKED : chromeMessage;
}
