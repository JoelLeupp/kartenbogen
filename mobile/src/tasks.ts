/** Heavy work. Runs in a worker, so the app stays responsive. */

import { effectiveDpi } from "./core/geometry";
import type { CardFormat, Frame, SheetSettings, Size } from "./core/models";
import { MM_PER_INCH, mmToPx } from "./core/units";
import { type CardPicture, cutPlanPdf, sheetsPdf } from "./export/pdf";
import { cropCard } from "./imaging/crop";
import { detectCards } from "./imaging/detect";
import type { Pixels } from "./imaging/page";
import { withResolution } from "./imaging/png";
import { arrange, type SheetItem, type SheetLayout } from "./layout/pack";
import { cutPlanTexts } from "./ui/texts";

const OTHER_DPI = [300, 600, 400, 200, 150];
const THUMBNAIL_SIDE = 520;

/** The page that is being cropped. Kept here, so it is copied only once. */
let page: Pixels | undefined;

const currentPage = () => {
  if (!page) throw new Error("no page is loaded");
  return page;
};

function canvasOf({ data, width, height }: Pixels): OffscreenCanvas {
  const canvas = new OffscreenCanvas(width, height);
  canvas.getContext("2d")!.putImageData(new ImageData(data, width, height), 0, 0);
  return canvas;
}

async function encode(canvas: OffscreenCanvas, type: string, quality?: number) {
  return new Uint8Array(await (await canvas.convertToBlob({ type, quality })).arrayBuffer());
}

function scaled(source: OffscreenCanvas | ImageBitmap, side: number): OffscreenCanvas {
  const factor = Math.min(1, side / Math.max(source.width, source.height));
  const canvas = new OffscreenCanvas(
    Math.max(1, Math.round(source.width * factor)),
    Math.max(1, Math.round(source.height * factor)),
  );
  const context = canvas.getContext("2d")!;
  context.imageSmoothingQuality = "high";
  context.drawImage(source, 0, 0, canvas.width, canvas.height);
  return canvas;
}

async function encodeCard(canvas: OffscreenCanvas, dpi: number) {
  return {
    png: withResolution(await encode(canvas, "image/png"), dpi),
    thumbnail: await encode(scaled(canvas, THUMBNAIL_SIDE), "image/jpeg", 0.88),
  };
}

/** Read a card. The bleed is the mirrored edge of the picture. */
async function withBleed(png: Uint8Array<ArrayBuffer>, sizeMm: Size, bleed: number): Promise<CardPicture> {
  const image = await createImageBitmap(new Blob([png]));
  const { width, height } = image;
  const across = Math.round(mmToPx(bleed, (width / sizeMm[0]) * MM_PER_INCH));
  const down = Math.round(mmToPx(bleed, (height / sizeMm[1]) * MM_PER_INCH));
  const canvas = new OffscreenCanvas(width + 2 * across, height + 2 * down);
  const context = canvas.getContext("2d")!;
  for (const [fx, x] of [[-1, across], [-1, 2 * width + across], [1, across]]) {
    for (const [fy, y] of [[-1, down], [-1, 2 * height + down], [1, down]]) {
      if (!bleed && (fx < 0 || fy < 0)) continue;
      context.setTransform(fx, 0, 0, fy, x, y);
      context.drawImage(image, 0, 0);
    }
  }
  image.close();
  return { jpeg: await encode(canvas, "image/jpeg", 1), sizeMm };
}

export const tasks = {
  setPage(pixels: Pixels): void {
    page = pixels;
  },

  /** Small picture of the loaded page. */
  async pagePicture(side: number) {
    return encode(scaled(canvasOf(currentPage()), side), "image/jpeg", 0.85);
  },

  /** Suggest frames. Tries other resolutions if nothing fits. */
  async analyse(dpi: number, formats: CardFormat[]): Promise<{ frames: Frame[]; dpi: number }> {
    const frames = detectCards(currentPage(), dpi, formats);
    if (frames.length) return { frames, dpi };
    for (const other of OTHER_DPI) {
      if (Math.abs(other - dpi) < 1) continue;
      const found = detectCards(currentPage(), other, formats);
      if (found.some((frame) => frame.certain)) {
        return { frames: found.map((frame) => ({ ...frame, certain: false })), dpi: other };
      }
    }
    return { frames, dpi };
  },

  async crop(frame: Frame, insetMm: number) {
    return encodeCard(canvasOf(cropCard(currentPage(), frame, insetMm)), effectiveDpi(frame));
  },

  /** Turn a saved card clockwise by quarter turns, without loss. */
  async turn(png: Uint8Array<ArrayBuffer>, quarterTurns: number, dpi: number) {
    const image = await createImageBitmap(new Blob([png]));
    const { width: w, height: h } = image;
    const turns = ((quarterTurns % 4) + 4) % 4;
    const canvas = turns % 2 ? new OffscreenCanvas(h, w) : new OffscreenCanvas(w, h);
    const context = canvas.getContext("2d")!;
    context.imageSmoothingEnabled = false;
    const matrix = [[1, 0, 0, 1, 0, 0], [0, 1, -1, 0, h, 0], [-1, 0, 0, -1, w, h], [0, -1, 1, 0, 0, w]];
    const [a, b, c, d, e, f] = matrix[turns];
    context.setTransform(a, b, c, d, e, f);
    context.drawImage(image, 0, 0);
    image.close();
    return encodeCard(canvas, dpi);
  },

  async arrange(items: SheetItem[], settings: SheetSettings) {
    return arrange(items, settings);
  },

  async sheetsPdf(
    sheets: SheetLayout[],
    cards: Map<string, { png: Uint8Array<ArrayBuffer>; sizeMm: Size }>,
    settings: SheetSettings,
    title: string,
  ) {
    const picture = (key: string) => {
      const { png, sizeMm } = cards.get(key)!;
      return withBleed(png, sizeMm, settings.bleed_mm);
    };
    return sheetsPdf(sheets, picture, settings, title);
  },

  async cutPlanPdf(sheets: SheetLayout[], titles: Map<string, string>) {
    return cutPlanPdf(sheets, titles, cutPlanTexts);
  },
};

export type Tasks = typeof tasks;
