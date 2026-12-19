import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { createApiClient, type Lecture } from "@vb/api-client";
import { describe, expect, it, vi } from "vitest";

import { ImportForm } from "./ImportForm";

const LECTURE: Lecture = {
  id: "lec-1",
  created_at: "2026-11-21T10:00:00Z",
  course_id: "course-1",
  title: "Shared responsibility",
  source: "text",
  segment_count: 1,
};

type Sent = { url: string; contentType: string | null; body: unknown };

// A fake API that records each request and answers with the given status and body.
function fakeServer(status: number, answer: unknown) {
  const sent: Sent[] = [];
  const fetchImpl: typeof fetch = async (input) => {
    const request = input as Request;
    const isForm = request.headers.get("content-type")?.startsWith("multipart/form-data") ?? false;
    sent.push({
      url: request.url,
      contentType: request.headers.get("content-type"),
      body: isForm ? await request.formData() : await request.json(),
    });
    return new Response(JSON.stringify(answer), { status, headers: { "Content-Type": "application/json" } });
  };
  return { sent, api: createApiClient("http://api.test", fetchImpl) };
}

function renderForm(server: ReturnType<typeof fakeServer>, onImported = vi.fn()) {
  const queryClient = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <ImportForm api={server.api} courseId="course-1" onImported={onImported} />
    </QueryClientProvider>,
  );
  return onImported;
}

const importButton = () => screen.getByRole("button", { name: "Import" });
const importToggle = () => screen.getByText("Already have a transcript? Import it");

describe("ImportForm (F24)", () => {
  it("leads with capturing from the extension, and keeps import closed until asked for", () => {
    renderForm(fakeServer(201, LECTURE));
    expect(screen.getByText(/click the Virtual Brain icon/)).toBeInTheDocument();
    const section = importToggle().closest("details")!;
    expect(section).not.toHaveAttribute("open"); // pasting is optional, so it doesn't look like a required step

    fireEvent.click(importToggle());
    expect(section).toHaveAttribute("open");
  });

  it("only allows importing once there is a title, a transcript and permission", () => {
    renderForm(fakeServer(201, LECTURE));
    fireEvent.click(importToggle());
    expect(importButton()).toBeDisabled();

    fireEvent.change(screen.getByLabelText("Lecture title"), { target: { value: "Shared responsibility" } });
    fireEvent.change(screen.getByLabelText(/Transcript \(plain text/), { target: { value: "AWS secures the cloud." } });
    expect(importButton()).toBeDisabled(); // permission not yet confirmed

    fireEvent.click(screen.getByLabelText(/I have permission/));
    expect(importButton()).toBeEnabled();
  });

  it("sends pasted text with the permission confirmation, then reports the new lecture", async () => {
    const server = fakeServer(201, LECTURE);
    const onImported = renderForm(server);
    fireEvent.click(importToggle());
    fireEvent.change(screen.getByLabelText("Lecture title"), { target: { value: "Shared responsibility" } });
    fireEvent.change(screen.getByLabelText(/Transcript \(plain text/), { target: { value: "AWS secures the cloud." } });
    fireEvent.click(screen.getByLabelText(/I have permission/));
    fireEvent.click(importButton());

    await vi.waitFor(() => expect(onImported).toHaveBeenCalledWith(LECTURE));
    expect(server.sent).toEqual([
      {
        url: "http://api.test/v1/courses/course-1/lectures/paste",
        contentType: "application/json",
        body: { title: "Shared responsibility", text: "AWS secures the cloud.", permission_confirmed: true },
      },
    ]);
  });

  it("uploads a file as a form, without setting the upload headers by hand", async () => {
    const server = fakeServer(201, { ...LECTURE, source: "vtt" });
    renderForm(server);
    fireEvent.click(importToggle());
    fireEvent.click(screen.getByRole("button", { name: "Upload a file" }));
    fireEvent.change(screen.getByLabelText("Lecture title"), { target: { value: "Shared responsibility" } });
    const file = new File(["WEBVTT\n\n00:00.000 --> 00:02.000\nHello."], "lecture.vtt", { type: "text/vtt" });
    fireEvent.change(screen.getByLabelText(/Transcript file/), { target: { files: [file] } });
    fireEvent.click(screen.getByLabelText(/I have permission/));
    fireEvent.click(importButton());

    await vi.waitFor(() => expect(server.sent).toHaveLength(1));
    const [request] = server.sent;
    expect(request!.url).toBe("http://api.test/v1/courses/course-1/lectures/upload");
    expect(request!.contentType).toMatch(/^multipart\/form-data; boundary=/); // the browser added the boundary
    const form = request!.body as FormData;
    expect([form.get("title"), form.get("permission_confirmed")]).toEqual(["Shared responsibility", "true"]);
    // The test browser renames uploaded files to "blob" when re-reading a form, so check the contents instead.
    expect(await (form.get("file") as File).text()).toContain("WEBVTT");
  });

  it("shows the server's explanation when an import is refused", async () => {
    renderForm(fakeServer(422, { detail: "No transcript text was found." }));
    fireEvent.click(importToggle());
    fireEvent.change(screen.getByLabelText("Lecture title"), { target: { value: "Empty" } });
    fireEvent.change(screen.getByLabelText(/Transcript \(plain text/), { target: { value: "   ." } });
    fireEvent.click(screen.getByLabelText(/I have permission/));
    fireEvent.click(importButton());

    expect(await screen.findByText("No transcript text was found.")).toBeInTheDocument();
  });
});
