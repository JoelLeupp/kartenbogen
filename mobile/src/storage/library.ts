/**
 * The library folder: cards, scans and settings as plain files. It has the
 * same structure as in the desktop app, see storage/library.py.
 */

import { CUSTOM_FOLDER, defaultCardFormats, findFormat } from "../core/formats";
import {
  type Card, type CardFormat, type CardSource, defaultSheet, type LibraryData, newId,
  type Scan, SCHEMA_VERSION, type Size, timestamp,
} from "../core/models";
import { type Files, sha256, slugify } from "./files";

const LIBRARY_FILE = "library.json";
export const ORIGINALS = "originale";
export const SHEETS = "druckbogen";
const TRASH = "papierkorb";
const THUMBNAILS = ".vorschau";
const NOT_CARD_FOLDERS = ["eingang", ORIGINALS, SHEETS, TRASH, THUMBNAILS];

const compare = (a: string, b: string) => {
  const [x, y] = [a.toLowerCase(), b.toLowerCase()];
  return x < y ? -1 : x > y ? 1 : 0;
};
const encode = (value: unknown) =>
  new TextEncoder().encode(`${JSON.stringify(value, null, 2)}\n`);
const cleanName = (name: string) => name.trim().split(/\s+/).join(" ");
const sidecar = (path: string) => path.replace(/\.[^.]+$/, ".json");

export class Library {
  readonly cards = new Map<string, Card>();
  readonly scans = new Map<string, Scan>();
  unreadable = 0;
  private readonly folders = new Map<string, string>();

  private constructor(
    readonly files: Files,
    public data: LibraryData,
  ) {}

  static async open(files: Files): Promise<Library> {
    const known = (await files.list("")).some((entry) => entry.name === LIBRARY_FILE);
    const library = new Library(files, {
      schema_version: SCHEMA_VERSION,
      card_formats: defaultCardFormats(),
      labels: [],
      sheet: defaultSheet(),
      crop_inset_mm: 0.5,
    });
    if (known) {
      const stored = await library.readJson<LibraryData>(LIBRARY_FILE);
      library.data = { ...library.data, ...stored, sheet: { ...defaultSheet(), ...stored.sheet } };
    } else await library.saveData();
    await library.load();
    return library;
  }

  private async load(): Promise<void> {
    await this.eachJson(ORIGINALS, async (path) => {
      const scan = await this.readJson<Scan>(path);
      if (!scan.id || !Array.isArray(scan.pages)) throw new Error("not a scan");
      this.scans.set(scan.id, scan);
    });
    for (const { name, folder } of await this.files.list("")) {
      if (!folder || NOT_CARD_FOLDERS.includes(name)) continue;
      const images = new Set((await this.files.list(name)).map((entry) => entry.name));
      await this.eachJson(name, async (path) => {
        const card = await this.readJson<Card>(path);
        if (!card.id || !images.has(card.image)) throw new Error("image is missing");
        this.cards.set(card.id, card);
        this.folders.set(card.id, name);
      });
    }
    const used = [...this.cards.values()].flatMap((card) => card.labels);
    this.data.labels = [...new Set([...this.data.labels, ...used])].sort(compare);
  }

  private async eachJson(folder: string, action: (path: string) => Promise<void>): Promise<void> {
    for (const { name } of await this.files.list(folder)) {
      if (!name.endsWith(".json")) continue;
      try {
        await action(`${folder}/${name}`);
      } catch (error) {
        console.warn("Skipped", folder, name, error);
        this.unreadable++;
      }
    }
  }

  private async readJson<T>(path: string): Promise<T> {
    return JSON.parse(new TextDecoder().decode(await this.files.read(path)));
  }

  private async freePath(folder: string, stem: string, suffix: string): Promise<string> {
    const taken = new Set((await this.files.list(folder)).map((entry) => entry.name));
    for (let number = 1; ; number++) {
      const name = number === 1 ? stem : `${stem}-${number}`;
      if (!taken.has(name + suffix) && !taken.has(`${name}.json`)) return `${folder}/${name}${suffix}`;
    }
  }

  // Settings ------------------------------------------------------------------

  saveData = () => this.files.write(LIBRARY_FILE, encode(this.data));

  formatById = (id: string) => this.data.card_formats.find((format) => format.id === id);

  /** Return the format with this size and create it if needed. */
  async ensureFormat(width: number, height: number, name: string): Promise<CardFormat> {
    const found = findFormat(this.data.card_formats, width, height);
    if (found) return found;
    const created = {
      id: newId(),
      name,
      width_mm: Math.max(width, height),
      height_mm: Math.min(width, height),
      folder: CUSTOM_FOLDER,
    };
    this.data.card_formats = [...this.data.card_formats, created];
    await this.saveData();
    return created;
  }

  // Scans ---------------------------------------------------------------------

  scanPath = (scan: Scan) => `${ORIGINALS}/${scan.file}`;

  /** Copy a file into the library. Returns the scan and whether it is new. */
  async addOriginal(fileName: string, data: Uint8Array<ArrayBuffer>): Promise<[Scan, boolean]> {
    const digest = await sha256(data);
    const known = [...this.scans.values()].find((scan) => scan.sha256 === digest);
    if (known) return [known, false];
    const dot = fileName.lastIndexOf(".");
    const stem = dot > 0 ? fileName.slice(0, dot) : fileName;
    const suffix = dot > 0 ? fileName.slice(dot).toLowerCase() : "";
    const path = await this.freePath(ORIGINALS, slugify(stem, "scan"), suffix);
    await this.files.write(path, data);
    const scan: Scan = {
      schema_version: SCHEMA_VERSION,
      id: newId(),
      file: path.slice(ORIGINALS.length + 1),
      name: stem,
      sha256: digest,
      added: timestamp(),
      pages: [],
    };
    return [scan, true];
  }

  /** Remove the copy of a scan that turned out to be unreadable. */
  async discardOriginal(scan: Scan): Promise<void> {
    if (!this.scans.has(scan.id)) await this.files.remove(this.scanPath(scan));
  }

  async saveScan(scan: Scan): Promise<void> {
    await this.files.write(sidecar(this.scanPath(scan)), encode(scan));
    this.scans.set(scan.id, scan);
  }

  scansSorted = () => [...this.scans.values()].sort((a, b) => compare(a.added, b.added));

  pagePicture = (scan: Scan, index: number) => `${THUMBNAILS}/scan-${scan.id}-${index}.jpg`;

  // Cards ---------------------------------------------------------------------

  imagePath = (card: Card) => `${this.folders.get(card.id)}/${card.image}`;
  thumbnailPath = (card: Card) => `${THUMBNAILS}/${card.id}.jpg`;

  cardsSorted = () =>
    [...this.cards.values()].sort(
      (a, b) => Date.parse(a.created) - Date.parse(b.created) || compare(a.title, b.title),
    );

  private nextTitle(base: string): string {
    const titles = new Set([...this.cards.values()].map((card) => card.title));
    let number = 1;
    while (titles.has(`${base} ${number}`)) number++;
    return `${base} ${number}`;
  }

  async addCard(
    png: Uint8Array,
    thumbnail: Uint8Array,
    format: CardFormat,
    size: Size,
    dpi: number,
    source: CardSource,
  ): Promise<Card> {
    const title = this.nextTitle(format.name);
    const folder = slugify(format.folder, CUSTOM_FOLDER);
    const path = await this.freePath(folder, slugify(title), ".png");
    const card: Card = {
      schema_version: SCHEMA_VERSION,
      id: newId(),
      title,
      image: path.slice(folder.length + 1),
      format_id: format.id,
      size_mm: size,
      labels: [],
      source,
      dpi: Math.round(dpi * 10) / 10,
      created: timestamp(),
    };
    await this.files.write(path, png);
    await this.files.write(this.thumbnailPath(card), thumbnail);
    await this.files.write(sidecar(path), encode(card));
    this.folders.set(card.id, folder);
    this.cards.set(card.id, card);
    return card;
  }

  /** Store a new picture for a card that exists. Title and labels stay. */
  async replaceImage(
    card: Card,
    png: Uint8Array,
    thumbnail: Uint8Array,
    changes: Pick<Card, "format_id" | "size_mm" | "dpi">,
  ): Promise<Card> {
    await this.files.write(this.imagePath(card), png);
    await this.files.write(this.thumbnailPath(card), thumbnail);
    return this.updateCard(card, { ...changes, dpi: Math.round(changes.dpi * 10) / 10 });
  }

  async updateCard(card: Card, changes: Partial<Card>): Promise<Card> {
    const changed = { ...card, ...changes };
    await this.files.write(sidecar(this.imagePath(card)), encode(changed));
    this.cards.set(card.id, changed);
    return changed;
  }

  /** Move a card into the trash folder of the library. */
  async deleteCard(card: Card): Promise<void> {
    const image = this.imagePath(card);
    const target = await this.freePath(TRASH, card.image.replace(/\.[^.]+$/, ""), ".png");
    await this.files.write(
      sidecar(target),
      encode({ ...card, image: target.slice(TRASH.length + 1) }),
    );
    await this.files.move(image, target);
    await this.files.remove(sidecar(image));
    await this.files.remove(this.thumbnailPath(card));
    this.cards.delete(card.id);
    this.folders.delete(card.id);
    for (const scan of this.scans.values()) {
      const linked = scan.pages.flatMap((page) => page.frames).filter((f) => f.card_id === card.id);
      for (const frame of linked) frame.card_id = null;
      if (linked.length) await this.saveScan(scan);
    }
  }

  // Labels --------------------------------------------------------------------

  /** Create a label, or return the existing one that differs only in case. */
  async addLabel(name: string): Promise<string | null> {
    const label = cleanName(name);
    if (!label) return null;
    const known = this.data.labels.find((other) => compare(other, label) === 0);
    if (known) return known;
    this.data.labels = [...this.data.labels, label].sort(compare);
    await this.saveData();
    return label;
  }

  async setLabel(cards: Card[], label: string, present: boolean): Promise<void> {
    for (const card of cards) {
      if (card.labels.includes(label) === present) continue;
      const labels = present
        ? [...card.labels, label].sort(compare)
        : card.labels.filter((item) => item !== label);
      await this.updateCard(card, { labels });
    }
  }

  /** Rename a label on all cards. Merges it if the new name exists. */
  async renameLabel(old: string, name: string): Promise<string> {
    const wanted = cleanName(name);
    if (!wanted || wanted === old) return old;
    const others = this.data.labels.filter((label) => label !== old);
    const target = others.find((label) => compare(label, wanted) === 0) ?? wanted;
    for (const card of this.cards.values()) {
      if (!card.labels.includes(old)) continue;
      const labels = new Set([...card.labels.filter((label) => label !== old), target]);
      await this.updateCard(card, { labels: [...labels].sort(compare) });
    }
    this.data.labels = [...new Set([...others, target])].sort(compare);
    await this.saveData();
    return target;
  }

  async deleteLabel(label: string): Promise<void> {
    await this.setLabel([...this.cards.values()], label, false);
    this.data.labels = this.data.labels.filter((item) => item !== label);
    await this.saveData();
  }
}
