import { expect, test } from "vitest";
import { timestamp } from "../src/core/models";
import { formatNumber, formatSizeCm, parseCm } from "../src/core/units";
import { withResolution } from "../src/imaging/png";

test.each([["9,5", 95], ["9.5 cm", 95], [" 15 ", 150], ["", null], ["0", null], ["1,2,3", null], ["-4", null]])(
  "reads %s as cm",
  (text, expected) => expect(parseCm(text)).toBe(expected),
);

test("formats numbers the German way", () => {
  expect(formatNumber(1.5)).toBe("1,5");
  expect(formatNumber(-0.001)).toBe("0");
  expect(formatSizeCm(200, 55)).toBe("20 × 5,5 cm");
});

test("timestamps carry the offset", () => {
  const now = new Date("2026-12-25T19:00:00Z");
  expect(timestamp(now)).toMatch(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$/);
  expect(new Date(timestamp(now)).getTime()).toBe(now.getTime());
});

test("writes the resolution into a PNG", () => {
  const base64 =
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==";
  const png = withResolution(Uint8Array.from(Buffer.from(base64, "base64")), 300);
  const at = Buffer.from(png).indexOf("pHYs");
  expect(new DataView(png.buffer).getUint32(at + 4)).toBe(11811);
  expect(Buffer.from(png).subarray(-8, -4).toString()).toBe("IEND");
});
