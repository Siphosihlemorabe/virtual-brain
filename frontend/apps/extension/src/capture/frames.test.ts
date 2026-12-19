import { describe, expect, it } from "vitest";

import { changedShare, MIN_GAP_S, ScreenWatcher, THUMB_HEIGHT, THUMB_WIDTH, thumbnail } from "./frames";

// Fixed test pictures at a real tab's size: a white page, with things drawn on it in black.
const W = 1920;
const H = 1080;

type Box = { x: number; y: number; w: number; h: number; ink?: number }; // ink: share of the box that is black

function picture(...boxes: Box[]): Uint8ClampedArray {
  const rgba = new Uint8ClampedArray(W * H * 4).fill(255);
  for (const { x, y, w, h, ink = 1 } of boxes) {
    const period = Math.round(1 / ink); // text-like: one dark column in every `period`
    for (let row = y; row < y + h; row++)
      for (let col = x; col < x + w; col++)
        if ((col - x) % period === 0) rgba.fill(0, (row * W + col) * 4, (row * W + col) * 4 + 3);
  }
  return rgba;
}

const thumb = (...boxes: Box[]) => thumbnail(picture(...boxes), W, H);
const slide = { x: 200, y: 150, w: 1500, h: 60, ink: 0.3 }; // a title line
const cursorAt = (x: number) => ({ x, y: 500, w: 16, h: 16 });

describe("thumbnail (F21): the small grey picture that changes are measured on", () => {
  it("is 64 by 36, from white (255) to black (0)", () => {
    const white = thumbnail(picture(), W, H);
    expect(white).toHaveLength(THUMB_WIDTH * THUMB_HEIGHT);
    expect(white.every((v) => v === 255)).toBe(true);
    expect(thumb({ x: 0, y: 0, w: W, h: H }).every((v) => v === 0)).toBe(true);
  });
});

describe("changedShare (F21): how much of the screen changed", () => {
  it("is 0 for the same picture and 1 for a completely different one", () => {
    expect(changedShare(thumb(slide), thumb(slide))).toBe(0);
    expect(changedShare(thumb(), thumb({ x: 0, y: 0, w: W, h: H }))).toBe(1);
  });
});

describe("ScreenWatcher (F21): which pictures are kept", () => {
  /** Shows the watcher one picture per second; returns the seconds at which it kept one. */
  function keptAt(pictures: Float32Array[]): number[] {
    const watcher = new ScreenWatcher();
    return pictures.flatMap((p, second) => (watcher.check(p, second) ? [second] : []));
  }

  it("keeps the first picture once the screen has settled", () => {
    expect(keptAt([thumb(slide), thumb(slide)])).toEqual([1]);
  });

  it("keeps nothing more while the screen stays the same", () => {
    expect(keptAt(Array.from({ length: 30 }, () => thumb(slide)))).toEqual([1]);
  });

  it("ignores a moving cursor", () => {
    const moving = Array.from({ length: 30 }, (_, s) => thumb(slide, cursorAt(300 + s * 40)));
    expect(keptAt(moving)).toEqual([1]);
  });

  it("keeps a new slide, once it has settled", () => {
    const next = { x: 200, y: 400, w: 1200, h: 300, ink: 0.3 };
    const pictures = [...Array(15).fill(thumb(slide)), ...Array(3).fill(thumb(next))];
    expect(keptAt(pictures)).toEqual([1, 16]); // the change shows at 15; it has settled at 16
  });

  it("keeps a slide where one new line of text appeared", () => {
    const line = { x: 200, y: 600, w: 600, h: 30, ink: 0.3 };
    const pictures = [...Array(15).fill(thumb(slide)), ...Array(3).fill(thumb(slide, line))];
    expect(keptAt(pictures)).toEqual([1, 15]); // too small a change to unsettle the screen, so kept straight away
  });

  it("never keeps a screen that keeps changing (a moving picture, a transition)", () => {
    const busy = Array.from({ length: 30 }, (_, s) => thumb({ x: 0, y: 0, w: W, h: H, ink: s % 2 ? 0.5 : 0.25 }));
    expect(keptAt(busy)).toEqual([]);
  });

  it(`keeps at most one every ${MIN_GAP_S} seconds, without losing a change made in between`, () => {
    const a = thumb(slide);
    const b = thumb({ x: 100, y: 700, w: 1500, h: 200, ink: 0.5 });
    const pictures = [a, a, a, b, b, b, b, b, b, b, b, b, b, b, b]; // b settles at 4, but 1 was only 3 s ago
    expect(keptAt(pictures)).toEqual([1, 1 + MIN_GAP_S]);
  });

  it("after 'Add screenshot', doesn't keep the same picture again", () => {
    const watcher = new ScreenWatcher();
    watcher.keptManually(thumb(slide), 0);
    expect([1, 2, 30].map((s) => watcher.check(thumb(slide), s))).toEqual([false, false, false]);
  });
});
