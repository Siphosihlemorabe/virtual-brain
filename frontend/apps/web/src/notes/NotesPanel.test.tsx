import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { createApiClient, type Lecture, type Note } from "@vb/api-client";
import { describe, expect, it } from "vitest";

import { NotesPanel } from "./NotesPanel";

const LECTURES: Lecture[] = [
  {
    id: "l-1",
    created_at: "2026-12-20T10:00:00Z",
    course_id: "c-1",
    title: "S3",
    source: "vtt",
    segment_count: 1,
    fit: null,
  },
];
const NOTES: Note[] = [
  {
    id: "n-2",
    created_at: "2026-12-20T11:00:00Z",
    updated_at: "2026-12-20T11:00:00Z",
    course_id: "c-1",
    lecture_id: "l-1",
    at_s: 42,
    text: "S3 = objects, not files.",
  },
  {
    id: "n-1",
    created_at: "2026-12-20T10:00:00Z",
    updated_at: "2026-12-20T10:00:00Z",
    course_id: "c-1",
    lecture_id: null,
    at_s: null,
    text: "Exam: 65 questions.",
  },
];

// A fake API: lists notes and lectures, records what is written, changed or deleted.
function fakeServer() {
  const sent: { method: string; path: string; body: unknown }[] = [];
  const fetchImpl: typeof fetch = async (input) => {
    const request = input as Request;
    const path = new URL(request.url).pathname;
    if (path === "/v1/notes/n-2/questions")
      return new Response(
        JSON.stringify({ status: request.method === "POST" ? "queued" : "done", live: 1, error: null }),
        {
          status: request.method === "POST" ? 202 : 200,
        },
      );
    if (path === "/v1/notes/n-2/quiz")
      return new Response(
        JSON.stringify([{ item_id: "i-1", question: "Is S3 for objects?", options: [{ index: 0, text: "Yes" }] }]),
      );
    if (request.method !== "GET") {
      const body = request.method === "DELETE" ? null : await request.json();
      sent.push({ method: request.method, path, body });
      if (request.method === "DELETE") return new Response(null, { status: 204 });
      return new Response(JSON.stringify(NOTES[0]), { status: request.method === "POST" ? 201 : 200 });
    }
    return new Response(JSON.stringify(path.endsWith("/notes") ? NOTES : LECTURES), { status: 200 });
  };
  return { sent, api: createApiClient("http://api.test", fetchImpl) };
}

function renderPanel(selectedLectureId: string | null = null) {
  const server = fakeServer();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <NotesPanel api={server.api} courseId="c-1" selectedLectureId={selectedLectureId} />
    </QueryClientProvider>,
  );
  return server;
}

describe("NotesPanel (F29)", () => {
  it("lists your notes, newest first, with the lecture and moment they're about", async () => {
    renderPanel();
    expect(await screen.findByText("S3 = objects, not files.")).toBeInTheDocument();
    expect(screen.getByText("S3 · 0:42")).toBeInTheDocument();
    expect(screen.getByText("Whole course")).toBeInTheDocument();
  });

  it("writes a note on the chosen lecture, at a moment", async () => {
    const server = renderPanel("l-1");
    fireEvent.change(await screen.findByLabelText("New note"), { target: { value: "Glacier is for archives." } });
    fireEvent.change(screen.getByLabelText("At (m:ss, optional)"), { target: { value: "1:05" } });
    fireEvent.click(screen.getByRole("button", { name: "Save note" }));
    await expect.poll(() => server.sent).toHaveLength(1);
    expect(server.sent[0]).toEqual({
      method: "POST",
      path: "/v1/courses/c-1/notes",
      body: { text: "Glacier is for archives.", lecture_id: "l-1", at_s: 65 },
    });
  });

  it("without a chosen lecture, a note is on the whole course", async () => {
    const server = renderPanel(null);
    fireEvent.change(await screen.findByLabelText("New note"), { target: { value: "Book the exam." } });
    fireEvent.click(screen.getByRole("button", { name: "Save note" }));
    await expect.poll(() => server.sent).toHaveLength(1);
    expect(server.sent[0]!.body).toEqual({ text: "Book the exam.", lecture_id: null, at_s: null });
  });

  it("quizzes you on a note: asks for questions, waits, then shows them", async () => {
    renderPanel();
    const [quizMe] = await screen.findAllByRole("button", { name: "Quiz me on this note" });
    fireEvent.click(quizMe!);
    expect(await screen.findByText("Is S3 for objects?", {}, { timeout: 4000 })).toBeInTheDocument();
  });

  it("edits a note, and deletes one only after you confirm", async () => {
    const server = renderPanel();
    const [edit] = await screen.findAllByRole("button", { name: "Edit" });
    fireEvent.click(edit!);
    fireEvent.change(screen.getByLabelText("Edit note"), { target: { value: "S3 stores objects." } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await expect.poll(() => server.sent).toHaveLength(1);
    expect(server.sent[0]).toEqual({ method: "PUT", path: "/v1/notes/n-2", body: { text: "S3 stores objects." } });

    fireEvent.click(screen.getAllByRole("button", { name: "Delete" })[1]!);
    expect(server.sent).toHaveLength(1); // not yet
    fireEvent.click(screen.getByRole("button", { name: "Yes, delete it" }));
    await expect.poll(() => server.sent).toHaveLength(2);
    expect(server.sent[1]).toEqual({ method: "DELETE", path: "/v1/notes/n-1", body: null });
  });
});
