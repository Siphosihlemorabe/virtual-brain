// The extension's background worker (F2): opens the side panel, keeps the offscreen recorder running while
// capturing, and shows a REC badge so you always know when the tab is being captured.
import type { FromOffscreen, ToBackground, ToOffscreen } from "./messages";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch((error: unknown) => console.error(error));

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

chrome.runtime.onMessage.addListener((message: ToBackground | FromOffscreen) => {
  if (message.type === "start") {
    void ensureOffscreen().then(() => {
      toOffscreen({
        target: "offscreen",
        type: "start",
        streamId: message.streamId,
        lectureId: message.lectureId,
        apiUrl: API_URL,
      });
      void chrome.action.setBadgeText({ text: "REC" });
      void chrome.action.setBadgeBackgroundColor({ color: "#dc2626" });
    });
  } else if (message.type === "quiz-me") {
    toOffscreen({ target: "offscreen", type: "close-segment" });
  } else if (message.type === "stop") {
    toOffscreen({ target: "offscreen", type: "stop" });
    void chrome.action.setBadgeText({ text: "" }); // capture has ended; the last upload may still be on its way
  } else if (message.type === "stopped") {
    void chrome.offscreen.closeDocument(); // nothing is recording any more
  }
});
