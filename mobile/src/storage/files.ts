/**
 * Files of the library folder. Paths are relative, such as `originale/a.json`.
 *
 * In the Android app they are normal files in the private storage of the app.
 * In a browser, used for development and tests, they live in the storage of
 * the page.
 */

import { host } from "../host";

export interface Entry {
  name: string;
  folder: boolean;
}

export interface Files {
  list(folder: string): Promise<Entry[]>;
  read(path: string): Promise<Uint8Array<ArrayBuffer>>;
  /** Write to a temporary file, then replace the target. */
  write(path: string, data: Uint8Array): Promise<void>;
  move(from: string, to: string): Promise<void>;
  remove(path: string): Promise<void>;
  /** Address of a picture. Change the version when its content changes. */
  url(path: string, version: string): Promise<string>;
}

const CHUNK = 3 * 256 * 1024; // a multiple of three needs no padding

export function toBase64(data: Uint8Array): string {
  let text = "";
  for (let at = 0; at < data.length; at += 0x8000) {
    text += String.fromCharCode(...data.subarray(at, at + 0x8000));
  }
  return btoa(text);
}

const hostFiles = (app: NonNullable<typeof host>): Files => {
  const address = (path: string) => `/files/${path.split("/").map(encodeURIComponent).join("/")}`;
  return {
    list: async (folder) => JSON.parse(app.list(folder)),
    read: async (path) => {
      const response = await fetch(address(path), { cache: "no-store" });
      if (!response.ok) throw new Error(`${path}: ${response.status}`);
      return new Uint8Array(await response.arrayBuffer());
    },
    write: async (path, data) => {
      const id = app.beginWrite(path);
      try {
        for (let at = 0; at < data.length; at += CHUNK) {
          app.append(id, toBase64(data.subarray(at, at + CHUNK)));
        }
        app.finishWrite(id);
      } catch (error) {
        app.cancelWrite(id);
        throw error;
      }
    },
    move: async (from, to) => app.move(from, to),
    remove: async (path) => app.remove(path),
    url: async (path, version) => `${address(path)}?v=${encodeURIComponent(version)}`,
  };
};

const browserFiles = (): Files => {
  const urls = new Map<string, string>();
  const root = navigator.storage.getDirectory();
  const folder = async (path: string, create = false) => {
    let current = await root;
    for (const part of path.split("/").filter(Boolean)) {
      current = await current.getDirectoryHandle(part, { create });
    }
    return current;
  };
  const split = (path: string) => {
    const at = path.lastIndexOf("/");
    return [path.slice(0, Math.max(at, 0)), path.slice(at + 1)];
  };
  const files: Files = {
    list: async (path) => {
      const entries: Entry[] = [];
      try {
        for await (const [name, handle] of (await folder(path)).entries()) {
          entries.push({ name, folder: handle.kind === "directory" });
        }
      } catch (error) {
        if ((error as Error).name !== "NotFoundError") throw error;
      }
      return entries;
    },
    read: async (path) => {
      const [parent, name] = split(path);
      const file = await (await (await folder(parent)).getFileHandle(name)).getFile();
      return new Uint8Array(await file.arrayBuffer());
    },
    write: async (path, data) => {
      const [parent, name] = split(path);
      const handle = await (await folder(parent, true)).getFileHandle(name, { create: true });
      const stream = await handle.createWritable(); // replaces the file when closed
      await stream.write(data as Uint8Array<ArrayBuffer>);
      await stream.close();
    },
    move: async (from, to) => {
      await files.write(to, await files.read(from));
      await files.remove(from);
    },
    remove: async (path) => {
      const [parent, name] = split(path);
      try {
        await (await folder(parent)).removeEntry(name);
      } catch (error) {
        if ((error as Error).name !== "NotFoundError") throw error;
      }
    },
    url: async (path, version) => {
      const key = `${path}?${version}`;
      if (!urls.has(key)) urls.set(key, URL.createObjectURL(new Blob([await files.read(path)])));
      return urls.get(key)!;
    },
  };
  return files;
};

export const openFiles = (): Files => (host ? hostFiles(host) : browserFiles());

export function slugify(text: string, fallback = "karte"): string {
  const umlauts: Record<string, string> = { ä: "ae", ö: "oe", ü: "ue", "\u00df": "ss" };
  const slug = text
    .toLowerCase()
    .replace(/[äöü\u00df]/g, (c) => umlauts[c])
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .slice(0, 60)
    .replace(/^-+|-+$/g, "");
  return slug || fallback;
}

export async function sha256(data: Uint8Array<ArrayBuffer>): Promise<string> {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", data));
  return [...digest].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}
