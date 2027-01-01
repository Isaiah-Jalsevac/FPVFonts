// RGBA PNG encode/decode for the browser (with CompressionStream) and Node.
//
// encodePngRgba writes a standard 8-bit truecolour+alpha (colour type 6) PNG
// using filter type 0 on every row and zlib deflate via CompressionStream.
// decodePngRgba validates the PNG signature and IHDR dimensions, then decodes
// through createImageBitmap + canvas (handles palette, greyscale, interlaced,
// any valid PNG). The shared OSD logic in js/osd/ does not depend on a DOM.

import { FontFormatError } from "./osd/model.js";

const SIGNATURE = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];

function toBytes(input) {
  if (input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  if (ArrayBuffer.isView(input)) {
    return new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
  }
  throw new TypeError("Expected a Uint8Array or ArrayBuffer.");
}

function readUint32(bytes, offset) {
  return (
    ((bytes[offset] << 24) |
      (bytes[offset + 1] << 16) |
      (bytes[offset + 2] << 8) |
      bytes[offset + 3]) >>>
    0
  );
}

function writeUint32(bytes, offset, value) {
  bytes[offset] = (value >>> 24) & 0xff;
  bytes[offset + 1] = (value >>> 16) & 0xff;
  bytes[offset + 2] = (value >>> 8) & 0xff;
  bytes[offset + 3] = value & 0xff;
}

const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) {
      c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    }
    table[n] = c >>> 0;
  }
  return table;
})();

function crc32(bytes, start, end) {
  let c = 0xffffffff;
  for (let i = start; i < end; i++) {
    c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
  }
  return (c ^ 0xffffffff) >>> 0;
}

function makeChunk(type, data) {
  const out = new Uint8Array(12 + data.length);
  writeUint32(out, 0, data.length);
  for (let i = 0; i < 4; i++) {
    out[4 + i] = type.charCodeAt(i);
  }
  out.set(data, 8);
  writeUint32(out, 8 + data.length, crc32(out, 4, 8 + data.length));
  return out;
}

async function zlibDeflate(bytes) {
  if (typeof CompressionStream !== "function") {
    throw new Error("PNG encoding needs CompressionStream support.");
  }
  const stream = new Blob([bytes])
    .stream()
    .pipeThrough(new CompressionStream("deflate"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

// Validate the PNG signature and IHDR chunk, returning the header dimensions
// before any pixel decoding happens.
export function pngDimensions(input) {
  const bytes = toBytes(input);
  const invalid = () => new FontFormatError("File is not a valid PNG image.");
  if (bytes.length < 33) throw invalid();
  for (let i = 0; i < SIGNATURE.length; i++) {
    if (bytes[i] !== SIGNATURE[i]) throw invalid();
  }
  if (readUint32(bytes, 8) !== 13) throw invalid();
  if (bytes[12] !== 0x49 || bytes[13] !== 0x48 || bytes[14] !== 0x44 || bytes[15] !== 0x52) {
    throw invalid();
  }
  const width = readUint32(bytes, 16);
  const height = readUint32(bytes, 20);
  if (width === 0 || height === 0) throw invalid();
  return { width, height };
}

export async function decodePngRgba(input) {
  const bytes = toBytes(input);
  const { width, height } = pngDimensions(bytes);
  if (typeof createImageBitmap !== "function") {
    throw new Error("PNG decoding is not available in this environment.");
  }

  let bitmap;
  try {
    bitmap = await createImageBitmap(new Blob([bytes], { type: "image/png" }), {
      premultiplyAlpha: "none",
      colorSpaceConversion: "none",
    });
  } catch {
    throw new FontFormatError("File is not a valid PNG image.");
  }

  try {
    if (bitmap.width !== width || bitmap.height !== height) {
      throw new FontFormatError("File is not a valid PNG image.");
    }
    let canvas;
    if (typeof OffscreenCanvas === "function") {
      canvas = new OffscreenCanvas(width, height);
    } else {
      canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
    }
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    if (!ctx) throw new Error("2D canvas is not available.");
    ctx.drawImage(bitmap, 0, 0);
    const imageData = ctx.getImageData(0, 0, width, height);
    return { width, height, data: imageData.data };
  } finally {
    if (typeof bitmap.close === "function") bitmap.close();
  }
}

// Encode { width, height, data } (8-bit RGBA, top-left origin) as a PNG.
export async function encodePngRgba(image) {
  const { width, height } = image;
  if (!Number.isInteger(width) || !Number.isInteger(height) || width < 1 || height < 1) {
    throw new Error("PNG dimensions must be positive integers.");
  }
  const data = toBytes(image.data);
  if (data.length !== width * height * 4) {
    throw new Error("PNG pixel data length does not match its dimensions.");
  }

  const stride = width * 4;
  const raw = new Uint8Array((stride + 1) * height);
  for (let y = 0; y < height; y++) {
    const rowStart = y * (stride + 1);
    raw[rowStart] = 0; // filter type: none
    raw.set(data.subarray(y * stride, (y + 1) * stride), rowStart + 1);
  }
  const compressed = await zlibDeflate(raw);

  const ihdr = new Uint8Array(13);
  writeUint32(ihdr, 0, width);
  writeUint32(ihdr, 4, height);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 6; // colour type: truecolour + alpha
  ihdr[10] = 0; // compression
  ihdr[11] = 0; // filter
  ihdr[12] = 0; // interlace

  const chunks = [
    Uint8Array.from(SIGNATURE),
    makeChunk("IHDR", ihdr),
    makeChunk("IDAT", compressed),
    makeChunk("IEND", new Uint8Array(0)),
  ];
  const total = chunks.reduce((sum, chunk) => sum + chunk.length, 0);
  const png = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    png.set(chunk, offset);
    offset += chunk.length;
  }
  return png;
}
