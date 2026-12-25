/** Generated scans. Real artwork never belongs in this repository. */

import { contains, corners, makeFrame } from "../src/core/geometry";
import type { CardFormat, Frame, Point } from "../src/core/models";
import type { Pixels } from "../src/imaging/page";

export function plainPage(width: number, height: number, level: number, noise = 0): Pixels {
  const data = new Uint8ClampedArray(width * height * 4);
  let seed = 1;
  for (let p = 0; p < data.length; p += 4) {
    seed = (seed * 48271) % 2147483647;
    data[p] = data[p + 1] = data[p + 2] = level + (seed / 2147483647 - 0.5) * noise;
    data[p + 3] = 255;
  }
  return { data, width, height };
}

export const whitePage = () => plainPage(2480, 3488, 253, 2.6);

function dot(page: Pixels, x: number, y: number, radius: number, color: number[]): void {
  for (let v = Math.floor(y - radius); v <= y + radius; v++) {
    for (let u = Math.floor(x - radius); u <= x + radius; u++) {
      if (u < 0 || v < 0 || u >= page.width || v >= page.height) continue;
      if ((u - x) ** 2 + (v - y) ** 2 > radius ** 2) continue;
      page.data.set(color, (v * page.width + u) * 4);
    }
  }
}

/** Paint a few colored dots in the middle of a card. */
function paint(page: Pixels, { center_px: [x, y], size_px }: Frame): void {
  const reach = Math.min(...size_px) * 0.25;
  for (let i = 0; i < 12; i++) {
    const color = [40 + ((i * 53) % 180), 40 + ((i * 97) % 180), 40 + ((i * 31) % 180)];
    dot(page, x + 2 * reach * Math.sin(i * 2.4), y + reach * Math.cos(i * 1.7), reach / 4, color);
  }
}

/** A white card on a white lid: only a thin shadow above the top edge. */
export function addWhiteCard(page: Pixels, format: CardFormat, center: Point, angle = 0): Frame {
  const frame = makeFrame(format, center, 300, { angle });
  const [[x0, y0], [x1, y1]] = corners(frame);
  for (let x = Math.ceil(x0); x <= x1; x++) {
    const y = Math.round(y0 + ((x - x0) / (x1 - x0)) * (y1 - y0));
    for (const row of [y - 1, y]) {
      if (row >= 0) page.data.set([205, 205, 205], (row * page.width + x) * 4);
    }
  }
  paint(page, frame);
  return frame;
}

export function addCardOnDark(
  page: Pixels, format: CardFormat, center: Point, dpi = 300, angle = 0,
): Frame {
  const frame = makeFrame(format, center, dpi, { angle });
  for (let y = 0, p = 0; y < page.height; y++) {
    for (let x = 0; x < page.width; x++, p += 4) {
      if (contains(frame, [x + 0.5, y + 0.5])) page.data.set([250, 250, 248], p);
    }
  }
  paint(page, frame);
  return frame;
}
