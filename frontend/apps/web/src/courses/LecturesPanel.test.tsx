import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { createApiClient, type Lecture } from "@vb/api-client";
import { describe, expect, it } from "vitest";

import { LecturesPanel } from "./LecturesPanel";

function lecture(overrides: Partial<Lecture>): Lecture {
  return {
    id: "l-1",
    created_at: "2026-12-20T10:00:00Z",
    course_id: "c-1",
    title: "Live session",
    source: "capture",
    segment_count: 2,
    fit: null,
    ...overrides,
  };
}

const SEGMENTS = [
  { id: "s-1", position: 0, start_s: 2, end_s: 129, lines: [{ text: "Let's talk about load balancing." }] },
];
const QUALITY = { labelled: 13, compared: 12, agreed: 10, false_alarms: 1, missed: 1, measured: false };

// A fake API: lists lectures, answers the fit quality, records labels.
function fakeServer(lectures: Lecture[]) {
  const labelled: { path: string; body: unknown }[] = [];
  const fetchImpl: typeof fetch = async (input) => {
    const request = input as Request;
    const path = new URL(request.url).pathname;
    if (request.method === "PUT") {
      labelled.push({ path, body: await request.json() });
      return new Response(JSON.stringify(lectures[0]), { status: 200 });
    }
    if (path === "/v1/quality/course-fit") return new Response(JSON.stringify(QUALITY));
    if (path.endsWith("/segments")) return new Response(JSON.stringify(SEGMENTS));
    return new Response(JSON.stringify(path.endsWith("/lectures") ? lectures : []), { status: 200 });
  };
  return { labelled, api: createApiClient("http://api.test", fetchImpl) };
}

function renderPanel(lectures: Lecture[], selectedLectureId: string | null = null) {
  const server = fakeServer(lectures);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <LecturesPanel api={server.api} courseId="c-1" selectedLectureId={selectedLectureId} onSelect={() => undefined} />
    </QueryClientProvider>,
  );
  return server;
}

describe("LecturesPanel (F24, F28)", () => {
  it("shows what the fit judge thought of each captured lecture (F28)", async () => {
    renderPanel([
      lecture({ fit: { score: 0.1, reason: "This is about Python, not AWS.", status: "asked", really: null } }),
      lecture({ id: "l-2", fit: { score: 0.9, reason: "Same subject.", status: "fits", really: null } }),
    ]);
    expect(await screen.findByText("May not fit this course: This is about Python, not AWS.")).toBeInTheDocument();
    expect(screen.getByText("Fits this course.")).toBeInTheDocument();
  });

  it("folds the chosen lecture's transcript away until you ask for it, so its quiz comes first (UI)", async () => {
    renderPanel([lecture({})], "l-1");
    const text = await screen.findByText("Let's talk about load balancing.");
    expect(text).not.toBeVisible();
    fireEvent.click(screen.getByText("Transcript (1 segment)"));
    expect(text).toBeVisible();
  });

  it("lets you say whether a lecture really belongs, and shows how the judge is doing (F28)", async () => {
    const server = renderPanel([lecture({})]);
    fireEvent.change(await screen.findByLabelText("Belongs here?"), { target: { value: "different" } });
    await expect
      .poll(() => server.labelled)
      .toEqual([{ path: "/v1/lectures/l-1/fit-label", body: { really: "different" } }]);
    expect(
      await screen.findByText(
        "The fit judge agreed with you on 10 of 12 lectures: 1 false alarm, 1 missed. Label 8 more to finish measuring.",
      ),
    ).toBeInTheDocument();
  });
});
