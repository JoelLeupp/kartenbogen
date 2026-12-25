/** Read pages of scanned files. Runs in the page, because pdf.js draws there. */

import type { PDFDocumentProxy } from "pdfjs-dist";
import * as pdfjs from "pdfjs-dist/legacy/build/pdf.mjs";
import PdfWorker from "pdfjs-dist/legacy/build/pdf.worker.mjs?worker";
import { PT_PER_INCH } from "../core/units";
import { FALLBACK_DPI, guessDpi, type Pixels } from "./page";

const MAX_PIXELS = 50_000_000; // more does not fit into the memory of many phones

export interface OpenScan {
  pageCount: number;
  loadPage(index: number): Promise<{ pixels: Pixels; dpi: number }>;
  close(): Promise<void>;
}

let worker: pdfjs.PDFWorker | undefined;

export async function openScan(name: string, data: Uint8Array<ArrayBuffer>): Promise<OpenScan> {
  const isPdf = String.fromCharCode(...data.subarray(0, 1024)).includes("%PDF-");
  if (!isPdf) return openImage(name, data);
  worker ??= new pdfjs.PDFWorker({ port: new PdfWorker() as unknown as null });
  const task = pdfjs.getDocument({
    data: data.slice(), // pdf.js takes the memory over
    worker,
    wasmUrl: new URL("pdfjs/", window.document.baseURI).href,
  });
  const document = await task.promise;
  return {
    pageCount: document.numPages,
    loadPage: (index) => renderPage(document as unknown as PDFDocumentProxy, index),
    close: () => task.destroy(),
  };
}

async function openImage(name: string, data: Uint8Array<ArrayBuffer>): Promise<OpenScan> {
  // The browser applies the EXIF rotation and converts to sRGB.
  const bitmap = await createImageBitmap(new Blob([data])).catch(() => {
    throw new Error(`not an image: ${name}`);
  });
  return {
    pageCount: 1,
    loadPage: async () => {
      const factor = shrink(bitmap.width, bitmap.height);
      const pixels = draw(
        Math.round(bitmap.width * factor),
        Math.round(bitmap.height * factor),
        (context, width, height) => context.drawImage(bitmap, 0, 0, width, height),
      );
      const dpi = guessDpi(bitmap.width, bitmap.height, statedDpi(data));
      return { pixels, dpi: dpi * factor };
    },
    close: async () => bitmap.close(),
  };
}

/** Render a page so that a scan inside it keeps its original pixels. */
async function renderPage(document: PDFDocumentProxy, index: number) {
  const page = await document.getPage(index + 1);
  const { width, height } = page.getViewport({ scale: 1 });
  const { fnArray, argsArray } = await page.getOperatorList();
  const images = fnArray.flatMap((fn, i) =>
    fn === pdfjs.OPS.paintImageXObject ? [argsArray[i] as [string, number, number]] : [],
  );
  let scale = FALLBACK_DPI / PT_PER_INCH;
  if (images.length === 1) {
    const [, imageWidth, imageHeight] = images[0];
    const long = Math.max(imageWidth, imageHeight) / Math.max(width, height);
    const short = Math.min(imageWidth, imageHeight) / Math.min(width, height);
    if (Math.abs(long / short - 1) < 0.03) scale = long;
  }
  const dpi = guessDpi(Math.round(width * scale), Math.round(height * scale), scale * PT_PER_INCH);
  const factor = shrink(width * scale, height * scale);
  const viewport = page.getViewport({ scale: scale * factor });
  const canvas = window.document.createElement("canvas");
  canvas.width = Math.round(viewport.width);
  canvas.height = Math.round(viewport.height);
  const context = canvas.getContext("2d", { willReadFrequently: true })!;
  await page.render({ canvas, canvasContext: context, viewport }).promise;
  const pixels = context.getImageData(0, 0, canvas.width, canvas.height);
  canvas.width = canvas.height = 0; // frees the memory at once
  page.cleanup();
  return { pixels: pixels as Pixels, dpi: dpi * factor };
}

const shrink = (width: number, height: number) =>
  Math.min(1, Math.sqrt(MAX_PIXELS / (width * height)));

function draw(
  width: number,
  height: number,
  paint: (context: CanvasRenderingContext2D, width: number, height: number) => void,
): Pixels {
  const canvas = window.document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d", { willReadFrequently: true })!;
  context.fillStyle = "white";
  context.fillRect(0, 0, width, height);
  context.imageSmoothingQuality = "high";
  paint(context, width, height);
  const pixels = context.getImageData(0, 0, width, height);
  canvas.width = canvas.height = 0;
  return pixels as Pixels;
}

/** Resolution written in a JPEG (JFIF) or PNG file. */
export function statedDpi(data: Uint8Array): number | null {
  const view = new DataView(data.buffer, data.byteOffset, data.byteLength);
  const text = (at: number, length: number) => String.fromCharCode(...data.subarray(at, at + length));
  if (text(1, 3) === "PNG") {
    for (let at = 8; at + 12 <= data.length; at += view.getUint32(at) + 12) {
      if (text(at + 4, 4) === "pHYs") return view.getUint32(at + 8) * 0.0254;
      if (text(at + 4, 4) === "IDAT") return null;
    }
  } else if (text(6, 4) === "JFIF" && data.length > 18) {
    const density = view.getUint16(14);
    if (data[13] === 1) return density;
    if (data[13] === 2) return density * 2.54;
  }
  return null;
}
