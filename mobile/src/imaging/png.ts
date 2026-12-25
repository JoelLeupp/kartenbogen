/** Add the print resolution to PNG files made by the browser. */

const TABLE = Uint32Array.from({ length: 256 }, (_, n) => {
  for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1;
  return n >>> 0;
});

function chunk(type: string, body: Uint8Array): Uint8Array {
  const bytes = new Uint8Array(body.length + 12);
  const view = new DataView(bytes.buffer);
  view.setUint32(0, body.length);
  bytes.set([...type].map((c) => c.charCodeAt(0)), 4);
  bytes.set(body, 8);
  let crc = 0xffffffff;
  for (const byte of bytes.subarray(4, body.length + 8)) crc = TABLE[(crc ^ byte) & 255] ^ (crc >>> 8);
  view.setUint32(body.length + 8, (crc ^ 0xffffffff) >>> 0);
  return bytes;
}

const HEADER_END = 33; // signature and IHDR

/** Return the file with resolution and sRGB marker right after the header. */
export function withResolution(png: Uint8Array, dpi: number): Uint8Array<ArrayBuffer> {
  const physical = new Uint8Array(9);
  const view = new DataView(physical.buffer);
  const perMetre = Math.round(dpi / 0.0254);
  view.setUint32(0, perMetre);
  view.setUint32(4, perMetre);
  physical[8] = 1;
  const parts = [png.subarray(0, HEADER_END), chunk("sRGB", new Uint8Array(1)), chunk("pHYs", physical)];
  // Drop chunks of the same kind that the browser may have written.
  const source = new DataView(png.buffer, png.byteOffset, png.byteLength);
  for (let at = HEADER_END; at < png.length; ) {
    const end = at + source.getUint32(at) + 12;
    const type = String.fromCharCode(...png.subarray(at + 4, at + 8));
    if (!["sRGB", "pHYs", "gAMA", "cHRM", "iCCP"].includes(type)) parts.push(png.subarray(at, end));
    at = end;
  }
  const result = new Uint8Array(parts.reduce((sum, part) => sum + part.length, 0));
  let at = 0;
  for (const part of parts) {
    result.set(part, at);
    at += part.length;
  }
  return result;
}
