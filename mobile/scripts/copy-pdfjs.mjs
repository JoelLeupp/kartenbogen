// The decoders for JPEG 2000, JBIG2 and color profiles are loaded on demand.
import { cpSync, rmSync } from "node:fs";

const target = new URL("../public/pdfjs/", import.meta.url);
rmSync(target, { recursive: true, force: true });
cpSync(new URL("../node_modules/pdfjs-dist/wasm/", import.meta.url), target, { recursive: true });
