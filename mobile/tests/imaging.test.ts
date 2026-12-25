import { describe, expect, test } from "vitest";
import { defaultCardFormats } from "../src/core/formats";
import { corners, effectiveDpi, makeFrame, overlap, resizeFromCorner } from "../src/core/geometry";
import type { Frame, Point } from "../src/core/models";
import { cropCard } from "../src/imaging/crop";
import { detectCards } from "../src/imaging/detect";
import { guessDpi } from "../src/imaging/page";
import { addCardOnDark, addWhiteCard, plainPage, whitePage } from "./synthetic";

const FORMATS = defaultCardFormats();
const [POSTCARD, , BOOKMARK] = FORMATS;
const HALF_MM = (0.5 / 25.4) * 300;

const worstCorner = (a: Frame, b: Frame) =>
  Math.max(...corners(a).flatMap((p, i) => p.map((v, k) => Math.abs(v - corners(b)[i][k]))));

describe("detection", () => {
  test.each([1, 2, 3, 4, 5])("finds %i white bookmarks on white", (count) => {
    const page = whitePage();
    const angles = [0.5, -0.4, 0, 0.9, -0.7].slice(0, count);
    const expected = angles.map((angle, i) =>
      addWhiteCard(page, BOOKMARK, [1240, 400 + 670 * i], angle),
    );
    const found = detectCards(page, 300, FORMATS);
    expect(found.map((f) => [f.format_id, f.certain])).toEqual(
      expected.map(() => [BOOKMARK.id, true]),
    );
    found.forEach((frame, i) => expect(worstCorner(frame, expected[i])).toBeLessThan(HALF_MM));
  });

  test("finds white postcards on white", () => {
    const page = whitePage();
    const expected = [
      addWhiteCard(page, POSTCARD, [1100, 800], 1.8),
      addWhiteCard(page, POSTCARD, [1200, 2300], -0.3),
    ];
    const found = detectCards(page, 300, FORMATS);
    expect(found.map((f) => f.format_id)).toEqual([POSTCARD.id, POSTCARD.id]);
    found.forEach((frame, i) => expect(worstCorner(frame, expected[i])).toBeLessThan(HALF_MM));
  });

  test("suggests a card cut off by the scan edge for review", () => {
    const page = whitePage();
    addWhiteCard(page, BOOKMARK, [1240, 320]);
    for (let p = 0; p < 14 * page.width * 4; p += 4) page.data.set([90, 90, 90], p);
    addWhiteCard(page, BOOKMARK, [1240, 1020]);
    const found = detectCards(page, 300, FORMATS);
    expect(found.map((f) => f.certain)).toEqual([false, true]);
    expect(Math.abs(found[0].center_px[1] - 320)).toBeLessThan(40);
  });

  test("finds cards on a dark background at 600 dpi", () => {
    const page = plainPage(4960, 5600, 40);
    const expected = [
      addCardOnDark(page, POSTCARD, [2400, 1400], 600, 12),
      addCardOnDark(page, BOOKMARK, [2480, 4300], 600, -5),
    ];
    const found = detectCards(page, 600, FORMATS);
    expect(found.map((f) => f.format_id)).toEqual([POSTCARD.id, BOOKMARK.id]);
    found.forEach((frame, i) => expect(worstCorner(frame, expected[i])).toBeLessThan(2 * HALF_MM));
  });

  test("finds nothing on an empty page", () => {
    expect(detectCards(whitePage(), 300, FORMATS)).toEqual([]);
  });
});

test("cropping straightens, turns and keeps the size", () => {
  const page = plainPage(3000, 3000, 40);
  const frame = addCardOnDark(page, POSTCARD, [1500, 1500], 300, 7);
  const image = cropCard(page, frame, 0.5);
  expect([image.width, image.height]).toEqual([1772, 1181]);
  let darkest = 255;
  for (let x = 0; x < image.width; x++) {
    darkest = Math.min(darkest, image.data[x * 4], image.data[(1180 * 1772 + x) * 4]);
  }
  for (let y = 0; y < image.height; y++) {
    darkest = Math.min(darkest, image.data[y * 1772 * 4], image.data[(y * 1772 + 1771) * 4]);
  }
  expect(darkest).toBeGreaterThan(240);
});

test.each([[0, 5, 5], [1, -5, 5], [2, -5, -5], [3, 5, -5]])(
  "%i quarter turns are clockwise",
  (quarter_turns, x, y) => {
    const page = plainPage(300, 200, 0);
    for (let row = 0; row < 50; row++) {
      page.data.fill(255, row * 300 * 4, (row * 300 + 50) * 4);
    }
    const image = cropCard(page, { ...makeFrame(POSTCARD, [150, 100], 50.8), quarter_turns });
    const bright: Point[] = [];
    for (const u of [5, image.width - 5]) {
      for (const v of [5, image.height - 5]) {
        if (image.data[(v * image.width + u) * 4] > 200) bright.push([u, v]);
      }
    }
    expect(bright).toEqual([[x < 0 ? image.width + x : x, y < 0 ? image.height + y : y]]);
  },
);

test("dragging a corner keeps the opposite corner and the ratio", () => {
  const frame = makeFrame(BOOKMARK, [1000, 1000], 300, { angle: 10 });
  const before = corners(frame);
  const changed = resizeFromCorner(frame, 2, [before[2][0] + 100, before[2][1] + 30]);
  expect(corners(changed)[0][0]).toBeCloseTo(before[0][0]);
  expect(corners(changed)[0][1]).toBeCloseTo(before[0][1]);
  expect(changed.size_px[0] / changed.size_px[1]).toBeCloseTo(200 / 55);
  expect(effectiveDpi(changed)).toBeGreaterThan(300);
});

test("overlap is a share of the smaller frame", () => {
  const frame = makeFrame(POSTCARD, [1000, 1000], 300);
  expect(overlap(frame, { ...frame, angle_deg: 0 })).toBeCloseTo(1);
  const half = { ...frame, center_px: [1000 + frame.size_px[0] / 2, 1000] as Point };
  expect(overlap(frame, half)).toBeCloseTo(0.5);
  expect(overlap(frame, { ...frame, center_px: [9000, 1000] })).toBe(0);
});

test.each([
  [2480, 3488, 498.3, 300],
  [2480, 1616, 353.7, 300],
  [4960, 7015, null, 600],
  [1000, 900, 300, 300],
  [1000, 900, 72, 300],
  [1000, 900, 350, 350],
])("resolution of %i × %i with %s dpi stated", (width, height, stated, expected) => {
  expect(guessDpi(width, height, stated)).toBe(expected);
});
