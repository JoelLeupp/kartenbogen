import { expect, test } from "vitest";
import { defaultSheet, type SheetSettings } from "../src/core/models";
import { cornerMarks, cutLines, marksHaveRoom } from "../src/layout/marks";
import {
  arrange, bottom, countCards, grown, right, type SheetItem, type SheetLayout, usedShare,
} from "../src/layout/pack";

const item = (key: string, width: number, height: number, count = 1): SheetItem => ({
  key, width, height, count,
});
const POSTCARD = item("postcard", 150, 100);
const BOOKMARK = item("bookmark", 55, 200);
const [A4, A3, SRA3] = [[210, 297], [297, 420], [320, 450]];

const settings = (paper = A3, changes: Partial<SheetSettings> = {}): SheetSettings => ({
  ...defaultSheet(), paper_width_mm: paper[0], paper_height_mm: paper[1], ...changes,
});
const counts = (sheets: SheetLayout[]) => Object.fromEntries(countCards(sheets));

/** No overlap, nothing in the margin, and the cuts free every card. */
function checkSheet(sheet: SheetLayout, margin: number, gap: number): void {
  const eps = 0.02;
  const boxes = sheet.placements.map((p) => grown(p.rect, sheet.bleed));
  for (const r of boxes) {
    expect(Math.min(r.x, r.y)).toBeGreaterThanOrEqual(margin - eps);
    expect(right(r)).toBeLessThanOrEqual(sheet.paperWidth - margin + eps);
    expect(bottom(r)).toBeLessThanOrEqual(sheet.paperHeight - margin + eps);
  }
  const space = Math.max(gap - 2 * sheet.bleed, 0) - eps;
  boxes.forEach((a, i) =>
    boxes.slice(i + 1).forEach((b) => {
      const distance = Math.max(b.x - right(a), a.x - right(b), b.y - bottom(a), a.y - bottom(b));
      expect(distance).toBeGreaterThanOrEqual(space);
    }),
  );
  const near = (a: number[], b: number[]) => a.every((v, i) => Math.abs(v - b[i]) < 1e-3);
  const pieces = [[0, 0, sheet.paperWidth, sheet.paperHeight]];
  for (const { vertical, position: p, start, end } of sheet.cuts) {
    const i = pieces.findIndex(([x0, y0, x1, y1]) =>
      vertical
        ? near([y0, y1], [start, end]) && x0 < p && p < x1
        : near([x0, x1], [start, end]) && y0 < p && p < y1,
    );
    expect(i, "every cut runs through a whole piece").toBeGreaterThanOrEqual(0);
    const [x0, y0, x1, y1] = pieces[i];
    pieces.splice(
      i, 1,
      ...(vertical ? [[x0, y0, p, y1], [p, y0, x1, y1]] : [[x0, y0, x1, p], [x0, p, x1, y1]]),
    );
  }
  for (const { rect: r } of sheet.placements) {
    expect(pieces.some((piece) => near(piece, [r.x, r.y, right(r), bottom(r)]))).toBe(true);
  }
}

test.each([
  [POSTCARD, A4, 3], [POSTCARD, A3, 6], [POSTCARD, SRA3, 8],
  [BOOKMARK, A4, 5], [BOOKMARK, A3, 10], [BOOKMARK, SRA3, 12],
])("numbers from the plan: $key", (card, paper, expected) => {
  for (const size of [paper, [...paper].reverse()]) {
    const { sheets } = arrange([card], settings(size, { gap_mm: 0 }));
    expect(counts(sheets)).toEqual({ [card.key]: expected });
    checkSheet(sheets[0], 5, 0);
  }
});

test("eight postcards with bleed fit on SRA3", () => {
  const { sheets } = arrange([POSTCARD], settings(SRA3, { bleed_mm: 2, gap_mm: 0 }));
  expect(sheets[0].placements).toHaveLength(8);
  checkSheet(sheets[0], 5, 0);
});

test("mixed cards repeat evenly", () => {
  const cards = [item("p0", 150, 100), item("p1", 150, 100), item("b0", 55, 200), item("b1", 55, 200)];
  const { sheets } = arrange(cards, settings());
  expect(counts(sheets)).toEqual({ p0: 2, p1: 2, b0: 2, b1: 2 });
  expect(usedShare(sheets[0])).toBeGreaterThan(0.8);
  checkSheet(sheets[0], 5, 2);
});

test("more cards than one sheet holds", () => {
  const cards = Array.from({ length: 8 }, (_, i) => item(`p${i}`, 150, 100));
  const { sheets } = arrange(cards, settings());
  expect(sheets.map((sheet) => sheet.placements.length)).toEqual([6, 6]);
  expect(Object.keys(counts(sheets))).toHaveLength(8);
  for (const sheet of sheets) checkSheet(sheet, 5, 2);
});

test("fixed counts", () => {
  const items = [item("a", 150, 100, 7), item("b", 200, 55, 3), item("c", 90, 60, 0)];
  const { sheets } = arrange(items, settings(A3, { fill: false }));
  expect(counts(sheets)).toEqual({ a: 7, b: 3 });
  for (const sheet of sheets) checkSheet(sheet, 5, 2);
});

test("many sizes stay correct", () => {
  const sizes = [[150, 100], [148, 105], [55, 200], [50, 50], [90, 60], [85, 55]];
  const { sheets } = arrange(sizes.map(([w, h], i) => item(`${i}`, w, h)), settings(SRA3));
  expect(Object.keys(counts(sheets))).toHaveLength(6);
  for (const sheet of sheets) checkSheet(sheet, 5, 2);
});

test("a card larger than the paper is reported", () => {
  const result = arrange([item("x", 400, 300), POSTCARD], settings(A4));
  expect(result.tooLarge).toEqual(["x"]);
  expect(counts(result.sheets)).toEqual({ postcard: 2 });
});

test("no cards", () => expect(arrange([], settings()).sheets).toEqual([]));

test.each([[0, 0], [2, 0], [0, 2], [6, 2]])(
  "corner marks never touch a card, gap %i, bleed %i",
  (gap_mm, bleed_mm) => {
    const [sheet] = arrange([POSTCARD, BOOKMARK], settings(A3, { gap_mm, bleed_mm })).sheets;
    const lines = cornerMarks(sheet);
    expect(lines.length).toBeGreaterThan(0);
    for (const [x1, y1, x2, y2] of lines) {
      expect(Math.min(x1, y1)).toBeGreaterThanOrEqual(0);
      expect(x2).toBeLessThanOrEqual(sheet.paperWidth);
      expect(y2).toBeLessThanOrEqual(sheet.paperHeight);
      for (const placement of sheet.placements) {
        const r = grown(placement.rect, sheet.bleed - 0.01);
        expect(x1 < right(r) && x2 > r.x && y1 < bottom(r) && y2 > r.y).toBe(false);
      }
    }
  },
);

test("cut lines are drawn once", () => {
  const lines = cutLines(arrange([POSTCARD], settings(A4, { gap_mm: 0 })).sheets[0]);
  expect(new Set(lines.map(String)).size).toBe(lines.length);
});

test("warns when marks have no room", () => {
  expect(marksHaveRoom(arrange([POSTCARD], settings()).sheets[0])).toBe(true);
  const tight = settings([150, 100], { margin_mm: 0 });
  expect(marksHaveRoom(arrange([POSTCARD], tight).sheets[0])).toBe(false);
});
