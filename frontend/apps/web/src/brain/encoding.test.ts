import type { BrainNode } from "@vb/api-client";
import { describe, expect, it } from "vitest";

import { AMBER, colourFor, describeNode, edgesFor, glowFor, GREY, layout, motionFor, VIOLET } from "./encoding";

function node(overrides: Partial<BrainNode>): BrainNode {
  return {
    id: "c1",
    name: "Amazon S3",
    met: true,
    p_mastery: 0.5,
    retrievability: 0.8,
    due: false,
    overconfident: false,
    mastered: false,
    ...overrides,
  };
}

describe("encoding (F14): every visual property comes from a number", () => {
  it("colour runs from grey (unknown) to violet (mastered) with mastery", () => {
    expect(colourFor(null)).toBe(GREY); // never answered
    expect(colourFor(0)).toBe(GREY);
    expect(colourFor(1)).toBe(VIOLET);
    const half = colourFor(0.5);
    expect(half).not.toBe(GREY);
    expect(half).not.toBe(VIOLET);
  });

  it("glow is today's chance of recall, and none when unknown", () => {
    expect(glowFor(0.9)).toBeCloseTo(0.9);
    expect(glowFor(0.3)).toBeLessThan(glowFor(0.9)); // it visibly dims as you forget
    expect(glowFor(null)).toBe(0);
  });

  it("due pulses, and reduced motion turns off rotation and pulse", () => {
    expect(motionFor(false)).toEqual({ rotate: true, pulse: true });
    expect(motionFor(true)).toEqual({ rotate: false, pulse: false });
  });

  it("prerequisites are solid lines, confusions dashed amber", () => {
    const edges = edgesFor(
      [{ concept_id: "b", requires_id: "a" }],
      [{ concept_id: "a", confused_with_id: "c", count: 2 }],
    );
    expect(edges).toEqual([
      { from: "b", to: "a", dashed: false, colour: GREY },
      { from: "a", to: "c", dashed: true, colour: AMBER },
    ]);
  });

  it("places every concept inside the brain shape, the same way every time", () => {
    const first = layout(12);
    expect(first).toHaveLength(12);
    expect(layout(12)).toEqual(first); // deterministic: the brain doesn't reshuffle on refresh
    for (const [x, y, z] of first) expect((x / 1.4) ** 2 + (y / 1.0) ** 2 + (z / 1.2) ** 2).toBeLessThanOrEqual(1.0001);
  });

  it("a clicked node shows the same information as the list", () => {
    const text = describeNode(node({ p_mastery: 0.43, retrievability: 0.61, due: true, overconfident: true }));
    expect(text).toEqual(["Amazon S3", "Learned 43%", "Would recall today 61%", "Due now", "Overconfident"]);
    expect(describeNode(node({ met: false, p_mastery: null, retrievability: null }))).toEqual([
      "Amazon S3",
      "Not answered yet",
    ]);
  });
});
