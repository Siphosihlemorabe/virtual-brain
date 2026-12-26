// The few Chrome calls the side panel makes, in one place, so tests can replace them.
import type { FromOffscreen, StreamIdReply, ToBackground } from "./messages";

/** A stream id for the active tab, made by the background worker, and which tab it is. Throws a message the
 * learner can act on. */
export async function activeTabStreamId(): Promise<{ streamId: string; tabId: number }> {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tab?.id === undefined) throw new Error("No tab to capture: open the lecture's tab first.");
  const ask: ToBackground = { type: "stream-id", tabId: tab.id };
  const answer = (await chrome.runtime.sendMessage(ask)) as StreamIdReply;
  if ("error" in answer) throw new Error(answer.error);
  return { streamId: answer.streamId, tabId: tab.id };
}

/** F30: the learner switched to another tab. Only its id: never its address or title (no "tabs" permission). */
export function onTabSwitched(listener: (tabId: number) => void): () => void {
  const wrapped = (info: { tabId: number }) => listener(info.tabId);
  chrome.tabs.onActivated.addListener(wrapped);
  return () => chrome.tabs.onActivated.removeListener(wrapped);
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
