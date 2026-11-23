// The messages the side panel, background worker and offscreen recorder send each other.

export type ToBackground =
  | { type: "start"; streamId: string; lectureId: string } // the side panel got the tab's audio stream
  | { type: "quiz-me" } // close the current segment now
  | { type: "stop" };

export type ToOffscreen =
  | { target: "offscreen"; type: "start"; streamId: string; lectureId: string; apiUrl: string }
  | { target: "offscreen"; type: "close-segment" }
  | { target: "offscreen"; type: "stop" };

export type FromOffscreen =
  | { type: "uploaded"; captureId: string; startS: number }
  | { type: "upload-failed"; error: string }
  | { type: "stopped" };
