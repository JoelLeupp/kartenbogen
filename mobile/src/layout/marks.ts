/** Lines that show where to cut, in millimetres. Same as layout/marks.py. */

import type { MarkStyle } from "../core/models";
import { bottom, EPS, grown, type Rect, right, type SheetLayout } from "./pack";

const MARK_LENGTH = 4;
const MARK_OFFSET = 0.5; // keeps ink away from the finished card
const MIN_LENGTH = 0.4;
const MIN_ROOM = 2.5;

export type MarkLine = [x1: number, y1: number, x2: number, y2: number];

export const markLines = (sheet: SheetLayout, style: MarkStyle) =>
  style === "corners" ? cornerMarks(sheet) : cutLines(sheet);

function unique(lines: MarkLine[]): MarkLine[] {
  const rounded = lines.map((line) => line.map((v) => Math.round(v * 1000) / 1000) as MarkLine);
  return [...new Map(rounded.map((line) => [line.join(), line])).values()];
}

/** Short lines that point at the corners. They never cross a card. */
export function cornerMarks(sheet: SheetLayout): MarkLine[] {
  const taken = sheet.placements.map((p) => grown(p.rect, sheet.bleed));
  const start = sheet.bleed + MARK_OFFSET;
  const lines: (MarkLine | null)[] = [];
  for (const { rect: r } of sheet.placements) {
    for (const y of [r.y, bottom(r)]) {
      lines.push(reach(taken, r.x - start, y, -1, 0, sheet));
      lines.push(reach(taken, right(r) + start, y, 1, 0, sheet));
    }
    for (const x of [r.x, right(r)]) {
      lines.push(reach(taken, x, r.y - start, 0, -1, sheet));
      lines.push(reach(taken, x, bottom(r) + start, 0, 1, sheet));
    }
  }
  return unique(lines.filter((line) => line !== null));
}

/** The outline of every card, each shared edge only once. */
export function cutLines(sheet: SheetLayout): MarkLine[] {
  return unique(
    sheet.placements.flatMap(({ rect: r }): MarkLine[] => [
      [r.x, r.y, right(r), r.y],
      [r.x, bottom(r), right(r), bottom(r)],
      [r.x, r.y, r.x, bottom(r)],
      [right(r), r.y, right(r), bottom(r)],
    ]),
  );
}

/** Whether corner marks around the block fit on the paper. */
export function marksHaveRoom(sheet: SheetLayout): boolean {
  const room = sheet.placements
    .map((p) => grown(p.rect, sheet.bleed))
    .flatMap((b) => [b.x, b.y, sheet.paperWidth - right(b), sheet.paperHeight - bottom(b)]);
  return Math.min(...room) >= MIN_ROOM - EPS;
}

/** Longest line from a point, stopped by cards and the paper edge. */
function reach(
  taken: Rect[],
  x: number,
  y: number,
  dx: number,
  dy: number,
  sheet: SheetLayout,
): MarkLine | null {
  let length = MARK_LENGTH;
  if (dx) length = Math.min(length, dx < 0 ? x : sheet.paperWidth - x);
  else length = Math.min(length, dy < 0 ? y : sheet.paperHeight - y);
  for (const r of taken) {
    let distance: number;
    if (dx && r.y + EPS < y && y < bottom(r) - EPS) {
      distance = dx < 0 ? x - right(r) : r.x - x;
    } else if (dy && r.x + EPS < x && x < right(r) - EPS) {
      distance = dy < 0 ? y - bottom(r) : r.y - y;
    } else continue;
    if (distance >= -MARK_OFFSET - EPS) length = Math.min(length, distance);
  }
  if (length < MIN_LENGTH) return null;
  const [endX, endY] = [x + dx * length, y + dy * length];
  return [Math.min(x, endX), Math.min(y, endY), Math.max(x, endX), Math.max(y, endY)];
}
