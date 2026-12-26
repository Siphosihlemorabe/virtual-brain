import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { type Capture, createApiClient, type SegmentProgress } from "@vb/api-client";
import { describe, expect, it, vi } from "vitest";

import { pollEvery, ProgressPanel } from "./ProgressPanel";

function segment(overrides: Partial<SegmentProgress>): SegmentProgress {
  return {
    segment_id: "seg-1",
    position: 0,
    status: "queued",
    attempts: 0,
    error: null,
    live: 0,
    dropped: 0,
    log: [],
    ...overrides,
  };
}

// A fake API: GET progress answers from `progress` (which a test can change), GET captures from `captures`,
// POST retry is recorded.
function fakeServer(progress: { current: SegmentProgress[] }, captures: Capture[] = []) {
  const posted: string[] = [];
  const fetchImpl: typeof fetch = async (input) => {
    const request = input as Request;
    if (request.method === "POST") {
      posted.push(new URL(request.url).pathname);
      progress.current = progress.current.map((s) => ({ ...s, status: "queued", attempts: 0 }));
      return new Response(JSON.stringify(progress.current[0]), { status: 202 });
    }
    if (new URL(request.url).pathname.endsWith("/captures")) return new Response(JSON.stringify(captures));
    return new Response(JSON.stringify(progress.current), { status: 200 });
  };
  return { posted, api: createApiClient("http://api.test", fetchImpl) };
}

function renderPanel(progress: { current: SegmentProgress[] }, captures: Capture[] = []) {
  const server = fakeServer(progress, captures);
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <ProgressPanel api={server.api} lectureId="lec-1" />
    </QueryClientProvider>,
  );
  return server;
}

function capture(overrides: Partial<Capture>): Capture {
  return {
    id: "cap-1",
    lecture_id: "lec-1",
    start_s: 0,
    status: "done",
    error: null,
    speech_found: true,
    segment_id: "seg-1",
    ...overrides,
  };
}

describe("ProgressPanel (F4-F6)", () => {
  it("also shows parts still being transcribed, with no speech, or failed (F26)", async () => {
    renderPanel({ current: [segment({ status: "done", live: 2 })] }, [
      capture({}), // became segment 1, shown as a segment
      capture({ id: "cap-2", start_s: 300, status: "running", speech_found: null, segment_id: null }),
      capture({ id: "cap-3", start_s: 600, speech_found: false, segment_id: null }),
      capture({
        id: "cap-4",
        start_s: 900,
        status: "failed",
        error: "model missing",
        speech_found: null,
        segment_id: null,
      }),
    ]);
    expect(await screen.findByText("Part from 5:00: transcribing…")).toBeInTheDocument();
    expect(screen.getByText("Part from 10:00: no speech was heard, so no questions.")).toBeInTheDocument();
    expect(screen.getByText("Part from 15:00: couldn't be transcribed (model missing).")).toBeInTheDocument();
    expect(screen.queryByText(/Part from 0:00/)).toBeNull(); // it is segment 1 now
  });

  it("says questions are being prepared while the agents work", async () => {
    renderPanel({ current: [segment({ status: "running" })] });
    expect(await screen.findByText("Preparing questions…")).toBeInTheDocument();
  });

  it("shows how many questions are ready, and the Reviewer's log with its flags marked", async () => {
    const log = [
      { agent: "Reviewer", kind: "flag", message: "FLAG q2: the quote was not found in this segment's transcript" },
      { agent: "Tutor", kind: "fix", message: "fix q2: Quoted the transcript word for word." },
      { agent: "Reviewer", kind: "recheck", message: "re-check q2: passed" },
    ];
    renderPanel({ current: [segment({ status: "done", live: 3, dropped: 1, log })] });

    expect(await screen.findByText("3 questions ready · 1 dropped by the Reviewer")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Agent log (3 lines)"));
    const flag = screen.getByText(/FLAG q2/);
    expect(flag.closest("li")).toHaveAttribute("data-kind", "flag");
    expect(screen.queryByText(/key/i)).toBeNull(); // counts and log only: no questions before the quiz
  });

  it("explains a failure and tries again when asked", async () => {
    const progress = { current: [segment({ status: "failed", attempts: 3, error: "LLMError: claude CLI timed out" })] };
    const server = renderPanel(progress);

    expect(await screen.findByText(/claude CLI timed out/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    await vi.waitFor(() => expect(server.posted).toEqual(["/v1/segments/seg-1/retry"]));
    expect(await screen.findByText("Preparing questions…")).toBeInTheDocument(); // refreshed after the retry
  });
});

describe("pollEvery", () => {
  it("checks every 2 seconds only while something is still queued or running", () => {
    expect(pollEvery([segment({ status: "queued" }), segment({ status: "done" })])).toBe(2000);
    expect(pollEvery([segment({ status: "done" }), segment({ status: "failed" })])).toBe(false);
    expect(pollEvery(undefined)).toBe(false);
  });
});
