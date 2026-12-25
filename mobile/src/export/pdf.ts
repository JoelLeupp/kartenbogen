/** Print-ready PDF in exact size, and a plan with numbered cuts. */

import { degrees, grayscale, PDFDocument, type PDFFont, type PDFPage, rgb, StandardFonts } from "pdf-lib";
import type { SheetSettings, Size } from "../core/models";
import { mmToPt } from "../core/units";
import { cutLines, type MarkLine, markLines } from "../layout/marks";
import type { Cut, SheetLayout } from "../layout/pack";

const MARK_WIDTH_PT = 0.35;
const SCALE_BAR_MM = 100;
const BLACK = grayscale(0);

export interface CardPicture {
  jpeg: Uint8Array; // with bleed
  sizeMm: Size; // without bleed
}

async function newDocument(title: string): Promise<PDFDocument> {
  const document = await PDFDocument.create();
  document.setTitle(title);
  document.setCreator("kartenbogen");
  return document;
}

export async function sheetsPdf(
  sheets: SheetLayout[],
  picture: (key: string) => Promise<CardPicture>,
  settings: SheetSettings,
  title: string,
): Promise<Uint8Array> {
  const document = await newDocument(title);
  const font = await document.embedFont(StandardFonts.Helvetica);
  const images = new Map<string, { image: Awaited<ReturnType<PDFDocument["embedJpg"]>>; size: Size }>();
  for (const sheet of sheets) {
    const height = mmToPt(sheet.paperHeight);
    const page = document.addPage([mmToPt(sheet.paperWidth), height]);
    for (const { key, rect } of sheet.placements) {
      let entry = images.get(key);
      if (!entry) {
        const { jpeg, sizeMm } = await picture(key);
        entry = { image: await document.embedJpg(jpeg), size: sizeMm };
        images.set(key, entry);
      }
      const [w, h] = entry.size.map((side) => mmToPt(side + 2 * sheet.bleed));
      const x = mmToPt(rect.x + rect.width / 2);
      const y = height - mmToPt(rect.y + rect.height / 2);
      const turned = rect.width > rect.height !== entry.size[0] > entry.size[1];
      page.drawImage(entry.image, {
        x: turned ? x + h / 2 : x - w / 2,
        y: turned ? y - w / 2 : y - h / 2,
        width: w,
        height: h,
        rotate: degrees(turned ? 90 : 0),
      });
    }
    for (const line of markLines(sheet, settings.marks)) {
      drawLine(page, line, settings.marks === "dashed" ? [4, 3] : undefined);
    }
    if (settings.scale_bar) drawScaleBar(page, sheet, font);
  }
  return document.save();
}

function drawLine(page: PDFPage, [x1, y1, x2, y2]: MarkLine, dashArray?: number[]): void {
  const height = page.getHeight();
  page.drawLine({
    start: { x: mmToPt(x1), y: height - mmToPt(y1) },
    end: { x: mmToPt(x2), y: height - mmToPt(y2) },
    thickness: MARK_WIDTH_PT,
    color: BLACK,
    dashArray,
  });
}

/** A bar at the bottom edge to check that nothing was scaled while printing. */
function drawScaleBar(page: PDFPage, sheet: SheetLayout, font: PDFFont): void {
  const length = sheet.paperWidth > SCALE_BAR_MM + 30 ? SCALE_BAR_MM : 20;
  const start = (sheet.paperWidth - length) / 2;
  const y = sheet.paperHeight - 2.2;
  drawLine(page, [start, y, start + length, y]);
  for (const x of [start, start + length]) drawLine(page, [x, y - 0.7, x, y + 0.7]);
  const at = { x: mmToPt(start + length) + 4, y: mmToPt(2.2) - 1.8 };
  page.drawText(`${length} mm`, { ...at, size: 5, font, color: BLACK });
}

/** One A4 page per sheet: outlines, numbered cuts and a list of positions. */
export async function cutPlanPdf(
  sheets: SheetLayout[],
  titles: Map<string, string>,
  texts: {
    title: string;
    page: (index: number, total: number) => string;
    cut: (index: number, cut: Cut) => string;
  },
): Promise<Uint8Array> {
  const document = await newDocument(texts.title);
  const font = await document.embedFont(StandardFonts.Helvetica);
  const bold = await document.embedFont(StandardFonts.HelveticaBold);
  const [pageW, pageH] = [mmToPt(210), mmToPt(297)];
  const [side, top] = [50, pageH - 50];
  sheets.forEach((sheet, index) => {
    const page = document.addPage([pageW, pageH]);
    page.drawText(texts.page(index + 1, sheets.length), { x: side, y: top, size: 15, font: bold });
    const rows = Math.ceil(sheet.cuts.length / 3);
    const rowHeight = Math.min(13, 330 / Math.max(rows, 1));
    const roomW = pageW - 2 * side;
    const roomH = top - 45 - rows * rowHeight - 60;
    const scale = Math.min(roomW / sheet.paperWidth, roomH / sheet.paperHeight);
    const left = (pageW - sheet.paperWidth * scale) / 2;
    const upper = top - 35;
    const at = (x: number, y: number) => ({ x: left + x * scale, y: upper - y * scale });
    drawOutline(page, sheet, titles, at, scale, font);
    drawCuts(page, sheet, at, bold);
    const start = upper - sheet.paperHeight * scale - 30;
    sheet.cuts.forEach((cut, i) => {
      const x = side + Math.floor(i / rows) * (roomW / 3);
      const size = Math.min(8.5, rowHeight * 0.75);
      page.drawText(texts.cut(i + 1, cut), { x, y: start - (i % rows) * rowHeight, size, font });
    });
  });
  return document.save();
}

type Place = (x: number, y: number) => { x: number; y: number };

function drawOutline(
  page: PDFPage,
  sheet: SheetLayout,
  titles: Map<string, string>,
  at: Place,
  scale: number,
  font: PDFFont,
): void {
  page.drawRectangle({
    ...at(0, sheet.paperHeight),
    width: sheet.paperWidth * scale,
    height: sheet.paperHeight * scale,
    borderColor: grayscale(0.6),
    borderWidth: 0.6,
  });
  for (const [x1, y1, x2, y2] of cutLines(sheet)) {
    page.drawLine({ start: at(x1, y1), end: at(x2, y2), thickness: 0.6, color: grayscale(0.75) });
  }
  const known = new Set(font.getCharacterSet());
  for (const { key, rect } of sheet.placements) {
    // The built-in PDF font has no emoji and few foreign letters.
    let text = [...(titles.get(key) ?? "")].filter((c) => known.has(c.codePointAt(0)!)).join("");
    while (text && font.widthOfTextAtSize(text, 6) > rect.width * scale - 6) text = text.slice(0, -1);
    const middle = at(rect.x + rect.width / 2, rect.y + rect.height / 2);
    const x = middle.x - font.widthOfTextAtSize(text, 6) / 2;
    page.drawText(text, { x, y: middle.y - 2, size: 6, font, color: grayscale(0.4) });
  }
}

function drawCuts(page: PDFPage, sheet: SheetLayout, at: Place, font: PDFFont): void {
  const color = rgb(0.78, 0.37, 0.07);
  sheet.cuts.forEach((cut, i) => {
    const point = (along: number) =>
      cut.vertical ? at(cut.position, along) : at(along, cut.position);
    page.drawLine({ start: point(cut.start), end: point(cut.end), thickness: 0.5, color });
    // Neighbouring cuts lie close together: put their numbers at opposite ends.
    const atStart = i % 2 === 0;
    const end = atStart ? cut.start : cut.end;
    const onEdge = [0, sheet.paperWidth, sheet.paperHeight].includes(end);
    const shift = (onEdge ? 6 : -7) * (atStart ? -1 : 1);
    const center = point(end);
    if (cut.vertical) center.y -= shift;
    else center.x += shift;
    page.drawCircle({ ...center, size: 5, borderColor: color, borderWidth: 0.5, color: grayscale(1) });
    const text = String(i + 1);
    const x = center.x - font.widthOfTextAtSize(text, 5.5) / 2;
    page.drawText(text, { x, y: center.y - 2, size: 5.5, font, color: BLACK });
  });
}
