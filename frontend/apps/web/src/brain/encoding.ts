import type { BrainNode, BrainSummary } from "@vb/api-client";

// What every visual property of the 3D brain means (F14, slice-1-design §10, research §6). Decorative graphics can
// hurt learning, so each property encodes one of the Brain's numbers, and nothing else. Pure functions: the
// three.js view only draws what these return, and these are what the tests check (not pixels).

export const GREY = "#94a3b8"; // unknown / not learned
export const VIOLET = "#7c3aed"; // mastered
export const AMBER = "#f59e0b"; // overconfident ring, confusion lines

/** Colour = mastery P(L): grey (unknown, 0) to violet (1). */
export function colourFor(pMastery: number | null): string {
  if (pMastery === null) return GREY;
  return mix(GREY, VIOLET, Math.min(1, Math.max(0, pMastery)));
}

/** Glow = the chance of recalling it today (FSRS); it visibly dims day by day. None when there is no evidence. */
export function glowFor(retrievability: number | null): number {
  return retrievability === null ? 0 : Math.min(1, Math.max(0, retrievability));
}

/** Slow idle rotation, and a pulse on due concepts; neither when the system asks for reduced motion. */
export function motionFor(reducedMotion: boolean): { rotate: boolean; pulse: boolean } {
  return { rotate: !reducedMotion, pulse: !reducedMotion };
}

export type Edge = { from: string; to: string; dashed: boolean; colour: string };

/** Lines = prerequisites (solid) and confirmed confusions (dashed amber). */
export function edgesFor(prerequisites: BrainSummary["prerequisites"], confusions: BrainSummary["confusions"]): Edge[] {
  return [
    ...prerequisites.map((p) => ({ from: p.concept_id, to: p.requires_id, dashed: false, colour: GREY })),
    ...confusions.map((c) => ({ from: c.concept_id, to: c.confused_with_id, dashed: true, colour: AMBER })),
  ];
}

/** Positions for n concepts inside a brain-like ellipsoid (two hemispheres), the same every time. */
export function layout(n: number): [number, number, number][] {
  const golden = Math.PI * (3 - Math.sqrt(5)); // spreads points evenly (a Fibonacci sphere)
  return Array.from({ length: n }, (_, i) => {
    const y = n === 1 ? 0 : 1 - (2 * i) / (n - 1);
    const ring = Math.sqrt(1 - y * y);
    const angle = i * golden;
    const shrink = 0.8; // nodes sit inside the outline, not on it
    const x = Math.cos(angle) * ring;
    const gap = x >= 0 ? 0.08 : -0.08; // a fissure between the hemispheres
    return [(x * shrink + gap) * 1.4 * 0.95, y * shrink, Math.sin(angle) * ring * shrink * 1.2];
  });
}

/** The brain outline: a point cloud on the ellipsoid's surface, procedural (no third-party model). */
export function outline(points: number): [number, number, number][] {
  return layout(points).map(([x, y, z]) => [(x / 0.8) * 1.0, (y / 0.8) * 1.0, (z / 0.8) * 1.0]);
}

/** What a click on a node shows: the same facts as the plain list. */
export function describeNode(node: BrainNode): string[] {
  if (!node.met) return [node.name, "Not answered yet"];
  const lines = [
    node.name,
    `Learned ${percent(node.p_mastery ?? 0)}`,
    `Would recall today ${percent(node.retrievability ?? 0)}`,
  ];
  if (node.mastered) lines.push("Mastered");
  if (node.due) lines.push("Due now");
  if (node.overconfident) lines.push("Overconfident");
  return lines;
}

function percent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

function mix(from: string, to: string, t: number): string {
  const a = parse(from);
  const b = parse(to);
  const c = a.map((v, i) => Math.round(v + (b[i]! - v) * t));
  return `#${c.map((v) => v.toString(16).padStart(2, "0")).join("")}`;
}

function parse(hex: string): number[] {
  return [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
}
