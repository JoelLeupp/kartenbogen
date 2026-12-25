/**
 * Data stored in the library folder. The field names match the JSON files of
 * the desktop app, so a library can move between phone and computer.
 */

export const SCHEMA_VERSION = 1;

export type Point = [number, number];
export type Size = [number, number];

/** A card size. The width is the longer side. */
export interface CardFormat {
  id: string;
  name: string;
  width_mm: number;
  height_mm: number;
  folder: string;
}

/** A paper size in portrait orientation. */
export interface PaperFormat {
  id: string;
  name: string;
  width_mm: number;
  height_mm: number;
}

/**
 * A card outline on a scanned page. `size_px` is measured along the rotated
 * frame, `angle_deg` is clockwise on screen and `quarter_turns` turns the
 * finished card clockwise.
 */
export interface Frame {
  id: string;
  center_px: Point;
  size_px: Size;
  angle_deg: number;
  quarter_turns: number;
  format_id: string;
  format_name: string;
  size_mm: Size;
  certain: boolean;
  card_id: string | null;
}

export interface ScanPage {
  index: number;
  width_px: number;
  height_px: number;
  dpi: number;
  status: "new" | "done";
  frames: Frame[];
}

export interface Scan {
  schema_version: number;
  id: string;
  file: string;
  name: string;
  sha256: string;
  added: string;
  pages: ScanPage[];
}

export interface CardSource {
  scan_id: string;
  file: string;
  page: number;
  frame_id: string;
}

export interface Card {
  schema_version: number;
  id: string;
  title: string;
  image: string;
  format_id: string;
  size_mm: Size;
  labels: string[];
  source: CardSource | null;
  dpi: number;
  created: string;
}

export type MarkStyle = "corners" | "dashed";

/** How cards are placed on the sheet. The paper size is as displayed. */
export interface SheetSettings {
  paper_width_mm: number;
  paper_height_mm: number;
  margin_mm: number;
  gap_mm: number;
  bleed_mm: number;
  marks: MarkStyle;
  fill: boolean;
  scale_bar: boolean;
  cut_plan: boolean;
}

/** Contents of library.json. */
export interface LibraryData {
  schema_version: number;
  card_formats: CardFormat[];
  labels: string[];
  sheet: SheetSettings;
  crop_inset_mm: number;
}

export const defaultSheet = (): SheetSettings => ({
  paper_width_mm: 297,
  paper_height_mm: 420,
  margin_mm: 5,
  gap_mm: 2,
  bleed_mm: 0,
  marks: "corners",
  fill: true,
  scale_bar: false,
  cut_plan: false,
});

export const newId = () => crypto.randomUUID().replaceAll("-", "");

/** Local time with offset, such as 2026-12-25T20:00:00+01:00. */
export function timestamp(date = new Date()): string {
  const offset = -date.getTimezoneOffset();
  const local = new Date(date.getTime() + offset * 60_000).toISOString().slice(0, 19);
  const two = (n: number) => String(Math.floor(Math.abs(n))).padStart(2, "0");
  return `${local}${offset < 0 ? "-" : "+"}${two(offset / 60)}:${two(offset % 60)}`;
}

export const needsReview = (page: ScanPage) =>
  !page.frames.length || page.frames.some((frame) => !frame.certain);
