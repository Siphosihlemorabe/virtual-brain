import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { createApiClient, type Library, type SearchResult } from "@vb/api-client";
import { describe, expect, it } from "vitest";

import { LibraryPanel } from "./LibraryPanel";

const NOTE = {
  id: "n-1",
  created_at: "2026-12-20T10:00:00Z",
  updated_at: "2026-12-20T10:00:00Z",
  course_id: "c-1",
  lecture_id: "l-1",
  at_s: 3,
  text: "EC2 = servers.",
};
const LIBRARY: Library = {
  grouped_by: "domain",
  sections: [
    {
      key: "3",
      title: "Cloud Technology and Services",
      weight: 0.34,
      concepts: [{ id: "k-1", name: "Compute", summary: "Virtual servers.", mastery: 0.62 }],
      passages: [
        { lecture_id: "l-1", lecture_title: "Compute and storage", at_s: 0, text: "EC2 gives you virtual servers." },
      ],
      slides: [{ id: "s-1", lecture_id: "l-1", at_s: 3 }],
      notes: [NOTE],
      questions: 2,
    },
  ],
  course_notes: [],
};
const RESULTS: SearchResult[] = [
  {
    kind: "transcript",
    lecture_id: "l-1",
    lecture_title: "Compute and storage",
    at_s: 300,
    text: "Glacier keeps archives.",
  },
  { kind: "note", lecture_id: null, lecture_title: null, at_s: null, text: "Glacier retrieval takes hours." },
];

// A fake API: the library, a practice quiz for domain 3, and search results; records what was asked.
function fakeServer() {
  const asked: string[] = [];
  const fetchImpl: typeof fetch = async (input) => {
    const url = new URL((input as Request).url);
    asked.push(url.pathname + url.search);
    if (url.pathname.endsWith("/practice"))
      return new Response(JSON.stringify([{ item_id: "i-1", question: "What does EC2 give you?", options: [] }]));
    if (url.pathname.endsWith("/search")) return new Response(JSON.stringify(RESULTS));
    return new Response(JSON.stringify(LIBRARY));
  };
  return { asked, api: createApiClient("http://api.test", fetchImpl) };
}

function renderPanel() {
  const server = fakeServer();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <LibraryPanel api={server.api} courseId="c-1" />
    </QueryClientProvider>,
  );
  return server;
}

describe("LibraryPanel (F29)", () => {
  it("shows each section starting with Test yourself, then its material", async () => {
    renderPanel();
    const section = await screen.findByRole("region", { name: "Cloud Technology and Services (34% of the exam)" });
    const parts = within(section);
    const buttons = parts.getAllByRole("button");
    expect(buttons[0]).toHaveTextContent("Test yourself (2 questions)"); // practice comes first (research §12.4)
    expect(parts.getByText("Compute · 62% learned")).toBeInTheDocument();
    expect(parts.getByText(/Compute and storage · 0:00/)).toBeInTheDocument();
    expect(parts.getByRole("img", { name: "Slide at 0:03" })).toBeInTheDocument();
    expect(parts.getByText("EC2 = servers.")).toBeInTheDocument();
  });

  it("Test yourself starts a practice quiz on that section", async () => {
    const server = renderPanel();
    fireEvent.click(await screen.findByRole("button", { name: "Test yourself (2 questions)" }));
    expect(await screen.findByText("What does EC2 give you?")).toBeInTheDocument();
    expect(server.asked).toContain("/v1/courses/c-1/practice?domain=3");
  });

  it("searches the course's transcripts, notes and slides", async () => {
    const server = renderPanel();
    fireEvent.change(await screen.findByLabelText("Search this course"), { target: { value: "glacier" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText("Glacier keeps archives.")).toBeInTheDocument();
    expect(screen.getByText("Transcript · Compute and storage · 5:00")).toBeInTheDocument();
    expect(screen.getByText("Note · whole course")).toBeInTheDocument();
    expect(server.asked).toContain("/v1/courses/c-1/search?q=glacier");
  });
});
