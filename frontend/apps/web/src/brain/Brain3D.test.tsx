import { fireEvent, render, screen } from "@testing-library/react";
import type { BrainSummary } from "@vb/api-client";
import { afterEach, describe, expect, it, vi } from "vitest";

import Brain3D, { prefersReducedMotion } from "./Brain3D";

const SUMMARY: BrainSummary = {
  course: "AWS",
  current_lecture: "Storage",
  learned: 0.43,
  recall_today: 0.61,
  due_now: [],
  overconfident: [],
  often_confused: [],
  ready_next: [],
  concepts: [
    {
      id: "c1",
      name: "Amazon S3",
      met: true,
      p_mastery: 0.43,
      retrievability: 0.61,
      due: true,
      overconfident: false,
      mastered: false,
    },
  ],
  prerequisites: [],
  confusions: [],
};

describe("Brain3D (F14)", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("without WebGL, says so and still shows every concept", () => {
    render(<Brain3D summary={SUMMARY} />); // the test browser has no WebGL
    expect(screen.getByText(/The 3D view needs WebGL/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Amazon S3" })).toBeInTheDocument();
  });

  it("choosing a concept opens the same information as the list", () => {
    render(<Brain3D summary={SUMMARY} />);
    fireEvent.click(screen.getByRole("button", { name: "Amazon S3" }));
    const details = screen.getByRole("status");
    expect(details).toHaveTextContent("Learned 43%");
    expect(details).toHaveTextContent("Would recall today 61%");
    expect(details).toHaveTextContent("Due now");
  });

  it("follows the system's reduced-motion setting", () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query === "(prefers-reduced-motion: reduce)" }));
    expect(prefersReducedMotion()).toBe(true);
    vi.stubGlobal("matchMedia", () => ({ matches: false }));
    expect(prefersReducedMotion()).toBe(false);
  });
});
