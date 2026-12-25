/** Steps that connect storage and image processing. */

import { background } from "./background";
import { cardSizeMm, effectiveDpi } from "./core/geometry";
import type { Card, Scan, ScanPage } from "./core/models";
import { openScan } from "./imaging/load";
import type { Library } from "./storage/library";
import { T } from "./ui/texts";

export interface LoadedPage {
  bitmap: ImageBitmap; // for the screen
  dpi: number;
}

const SCREEN_SIDE = 2400;

/**
 * Copy a scan into the library and suggest frames on every page. Returns the
 * scan and false if it was already there.
 */
export async function importScan(
  library: Library,
  name: string,
  data: Uint8Array<ArrayBuffer>,
): Promise<[Scan, boolean]> {
  const opened = await openScan(name, data); // fails before anything is stored
  try {
    const [scan, isNew] = await library.addOriginal(name, data);
    if (!isNew) return [scan, false];
    try {
      for (let index = 0; index < opened.pageCount; index++) {
        const { pixels, dpi: guessed } = await opened.loadPage(index);
        const { width, height } = pixels;
        await background.setPage({ data: pixels.data, width, height });
        const { frames, dpi } = await background.analyse(guessed, library.data.card_formats);
        const picture = await background.pagePicture(240);
        await library.files.write(library.pagePicture(scan, index), picture);
        scan.pages.push({ index, width_px: width, height_px: height, dpi, status: "new", frames });
      }
    } catch (error) {
      await library.discardOriginal(scan);
      throw error;
    }
    await library.saveScan(scan);
    return [scan, true];
  } finally {
    await opened.close();
  }
}

/** Load a page into the worker and return a picture for the screen. */
export async function loadPage(
  library: Library,
  scan: Scan,
  page: ScanPage,
): Promise<ImageBitmap> {
  const opened = await openScan(scan.file, await library.files.read(library.scanPath(scan)));
  try {
    const { pixels } = await opened.loadPage(page.index);
    const { data, width, height } = pixels;
    const factor = Math.min(1, SCREEN_SIDE / Math.max(width, height));
    const bitmap = await createImageBitmap(new ImageData(data, width, height), {
      resizeWidth: Math.round(width * factor),
      resizeHeight: Math.round(height * factor),
      resizeQuality: "high",
    });
    await background.setPage({ data, width, height });
    return bitmap;
  } finally {
    await opened.close();
  }
}

/**
 * Cut out all frames of the page that is loaded in the worker. Cards that were
 * saved before are replaced.
 */
export async function savePage(library: Library, scan: Scan, page: ScanPage): Promise<Card[]> {
  const cards: Card[] = [];
  for (const frame of page.frames) {
    const { png, thumbnail } = await background.crop(frame, library.data.crop_inset_mm);
    const size = cardSizeMm(frame);
    const format =
      library.formatById(frame.format_id) ?? (await library.ensureFormat(...size, T.customFormat));
    const dpi = effectiveDpi(frame);
    const known = library.cards.get(frame.card_id ?? "");
    if (known) {
      const changes = { format_id: format.id, size_mm: size, dpi };
      cards.push(await library.replaceImage(known, png, thumbnail, changes));
    } else {
      const source = { scan_id: scan.id, file: scan.file, page: page.index + 1, frame_id: frame.id };
      const card = await library.addCard(png, thumbnail, format, size, dpi, source);
      frame.card_id = card.id;
      cards.push(card);
    }
    frame.certain = true;
    // Saved after every card, so an interruption never creates a card twice.
    await library.saveScan(scan);
  }
  page.status = "done";
  await library.saveScan(scan);
  return cards;
}

export async function turnCard(library: Library, card: Card, quarterTurns: number): Promise<void> {
  const original = await library.files.read(library.imagePath(card));
  const { png, thumbnail } = await background.turn(original, quarterTurns, card.dpi);
  const [width, height] = card.size_mm;
  await library.replaceImage(card, png, thumbnail, {
    format_id: card.format_id,
    size_mm: quarterTurns % 2 ? [height, width] : [width, height],
    dpi: card.dpi,
  });
  const scan = library.scans.get(card.source?.scan_id ?? "");
  const frame = scan?.pages.flatMap((page) => page.frames).find((f) => f.card_id === card.id);
  if (scan && frame) {
    frame.quarter_turns = (((frame.quarter_turns + quarterTurns) % 4) + 4) % 4;
    await library.saveScan(scan);
  }
}
