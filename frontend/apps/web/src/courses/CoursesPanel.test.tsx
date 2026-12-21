import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { type Course, createApiClient } from "@vb/api-client";
import { describe, expect, it, vi } from "vitest";

import { CoursesPanel } from "./CoursesPanel";

const AWS: Course = {
  id: "c-1",
  created_at: "2026-12-20T10:00:00Z",
  name: "AWS",
  platform: "DataCamp",
  exam_code: "CLF-C02",
  goal: { topic: "AWS Cloud Practitioner", reason: "certificate", target_date: "2027-01-31", level: "new" },
  days_left: 42,
};
const PYTHON: Course = {
  id: "c-2",
  created_at: "2026-12-20T11:00:00Z",
  name: "Python",
  platform: null,
  exam_code: null,
  goal: { topic: "Python for data analysis", reason: "skill", target_date: null, level: "some" },
  days_left: null,
};
const EXAMS = [{ code: "CLF-C02", name: "AWS Certified Cloud Practitioner", guide_version: "1", domains: [] }];

// A fake API: lists courses and exams, records what is created or changed.
function fakeServer(courses: Course[]) {
  const sent: { method: string; path: string; body: unknown }[] = [];
  const fetchImpl: typeof fetch = async (input) => {
    const request = input as Request;
    const path = new URL(request.url).pathname;
    if (request.method !== "GET") {
      const body = await request.json();
      sent.push({ method: request.method, path, body });
      return new Response(JSON.stringify({ ...AWS, id: "c-new" }), { status: request.method === "POST" ? 201 : 200 });
    }
    return new Response(JSON.stringify(path === "/v1/exams" ? EXAMS : courses), { status: 200 });
  };
  return { sent, api: createApiClient("http://api.test", fetchImpl) };
}

function renderPanel(courses: Course[], selectedId: string | null = null) {
  const server = fakeServer(courses);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <CoursesPanel api={server.api} selectedId={selectedId} onSelect={vi.fn()} />
    </QueryClientProvider>,
  );
  return server;
}

function fillNewCourse(name: string, topic: string) {
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: name } });
  fireEvent.change(screen.getByLabelText("What are you learning?"), { target: { value: topic } });
}

describe("CoursesPanel (F18, F27)", () => {
  it("shows each course's goal, and the days left before its exam", async () => {
    renderPanel([AWS, PYTHON]);
    expect(await screen.findByText(/Certificate · new to it · 42 days to go/)).toBeInTheDocument();
    expect(screen.getByText(/Skill · some experience/)).toBeInTheDocument();
  });

  it("a certificate course asks for its exam outline and sends the goal with it", async () => {
    const server = renderPanel([]);
    await screen.findByText(/No courses yet/);
    fillNewCourse("AWS", "AWS Cloud Practitioner");
    fireEvent.click(screen.getByLabelText("A certificate"));
    fireEvent.change(await screen.findByLabelText("Exam outline"), { target: { value: "CLF-C02" } });
    fireEvent.change(screen.getByLabelText("Exam date (optional)"), { target: { value: "2027-01-31" } });
    fireEvent.change(screen.getByLabelText("Where are you starting?"), { target: { value: "new" } });
    fireEvent.click(screen.getByRole("button", { name: "Create course" }));

    await expect.poll(() => server.sent).toHaveLength(1);
    expect(server.sent[0]).toEqual({
      method: "POST",
      path: "/v1/courses",
      body: {
        name: "AWS",
        platform: null,
        exam_code: "CLF-C02",
        goal: { topic: "AWS Cloud Practitioner", reason: "certificate", target_date: "2027-01-31", level: "new" },
      },
    });
  });

  it("says so when the certificate's outline isn't loaded yet", async () => {
    renderPanel([]);
    fireEvent.click(await screen.findByLabelText("A certificate"));
    fireEvent.change(screen.getByLabelText("Exam outline"), { target: { value: "" } });
    expect(screen.getByText(/isn't loaded yet, so the course works without one/)).toBeInTheDocument();
  });

  it("a skill course has no exam outline", async () => {
    const server = renderPanel([]);
    await screen.findByText(/No courses yet/);
    fillNewCourse("Python", "Python for data analysis");
    fireEvent.click(screen.getByLabelText("A skill"));
    expect(screen.queryByLabelText("Exam outline")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Create course" }));
    await expect.poll(() => server.sent).toHaveLength(1);
    expect(server.sent[0]!.body).toMatchObject({ exam_code: null, goal: { reason: "skill", target_date: null } });
  });

  it("with courses already there, the new-course form opens from a button (UI)", async () => {
    renderPanel([AWS]);
    fireEvent.click(await screen.findByRole("button", { name: "+ New course" }));
    expect(screen.getByRole("button", { name: "Create course" })).toBeInTheDocument();
  });

  it("starts with the new-course form folded away when there are courses (UI)", async () => {
    renderPanel([AWS]);
    await screen.findByRole("button", { name: "+ New course" });
    expect(screen.queryByRole("button", { name: "Create course" })).not.toBeInTheDocument();
  });

  it("the chosen course's goal can be changed later", async () => {
    const server = renderPanel([AWS], "c-1");
    fireEvent.click(await screen.findByRole("button", { name: "Change goal" }));
    fireEvent.change(screen.getAllByLabelText("Where are you starting?")[0]!, { target: { value: "some" } });
    fireEvent.click(screen.getByRole("button", { name: "Save goal" }));
    await expect.poll(() => server.sent).toHaveLength(1);
    expect(server.sent[0]).toEqual({
      method: "PUT",
      path: "/v1/courses/c-1/goal",
      body: { topic: "AWS Cloud Practitioner", reason: "certificate", target_date: "2027-01-31", level: "some" },
    });
  });
});
