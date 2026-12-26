import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { createApiClient, type Screenshot } from "@vb/api-client";
import { describe, expect, it } from "vitest";

import { ScreenshotsPanel } from "./ScreenshotsPanel";

const SHOTS: Screenshot[] = [
  {
    id: "s1",
    created_at: "2026-12-19T10:00:00Z",
    lecture_id: "lec-1",
    at_s: 3,
    trigger: "auto",
    content_type: "image/webp",
    kind: "quiz",
    hand_kind: null,
  },
  {
    id: "s2",
    created_at: "2026-12-19T10:01:00Z",
    lecture_id: "lec-1",
    at_s: 75,
    trigger: "manual",
    content_type: "image/webp",
    kind: null,
    hand_kind: "video",
  },
];

// A fake API that lists the screenshots still kept, and deletes on request.
function fakeServer(start: Screenshot[]) {
  let kept = [...start];
  const deleted: string[] = [];
  const labelled: { path: string; body: unknown }[] = [];
  const fetchImpl: typeof fetch = async (input) => {
    const request = input as Request;
    const path = new URL(request.url).pathname;
    if (path === "/v1/quality/screen-labels") {
      const quality = { hand_labelled: 41, compared: 40, agreed: 37, accuracy: 0.925, quizzes_found: 6 };
      return new Response(JSON.stringify({ ...quality, quizzes_missed: 1, false_quizzes: 2, measured: false }));
    }
    if (request.method === "PUT") {
      labelled.push({ path, body: await request.json() });
      return new Response(JSON.stringify({ ...kept[0], hand_kind: "other" }), { status: 200 });
    }
    if (request.method === "DELETE") {
      const id = path.split("/")[3]!;
      deleted.push(id);
      kept = kept.filter((s) => s.id !== id);
      return new Response(null, { status: 204 });
    }
    return new Response(JSON.stringify(kept), { status: 200 });
  };
  return { deleted, labelled, api: createApiClient("http://api.test", fetchImpl) };
}

function renderPanel(shots: Screenshot[]) {
  const server = fakeServer(shots);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ScreenshotsPanel api={server.api} lectureId="lec-1" />
    </QueryClientProvider>,
  );
  return server;
}

describe("ScreenshotsPanel (F21)", () => {
  it("shows each kept screenshot with its time, and whether you added it", async () => {
    renderPanel(SHOTS);
    const pictures = await screen.findAllByRole("img");
    expect(pictures.map((p) => p.getAttribute("alt"))).toEqual(["Screenshot at 0:03", "Screenshot at 1:15"]);
    expect(pictures[0]!.getAttribute("src")).toMatch(/\/v1\/screenshots\/s1\/image$/);
    expect(screen.getByText("0:03")).toBeInTheDocument();
    expect(screen.getByText("1:15 · added by you")).toBeInTheDocument();
  });

  it("deletes a screenshot only after you confirm, then it's gone", async () => {
    const server = renderPanel(SHOTS);
    const [first] = await screen.findAllByRole("button", { name: "Delete" });
    fireEvent.click(first!);
    expect(server.deleted).toEqual([]); // nothing yet: deleting can't be undone
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(server.deleted).toEqual([]);

    fireEvent.click(screen.getAllByRole("button", { name: "Delete" })[0]!);
    fireEvent.click(screen.getByRole("button", { name: "Yes, delete it" }));
    await screen.findByText("1:15 · added by you");
    await expect.poll(() => screen.queryAllByRole("img").length).toBe(1);
    expect(server.deleted).toEqual(["s1"]);
  });

  it("shows what the screen reader saw, and lets you say what it really is (F25)", async () => {
    const server = renderPanel(SHOTS);
    expect(await screen.findByText("Seen as: quiz")).toBeInTheDocument();
    expect(screen.getByText("Not read yet")).toBeInTheDocument();
    const [first] = screen.getAllByLabelText("Really is");
    expect((first as HTMLSelectElement).value).toBe(""); // not labelled by hand yet
    fireEvent.change(first!, { target: { value: "other" } });
    await expect
      .poll(() => server.labelled)
      .toEqual([{ path: "/v1/screenshots/s1/hand-label", body: { kind: "other" } }]);
  });

  it("shows how often the screen reader agrees with your labels, and whether that's enough yet (F25)", async () => {
    renderPanel(SHOTS);
    expect(
      await screen.findByText(
        "The screen reader agreed with your labels on 37 of 40 (93%): 6 quizzes found, 1 missed, 2 false. Label 10 more to finish measuring.",
      ),
    ).toBeInTheDocument();
  });

  it("says when the lecture has no screenshots", async () => {
    renderPanel([]);
    expect(await screen.findByText(/No screenshots kept for this lecture/)).toBeInTheDocument();
  });
});
