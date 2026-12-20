import { describe, expect, it, vi } from "vitest";

import {
  CaptureClock,
  followCapture,
  followQuestions,
  followReading,
  SEGMENT_SECONDS,
  uploadScreenshot,
  uploadSegment,
} from "./session";

describe("CaptureClock (F3): when segments close and where they start", () => {
  it("closes a segment after the configured length", () => {
    let now = 0;
    const clock = new CaptureClock(() => now);
    clock.start();
    now = (SEGMENT_SECONDS - 1) * 1000;
    expect(clock.shouldClose()).toBe(false);
    now = SEGMENT_SECONDS * 1000;
    expect(clock.shouldClose()).toBe(true);
  });

  it("each segment starts where the last one ended, in seconds from the start of capture", () => {
    let now = 0;
    const clock = new CaptureClock(() => now);
    clock.start();
    now = 42_000; // "Quiz me" after 42 s
    expect(clock.closeSegment()).toEqual({ startS: 0, endS: 42 });
    now = 342_000;
    expect(clock.closeSegment()).toEqual({ startS: 42, endS: 342 });
    expect(clock.shouldClose()).toBe(false); // a fresh segment just began
  });
});

describe("uploadSegment (F3)", () => {
  it("sends the audio with its start time to the lecture, and returns the capture", async () => {
    const sent: { url: string; start: FormDataEntryValue | null; audio: FormDataEntryValue | null }[] = [];
    const fetchImpl = vi.fn(async (url: string | URL | Request, init?: RequestInit) => {
      const form = init!.body as FormData;
      sent.push({ url: String(url), start: form.get("start_s"), audio: form.get("audio") });
      return new Response(JSON.stringify({ id: "cap-1", status: "queued" }), { status: 202 });
    });
    const blob = new Blob(["opus"], { type: "audio/webm" });

    const capture = await uploadSegment(fetchImpl as typeof fetch, "http://api.test", "lec-1", blob, 300);

    expect(capture).toEqual({ id: "cap-1", status: "queued" });
    expect(sent[0]!.url).toBe("http://api.test/v1/lectures/lec-1/captures");
    expect(sent[0]!.start).toBe("300");
    expect((sent[0]!.audio as Blob).type).toBe("audio/webm");
  });

  it("explains a refusal from the server", async () => {
    const fetchImpl = vi.fn(
      async () => new Response(JSON.stringify({ detail: "Accept the capture notice first." }), { status: 403 }),
    );
    await expect(uploadSegment(fetchImpl as typeof fetch, "http://api.test", "lec-1", new Blob(), 0)).rejects.toThrow(
      "Accept the capture notice first.",
    );
  });
});

describe("CaptureClock.elapsedS (F21): when a screenshot was taken", () => {
  it("counts seconds from the start of capture, across segments", () => {
    let now = 1_000;
    const clock = new CaptureClock(() => now);
    clock.start();
    now = 43_500;
    clock.closeSegment(); // "Quiz me" doesn't reset the lecture's time
    now = 61_000;
    expect(clock.elapsedS()).toBe(60);
  });
});

describe("uploadScreenshot (F21)", () => {
  it("sends the picture with its time and why it was taken, and returns the screenshot's id", async () => {
    const sent: { url: string; at: FormDataEntryValue | null; trigger: FormDataEntryValue | null; image: Blob }[] = [];
    const fetchImpl = vi.fn(async (url: string | URL | Request, init?: RequestInit) => {
      const form = init!.body as FormData;
      sent.push({
        url: String(url),
        at: form.get("at_s"),
        trigger: form.get("trigger"),
        image: form.get("image") as Blob,
      });
      return new Response(JSON.stringify({ id: "shot-1" }), { status: 201 });
    });
    const picture = new Blob(["webp"], { type: "image/webp" });

    const shot = await uploadScreenshot(fetchImpl as typeof fetch, "http://api.test", "lec-1", picture, 61.5, "manual");

    expect(shot).toEqual({ id: "shot-1" });
    expect(sent).toEqual([
      { url: "http://api.test/v1/lectures/lec-1/screenshots", at: "61.5", trigger: "manual", image: expect.any(Blob) },
    ]);
    expect(sent[0]!.image.type).toBe("image/webp");
  });

  it("explains a refusal from the server", async () => {
    const fetchImpl = vi.fn(
      async () =>
        new Response(JSON.stringify({ detail: "Only PNG, JPEG or WebP pictures are kept." }), { status: 422 }),
    );
    await expect(
      uploadScreenshot(fetchImpl as typeof fetch, "http://api.test", "lec-1", new Blob(), 0, "auto"),
    ).rejects.toThrow("Only PNG, JPEG or WebP pictures are kept.");
  });
});

describe("followCapture (F3): what became of an uploaded segment", () => {
  function server(...answers: object[]) {
    const asked: string[] = [];
    const fetchImpl = vi.fn(async (url: string | URL | Request) => {
      asked.push(String(url));
      return new Response(JSON.stringify(answers[Math.min(asked.length - 1, answers.length - 1)]), { status: 200 });
    });
    return { asked, fetchImpl: fetchImpl as typeof fetch };
  }
  const noWait = async () => undefined;

  it("asks until the capture is transcribed, then says whether speech was heard", async () => {
    const { asked, fetchImpl } = server(
      { status: "queued", speech_found: null, error: null },
      { status: "running", speech_found: null, error: null },
      { status: "done", speech_found: false, error: null, segment_id: null },
    );
    expect(await followCapture(fetchImpl, "http://api.test", "cap-1", noWait)).toEqual({
      speechFound: false,
      segmentId: null,
    });
    expect(asked).toEqual(Array(3).fill("http://api.test/v1/captures/cap-1"));
  });

  it("reports a failed transcription with its reason", async () => {
    const { fetchImpl } = server({ status: "failed", speech_found: null, error: "the model could not be loaded" });
    expect(await followCapture(fetchImpl, "http://api.test", "cap-1", noWait)).toEqual({
      error: "the model could not be loaded",
    });
  });

  it("gives up after a while instead of asking forever", async () => {
    const { asked, fetchImpl } = server({ status: "queued", speech_found: null, error: null });
    expect(await followCapture(fetchImpl, "http://api.test", "cap-1", noWait, 4)).toBeNull();
    expect(asked).toHaveLength(4);
  });
});

describe("followReading (F25): what a screenshot turned out to be", () => {
  const noWait = async () => undefined;

  it("asks until the screenshot has been read, then says whether to ask the learner about its quiz", async () => {
    const answers = [
      { kind: null, course_quiz: null, ask_learner: false },
      {
        kind: "quiz",
        course_quiz: { id: "cq-1", question: "Which service stores objects?", options: ["S3", "EBS"] },
        ask_learner: true,
      },
    ];
    let asked = 0;
    const fetchImpl = vi.fn(async () => new Response(JSON.stringify(answers[Math.min(asked++, 1)]), { status: 200 }));
    expect(await followReading(fetchImpl as typeof fetch, "http://api.test", "shot-1", noWait)).toEqual({
      kind: "quiz",
      askLearner: true,
      courseQuiz: { id: "cq-1", question: "Which service stores objects?" },
    });
    expect(fetchImpl).toHaveBeenCalledWith("http://api.test/v1/screenshots/shot-1/reading");
  });

  it("gives up after a while", async () => {
    const fetchImpl = vi.fn(
      async () => new Response(JSON.stringify({ kind: null, course_quiz: null, ask_learner: false }), { status: 200 }),
    );
    expect(await followReading(fetchImpl as typeof fetch, "http://api.test", "shot-1", noWait, 3)).toBeNull();
    expect(fetchImpl).toHaveBeenCalledTimes(3);
  });
});

describe("followQuestions (F26): when a segment's questions are ready", () => {
  const noWait = async () => undefined;
  const progress = (status: string, live = 0, error: string | null = null) => [
    { segment_id: "other", status: "done", live: 9, dropped: 0, error: null },
    { segment_id: "seg-1", status, live, dropped: 0, error },
  ];

  it("asks the lecture's progress until this segment is done, then says how many questions are ready", async () => {
    const answers = [progress("queued"), progress("running"), progress("done", 3)];
    let asked = 0;
    const fetchImpl = vi.fn(async () => new Response(JSON.stringify(answers[Math.min(asked++, 2)]), { status: 200 }));
    expect(await followQuestions(fetchImpl as typeof fetch, "http://api.test", "lec-1", "seg-1", noWait)).toEqual({
      live: 3,
    });
    expect(fetchImpl).toHaveBeenCalledWith("http://api.test/v1/lectures/lec-1/progress");
  });

  it("reports a segment whose questions couldn't be prepared", async () => {
    const fetchImpl = vi.fn(
      async () => new Response(JSON.stringify(progress("failed", 0, "model unavailable")), { status: 200 }),
    );
    expect(await followQuestions(fetchImpl as typeof fetch, "http://api.test", "lec-1", "seg-1", noWait)).toEqual({
      error: "model unavailable",
    });
  });

  it("gives up after a while", async () => {
    const fetchImpl = vi.fn(async () => new Response(JSON.stringify(progress("running")), { status: 200 }));
    expect(await followQuestions(fetchImpl as typeof fetch, "http://api.test", "lec-1", "seg-1", noWait, 2)).toBeNull();
  });
});

describe("CaptureClock with an offset (F30): resuming a paused tab", () => {
  it("continues the lecture's time where the tab was paused", () => {
    let now = 0;
    const clock = new CaptureClock(() => now);
    clock.start(42_000); // the tab had 42 s recorded before it was paused
    now = 18_000;
    expect(clock.elapsedS()).toBe(60);
    expect(clock.closeSegment()).toEqual({ startS: 42, endS: 60 }); // its next segment starts at 0:42
  });
});
