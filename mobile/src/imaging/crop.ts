/** Cut a card out of a page: straighten, crop, turn. */

import { effectiveDpi, rotate } from "../core/geometry";
import type { Frame } from "../core/models";
import { MM_PER_INCH } from "../core/units";
import type { Pixels } from "./page";

/**
 * Return the finished card. The inset removes the shadow around the card. The
 * rest is scaled back to the full size, so the card keeps its format.
 */
export function cropCard(page: Pixels, frame: Frame, insetMm = 0): Pixels {
  const [frameW, frameH] = frame.size_px;
  const inset = (insetMm / MM_PER_INCH) * effectiveDpi(frame);
  const [width, height] = [Math.max(1, Math.round(frameW)), Math.max(1, Math.round(frameH))];
  const [ax, ay] = rotate([Math.max(frameW - 2 * inset, 1) / width, 0], frame.angle_deg);
  const [bx, by] = rotate([0, Math.max(frameH - 2 * inset, 1) / height], frame.angle_deg);
  const left = frame.center_px[0] - 0.5 - (ax * (width - 1)) / 2 - (bx * (height - 1)) / 2;
  const top = frame.center_px[1] - 0.5 - (ay * (width - 1)) / 2 - (by * (height - 1)) / 2;

  const turns = ((frame.quarter_turns % 4) + 4) % 4;
  const [outW, outH] = turns % 2 ? [height, width] : [width, height];
  const data = new Uint8ClampedArray(outW * outH * 4);
  // Position in the result of the first pixel, and steps along x and y.
  const [first, stepX, stepY] = [
    [0, 1, outW],
    [outW - 1, outW, -1],
    [outW * outH - 1, -1, -outW],
    [outW * (outH - 1), -outW, 1],
  ][turns];

  const wx = new Float64Array(4);
  const wy = new Float64Array(4);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const sx = left + ax * x + bx * y;
      const sy = top + ay * x + by * y;
      const [ix, iy] = [Math.floor(sx), Math.floor(sy)];
      cubicWeights(sx - ix, wx);
      cubicWeights(sy - iy, wy);
      let r = 0;
      let g = 0;
      let b = 0;
      for (let j = 0; j < 4; j++) {
        const row = iy - 1 + j;
        for (let i = 0; i < 4; i++) {
          const column = ix - 1 + i;
          const w = wx[i] * wy[j];
          if (row < 0 || column < 0 || row >= page.height || column >= page.width) {
            r += 255 * w;
            g += 255 * w;
            b += 255 * w;
          } else {
            const p = (row * page.width + column) * 4;
            r += page.data[p] * w;
            g += page.data[p + 1] * w;
            b += page.data[p + 2] * w;
          }
        }
      }
      const p = (first + x * stepX + y * stepY) * 4;
      data[p] = r;
      data[p + 1] = g;
      data[p + 2] = b;
      data[p + 3] = 255;
    }
  }
  return { data, width: outW, height: outH };
}

function cubicWeights(t: number, into: Float64Array): void {
  const a = -0.75;
  into[0] = ((a * (t + 1) - 5 * a) * (t + 1) + 8 * a) * (t + 1) - 4 * a;
  into[1] = ((a + 2) * t - (a + 3)) * t * t + 1;
  into[2] = ((a + 2) * (1 - t) - (a + 3)) * (1 - t) * (1 - t) + 1;
  into[3] = 1 - into[0] - into[1] - into[2];
}
