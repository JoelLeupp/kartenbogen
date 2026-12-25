/** Functions of the Android app around this page. Missing in a normal browser. */

interface Host {
  list(folder: string): string;
  beginWrite(path: string): number;
  append(id: number, base64: string): void;
  finishWrite(id: number): void;
  cancelWrite(id: number): void;
  move(from: string, to: string): void;
  remove(path: string): void;
  /** Let the person choose where to save a file of the library. */
  saveAs(path: string, name: string): void;
  share(paths: string): void;
  print(path: string, name: string): void;
  saveBackup(name: string): void;
  /** Files that other apps shared with this one, as JSON. */
  takeShared(): string;
}

export type HostEvent =
  | { type: "saved"; name: string }
  | { type: "failed"; message: string }
  | { type: "shared" };

declare global {
  interface Window {
    KartenbogenHost?: Host;
    /** Called by the Android app. */
    kartenbogenEvent?: (event: HostEvent) => void;
    /** Returns whether the page used the back button. */
    kartenbogenBack?: () => boolean;
  }
}

export const host = typeof window === "undefined" ? undefined : window.KartenbogenHost;
