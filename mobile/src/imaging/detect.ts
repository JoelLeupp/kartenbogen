/**
 * Find cards on a scanned page. Same method as imaging/detect.py.
 *
 * White cards on a white scanner lid only show a thin shadow along the top
 * edge. The main method looks for this line. Cards on a dark background and
 * fully painted cards are found by their area. Detection only suggests frames:
 * what is doubtful is marked as not certain.
 */

import { makeFrame, overlap } from "../core/geometry";
import type { CardFormat, Frame, Point } from "../core/models";
import type { Pixels } from "./page";

const DPI = 300; // working resolution
const MM = DPI / 25.4;
const WIDTH_TOLERANCE = 0.04;
const AREA_TOLERANCE = 0.03;
const MIN_FILL = 0.8; // share of the line that must be visible
const MIN_FILL_SHORT = 0.92; // stricter for cards that stand upright on the scan
const EDGE_PX = 9; // ignore the dark frame around the scan
const MAX_ANGLE_DEG = 3;
const STRIP_PX = 40;
const MIN_INK = 0.01;

/** One byte per pixel. */
interface Mask {
  data: Uint8Array;
  width: number;
  height: number;
}

interface Line {
  y: number; // at x = 0
  slope: number;
  x0: number;
  x1: number;
  format: CardFormat;
  landscape: boolean;
  fill: number;
}

/** Suggest frames, sorted from top to bottom. */
export function detectCards(page: Pixels, dpi: number, formats: CardFormat[]): Frame[] {
  if (!formats.length) return [];
  const scale = DPI / dpi;
  const { gray, ink } = readPage(page, scale);
  if (Math.min(gray.width, gray.height) < 200) return [];

  let frames: Frame[];
  const level = backgroundLevel(gray);
  if (level < 110) {
    const bright = gray.data.map((value) => (value > level + 50 ? 1 : 0));
    frames = findAreas({ ...gray, data: bright }, formats, true);
  } else {
    frames = findByTopEdge(gray, formats);
    frames.push(...findUnseen(frames, ink, formats));
    frames = withoutOverlaps([...frames, ...findAreas(closeGaps(ink, 12), formats, false)]);
  }
  return frames
    .map((frame) => ({
      ...frame,
      center_px: [frame.center_px[0] / scale, frame.center_px[1] / scale] as Point,
      size_px: [frame.size_px[0] / scale, frame.size_px[1] / scale] as Point,
    }))
    .sort((a, b) => a.center_px[1] - b.center_px[1] || a.center_px[0] - b.center_px[0]);
}

/** Gray values and painted pixels (dark or colorful) in working resolution. */
function readPage(page: Pixels, scale: number): { gray: Mask; ink: Mask } {
  const { data } = Math.abs(scale - 1) > 0.005 ? resize(page, scale) : page;
  const width = Math.abs(scale - 1) > 0.005 ? Math.round(page.width * scale) : page.width;
  const height = data.length / 4 / width;
  const gray = new Uint8Array(width * height);
  const ink = new Uint8Array(width * height);
  for (let i = 0, p = 0; i < gray.length; i++, p += 4) {
    const r = data[p];
    const g = data[p + 1];
    const b = data[p + 2];
    const value = (r * 4899 + g * 9617 + b * 1868 + 8192) >> 14;
    gray[i] = value;
    ink[i] = value < 200 || Math.max(r, g, b) - Math.min(r, g, b) > 30 ? 1 : 0;
  }
  const mask = { data: ink, width, height };
  clearEdges(mask);
  return { gray: { data: gray, width, height }, ink: mask };
}

/** Average when shrinking, interpolate when enlarging. */
function resize(page: Pixels, scale: number): Pixels {
  const width = Math.round(page.width * scale);
  const height = Math.round(page.height * scale);
  const columns = weights(page.width, width);
  const rows = weights(page.height, height);
  const data = new Uint8ClampedArray(width * height * 4);
  const line = new Float32Array(width * 3);
  for (let y = 0; y < height; y++) {
    line.fill(0);
    for (const [sy, wy] of rows[y]) {
      const start = sy * page.width * 4;
      for (let x = 0; x < width; x++) {
        for (const [sx, wx] of columns[x]) {
          const p = start + sx * 4;
          const w = wx * wy;
          line[x * 3] += page.data[p] * w;
          line[x * 3 + 1] += page.data[p + 1] * w;
          line[x * 3 + 2] += page.data[p + 2] * w;
        }
      }
    }
    for (let x = 0, p = y * width * 4; x < width; x++, p += 4) {
      data[p] = line[x * 3];
      data[p + 1] = line[x * 3 + 1];
      data[p + 2] = line[x * 3 + 2];
      data[p + 3] = 255;
    }
  }
  return { data, width, height };
}

function weights(from: number, to: number): [number, number][][] {
  const step = from / to;
  return Array.from({ length: to }, (_, i) => {
    if (step <= 1) {
      const at = Math.min(Math.max((i + 0.5) * step - 0.5, 0), from - 1);
      const low = Math.floor(at);
      return [[low, 1 - at + low], [Math.min(low + 1, from - 1), at - low]];
    }
    const [start, end] = [i * step, Math.min((i + 1) * step, from)];
    const found: [number, number][] = [];
    for (let s = Math.floor(start); s < end; s++) {
      found.push([s, (Math.min(end, s + 1) - Math.max(start, s)) / (end - start)]);
    }
    return found;
  });
}

function clearEdges({ data, width, height }: Mask): void {
  data.fill(0, 0, EDGE_PX * width);
  data.fill(0, (height - EDGE_PX) * width);
  for (let y = 0; y < height; y++) {
    data.fill(0, y * width, y * width + EDGE_PX);
    data.fill(0, (y + 1) * width - EDGE_PX, (y + 1) * width);
  }
}

// Top edge ----------------------------------------------------------------

/** Mark pixels darker than the pixels 7 px above and 7 px below. */
function ridgeMask({ data, width, height }: Mask): Mask {
  const sums = new Int16Array(width * height); // of 5 pixels in a row
  for (let y = 0; y < height; y++) {
    const row = y * width;
    for (let x = 0; x < width; x++) {
      let sum = 0;
      for (let k = x - 2; k <= x + 2; k++) {
        sum += data[row + (k < 0 ? -k : k >= width ? 2 * width - 2 - k : k)];
      }
      sums[row + x] = sum;
    }
  }
  const outside = 253 * 5;
  const mask = new Uint8Array(width * height);
  for (let y = EDGE_PX; y < height - EDGE_PX; y++) {
    for (let x = 0, i = y * width; x < width; x++, i++) {
      const above = y >= 7 ? sums[i - 7 * width] : outside;
      const below = y + 7 < height ? sums[i + 7 * width] : outside;
      if (Math.min(above, below) - sums[i] > 6) {
        mask[i - width] = mask[i] = mask[i + width] = 1;
      }
    }
  }
  return { data: mask, width, height };
}

/**
 * Count marked pixels along lines, for each slope and start height. The page
 * is split into narrow strips, so a sloped line becomes a shift per strip.
 */
function slopeScores({ data, width, height }: Mask, slopes: number[]): Float32Array {
  const scores = new Float32Array(slopes.length * height);
  const profile = new Uint8Array(height);
  for (let strip = 0; strip < Math.floor(width / STRIP_PX); strip++) {
    for (let y = 0; y < height; y++) {
      let sum = 0;
      const start = y * width + strip * STRIP_PX;
      for (let i = start; i < start + STRIP_PX; i++) sum += data[i];
      profile[y] = sum;
    }
    slopes.forEach((slope, s) => {
      const shift = Math.round(slope * (strip + 0.5) * STRIP_PX);
      const row = s * height;
      const end = Math.min(height, height - shift);
      for (let y = Math.max(0, -shift); y < end; y++) scores[row + y] += profile[y + shift];
    });
  }
  return scores;
}

function findByTopEdge(gray: Mask, formats: CardFormat[]): Frame[] {
  const mask = ridgeMask(gray);
  const { width, height } = mask;
  const limit = Math.tan((MAX_ANGLE_DEG * Math.PI) / 180);
  const slopes: number[] = [];
  for (let slope = -limit; slope < limit; slope += 2 / width) slopes.push(slope);
  const scores = slopeScores(mask, slopes);
  const shortest = Math.min(...formats.flatMap((f) => [f.width_mm, f.height_mm])) * MM;

  const lines: Line[] = [];
  for (let round = 0; round < 80; round++) {
    let best = 0;
    for (let i = 1; i < scores.length; i++) if (scores[i] > scores[best]) best = i;
    if (scores[best] < 0.7 * shortest) break;
    const y = best % height;
    const slope = slopes[(best - y) / height];
    const row = new Uint8Array(width);
    for (let x = 0; x < width; x++) {
      const at = Math.round(y + slope * x);
      if (at >= 0 && at < height) row[x] = mask.data[at * width + x];
    }
    lines.push(...matchLine(row, y, slope, formats));
    for (let s = 0; s < slopes.length; s++) {
      scores.fill(0, s * height + Math.max(0, y - 30), s * height + Math.min(height, y + 30));
    }
  }
  return selectLines(lines);
}

function matchLine(row: Uint8Array, y: number, slope: number, formats: CardFormat[]): Line[] {
  const runs: Point[] = [];
  let sum = 0;
  for (let x = 0; x < 30; x++) sum += row[x];
  let start = -1;
  for (let x = 0; x <= row.length; x++) {
    sum += (row[x + 30] ?? 0) - (row[x - 31] ?? 0);
    const visible = x < row.length && sum > 30;
    if (visible && start < 0) start = x;
    if (!visible && start >= 0) {
      runs.push([start, x - 1]);
      start = -1;
    }
  }
  if (!runs.length) return [];
  // The whole line first: gaps are normal where the painting touches the edge.
  const candidates: Point[] = [[runs[0][0], runs[runs.length - 1][1]]];
  if (runs.length > 1) candidates.push(...runs);
  const found: Line[] = [];
  for (const [index, [x0, x1]] of candidates.entries()) {
    const match = matchLength((x1 - x0) / MM, formats);
    if (!match) continue;
    let marked = 0;
    for (let x = x0; x < x1; x++) marked += row[x];
    const fill = marked / (x1 - x0);
    if (fill > (match.landscape ? MIN_FILL : MIN_FILL_SHORT)) {
      found.push({ y, slope, x0, x1, fill, ...match });
      if (index === 0) break;
    }
  }
  return found;
}

function matchLength(length: number, formats: CardFormat[]) {
  const options = [
    ...formats.map((format) => ({ format, landscape: true, side: format.width_mm })),
    ...formats.map((format) => ({ format, landscape: false, side: format.height_mm })),
  ].map((option) => ({ ...option, deviation: Math.abs(length / option.side - 1) }));
  const best = options.reduce((a, b) => (b.deviation < a.deviation ? b : a));
  return best.deviation < WIDTH_TOLERANCE
    ? { format: best.format, landscape: best.landscape }
    : null;
}

/** Turn lines into frames. Long edges win over short ones, then the clearest. */
function selectLines(lines: Line[]): Frame[] {
  const ordered = [...lines].sort(
    (a, b) => Number(b.landscape) - Number(a.landscape) || b.fill - a.fill,
  );
  return withoutOverlaps(
    ordered.map(({ y, slope, x0, x1, format, landscape }) => {
      const middle = (x0 + x1) / 2;
      const half = ((landscape ? format.height_mm : format.width_mm) * MM) / 2;
      const angle = Math.atan(slope);
      const center: Point = [
        middle - Math.sin(angle) * half,
        y + slope * middle + Math.cos(angle) * half,
      ];
      const degrees = (angle * 180) / Math.PI;
      return makeFrame(format, center, DPI, { landscape, angle: degrees, certain: landscape });
    }),
  );
}

// Cards without a visible top edge ------------------------------------------

/**
 * Suggest cards in a stack where paint shows but no edge was found. This
 * happens when a card touches the edge of the scanner glass.
 */
function findUnseen(frames: Frame[], ink: Mask, formats: CardFormat[]): Frame[] {
  const stack = frames
    .filter((frame) => frame.certain)
    .sort((a, b) => a.center_px[1] - b.center_px[1]);
  if (!stack.length) return [];
  const { width, height } = ink;
  const pairs = stack.slice(1).map((below, i) => ({
    above: stack[i],
    below,
    distance: below.center_px[1] - stack[i].center_px[1],
  }));
  const pitches = pairs
    .filter(
      ({ above, below, distance }) =>
        above.format_id === below.format_id && distance < 1.4 * above.size_px[1],
    )
    .map(({ distance }) => distance)
    .sort((a, b) => a - b);
  const n = pitches.length;
  const pitch = n
    ? (pitches[(n - 1) >> 1] + pitches[n >> 1]) / 2
    : stack[0].size_px[1] + 3 * MM;

  const found: Frame[] = [];
  const look = (x: number, wantedY: number, reference: Frame) => {
    const half = reference.size_px[1] / 2;
    const y = Math.min(Math.max(wantedY, half), height - half);
    const format = formats.find((f) => f.id === reference.format_id)!;
    const candidate = makeFrame(format, [x, y], DPI, { certain: false });
    if ([...frames, ...found].some((other) => overlap(candidate, other) >= 0.1)) return;
    const left = Math.max(0, Math.round(x - reference.size_px[0] / 2));
    const right = Math.min(width, Math.round(x + reference.size_px[0] / 2));
    const [top, bottom] = [Math.max(0, Math.round(y - half)), Math.min(height, Math.round(y + half))];
    let painted = 0;
    for (let row = top; row < bottom; row++) {
      for (let i = row * width + left; i < row * width + right; i++) painted += ink.data[i];
    }
    if (painted > MIN_INK * (right - left) * (bottom - top)) found.push(candidate);
  };

  const [first, last] = [stack[0], stack[stack.length - 1]];
  look(first.center_px[0], first.center_px[1] - pitch, first);
  for (const { above, distance } of pairs) {
    if (distance > 1.8 * above.size_px[1]) {
      look(above.center_px[0], above.center_px[1] + pitch, above);
    }
  }
  look(last.center_px[0], last.center_px[1] + pitch, last);
  return found;
}

/** Median gray value along the border of the page. */
function backgroundLevel({ data, width, height }: Mask): number {
  const histogram = new Uint32Array(256);
  let total = 0;
  const e = EDGE_PX;
  const count = (x0: number, x1: number, y0: number, y1: number) => {
    for (let y = y0; y < y1; y++) {
      for (let x = x0; x < x1; x++) histogram[data[y * width + x]]++;
    }
    total += (x1 - x0) * (y1 - y0);
  };
  count(0, width, e, e + 20);
  count(0, width, height - e - 20, height - e);
  count(e, e + 20, 0, height);
  count(width - e - 20, width - e, 0, height);
  let seen = 0;
  for (let value = 0; value < 256; value++) {
    seen += histogram[value];
    if (seen * 2 >= total) return value;
  }
  return 255;
}

/** Close gaps of up to twice the reach: grow, then shrink. */
function closeGaps(mask: Mask, reach: number): Mask {
  let { data } = mask;
  const { width, height } = mask;
  // Shrinking is growing the background. Pixels outside the page do not count.
  for (const target of [1, 0]) {
    for (const [lines, length, lineStep, step] of [
      [height, width, width, 1],
      [width, height, 1, width],
    ]) {
      const result = data.slice();
      for (let line = 0; line < lines; line++) {
        const start = line * lineStep;
        let last = -Infinity;
        for (let i = 0; i < length; i++) {
          if (data[start + i * step] === target) last = i;
          else if (i - last <= reach) result[start + i * step] = target;
        }
        last = Infinity;
        for (let i = length - 1; i >= 0; i--) {
          if (data[start + i * step] === target) last = i;
          else if (last - i <= reach) result[start + i * step] = target;
        }
      }
      data = result;
    }
  }
  return { data, width, height };
}

/** Find areas whose length and width both fit a format. */
function findAreas(mask: Mask, formats: CardFormat[], certain: boolean): Frame[] {
  clearEdges(mask);
  const frames: Frame[] = [];
  for (const outline of areaOutlines(mask, 20 * MM)) {
    const { center, width, height, angle } = smallestRectangle(outline);
    if (Math.min(width, height) < 20 * MM) continue;
    const [long, short] = [Math.max(width, height) / MM, Math.min(width, height) / MM];
    const options = formats.map((format) => ({
      format,
      deviation: Math.max(
        Math.abs(long / format.width_mm - 1),
        Math.abs(short / format.height_mm - 1),
      ),
    }));
    const best = options.reduce((a, b) => (b.deviation < a.deviation ? b : a));
    if (best.deviation < AREA_TOLERANCE) {
      const middle: Point = [center[0] + 0.5, center[1] + 0.5];
      frames.push(makeFrame(best.format, middle, DPI, { landscape: width >= height, angle, certain }));
    }
  }
  return withoutOverlaps(frames);
}

/** Convex outlines of connected areas that are large enough. */
function areaOutlines({ data, width, height }: Mask, minSide: number): Point[][] {
  const runs: { y: number; x0: number; x1: number }[] = [];
  const parent: number[] = [];
  const root = (i: number) => {
    while (parent[i] !== i) i = parent[i] = parent[parent[i]];
    return i;
  };
  let previous = 0; // first run of the row above
  for (let y = 0; y < height; y++) {
    const current = runs.length;
    let above = previous;
    for (let x = 0; x < width; x++) {
      if (!data[y * width + x]) continue;
      const x0 = x;
      while (x + 1 < width && data[y * width + x + 1]) x++;
      const index = runs.length;
      runs.push({ y, x0, x1: x });
      parent.push(index);
      while (above < current && runs[above].x1 < x0 - 1) above++;
      for (let k = above; k < current && runs[k].x0 <= x + 1; k++) parent[root(k)] = root(index);
    }
    previous = current;
  }
  const areas = new Map<number, Point[]>();
  runs.forEach(({ y, x0, x1 }, i) => {
    const key = root(i);
    let points = areas.get(key);
    if (!points) areas.set(key, (points = []));
    points.push([x0, y], [x1, y]);
  });
  const outlines: Point[][] = [];
  for (const points of areas.values()) {
    let [left, right] = [Infinity, -Infinity];
    for (const [x] of points) {
      left = Math.min(left, x);
      right = Math.max(right, x);
    }
    const tall = points[points.length - 1][1] - points[0][1];
    if (right - left >= minSide / 2 && tall >= minSide / 2) outlines.push(convexHull(points));
  }
  return outlines;
}

function convexHull(points: Point[]): Point[] {
  const sorted = [...points].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const half = (ordered: Point[]) => {
    const chain: Point[] = [];
    for (const p of ordered) {
      while (chain.length > 1) {
        const [a, b] = [chain[chain.length - 2], chain[chain.length - 1]];
        if ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) > 0) break;
        chain.pop();
      }
      chain.push(p);
    }
    chain.pop();
    return chain;
  };
  return [...half(sorted), ...half(sorted.reverse())];
}

function smallestRectangle(hull: Point[]) {
  let best = { center: [0, 0] as Point, width: 0, height: 0, angle: 0 };
  let smallest = Infinity;
  hull.forEach(([x, y], i) => {
    const [u, v] = hull[(i + 1) % hull.length];
    // The same rectangle can be described by four angles. Take the flattest.
    let angle = Math.atan2(v - y, u - x);
    angle -= Math.round(angle / (Math.PI / 2)) * (Math.PI / 2);
    const [cos, sin] = [Math.cos(angle), Math.sin(angle)];
    let [a0, a1, b0, b1] = [Infinity, -Infinity, Infinity, -Infinity];
    for (const [px, py] of hull) {
      const a = px * cos + py * sin;
      const b = py * cos - px * sin;
      a0 = Math.min(a0, a);
      a1 = Math.max(a1, a);
      b0 = Math.min(b0, b);
      b1 = Math.max(b1, b);
    }
    const [width, height] = [a1 - a0, b1 - b0];
    if (width * height < smallest) {
      smallest = width * height;
      const [a, b] = [(a0 + a1) / 2, (b0 + b1) / 2];
      best = {
        center: [a * cos - b * sin, a * sin + b * cos],
        width,
        height,
        angle: (angle * 180) / Math.PI,
      };
    }
  });
  return best;
}

function withoutOverlaps(frames: Frame[]): Frame[] {
  const kept: Frame[] = [];
  for (const frame of frames) {
    if (kept.every((other) => overlap(frame, other) < 0.1)) kept.push(frame);
  }
  return kept;
}
