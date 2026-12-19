// The few Chrome calls the side panel makes, in one place, so tests can replace them.
import type { FromOffscreen, StreamIdReply, ToBackground } from "./messages";

/** A stream id for the active tab's audio, made by the background worker. Throws a message the learner can act on. */
export async function activeTabStreamId(): Promise<string> {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tab?.id === undefined) throw new Error("No tab to capture: open the lecture's tab first.");
  const ask: ToBackground = { type: "stream-id", tabId: tab.id };
  const answer = (await chrome.runtime.sendMessage(ask)) as StreamIdReply;
  if ("error" in answer) throw new Error(answer.error);
  return answer.streamId;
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
