// MAX7456 .mcm reader/writer.
//
// Layout: header line "MAX7456", then 256 glyphs x 64 lines. Each line holds
// 8 binary digits = 4 pixels, leftmost first. The first 54 lines are a flat
// row-major 12x18 pixel stream (3 lines of 4 px per row); the last 10 lines are
// padding. Pixel codes: 00 black, 10 white, 01/11 transparent.

import {
  FontFormatError,
  GLYPH_COUNT,
  PIX_BLACK,
  PIX_TRANSPARENT,
  PIX_WHITE,
  createGlyph,
  quantiseRgba,
  resampleGlyph,
} from "./model.js";

export const MCM_HEADER = "MAX7456";
export const MCM_CELL_WIDTH = 12;
export const MCM_CELL_HEIGHT = 18;
export const MCM_LINES_PER_GLYPH = 64;
export const MCM_GLYPH_LINES = 54;
export const MCM_DATA_LINES = GLYPH_COUNT * MCM_LINES_PER_GLYPH;
export const MCM_PAD_LINE = "01010101";
export const MCM_MAX_BYTES = 1024 * 1024;

function toBytes(input) {
  if (input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  if (ArrayBuffer.isView(input)) {
    return new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
  }
  throw new TypeError("Expected a Uint8Array or ArrayBuffer.");
}

function splitLines(bytes) {
  for (let i = 0; i < bytes.length; i++) {
    if (bytes[i] > 0x7f) {
      throw new FontFormatError("File is not ASCII text; expected a MAX7456 .mcm font.");
    }
  }
  const text = new TextDecoder("ascii").decode(bytes);
  const lines = text.split("\n");
  if (lines.length && lines[lines.length - 1] === "") {
    lines.pop();
  }
  for (let i = 0; i < lines.length; i++) {
    if (lines[i].endsWith("\r")) lines[i] = lines[i].slice(0, -1);
  }
  if (lines.length === 0 || (lines.length === 1 && lines[0] === "")) {
    throw new FontFormatError('Line 1: expected header "MAX7456".');
  }
  return lines;
}

export function parseMcm(input) {
  const bytes = toBytes(input);
  if (bytes.length > MCM_MAX_BYTES) {
    throw new FontFormatError("File is too large to be a MAX7456 .mcm font.");
  }

  const lines = splitLines(bytes);
  if (lines[0] !== MCM_HEADER) {
    throw new FontFormatError('Line 1: expected header "MAX7456".');
  }

  const found = lines.length - 1;
  if (found !== MCM_DATA_LINES) {
    throw new FontFormatError(
      `Expected ${MCM_DATA_LINES} glyph lines after the header, found ${found}.`,
    );
  }

  for (let i = 1; i < lines.length; i++) {
    const line = lines[i];
    if (line.length !== 8 || /[^01]/.test(line)) {
      throw new FontFormatError(
        `Line ${i + 1}: expected 8 binary digits (0 or 1).`,
      );
    }
  }

  const glyphs = [];
  for (let code = 0; code < GLYPH_COUNT; code++) {
    const glyph = createGlyph(MCM_CELL_WIDTH, MCM_CELL_HEIGHT);
    const data = glyph.data;
    let pos = 0;
    const base = 1 + code * MCM_LINES_PER_GLYPH;
    for (let l = 0; l < MCM_GLYPH_LINES; l++) {
      const line = lines[base + l];
      for (let i = 0; i < 8; i += 2) {
        const pair = line[i] + line[i + 1];
        if (pair === "00") {
          data[pos] = 0;
          data[pos + 1] = 0;
          data[pos + 2] = 0;
          data[pos + 3] = 255;
        } else if (pair === "10") {
          data[pos] = 255;
          data[pos + 1] = 255;
          data[pos + 2] = 255;
          data[pos + 3] = 255;
        } else {
          data[pos] = 0;
          data[pos + 1] = 0;
          data[pos + 2] = 0;
          data[pos + 3] = 0;
        }
        pos += 4;
      }
    }
    glyphs.push(glyph);
  }

  return { pages: [glyphs] };
}

const CODE_PAIRS = {
  [PIX_BLACK]: "00",
  [PIX_TRANSPARENT]: "01",
  [PIX_WHITE]: "10",
};

export function writeMcm(font) {
  if (!font || !Array.isArray(font.pages) || font.pages.length === 0) {
    throw new Error("Font has no pages.");
  }
  const page = font.pages[0];
  if (!page || page.length !== GLYPH_COUNT) {
    throw new Error(`An MCM font needs ${GLYPH_COUNT} glyphs.`);
  }

  const lines = [MCM_HEADER];
  const pixelCount = MCM_CELL_WIDTH * MCM_CELL_HEIGHT;

  for (let g = 0; g < GLYPH_COUNT; g++) {
    const source = page[g];
    const glyph =
      source.width === MCM_CELL_WIDTH && source.height === MCM_CELL_HEIGHT
        ? source
        : resampleGlyph(source, MCM_CELL_WIDTH, MCM_CELL_HEIGHT);
    const data = glyph.data;
    const codes = new Uint8Array(pixelCount);
    for (let i = 0; i < pixelCount; i++) {
      const p = i * 4;
      codes[i] = quantiseRgba(data[p], data[p + 1], data[p + 2], data[p + 3]);
    }
    for (let l = 0; l < MCM_GLYPH_LINES; l++) {
      let line = "";
      for (let k = 0; k < 4; k++) {
        line += CODE_PAIRS[codes[l * 4 + k]];
      }
      lines.push(line);
    }
    for (let l = MCM_GLYPH_LINES; l < MCM_LINES_PER_GLYPH; l++) {
      lines.push(MCM_PAD_LINE);
    }
  }

  const text = lines.join("\n");
  const bytes = new Uint8Array(text.length);
  for (let i = 0; i < text.length; i++) {
    bytes[i] = text.charCodeAt(i);
  }
  return bytes;
}
