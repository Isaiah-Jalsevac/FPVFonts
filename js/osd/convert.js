// Conversion orchestration shared by the browser converter and Node tests.
//
// A parsed source is { format, font, cellWidth, cellHeight, pages }. Format
// detection and conversion use the file contents only, never file names.

import { FontFormatError } from "./model.js";
import { parseMcm, writeMcm } from "./mcm.js";
import { readPngSheet, writePngSheet } from "./pngsheet.js";

const PNG_SIGNATURE = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];
const MCM_HEADER_BYTES = [0x4d, 0x41, 0x58, 0x37, 0x34, 0x35, 0x36]; // "MAX7456"

export const UNKNOWN_FORMAT_MESSAGE =
  "Expected a MAX7456 .mcm font or an msp-osd/Walksnail PNG sheet.";

export const TARGETS = {
  mcm: {
    id: "mcm",
    kind: "mcm",
    label: "MAX7456 .mcm (12×18)",
    cell: [12, 18],
    filename: "converted.mcm",
    mime: "application/octet-stream",
  },
  "png-36x54": {
    id: "png-36x54",
    kind: "png",
    label: "PNG 36×54",
    cell: [36, 54],
    filename: "converted-36x54.png",
    mime: "image/png",
  },
  "png-24x36": {
    id: "png-24x36",
    kind: "png",
    label: "PNG 24×36",
    cell: [24, 36],
    filename: "converted-24x36.png",
    mime: "image/png",
  },
};

function toBytes(input) {
  if (input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  if (ArrayBuffer.isView(input)) {
    return new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
  }
  throw new TypeError("Expected a Uint8Array or ArrayBuffer.");
}

function startsWithBytes(bytes, pattern) {
  if (bytes.length < pattern.length) return false;
  for (let i = 0; i < pattern.length; i++) {
    if (bytes[i] !== pattern[i]) return false;
  }
  return true;
}

// "mcm", "png" or "unknown", based on the file's leading bytes.
export function detectFormat(input) {
  const bytes = toBytes(input);
  if (startsWithBytes(bytes, PNG_SIGNATURE)) return "png";
  if (startsWithBytes(bytes, MCM_HEADER_BYTES)) return "mcm";
  return "unknown";
}

export function targetFor(id) {
  if (typeof id !== "string" || !Object.hasOwn(TARGETS, id)) {
    throw new TypeError(`Unknown output target: ${id}`);
  }
  return TARGETS[id];
}

// Parse a font file into the internal model. PNG pixel decoding is
// injectable for Node tests ({ decodePng }); browsers use the default.
export async function readFont(input, options = {}) {
  const bytes = toBytes(input);
  const format = detectFormat(bytes);
  if (format === "unknown") {
    throw new FontFormatError(UNKNOWN_FORMAT_MESSAGE);
  }
  if (format === "mcm") {
    const font = parseMcm(bytes);
    return { format: "mcm", font, cellWidth: 12, cellHeight: 18, pages: 1 };
  }
  const font = await readPngSheet(bytes, options.decodePng);
  const first = font.pages[0][0];
  return {
    format: "png",
    font,
    cellWidth: first.width,
    cellHeight: first.height,
    pages: font.pages.length,
  };
}

export function sourceLabel(source) {
  const pageText = source.pages === 1 ? "1 page" : `${source.pages} pages`;
  const fmt = source.format === "mcm" ? "MAX7456 .mcm" : "PNG sheet";
  return `${fmt}, ${source.cellWidth}×${source.cellHeight}, ${pageText}`;
}

export function conversionNotices(source, targetId) {
  const target = targetFor(targetId);
  const warnings = [];
  const notes = [];
  const { format, cellWidth: sw, cellHeight: sh, pages } = source;
  const [tw, th] = target.cell;

  if (target.kind === "mcm") {
    if (format === "png") {
      warnings.push(
        `HD to analog: colour and detail are lost. Glyphs are scaled to ${tw}×${th} and reduced to transparent, black or white.`,
      );
      if (pages > 1) {
        const dropped = pages - 1;
        warnings.push(
          `Only page 1 (glyphs 0–255) is kept in a .mcm font; ${dropped} extra ${dropped === 1 ? "page is" : "pages are"} dropped.`,
        );
      }
    } else {
      notes.push("Re-encoded as a MAX7456 .mcm font.");
    }
  } else if (format === "mcm") {
    const factor = Math.floor(Math.min(tw / sw, th / sh));
    notes.push(
      `Analog ${sw}×${sh} glyphs are enlarged ×${factor} and centred in ${tw}×${th} cells.`,
    );
  } else {
    if (sw !== tw || sh !== th) {
      notes.push(
        `Glyphs are resampled from ${sw}×${sh} to ${tw}×${th} cells (nearest neighbour, centred).`,
      );
    } else {
      notes.push("Cell size unchanged; re-encoded as an 8-bit RGBA PNG sheet.");
    }
    if (pages > 1) {
      notes.push(`All ${pages} pages are kept.`);
    }
  }

  return { warnings, notes };
}

// Convert a parsed source to the chosen target. Returns fixed download names;
// nothing is derived from the uploaded file's name.
export async function convertFont(source, targetId) {
  const target = targetFor(targetId);
  const { warnings, notes } = conversionNotices(source, targetId);
  let bytes;
  if (target.kind === "mcm") {
    bytes = writeMcm(source.font);
  } else {
    bytes = await writePngSheet(source.font, target.cell[0], target.cell[1]);
  }
  return {
    targetId: target.id,
    filename: target.filename,
    mime: target.mime,
    bytes,
    warnings,
    notes,
  };
}
