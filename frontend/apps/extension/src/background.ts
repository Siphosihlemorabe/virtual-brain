// The extension's background worker (F2): opens the side panel, makes the capture id for the tab, keeps the
// offscreen recorder running while capturing, and shows a REC badge so you always know when the tab is captured.
import { captureErrorMessage } from "./capture/permission";
import { API_URL } from "./config";
import type { FromOffscreen, StreamIdReply, ToBackground, ToOffscreen } from "./messages";

// Chrome lets us capture a tab only after the icon is clicked on it, and only if that click reaches this worker.
// Letting the icon open the panel by itself skips the worker, so it's turned off (explicitly: Chrome remembers it
// across updates) and the worker opens the panel instead.
chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: false }).catch((error: unknown) => console.error(error));
chrome.action.onClicked.addListener((tab) => {
  chrome.sidePanel.open({ windowId: tab.windowId }).catch((error: unknown) => console.error(error));
  // F30: in several-tabs mode, the panel records this tab (the click is what lets Chrome capture it).
  if (tab.id !== undefined) chrome.runtime.sendMessage({ type: "icon-clicked", tabId: tab.id }).catch(() => undefined);
});

async function ensureOffscreen(): Promise<void> {
  if (await chrome.offscreen.hasDocument()) return;
  await chrome.offscreen.createDocument({
    url: "offscreen.html",
    reasons: [chrome.offscreen.Reason.USER_MEDIA],
    justification: "Record the audio of the tab you chose, while you study, until you press Stop.",
  });
}

function toOffscreen(message: ToOffscreen): void {
  chrome.runtime.sendMessage(message).catch((error: unknown) => console.error(error));
}

chrome.runtime.onMessage.addListener((message: ToBackground | FromOffscreen, _sender, reply) => {
  if (message.type === "stream-id") {
    // Made here rather than in the side panel: Chrome guarantees the offscreen recorder can use an id made by
    // this worker, but not one made by the panel.
    chrome.tabCapture.getMediaStreamId({ targetTabId: message.tabId }, (streamId) => {
      const error = chrome.runtime.lastError;
      const answer: StreamIdReply = error ? { error: captureErrorMessage(error.message ?? "") } : { streamId };
      reply(answer);
    });
    return true; // the answer comes later, so Chrome must keep the channel open
  }
  if (message.type === "start") {
    void ensureOffscreen().then(() => {
      toOffscreen({
        target: "offscreen",
        type: "start",
        streamId: message.streamId,
        lectureId: message.lectureId,
        apiUrl: API_URL,
        offsetS: message.offsetS ?? 0,
      });
      void chrome.action.setBadgeText({ text: "REC" });
      void chrome.action.setBadgeBackgroundColor({ color: "#dc2626" });
    });
  } else if (message.type === "quiz-me") {
    toOffscreen({ target: "offscreen", type: "close-segment" });
  } else if (message.type === "screenshot") {
    toOffscreen({ target: "offscreen", type: "screenshot" });
  } else if (message.type === "stop") {
    toOffscreen({ target: "offscreen", type: "stop" });
    void chrome.action.setBadgeText({ text: "" }); // capture has ended; the last upload may still be on its way
  } else if (message.type === "stopped") {
    void chrome.offscreen.closeDocument(); // nothing is recording any more
  }
});
