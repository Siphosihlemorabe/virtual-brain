// Which pictures of the tab are kept (F21). Research §11.1: one screenshot per slide, not continuous video, and the
// threshold must be tuned on real lectures. Every picture is shrunk to a small grey thumbnail and compared cell by
// cell: a cell has changed when its grey level moved by more than CELL_CHANGE.
// The numbers below are first guesses, measured against fixed test pictures; tune them on real lectures (M7).

export const THUMB_WIDTH = 64;
export const THUMB_HEIGHT = 36; // 16:9, like most tabs: each cell covers 30×30 pixels of a 1920×1080 tab
export const CELL_CHANGE = 24; // grey levels (0-255): a moving cursor barely moves a cell; a line of text does
export const CHANGED_SHARE = 0.005; // share of cells that must change for a new picture (about 12 of 2,304)
export const STILL_SHARE = 0.05; // under this share changed in the last second, the screen has settled
export const MIN_GAP_S = 10; // at most one automatic screenshot this often

/** The picture as a THUMB_WIDTH × THUMB_HEIGHT grid of grey levels, each the average of the pixels it covers. */
export function thumbnail(rgba: Uint8ClampedArray, width: number, height: number): Float32Array {
  const sums = new Float32Array(THUMB_WIDTH * THUMB_HEIGHT);
  const counts = new Uint32Array(THUMB_WIDTH * THUMB_HEIGHT);
  for (let y = 0; y < height; y++) {
    const row = Math.floor((y * THUMB_HEIGHT) / height) * THUMB_WIDTH;
    for (let x = 0; x < width; x++) {
      const cell = row + Math.floor((x * THUMB_WIDTH) / width);
      const i = (y * width + x) * 4;
      sums[cell]! += 0.299 * rgba[i]! + 0.587 * rgba[i + 1]! + 0.114 * rgba[i + 2]!; // perceived brightness
      counts[cell]!++;
    }
  }
  return sums.map((sum, cell) => sum / counts[cell]!);
}

/** The share of cells (0 to 1) whose grey level moved by more than CELL_CHANGE. */
export function changedShare(a: Float32Array, b: Float32Array): number {
  let changed = 0;
  for (let i = 0; i < a.length; i++) if (Math.abs(a[i]! - b[i]!) > CELL_CHANGE) changed++;
  return changed / a.length;
}

/** Shown one thumbnail a second; says which pictures to keep: new enough, settled, and not too soon. */
export class ScreenWatcher {
  private kept: Float32Array | null = null;
  private keptAtS = -Infinity;
  private previous: Float32Array | null = null;

  check(current: Float32Array, atS: number): boolean {
    // Settled: barely changed since the last check, so not mid-transition and not a moving picture.
    const settled = this.previous !== null && changedShare(this.previous, current) < STILL_SHARE;
    this.previous = current;
    if (!settled || atS - this.keptAtS < MIN_GAP_S) return false;
    if (this.kept !== null && changedShare(this.kept, current) < CHANGED_SHARE) return false;
    this.keep(current, atS);
    return true;
  }

  /** "Add screenshot" kept this picture, so it isn't kept again automatically. */
  keptManually(current: Float32Array, atS: number): void {
    this.keep(current, atS);
  }

  private keep(current: Float32Array, atS: number): void {
    this.kept = current;
    this.keptAtS = atS;
  }
}
