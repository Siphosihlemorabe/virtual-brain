import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { type BrainSummary, createApiClient } from "@vb/api-client";
import { describe, expect, it } from "vitest";

import { BrainPanel } from "./BrainPanel";

const S3 = { id: "c1", name: "Amazon S3" };
const SUBNET = { id: "c2", name: "Subnet" };

function summary(overrides: Partial<BrainSummary>): BrainSummary {
  return {
    course: "AWS Cloud Practitioner",
    current_lecture: "Storage",
    learned: 0.43,
    recall_today: 0.61,
    due_now: [S3],
    overconfident: [S3],
    often_confused: [{ concept: "Amazon S3", confused_with: "Amazon EBS", count: 3 }],
    ready_next: [SUBNET],
    concepts: [],
    prerequisites: [],
    confusions: [],
    ...overrides,
  };
}

function renderPanel(body: BrainSummary) {
  const fetchImpl: typeof fetch = async () => new Response(JSON.stringify(body), { status: 200 });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <BrainPanel api={createApiClient("http://api.test", fetchImpl)} courseId="course-1" />
    </QueryClientProvider>,
  );
}

describe("BrainPanel (F13)", () => {
  it("shows the two honest numbers and the course", async () => {
    renderPanel(summary({}));
    expect(await screen.findByText("Learned 43%")).toBeInTheDocument();
    expect(screen.getByText("Would recall today 61%")).toBeInTheDocument();
    expect(screen.getByText(/AWS Cloud Practitioner · Storage/)).toBeInTheDocument();
  });

  it("lists what to do next", async () => {
    renderPanel(summary({}));
    expect(await screen.findByText("Due now (1): Amazon S3")).toBeInTheDocument();
    expect(screen.getByText("Overconfident (1): Amazon S3")).toBeInTheDocument();
    expect(screen.getByText("Often confused: Amazon S3 ↔ Amazon EBS")).toBeInTheDocument();
    expect(screen.getByText("Ready to learn next: Subnet")).toBeInTheDocument();
  });

  it("says plainly when nothing is known yet", async () => {
    renderPanel(
      summary({
        learned: null,
        recall_today: null,
        due_now: [],
        overconfident: [],
        often_confused: [],
        ready_next: [],
      }),
    );
    expect(await screen.findByText(/Answer a few questions/)).toBeInTheDocument();
    expect(screen.getByText("Due now: nothing")).toBeInTheDocument();
  });
});
