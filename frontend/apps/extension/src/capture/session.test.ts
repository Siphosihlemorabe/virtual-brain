import { describe, expect, it, vi } from "vitest";

import { CaptureClock, SEGMENT_SECONDS, uploadSegment } from "./session";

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
