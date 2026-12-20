// The messages the side panel, background worker and offscreen recorder send each other.

export type ToBackground =
  | { type: "stream-id"; tabId: number } // make a capture id for this tab (answered with a StreamIdReply)
  | { type: "start"; streamId: string; lectureId: string; offsetS?: number } // record this tab (F30: offsetS on resume)
  | { type: "quiz-me" } // close the current segment now
  | { type: "screenshot" } // keep the current picture of the tab ("Add screenshot", F21)
  | { type: "stop" };

// The worker's answer to "stream-id": the id, or what to tell the learner.
export type StreamIdReply = { streamId: string } | { error: string };

export type ToOffscreen =
  | { target: "offscreen"; type: "start"; streamId: string; lectureId: string; apiUrl: string; offsetS: number }
  | { target: "offscreen"; type: "close-segment" }
  | { target: "offscreen"; type: "screenshot" }
  | { target: "offscreen"; type: "stop" };

export type FromOffscreen =
  | { type: "uploaded"; captureId: string; startS: number }
  | { type: "upload-failed"; error: string }
  | { type: "transcribed"; startS: number; speechFound: boolean }
  | { type: "transcription-failed"; startS: number; error: string }
  | { type: "questions-ready"; startS: number; live: number } // F26
  | { type: "questions-failed"; startS: number; error: string }
  | { type: "screenshot-read"; atS: number; kind: string } // what the screen reader saw (F26)
  | { type: "screenshot-kept"; trigger: "auto" | "manual"; atS: number }
  | { type: "screenshot-failed"; error: string }
  | { type: "paused"; lectureId: string; elapsedS: number } // F30: another tab is being recorded now
  | { type: "icon-clicked"; tabId: number } // from the worker: the icon (or shortcut) on this tab (F30)
  | { type: "course-quiz"; courseQuizId: string; question: string } // ask how it went (F25)
  | { type: "stopped" };
