/** Frames on a scan: creation, corners and hit tests. Pure math, no images. */

import { type CardFormat, type Frame, newId, type Point, type Size } from "./models";
import { MM_PER_INCH, mmToPx } from "./units";

/** Rotate clockwise on screen, where y points down. */
export function rotate([x, y]: Point, angleDeg: number): Point {
  const angle = (angleDeg * Math.PI) / 180;
  const cos = Math.cos(angle);
  const sin = Math.sin(angle);
  return [x * cos - y * sin, x * sin + y * cos];
}

/** Place a frame with the exact size of the format. */
export function makeFrame(
  format: CardFormat,
  center: Point,
  dpi: number,
  { landscape = true, angle = 0, certain = true } = {},
): Frame {
  const size: Size = landscape
    ? [format.width_mm, format.height_mm]
    : [format.height_mm, format.width_mm];
  return {
    id: newId(),
    center_px: center,
    size_px: [mmToPx(size[0], dpi), mmToPx(size[1], dpi)],
    angle_deg: angle,
    quarter_turns: 0,
    format_id: format.id,
    format_name: format.name,
    size_mm: size,
    certain,
    card_id: null,
  };
}

/** Give the frame another format. Center, angle and turns stay. */
export function changeFormat(
  frame: Frame,
  format: CardFormat,
  dpi: number,
  landscape: boolean,
): Frame {
  const changed = makeFrame(format, frame.center_px, dpi, { landscape, angle: frame.angle_deg });
  return {
    ...changed,
    id: frame.id,
    quarter_turns: frame.quarter_turns,
    card_id: frame.card_id,
  };
}

/** Corners in page pixels: top left, top right, bottom right, bottom left. */
export function corners(frame: Frame): Point[] {
  const [w, h] = [frame.size_px[0] / 2, frame.size_px[1] / 2];
  const [cx, cy] = frame.center_px;
  return ([[-w, -h], [w, -h], [w, h], [-w, h]] as Point[]).map((corner) => {
    const [x, y] = rotate(corner, frame.angle_deg);
    return [cx + x, cy + y];
  });
}

export function contains(frame: Frame, point: Point): boolean {
  const offset: Point = [point[0] - frame.center_px[0], point[1] - frame.center_px[1]];
  const [x, y] = rotate(offset, -frame.angle_deg);
  return Math.abs(x) <= frame.size_px[0] / 2 && Math.abs(y) <= frame.size_px[1] / 2;
}

/** Drag a corner to a point. The opposite corner and the aspect ratio stay. */
export function resizeFromCorner(frame: Frame, corner: number, point: Point, minPx = 40): Frame {
  const fixed = corners(frame)[(corner + 2) % 4];
  const offset = rotate([point[0] - fixed[0], point[1] - fixed[1]], -frame.angle_deg);
  const [width, height] = frame.size_px;
  const sx = corner === 1 || corner === 2 ? 1 : -1;
  const sy = corner === 2 || corner === 3 ? 1 : -1;
  // Project the pointer onto the diagonal so that both directions count.
  const along =
    (offset[0] * sx * width + offset[1] * sy * height) / (width * width + height * height);
  const factor = Math.max(along, minPx / Math.min(width, height));
  const size: Size = [width * factor, height * factor];
  const [x, y] = rotate([(sx * size[0]) / 2, (sy * size[1]) / 2], frame.angle_deg);
  return { ...frame, size_px: size, center_px: [fixed[0] + x, fixed[1] + y] };
}

/** Resolution of the card when it is printed in its format. */
export const effectiveDpi = (frame: Frame) => (frame.size_px[0] / frame.size_mm[0]) * MM_PER_INCH;

/** Size of the finished card after the quarter turns. */
export const cardSizeMm = (frame: Frame): Size =>
  frame.quarter_turns % 2 ? [frame.size_mm[1], frame.size_mm[0]] : [...frame.size_mm];

/** Shared area as a share of the smaller frame. */
export function overlap(a: Frame, b: Frame): number {
  let shape = corners(a);
  const clip = corners(b);
  for (let i = 0; i < 4 && shape.length; i++) {
    const [p, q] = [clip[i], clip[(i + 1) % 4]];
    const side = (r: Point) => (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]);
    const kept: Point[] = [];
    shape.forEach((current, k) => {
      const next = shape[(k + 1) % shape.length];
      const [s, t] = [side(current), side(next)];
      if (s >= 0) kept.push(current);
      if (s >= 0 !== t >= 0) {
        const u = s / (s - t);
        kept.push([current[0] + u * (next[0] - current[0]), current[1] + u * (next[1] - current[1])]);
      }
    });
    shape = kept;
  }
  let area = 0;
  shape.forEach(([x, y], i) => {
    const [u, v] = shape[(i + 1) % shape.length];
    area += x * v - u * y;
  });
  const smaller = Math.min(a.size_px[0] * a.size_px[1], b.size_px[0] * b.size_px[1]);
  return Math.abs(area) / 2 / smaller;
}
