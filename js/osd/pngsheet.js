// msp-osd / Walksnail PNG font sheet reader/writer.
//
// Layout: 256 glyphs stacked vertically per page, extra pages as columns to
// the right. Sheet height is 256 * 36 (9216) for 24x36 cells or 256 * 54
// (13824) for 36x54 cells; width is a positive multiple of the cell width.
// Pixels are 8-bit RGBA with straight alpha, top-left origin.

import {
  FontFormatError,
  GLYPH_COUNT,
  createGlyph,
  resampleGlyph,
} from "./model.js";
import { decodePngRgba, encodePngRgba, pngDimensions } from "../png.js";

export const PNG_CELL_SIZES = [
  [24, 36],
  [36, 54],
];
export const PNG_MAX_PAGES = 8;
export const PNG_MAX_BYTES = 16 * 1024 * 1024;

function toBytes(input) {
  if (input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  if (ArrayBuffer.isView(input)) {
    return new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
  }
  throw new TypeError("Expected a Uint8Array or ArrayBuffer.");
}

export function pngSheetLayout(width, height) {
  let cellWidth;
  let cellHeight;
  if (height === GLYPH_COUNT * 36) {
    cellWidth = 24;
    cellHeight = 36;
  } else if (height === GLYPH_COUNT * 54) {
    cellWidth = 36;
    cellHeight = 54;
  } else {
    throw new FontFormatError(
      `PNG sheet height ${height} is not valid; expected ${GLYPH_COUNT * 36} (24x36 cells) or ${GLYPH_COUNT * 54} (36x54 cells).`,
    );
  }
  if (width < cellWidth || width % cellWidth !== 0) {
    throw new FontFormatError(
      `PNG sheet width ${width} must be a multiple of ${cellWidth} for ${cellWidth}x${cellHeight} cells.`,
    );
  }
  const pages = width / cellWidth;
  if (pages > PNG_MAX_PAGES) {
    throw new FontFormatError(
      `PNG sheet has ${pages} pages; at most ${PNG_MAX_PAGES} are supported.`,
    );
  }
  return { cellWidth, cellHeight, pages };
}

// Build a font from decoded RGBA sheet pixels: { width, height, data }.
export function parsePngSheet(width, height, rgba) {
  const src = rgba instanceof Uint8ClampedArray || rgba instanceof Uint8Array
    ? rgba
    : new Uint8Array(rgba);
  if (src.length !== width * height * 4) {
    throw new Error("PNG pixel data length does not match its dimensions.");
  }
  const { cellWidth, cellHeight, pages } = pngSheetLayout(width, height);
  const rowBytes = cellWidth * 4;
  const result = [];

  for (let page = 0; page < pages; page++) {
    const x0 = page * cellWidth;
    const glyphs = [];
    for (let code = 0; code < GLYPH_COUNT; code++) {
      const glyph = createGlyph(cellWidth, cellHeight);
      const data = glyph.data;
      for (let y = 0; y < cellHeight; y++) {
        const srcStart = ((code * cellHeight + y) * width + x0) * 4;
        data.set(src.subarray(srcStart, srcStart + rowBytes), y * rowBytes);
      }
      glyphs.push(glyph);
    }
    result.push(glyphs);
  }
  return { pages: result };
}

// Lay a font out as RGBA sheet pixels for the given cell size.
export function encodePngSheet(font, cellWidth = 36, cellHeight = 54) {
  const validCell =
    (cellWidth === 24 && cellHeight === 36) ||
    (cellWidth === 36 && cellHeight === 54);
  if (!validCell) {
    throw new Error("PNG sheet cell size must be 24x36 or 36x54.");
  }
  if (!font || !Array.isArray(font.pages) || font.pages.length === 0) {
    throw new Error("Font has no pages.");
  }
  if (font.pages.length > PNG_MAX_PAGES) {
    throw new Error(`A PNG font sheet supports at most ${PNG_MAX_PAGES} pages.`);
  }
  const width = font.pages.length * cellWidth;
  const height = GLYPH_COUNT * cellHeight;
  const rowBytes = cellWidth * 4;
  const out = new Uint8ClampedArray(width * height * 4);

  for (let page = 0; page < font.pages.length; page++) {
    const glyphs = font.pages[page];
    if (!glyphs || glyphs.length !== GLYPH_COUNT) {
      throw new Error(`A PNG font sheet needs ${GLYPH_COUNT} glyphs per page.`);
    }
    const x0 = page * cellWidth;
    for (let code = 0; code < GLYPH_COUNT; code++) {
      const source = glyphs[code];
      const glyph =
        source.width === cellWidth && source.height === cellHeight
          ? source
          : resampleGlyph(source, cellWidth, cellHeight);
      const data = glyph.data;
      for (let y = 0; y < cellHeight; y++) {
        const dstStart = ((code * cellHeight + y) * width + x0) * 4;
        out.set(data.subarray(y * rowBytes, (y + 1) * rowBytes), dstStart);
      }
    }
  }
  return { width, height, data: out };
}

export async function writePngSheet(font, cellWidth = 36, cellHeight = 54) {
  return encodePngRgba(encodePngSheet(font, cellWidth, cellHeight));
}

export async function readPngSheet(input, decode = decodePngRgba) {
  const bytes = toBytes(input);
  if (bytes.length > PNG_MAX_BYTES) {
    throw new FontFormatError("File is too large to be a PNG font sheet.");
  }
  const header = pngDimensions(bytes);
  // Validate dimensions before decoding any pixels.
  pngSheetLayout(header.width, header.height);
  const decoded = await decode(bytes);
  if (decoded.width !== header.width || decoded.height !== header.height) {
    throw new FontFormatError("File is not a valid PNG image.");
  }
  return parsePngSheet(decoded.width, decoded.height, decoded.data);
}
