import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { createApiClient } from "@vb/api-client";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { FromOffscreen, ToBackground } from "./messages";

// The Chrome calls are replaced: tests can't capture a real tab.
const told: ToBackground[] = [];
let news: ((message: FromOffscreen) => void) | null = null;
let tabSwitched: ((tabId: number) => void) | null = null;
vi.mock("./chrome-api", () => ({
  activeTabStreamId: vi.fn(async () => ({ streamId: "stream-1", tabId: 1 })),
  onTabSwitched: (listener: (tabId: number) => void) => {
    tabSwitched = listener;
    return () => undefined;
  },
  tellBackground: (message: ToBackground) => told.push(message),
  onRecorderNews: (listener: (message: FromOffscreen) => void) => {
    news = listener;
    return () => undefined;
  },
}));

const { CapturePanel } = await import("./CapturePanel");
const { activeTabStreamId } = await import("./chrome-api");

function fakeServer(accepted: boolean) {
  const calls: { method: string; path: string; body: unknown }[] = [];
  let consented = accepted;
  let lectures = 0;
  const fetchImpl: typeof fetch = async (input) => {
    const request = input as Request;
    const path = new URL(request.url).pathname;
    const sent = request.method === "POST" ? await request.text() : "";
    const body = sent ? JSON.parse(sent) : null; // some POSTs have no body (a new study session)
    calls.push({ method: request.method, path, body });
    if (path === "/v1/consent" && request.method === "POST") consented = true;
    if (path === "/v1/consent") {
      const status = {
        notice_version: "capture-2026-11",
        notice: "Only the audio of the tab you choose.",
        accepted: consented,
        accepted_at: null,
      };
      return new Response(JSON.stringify(status), { status: request.method === "POST" ? 201 : 200 });
    }
    if (path === "/v1/courses")
      return new Response(
        JSON.stringify([
          { id: "course-1", name: "AWS", platform: null, exam_code: null, created_at: "2026-11-23T10:00:00Z" },
        ]),
        { status: 200 },
      );
    if (path === "/v1/lectures/lec-1/fit")
      return new Response(
        JSON.stringify({
          status: "asked",
          score: 0.1,
          reason: "This is about Python, not AWS.",
          ask_learner: true,
          course_name: "AWS",
          other_courses: [{ id: "course-2", name: "Python" }],
        }),
      );
    if (path === "/v1/lectures/lec-1/fit-answer")
      return new Response(JSON.stringify({ id: "lec-1", course_id: "course-2" }), { status: 200 });
    if (path === "/v1/course-quizzes/cq-1/answers")
      return new Response(JSON.stringify({ counted: true, concepts: 1 }), { status: 201 });
    if (path === "/v1/study-sessions") return new Response(JSON.stringify({ id: "ss-1" }), { status: 201 });
    if (path === "/v1/courses/course-1/lectures")
      return new Response(
        JSON.stringify({
          id: `lec-${++lectures}`,
          title: "Live",
          source: "capture",
          segment_count: 0,
          course_id: "course-1",
          created_at: "2026-11-23T10:00:00Z",
        }),
        { status: 201 },
      );
    return new Response("{}", { status: 404 });
  };
  return { calls, api: createApiClient("http://api.test", fetchImpl) };
}

let clockMs = 0; // the panel's clock in these tests: moved by hand
function renderPanel(accepted: boolean) {
  const server = fakeServer(accepted);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <CapturePanel api={server.api} now={() => clockMs} />
    </QueryClientProvider>,
  );
  return server;
}

describe("CapturePanel (F1-F3)", () => {
  beforeEach(() => {
    told.length = 0;
    clockMs = 1_000_000;
    // Answers queued with mockResolvedValueOnce by a test that failed early must not leak into the next test.
    vi.mocked(activeTabStreamId).mockReset();
    vi.mocked(activeTabStreamId).mockImplementation(async () => ({ streamId: "stream-1", tabId: 1 }));
    news = null;
    tabSwitched = null;
  });

  it("shows what is captured, and nothing can start until it is accepted (F1)", async () => {
    const server = renderPanel(false);
    expect(await screen.findByText(/Only the audio of the tab you choose/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Start" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "I understand, and accept" }));
    expect(await screen.findByRole("button", { name: "Start" })).toBeInTheDocument();
    expect(server.calls).toContainEqual({
      method: "POST",
      path: "/v1/consent",
      body: { notice_version: "capture-2026-11" },
    });
  });

  it("Start makes a lecture and starts capturing this tab only after the click (F2)", async () => {
    const server = renderPanel(true);
    fireEvent.change(await screen.findByLabelText("Lecture title"), { target: { value: "Live: EC2" } });
    fireEvent.click(await screen.findByRole("button", { name: "Start" }));

    expect(await screen.findByText(/Capturing this tab/)).toBeInTheDocument();
    expect(server.calls).toContainEqual({
      method: "POST",
      path: "/v1/courses/course-1/lectures",
      body: { title: "Live: EC2", study_session_id: "ss-1" }, // every recording is in a study session (F30)
    });
    expect(told).toEqual([{ type: "start", streamId: "stream-1", lectureId: "lec-1", offsetS: 0 }]);
  });

  it("when Chrome won't capture this tab, says what to do and starts nothing (F2)", async () => {
    vi.mocked(activeTabStreamId).mockRejectedValueOnce(
      new Error("Click the Virtual Brain icon while you're on the lecture's tab, then press Start."),
    );
    const server = renderPanel(true);
    fireEvent.click(await screen.findByRole("button", { name: "Start" }));

    // The message as written, without "Error:" in front of it.
    expect(
      await screen.findByText("Click the Virtual Brain icon while you're on the lecture's tab, then press Start."),
    ).toBeInTheDocument();
    expect(told).toEqual([]);
    expect(server.calls.map((c) => c.path)).not.toContain("/v1/courses/course-1/lectures"); // no empty lecture
  });

  it("Quiz me closes the segment, and Stop ends capture straight away (F2, F3)", async () => {
    renderPanel(true);
    fireEvent.click(await screen.findByRole("button", { name: "Start" }));
    fireEvent.click(await screen.findByRole("button", { name: "Quiz me" }));
    fireEvent.click(screen.getByRole("button", { name: "Stop" }));
    expect(told.map((m) => m.type)).toEqual(["start", "quiz-me", "stop"]);
    expect(await screen.findByRole("button", { name: "Start" })).toBeInTheDocument();
  });

  it("Add screenshot keeps the current picture, and the panel counts what was kept (F21)", async () => {
    renderPanel(true);
    expect(screen.queryByRole("button", { name: "Add screenshot" })).toBeNull(); // nothing to picture before Start
    fireEvent.click(await screen.findByRole("button", { name: "Start" }));
    fireEvent.click(await screen.findByRole("button", { name: "Add screenshot" }));
    expect(told.map((m) => m.type)).toEqual(["start", "screenshot"]);

    news!({ type: "screenshot-kept", trigger: "auto", atS: 12 });
    news!({ type: "screenshot-kept", trigger: "manual", atS: 30 });
    expect(await screen.findByText("Screenshots kept: 2")).toBeInTheDocument();
    news!({ type: "screenshot-failed", error: "Error: network down" });
    expect(await screen.findByText(/Couldn't keep a screenshot: Error: network down/)).toBeInTheDocument();
  });

  it("after a course quiz, asks how it went, and says whether it counted (F25)", async () => {
    const server = renderPanel(true);
    fireEvent.click(await screen.findByRole("button", { name: "Start" }));
    await screen.findByText(/Capturing this tab/);
    news!({ type: "course-quiz", courseQuizId: "cq-1", question: "Which service stores objects?" });

    expect(await screen.findByText("Which service stores objects?")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Wrong first try" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Used a hint, retried, or skipped" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Right first try, no hint" }));

    expect(await screen.findByText("Counted in your Brain (1 concept).")).toBeInTheDocument();
    expect(server.calls).toContainEqual({
      method: "POST",
      path: "/v1/course-quizzes/cq-1/answers",
      body: { outcome: "right_first_try" },
    });
    expect(screen.queryByRole("button", { name: "Wrong first try" })).toBeNull(); // asked once
  });

  it("says when a segment's questions are ready and links to that lecture's quiz (F26)", async () => {
    renderPanel(true);
    fireEvent.click(await screen.findByRole("button", { name: "Start" }));
    await screen.findByText(/Capturing this tab/);
    news!({ type: "questions-ready", startS: 0, live: 3 });
    expect(await screen.findByText("Segment from 0:00: 3 questions ready.")).toBeInTheDocument();
    const link = screen.getByRole("link", { name: "Open the quiz" });
    expect(link.getAttribute("href")).toMatch(/\?course=course-1&lecture=lec-1$/);
    news!({ type: "questions-failed", startS: 300, error: "model unavailable" });
    expect(
      await screen.findByText("Segment from 5:00: questions couldn't be prepared (model unavailable)."),
    ).toBeInTheDocument();
  });

  it("asks where a lecture belongs when it looks different from the course, and moves it (F28)", async () => {
    const server = renderPanel(true);
    fireEvent.click(await screen.findByRole("button", { name: "Start" }));
    await screen.findByText(/Capturing this tab/);
    news!({ type: "questions-ready", startS: 0, live: 2 });

    expect(
      await screen.findByText("This looks different from AWS: This is about Python, not AWS."),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Keep it here" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Move it to"), { target: { value: "course-2" } });
    fireEvent.click(screen.getByRole("button", { name: "Move it" }));

    expect(await screen.findByText("Moved to Python.")).toBeInTheDocument();
    expect(server.calls).toContainEqual({
      method: "POST",
      path: "/v1/lectures/lec-1/fit-answer",
      body: { choice: "move", course_id: "course-2" },
    });
    expect(screen.queryByRole("button", { name: "Keep it here" })).toBeNull(); // asked once
  });

  it("in one-tab mode, switching tabs asks nothing (F30)", async () => {
    renderPanel(true);
    fireEvent.click(await screen.findByRole("button", { name: "Start" }));
    await screen.findByText(/Capturing this tab/);
    tabSwitched!(2);
    expect(screen.queryByText(/Record this tab too/)).toBeNull();
  });

  it("in several-tabs mode, a switch asks, and the icon there records that tab as its own lecture (F30)", async () => {
    vi.mocked(activeTabStreamId).mockResolvedValueOnce({ streamId: "stream-1", tabId: 1 });
    vi.mocked(activeTabStreamId).mockResolvedValueOnce({ streamId: "stream-2", tabId: 2 });
    const server = renderPanel(true);
    fireEvent.click(await screen.findByLabelText("Several tabs"));
    fireEvent.click(screen.getByRole("button", { name: "Start" }));
    await screen.findByText(/Capturing this tab/, {}, { timeout: 5000 });

    tabSwitched!(2);
    expect(
      await screen.findByText(
        "Record this tab too? Click the Virtual Brain icon or press Alt+Shift+V.",
        {},
        { timeout: 5000 },
      ),
    ).toBeInTheDocument();
    news!({ type: "icon-clicked", tabId: 2 });

    await expect.poll(() => told.length, { timeout: 5000 }).toBe(2);
    expect(told[1]).toEqual({ type: "start", streamId: "stream-2", lectureId: "lec-2", offsetS: 0 });
    const lectureBodies = server.calls.filter((c) => c.path === "/v1/courses/course-1/lectures").map((c) => c.body);
    expect(lectureBodies.every((b) => (b as { study_session_id: string }).study_session_id === "ss-1")).toBe(true);
    expect(await screen.findByText(/Now recording this tab/, {}, { timeout: 5000 })).toBeInTheDocument();
    expect(screen.queryByText(/Record this tab too/)).toBeNull();
  });

  it("coming back to a paused tab resumes its own lecture where it stopped (F30)", async () => {
    vi.mocked(activeTabStreamId).mockResolvedValueOnce({ streamId: "stream-1", tabId: 1 });
    vi.mocked(activeTabStreamId).mockResolvedValueOnce({ streamId: "stream-2", tabId: 2 });
    vi.mocked(activeTabStreamId).mockResolvedValueOnce({ streamId: "stream-3", tabId: 1 });
    renderPanel(true);
    fireEvent.click(await screen.findByLabelText("Several tabs"));
    fireEvent.click(screen.getByRole("button", { name: "Start" }));
    await screen.findByText(/Capturing this tab/, {}, { timeout: 5000 });
    news!({ type: "icon-clicked", tabId: 2 });
    await expect.poll(() => told.length, { timeout: 5000 }).toBe(2);
    news!({ type: "paused", lectureId: "lec-1", elapsedS: 42 });

    news!({ type: "icon-clicked", tabId: 1 });
    await expect.poll(() => told.length, { timeout: 5000 }).toBe(3);
    expect(told[2]).toEqual({ type: "start", streamId: "stream-3", lectureId: "lec-1", offsetS: 42 });
  });

  it("says what each screenshot turned out to be (F26)", async () => {
    renderPanel(true);
    fireEvent.click(await screen.findByRole("button", { name: "Start" }));
    await screen.findByText(/Capturing this tab/);
    news!({ type: "screenshot-read", atS: 12, kind: "video" });
    news!({ type: "screenshot-read", atS: 75, kind: "coding_exercise" });
    expect(await screen.findByText("Screenshot at 0:12: a slide.")).toBeInTheDocument();
    expect(screen.getByText("Screenshot at 1:15: a coding exercise.")).toBeInTheDocument();
  });

  it("reports each uploaded segment, and any failure, as they happen (F3)", async () => {
    renderPanel(true);
    fireEvent.click(await screen.findByRole("button", { name: "Start" }));
    await screen.findByText(/Capturing this tab/);
    news!({ type: "uploaded", captureId: "cap-1", startS: 300 });
    expect(await screen.findByText("Segment from 5:00 sent: transcribing…")).toBeInTheDocument();
    news!({ type: "upload-failed", error: "Error: network down" });
    expect(await screen.findByText(/Couldn't send a segment: Error: network down/)).toBeInTheDocument();
  });

  it("says when a segment had no speech, so no questions will come (F3)", async () => {
    // Found in the first real test (19 Dec): a silent capture just never produced questions.
    renderPanel(true);
    fireEvent.click(await screen.findByRole("button", { name: "Start" }));
    await screen.findByText(/Capturing this tab/);
    news!({ type: "transcribed", startS: 0, speechFound: false });
    expect(
      await screen.findByText(
        "Segment from 0:00: no speech was heard, so there are no questions. Was the video playing?",
      ),
    ).toBeInTheDocument();
    news!({ type: "transcribed", startS: 300, speechFound: true });
    expect(await screen.findByText("Segment from 5:00 transcribed: questions are on their way.")).toBeInTheDocument();
    news!({ type: "transcription-failed", startS: 600, error: "the model could not be loaded" });
    expect(
      await screen.findByText("Segment from 10:00 couldn't be transcribed: the model could not be loaded"),
    ).toBeInTheDocument();
  });

  it("says when the first questions will come, and that Quiz me brings them now (F26)", async () => {
    // Found in a real session (26 Dec): after Start, nothing said questions only come after 5 minutes.
    renderPanel(true);
    fireEvent.click(await screen.findByRole("button", { name: "Start" }));
    expect(await screen.findByText("First questions in 5:00, or press Quiz me to get them now.")).toBeInTheDocument();

    clockMs += 72_000;
    news!({ type: "screenshot-kept", trigger: "auto", atS: 72 }); // anything that redraws the panel
    expect(await screen.findByText("First questions in 3:48, or press Quiz me to get them now.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Quiz me" }));
    expect(await screen.findByText("Sending this part now: its questions come next.")).toBeInTheDocument();
    news!({ type: "uploaded", captureId: "cap-1", startS: 0 });
    expect(await screen.findByText("Next questions in 5:00, or press Quiz me to get them now.")).toBeInTheDocument();
  });

  it("after Stop, says what is happening until the questions are ready, then links to them (F26)", async () => {
    renderPanel(true);
    fireEvent.click(await screen.findByRole("button", { name: "Start" }));
    fireEvent.click(await screen.findByRole("button", { name: "Stop" }));
    expect(await screen.findByText("Stopped. Sending the last part…")).toBeInTheDocument();

    news!({ type: "uploaded", captureId: "cap-1", startS: 0 });
    expect(await screen.findByText(/Stopped. Turning what you heard into questions/)).toBeInTheDocument();
    expect(screen.getByText(/You can close this panel/)).toBeInTheDocument();

    news!({ type: "transcribed", startS: 0, speechFound: true });
    news!({ type: "questions-ready", startS: 0, live: 3 });
    expect(await screen.findByText("All done: 3 questions ready.")).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Open the quiz" }).length).toBeGreaterThan(0);
  });

  it("after Stop, says so plainly when no questions came (F26)", async () => {
    renderPanel(true);
    fireEvent.click(await screen.findByRole("button", { name: "Start" }));
    fireEvent.click(await screen.findByRole("button", { name: "Stop" }));
    news!({ type: "uploaded", captureId: "cap-1", startS: 0 });
    news!({ type: "transcribed", startS: 0, speechFound: false });
    expect(await screen.findByText("Done, but no questions this time: see above for why.")).toBeInTheDocument();
  });
});
