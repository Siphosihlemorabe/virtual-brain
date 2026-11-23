// The few Chrome calls the side panel makes, in one place, so tests can replace them.
import type { FromOffscreen, ToBackground } from "./messages";

/** A stream id for the active tab's audio. Must be called from the learner's click (Chrome requires a gesture). */
export async function activeTabStreamId(): Promise<string> {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tab?.id === undefined) throw new Error("No tab to capture: open the lecture's tab first.");
  return new Promise((resolve, reject) =>
    chrome.tabCapture.getMediaStreamId({ targetTabId: tab.id }, (id) => {
      const error = chrome.runtime.lastError;
      if (error) reject(new Error(error.message));
      else resolve(id);
    }),
  );
}

export function tellBackground(message: ToBackground): void {
  chrome.runtime.sendMessage(message).catch((error: unknown) => console.error(error));
}

/** Listen for the recorder's news (uploads, failures); returns a function that stops listening. */
export function onRecorderNews(listener: (message: FromOffscreen) => void): () => void {
  const wrapped = (message: FromOffscreen) => listener(message);
  chrome.runtime.onMessage.addListener(wrapped);
  return () => chrome.runtime.onMessage.removeListener(wrapped);
}
