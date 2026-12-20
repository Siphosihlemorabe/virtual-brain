// The parts of capture that don't need Chrome (F3): when a segment closes, where it starts, and uploading it.

export const SEGMENT_SECONDS = 300; // ~5-minute segments, like imported transcripts (slice-1-design, decision D1)

/** Times segments from the moment capture starts. `now` returns milliseconds (Date.now; tests pass their own). */
export class CaptureClock {
  private startedAt = 0;
  private segmentStart = 0;

  constructor(private readonly now: () => number) {}

  /** `offsetMs`: time this lecture already has, when a paused tab resumes (F30). */
  start(offsetMs = 0): void {
    this.segmentStart = this.now();
    this.startedAt = this.segmentStart - offsetMs;
  }

  /** Seconds since capture started: a screenshot's time in the lecture (F21). Segments don't reset it. */
  elapsedS(): number {
    return (this.now() - this.startedAt) / 1000;
  }

  shouldClose(): boolean {
    return this.now() - this.segmentStart >= SEGMENT_SECONDS * 1000;
  }

  /** Close the current segment ("Quiz me", Stop, or the timer) and start the next one where it ended. */
  closeSegment(): { startS: number; endS: number } {
    const end = this.now();
    const segment = { startS: (this.segmentStart - this.startedAt) / 1000, endS: (end - this.startedAt) / 1000 };
    this.segmentStart = end;
    return segment;
  }
}

export type UploadedCapture = { id: string; status: string };

/** POST one segment's audio to the API; it is kept there only until it is transcribed (F3). */
export async function uploadSegment(
  fetchImpl: typeof fetch,
  apiUrl: string,
  lectureId: string,
  audio: Blob,
  startS: number,
): Promise<UploadedCapture> {
  const form = new FormData();
  form.append("start_s", String(startS));
  form.append("audio", audio, "segment.webm");
  const response = await fetchImpl(`${apiUrl}/v1/lectures/${lectureId}/captures`, { method: "POST", body: form });
  const body = (await response.json()) as { detail?: string } & UploadedCapture;
  if (!response.ok) throw new Error(body.detail ?? `upload failed (${response.status})`);
  return { id: body.id, status: body.status };
}

export type CaptureOutcome = { speechFound: boolean; segmentId: string | null } | { error: string };

/** Asks the API every few seconds until the segment is transcribed; null if it takes longer than `tries` asks. */
export async function followCapture(
  fetchImpl: typeof fetch,
  apiUrl: string,
  captureId: string,
  wait: () => Promise<void> = () => new Promise((resolve) => setTimeout(resolve, 5000)),
  tries = 180, // 15 minutes at 5 s: transcription waits its turn behind earlier segments
): Promise<CaptureOutcome | null> {
  for (let i = 0; i < tries; i++) {
    if (i > 0) await wait();
    const response = await fetchImpl(`${apiUrl}/v1/captures/${captureId}`);
    const body = (await response.json()) as {
      status: string;
      speech_found: boolean | null;
      error: string | null;
      segment_id?: string | null;
    };
    if (body.status === "done") return { speechFound: body.speech_found ?? false, segmentId: body.segment_id ?? null };
    if (body.status === "failed") return { error: body.error ?? "transcription failed" };
  }
  return null;
}

export type QuestionsOutcome = { live: number } | { error: string };

/** Asks the lecture's progress until this segment's questions are ready (F26); null if it takes too long. */
export async function followQuestions(
  fetchImpl: typeof fetch,
  apiUrl: string,
  lectureId: string,
  segmentId: string,
  wait: () => Promise<void> = () => new Promise((resolve) => setTimeout(resolve, 5000)),
  tries = 180, // 15 minutes at 5 s: the agents take a few minutes per segment
): Promise<QuestionsOutcome | null> {
  for (let i = 0; i < tries; i++) {
    if (i > 0) await wait();
    const response = await fetchImpl(`${apiUrl}/v1/lectures/${lectureId}/progress`);
    const segments = (await response.json()) as {
      segment_id: string;
      status: string;
      live: number;
      error: string | null;
    }[];
    const segment = segments.find((s) => s.segment_id === segmentId);
    if (segment?.status === "done") return { live: segment.live };
    if (segment?.status === "failed") return { error: segment.error ?? "unknown error" };
  }
  return null;
}

export type ScreenshotOutcome = {
  kind: string;
  askLearner: boolean;
  courseQuiz: { id: string; question: string } | null;
};

/** Asks the API until the screenshot has been read (F25); null if that takes longer than `tries` asks. */
export async function followReading(
  fetchImpl: typeof fetch,
  apiUrl: string,
  screenshotId: string,
  wait: () => Promise<void> = () => new Promise((resolve) => setTimeout(resolve, 5000)),
  tries = 36, // 3 minutes at 5 s: screenshots are read one by one in the background
): Promise<ScreenshotOutcome | null> {
  for (let i = 0; i < tries; i++) {
    if (i > 0) await wait();
    const response = await fetchImpl(`${apiUrl}/v1/screenshots/${screenshotId}/reading`);
    const body = (await response.json()) as {
      kind: string | null;
      course_quiz: { id: string; question: string } | null;
      ask_learner: boolean;
    };
    if (body.kind !== null) {
      const quiz = body.course_quiz ? { id: body.course_quiz.id, question: body.course_quiz.question } : null;
      return { kind: body.kind, askLearner: body.ask_learner, courseQuiz: quiz };
    }
  }
  return null;
}

/** POST one picture of the tab to the API; it is kept until the learner deletes it (F21). */
export async function uploadScreenshot(
  fetchImpl: typeof fetch,
  apiUrl: string,
  lectureId: string,
  image: Blob,
  atS: number,
  trigger: "auto" | "manual",
): Promise<{ id: string }> {
  const form = new FormData();
  form.append("at_s", String(atS));
  form.append("trigger", trigger);
  form.append("image", image, "screenshot.webp");
  const response = await fetchImpl(`${apiUrl}/v1/lectures/${lectureId}/screenshots`, { method: "POST", body: form });
  const body = (await response.json()) as { detail?: string; id: string };
  if (!response.ok) throw new Error(body.detail ?? `upload failed (${response.status})`);
  return { id: body.id };
}
