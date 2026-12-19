// The messages the side panel, background worker and offscreen recorder send each other.

export type ToBackground =
  | { type: "stream-id"; tabId: number } // make a capture id for this tab (answered with a StreamIdReply)
  | { type: "start"; streamId: string; lectureId: string } // the side panel got the tab's audio stream
  | { type: "quiz-me" } // close the current segment now
  | { type: "stop" };

// The worker's answer to "stream-id": the id, or what to tell the learner.
export type StreamIdReply = { streamId: string } | { error: string };

export type ToOffscreen =
  | { target: "offscreen"; type: "start"; streamId: string; lectureId: string; apiUrl: string }
  | { target: "offscreen"; type: "close-segment" }
  | { target: "offscreen"; type: "stop" };

export type FromOffscreen =
  | { type: "uploaded"; captureId: string; startS: number }
  | { type: "upload-failed"; error: string }
  | { type: "stopped" };
