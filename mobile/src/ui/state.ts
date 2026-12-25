/** State that the screens share, and the actions that change it. */

import { createContext } from "preact";
import { useContext } from "preact/hooks";
import type { Card, Frame, Scan, ScanPage } from "../core/models";
import { host } from "../host";
import { importScan } from "../service";
import type { Library } from "../storage/library";
import * as text from "./texts";
import { T } from "./texts";

export type Tab = "cards" | "crop" | "sheet";

export interface Dialog {
  title?: string;
  message?: string;
  /** Asks for a text if present. */
  input?: { value: string; hint?: string };
  confirm: string;
  danger?: boolean;
  onConfirm: (value: string) => void;
}

/** A stack of things that the back button closes. */
const backActions: (() => void)[] = [];

export function onBack(action: () => void): () => void {
  backActions.push(action);
  return () => void backActions.splice(backActions.lastIndexOf(action), 1);
}

if (typeof window !== "undefined") {
  window.kartenbogenBack = () => {
    backActions.at(-1)?.();
    return backActions.length > 0;
  };
}

export class AppState {
  tab: Tab = "cards";
  /** Label shown on the cards screen. Undefined shows all, null those without. */
  filter: string | null | undefined = undefined;
  /** Chosen cards with the number of copies, in the order they were chosen. */
  readonly selection = new Map<string, number>();
  editing: { scan: Scan; page: ScanPage; frameId?: string } | undefined;
  busy: string | undefined;
  toast: string | undefined;
  dialog: Dialog | undefined;
  private toastTimer = 0;

  constructor(
    readonly library: Library,
    readonly refresh: () => void,
  ) {}

  set(changes: Partial<Pick<AppState, "tab" | "filter" | "editing" | "busy" | "dialog">>): void {
    Object.assign(this, changes);
    this.refresh();
  }

  say(message: string): void {
    this.toast = message;
    clearTimeout(this.toastTimer);
    this.toastTimer = window.setTimeout(() => {
      this.toast = undefined;
      this.refresh();
    }, 3000 + message.length * 40);
    this.refresh();
  }

  /** Run an action, cover the screen meanwhile and report errors. */
  async run<R>(busy: string | undefined, action: () => Promise<R>): Promise<R | undefined> {
    if (busy) this.set({ busy });
    try {
      return await action();
    } catch (error) {
      console.error(error);
      this.dialog = {
        title: T.error,
        message: error instanceof Error ? error.message : String(error),
        confirm: T.close,
        onConfirm: () => {},
      };
    } finally {
      if (busy) this.busy = undefined;
      this.refresh();
    }
  }

  toggle(card: Card): void {
    if (!this.selection.delete(card.id)) this.selection.set(card.id, 1);
    this.refresh();
  }

  chosenCards = (): Card[] =>
    [...this.selection.keys()].flatMap((id) => this.library.cards.get(id) ?? []);

  async deleteCards(cards: Card[]): Promise<void> {
    await this.run(undefined, async () => {
      for (const card of cards) {
        await this.library.deleteCard(card);
        this.selection.delete(card.id);
      }
    });
  }

  /** Read scans one after the other and open the crop screen. */
  async addScans(sources: { name: string; read: () => Promise<ArrayBuffer> }[]): Promise<void> {
    if (!sources.length || this.busy) return;
    let [pages, known] = [0, 0];
    const failed: string[] = [];
    for (const [index, source] of sources.entries()) {
      this.set({ busy: text.importing(index + 1, sources.length) });
      try {
        const data = new Uint8Array(await source.read());
        const [scan, isNew] = await importScan(this.library, source.name, data);
        if (isNew) pages += scan.pages.length;
        else known++;
      } catch (error) {
        console.error(source.name, error);
        failed.push(source.name);
      }
    }
    this.set({ busy: undefined, editing: undefined, tab: "crop" });
    this.say(text.importResult(pages, known, failed));
  }

  /** Read files that another app shared with this one. */
  async takeShared(): Promise<void> {
    const shared: { name: string; url: string }[] = JSON.parse(host?.takeShared() ?? "[]");
    await this.addScans(
      shared.map(({ name, url }) => ({
        name,
        read: async () => {
          const response = await fetch(url);
          if (!response.ok) throw new Error(`${name}: ${response.status}`);
          return response.arrayBuffer();
        },
      })),
    );
  }

  cropAgain(card: Card): void {
    const scan = this.library.scans.get(card.source?.scan_id ?? "");
    const owns = (frame: Frame) => frame.card_id === card.id;
    const page = scan?.pages.find((p) => p.frames.some(owns));
    if (scan && page) {
      this.set({ tab: "crop", editing: { scan, page, frameId: page.frames.find(owns)?.id } });
    }
  }
}

export const StateContext = createContext<AppState>(null!);
export const useApp = () => useContext(StateContext);
