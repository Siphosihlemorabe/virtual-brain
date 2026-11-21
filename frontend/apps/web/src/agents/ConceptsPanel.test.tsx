import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { createApiClient, type LectureConcept } from "@vb/api-client";
import { describe, expect, it } from "vitest";

import { ConceptsPanel } from "./ConceptsPanel";

const CONCEPTS: LectureConcept[] = [
  {
    id: "c1",
    name: "IAM role",
    summary: "Short-term identity.",
    task_statement: "2.1",
    live_questions: 2,
    requires: ["IAM"],
  },
  { id: "c2", name: "IAM", summary: "Who can do what.", task_statement: null, live_questions: 0, requires: [] },
];

function renderPanel(concepts: LectureConcept[]) {
  const fetchImpl: typeof fetch = async () => new Response(JSON.stringify(concepts), { status: 200 });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ConceptsPanel api={createApiClient("http://api.test", fetchImpl)} lectureId="lec-1" />
    </QueryClientProvider>,
  );
}

describe("ConceptsPanel (F4, F18)", () => {
  it("lists each concept with its exam task, questions and prerequisites", async () => {
    renderPanel(CONCEPTS);
    expect(await screen.findByText("IAM role")).toBeInTheDocument();
    expect(screen.getByText("Exam task 2.1 · 2 questions · needs IAM")).toBeInTheDocument();
    expect(screen.getByText("Outside the exam outline · no questions yet")).toBeInTheDocument();
  });

  it("says so when the lecture taught no new concepts", async () => {
    renderPanel([]);
    expect(await screen.findByText(/No new concepts/)).toBeInTheDocument();
  });
});
