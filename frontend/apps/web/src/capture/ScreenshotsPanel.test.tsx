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
  },
  {
    id: "s2",
    created_at: "2026-12-19T10:01:00Z",
    lecture_id: "lec-1",
    at_s: 75,
    trigger: "manual",
    content_type: "image/webp",
  },
];

// A fake API that lists the screenshots still kept, and deletes on request.
function fakeServer(start: Screenshot[]) {
  let kept = [...start];
  const deleted: string[] = [];
  const fetchImpl: typeof fetch = async (input) => {
    const request = input as Request;
    const path = new URL(request.url).pathname;
    if (request.method === "DELETE") {
      const id = path.split("/")[3]!;
      deleted.push(id);
      kept = kept.filter((s) => s.id !== id);
      return new Response(null, { status: 204 });
    }
    return new Response(JSON.stringify(kept), { status: 200 });
  };
  return { deleted, api: createApiClient("http://api.test", fetchImpl) };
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

  it("says when the lecture has no screenshots", async () => {
    renderPanel([]);
    expect(await screen.findByText(/No screenshots kept for this lecture/)).toBeInTheDocument();
  });
});
