/** Built-in card and paper sizes. */

import type { CardFormat, PaperFormat } from "./models";

export const PAPER_FORMATS: PaperFormat[] = [
  { id: "a4", name: "A4", width_mm: 210, height_mm: 297 },
  { id: "a3", name: "A3", width_mm: 297, height_mm: 420 },
  { id: "sra3", name: "SRA3", width_mm: 320, height_mm: 450 },
];

export const CUSTOM_FOLDER = "weitere";

export const defaultCardFormats = (): CardFormat[] => [
  { id: "postcard-150x100", name: "Postkarte", width_mm: 150, height_mm: 100, folder: "postkarten" },
  { id: "postcard-a6", name: "Postkarte A6", width_mm: 148, height_mm: 105, folder: "postkarten" },
  { id: "bookmark-200x55", name: "Lesezeichen", width_mm: 200, height_mm: 55, folder: "lesezeichen" },
];

/** Return the format with this size, in either orientation. */
export function findFormat<T extends PaperFormat | CardFormat>(
  formats: T[],
  width: number,
  height: number,
): T | undefined {
  const [short, long] = [Math.min(width, height), Math.max(width, height)];
  return formats.find((item) => {
    const a = Math.min(item.width_mm, item.height_mm);
    const b = Math.max(item.width_mm, item.height_mm);
    return Math.abs(a - short) < 0.05 && Math.abs(b - long) < 0.05;
  });
}
