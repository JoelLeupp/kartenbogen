/**
 * Place cards on sheets so that a guillotine cutter can separate them. Same
 * method as layout/pack.py.
 *
 * Every cut runs straight through the sheet or through a piece that was
 * already cut off. The search is exact for the usual numbers of card sizes:
 * for each piece of paper it keeps all useful combinations of card counts.
 */

import type { SheetSettings } from "../core/models";

const UNIT = 100; // the search uses whole hundredths of a millimetre
const MAX_PATTERNS = 60;
const MAX_FRONT = 24;
const COARSE_PATTERNS = 12;
const COARSE_FRONT = 6;
const TIME_LIMIT_MS = 1000;
const MAX_SHEETS = 100;
export const EPS = 1e-6;

/** A card to place. `count` is ignored when the sheet is filled. */
export interface SheetItem {
  key: string;
  width: number;
  height: number;
  count: number;
}

export interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

export const right = (r: Rect) => r.x + r.width;
export const bottom = (r: Rect) => r.y + r.height;
export const grown = (r: Rect, by: number): Rect => ({
  x: r.x - by,
  y: r.y - by,
  width: r.width + 2 * by,
  height: r.height + 2 * by,
});

export interface Placement {
  key: string;
  rect: Rect; // finished card, without bleed
}

/** A straight cut at x (vertical) or y (horizontal) = position. */
export interface Cut {
  vertical: boolean;
  position: number;
  start: number;
  end: number;
}

export interface SheetLayout {
  paperWidth: number;
  paperHeight: number;
  bleed: number;
  placements: Placement[];
  cuts: Cut[];
}

export interface LayoutResult {
  sheets: SheetLayout[];
  tooLarge: string[];
}

export function usedShare(sheet: SheetLayout): number {
  const area = sheet.placements.reduce((sum, p) => sum + p.rect.width * p.rect.height, 0);
  return area / (sheet.paperWidth * sheet.paperHeight);
}

export function countCards(sheets: SheetLayout[]): Map<string, number> {
  const counts = new Map<string, number>();
  for (const { key } of sheets.flatMap((sheet) => sheet.placements)) {
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  return counts;
}

// Search --------------------------------------------------------------------

type Counts = number[];
type Slot = { kind: number; width: number; height: number };
type Split = { vertical: boolean; offset: number; first: Tree; second: Tree };
type Tree = Slot | Split;
type Option = { counts: Counts; tree: Tree | null };

class TimeUp extends Error {}

const covers = (a: Counts, b: Counts) => a.every((n, i) => n >= b[i]);

/** The first item with the highest score. Scores are compared part by part. */
function best<T>(items: T[], score: (item: T) => number[]): T {
  let winner = items[0];
  let top = score(winner);
  for (const item of items.slice(1)) {
    const next = score(item);
    const i = next.findIndex((n, k) => n !== top[k]);
    if (i >= 0 && next[i] > top[i]) [winner, top] = [item, next];
  }
  return winner;
}

/** Finds the combinations of cards that fit into a rectangle. */
class Search {
  private readonly areas: number[];
  private readonly xPatterns: number[];
  private readonly yPatterns: number[];
  private readonly maxPatterns: number;
  private readonly maxFront: number;
  private readonly deadline: number;
  private readonly memo = new Map<string, Option[]>();

  constructor(
    private readonly sizes: number[][],
    width: number,
    height: number,
    coarse = false,
  ) {
    this.maxPatterns = coarse ? COARSE_PATTERNS : MAX_PATTERNS;
    this.maxFront = coarse ? COARSE_FRONT : MAX_FRONT;
    this.deadline = coarse ? Infinity : performance.now() + TIME_LIMIT_MS;
    this.areas = sizes.map(([a, b]) => a * b);
    const sides = [...new Set(sizes.flat())].sort((a, b) => a - b);
    this.xPatterns = this.patterns(sides, width);
    this.yPatterns = this.patterns(sides, height);
  }

  /** Positions that cards can reach when they stand edge to edge. */
  private patterns(sides: number[], limit: number): number[] {
    let sums = new Set([0]);
    for (const side of sides) {
      for (const value of [...sums].sort((a, b) => a - b)) {
        for (let reach = value + side; reach <= limit && !sums.has(reach); reach += side) {
          sums.add(reach);
        }
      }
    }
    if (sums.size > this.maxPatterns) {
      sums = new Set();
      for (const side of sides) for (let at = 0; at <= limit; at += side) sums.add(at);
    }
    const ordered = [...sums].sort((a, b) => a - b);
    if (ordered.length <= this.maxPatterns) return ordered;
    // Single cards and long rows matter most, the middle can be thinned out.
    const step = ordered.length / this.maxPatterns;
    const chosen = new Set([0, ordered[ordered.length - 1], ...sides.filter((s) => s <= limit)]);
    for (let i = 0; i < this.maxPatterns; i++) chosen.add(ordered[Math.floor(i * step)]);
    return [...chosen].sort((a, b) => a - b);
  }

  /** All combinations that are not worse than another one. */
  fronts(wantedWidth: number, wantedHeight: number): Option[] {
    const width = this.xPatterns.findLast((at) => at <= wantedWidth)!;
    const height = this.yPatterns.findLast((at) => at <= wantedHeight)!;
    const key = `${width}/${height}`;
    const known = this.memo.get(key);
    if (known) return known;
    if (performance.now() > this.deadline) throw new TimeUp();

    const zero = this.sizes.map(() => 0);
    const found = new Map<string, Option>([[zero.join(), { counts: zero, tree: null }]]);
    this.sizes.forEach(([a, b], kind) => {
      const counts = this.sizes.map((_, i) => Number(i === kind));
      for (const [w, h] of [[a, b], [b, a]]) {
        if (w <= width && h <= height && !found.has(counts.join())) {
          found.set(counts.join(), { counts, tree: { kind, width: w, height: h } });
        }
      }
    });
    if (found.size > 1) {
      for (const vertical of [true, false]) {
        const length = vertical ? width : height;
        for (const offset of (vertical ? this.xPatterns : this.yPatterns).slice(1)) {
          if (offset > Math.floor(length / 2)) break;
          const [first, second] = vertical
            ? [this.fronts(offset, height), this.fronts(width - offset, height)]
            : [this.fronts(width, offset), this.fronts(width, height - offset)];
          combine(found, first, second, vertical, offset);
        }
      }
    }
    const result = this.reduce([...found.values()]);
    this.memo.set(key, result);
    return result;
  }

  area(counts: Counts): number {
    return counts.reduce((sum, n, i) => sum + n * this.areas[i], 0);
  }

  private reduce(found: Option[]): Option[] {
    const ranked = found
      .map((option) => ({ option, area: this.area(option.counts) }))
      .sort((a, b) => b.area - a.area);
    const kept: Option[] = [];
    for (const { option } of ranked) {
      if (!kept.some((other) => covers(other.counts, option.counts))) kept.push(option);
    }
    if (kept.length <= this.maxFront) return kept;
    // Keep dense combinations and also those with many different cards.
    const half = Math.floor(this.maxFront / 2);
    const kinds = (option: Option) => option.counts.filter(Boolean).length;
    const mixed = kept.slice(half).sort((a, b) => kinds(b) - kinds(a));
    return [...kept.slice(0, half), ...mixed.slice(0, half)];
  }
}

function combine(
  found: Map<string, Option>,
  first: Option[],
  second: Option[],
  vertical: boolean,
  offset: number,
): void {
  for (const a of first) {
    for (const b of second) {
      const counts = a.counts.map((n, i) => n + b.counts[i]);
      const key = counts.join();
      if (found.has(key)) continue;
      const tree =
        a.tree && b.tree
          ? { vertical, offset, first: a.tree, second: b.tree }
          : (a.tree ?? b.tree); // nothing on one side: keep the other tree
      found.set(key, { counts, tree });
    }
  }
}

// Result ----------------------------------------------------------------------

/** Tree with positions in mm. Empty slots are already removed. */
interface Placed {
  box: Rect;
  placement?: Placement;
  vertical?: boolean;
  children?: [Placed, Placed];
}

function build(
  tree: Tree,
  keys: string[][],
  spacing: number,
  dx: number,
  dy: number,
  x = 0,
  y = 0,
): Placed | null {
  if ("kind" in tree) {
    const key = keys[tree.kind].shift();
    if (key === undefined) return null;
    const rect = {
      x: x / UNIT + dx,
      y: y / UNIT + dy,
      width: tree.width / UNIT - spacing,
      height: tree.height / UNIT - spacing,
    };
    return { box: rect, placement: { key, rect } };
  }
  const { vertical, offset } = tree;
  const first = build(tree.first, keys, spacing, dx, dy, x, y);
  const second = build(
    tree.second, keys, spacing, dx, dy, x + (vertical ? offset : 0), y + (vertical ? 0 : offset),
  );
  if (!first || !second) return first ?? second;
  const left = Math.min(first.box.x, second.box.x);
  const top = Math.min(first.box.y, second.box.y);
  const box = {
    x: left,
    y: top,
    width: Math.max(right(first.box), right(second.box)) - left,
    height: Math.max(bottom(first.box), bottom(second.box)) - top,
  };
  return { box, vertical, children: [first, second] };
}

const leaves = (node: Placed): Placement[] =>
  node.placement ? [node.placement] : node.children!.flatMap(leaves);

/** Cuts in working order: trim the piece, then divide it. */
function cutsOf(node: Placed, piece: Rect): Cut[] {
  const { box } = node;
  const cuts: Cut[] = [];
  const add = (vertical: boolean, position: number, start: number, end: number) =>
    cuts.push({ vertical, position, start, end });
  if (box.x - piece.x > EPS) add(true, box.x, piece.y, bottom(piece));
  if (right(piece) - right(box) > EPS) add(true, right(box), piece.y, bottom(piece));
  if (box.y - piece.y > EPS) add(false, box.y, box.x, right(box));
  if (bottom(piece) - bottom(box) > EPS) add(false, bottom(box), box.x, right(box));
  if (node.children) {
    const [first, second] = node.children;
    if (node.vertical) {
      const at = right(first.box);
      add(true, at, box.y, bottom(box));
      cuts.push(...cutsOf(first, { ...box, width: at - box.x }));
      cuts.push(...cutsOf(second, { ...box, x: at, width: right(box) - at }));
    } else {
      const at = bottom(first.box);
      add(false, at, box.x, right(box));
      cuts.push(...cutsOf(first, { ...box, height: at - box.y }));
      cuts.push(...cutsOf(second, { ...box, y: at, height: bottom(box) - at }));
    }
  }
  return cuts;
}

/** Repeat the keys evenly and keep equal cards together. */
function share(keys: string[], slots: number): string[] {
  const each = Math.floor(slots / keys.length);
  const rest = slots % keys.length;
  return keys.flatMap((key, i) => Array<string>(each + Number(i < rest)).fill(key));
}

/**
 * Place cards on as many sheets as needed. When filling, each card is repeated
 * as evenly as possible on one sheet. If the cards need several sheets, each
 * is placed once and only the last sheet is filled up.
 */
export function arrange(items: SheetItem[], settings: SheetSettings): LayoutResult {
  const result: LayoutResult = { sheets: [], tooLarge: [] };
  // With bleed, neighbours need room for the bleed of both cards.
  const spacing = Math.max(settings.gap_mm, 2 * settings.bleed_mm);
  const outer = Math.max(settings.margin_mm, 0) + settings.bleed_mm;
  const width = Math.round((settings.paper_width_mm - 2 * outer + spacing) * UNIT);
  const height = Math.round((settings.paper_height_mm - 2 * outer + spacing) * UNIT);

  const groups = new Map<string, { size: number[]; items: SheetItem[] }>();
  for (const item of items) {
    const sides = [Math.max(item.width, item.height), Math.min(item.width, item.height)];
    const size = sides.map((side) => Math.round((side + spacing) * UNIT));
    if (size[0] > Math.max(width, height) || size[1] > Math.min(width, height)) {
      result.tooLarge.push(item.key);
    } else if (settings.fill || item.count > 0) {
      const group = groups.get(size.join()) ?? { size, items: [] };
      group.items.push(item);
      groups.set(size.join(), group);
    }
  }
  if (!groups.size) return result;

  const sizes = [...groups.values()].map((group) => group.size);
  let search = new Search(sizes, width, height);
  let front: Option[];
  try {
    front = search.fronts(width, height);
  } catch (error) {
    if (!(error instanceof TimeUp)) throw error;
    search = new Search(sizes, width, height, true);
    front = search.fronts(width, height);
  }
  let waiting = [...groups.values()].map((group) =>
    group.items.flatMap((item) => Array<string>(settings.fill ? 1 : item.count).fill(item.key)),
  );

  while (waiting.some((keys) => keys.length) && result.sheets.length < MAX_SHEETS) {
    const needed = waiting.map((keys) => keys.length);
    const full = front.filter((option) => covers(option.counts, needed));
    let chosen: Option;
    let sheetKeys: string[][];
    if (settings.fill && full.length) {
      // First give every card the same number of copies, then use more paper.
      chosen = best(full, ({ counts }) => [
        Math.min(...counts.map((n, i) => (needed[i] ? Math.floor(n / needed[i]) : Infinity))),
        search.area(counts.map((n, i) => (needed[i] ? n : 0))),
      ]);
      sheetKeys = waiting.map((keys, i) => (keys.length ? share(keys, chosen.counts[i]) : []));
      waiting = waiting.map(() => []);
    } else {
      chosen = best(front, ({ counts }) => [
        search.area(counts.map((n, i) => Math.min(n, needed[i]))),
      ]);
      sheetKeys = waiting.map((keys, i) => keys.slice(0, chosen.counts[i]));
      waiting = waiting.map((keys, i) => keys.slice(chosen.counts[i]));
    }
    if (!chosen.tree || sheetKeys.every((keys) => !keys.length)) break;
    result.sheets.push(makeSheet(chosen.tree, sheetKeys, spacing, settings));
  }
  return result;
}

function makeSheet(
  tree: Tree,
  keys: string[][],
  spacing: number,
  settings: SheetSettings,
): SheetLayout {
  const paper = { x: 0, y: 0, width: settings.paper_width_mm, height: settings.paper_height_mm };
  const copy = () => keys.map((list) => [...list]);
  const { box } = build(tree, copy(), spacing, 0, 0)!;
  const dx = (paper.width - box.width) / 2 - box.x;
  const dy = (paper.height - box.height) / 2 - box.y;
  const placed = build(tree, copy(), spacing, dx, dy)!;
  return {
    paperWidth: paper.width,
    paperHeight: paper.height,
    bleed: settings.bleed_mm,
    placements: leaves(placed),
    cuts: cutsOf(placed, paper),
  };
}
