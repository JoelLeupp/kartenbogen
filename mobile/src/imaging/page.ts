/** Pixels of a scanned page and its resolution. */

import { MM_PER_INCH } from "../core/units";

export interface Pixels {
  data: Uint8ClampedArray<ArrayBuffer>; // RGBA
  width: number;
  height: number;
}

export const FALLBACK_DPI = 300;
const COMMON_DPI = [150, 200, 240, 300, 400, 600, 800, 1200];
const SCANNER_WIDTHS_MM = [210, 215.9, 297];

/** Find the real resolution. Many scanner apps write a wrong value. */
export function guessDpi(width: number, height: number, stated: number | null): number {
  if (stated) {
    const match = COMMON_DPI.find((dpi) => Math.abs(stated - dpi) <= 1);
    if (match) return match;
  }
  for (const side of [width, height]) {
    for (const dpi of [300, 600, 400, 200, 1200, 150, 240, 800]) {
      if (SCANNER_WIDTHS_MM.some((mm) => Math.abs((side / dpi) * MM_PER_INCH - mm) < 0.6)) {
        return dpi;
      }
    }
  }
  return stated && stated >= 100 && stated <= 2400 ? stated : FALLBACK_DPI;
}
