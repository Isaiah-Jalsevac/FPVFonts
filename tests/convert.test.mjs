import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  TARGETS,
  UNKNOWN_FORMAT_MESSAGE,
  conversionNotices,
  convertFont,
  detectFormat,
  readFont,
  sourceLabel,
  targetFor,
} from "../js/osd/convert.js";
import {
  FontFormatError,
  createGlyph,
} from "../js/osd/model.js";
import { parseMcm, writeMcm } from "../js/osd/mcm.js";
import {
  encodePngSheet,
  parsePngSheet,
  writePngSheet,
} from "../js/osd/pngsheet.js";
import { encodePngRgba } from "../js/png.js";
import { decodeRgbaPng } from "./png_helper.mjs";

const BOLD_URL = new URL("../fonts/betaflight/bold.mcm", import.meta.url);
const HD_36_URL = new URL("../fonts/material/material-osd-36x54.png", import.meta.url);
const HD_24_URL = new URL("../fonts/material/material-osd-24x36.png", import.meta.url);

const nodeDecode = (bytes) => decodeRgbaPng(bytes);

function bytesOf(url) {
  return new Uint8Array(readFileSync(url));
}

function solidFont(colors) {
  const glyphs = Array.from({ length: 256 }, () => createGlyph(24, 36));
  for (const [code, rgba] of Object.entries(colors)) {
    const data = glyphs[Number(code)].data;
    for (let i = 0; i < data.length; i += 4) {
      data.set(rgba, i);
    }
  }
  return { pages: [glyphs] };
}

function pixel(glyph, x, y) {
  const i = (y * glyph.width + x) * 4;
  return Array.from(glyph.data.slice(i, i + 4));
}

function expectFormatError(fn, message) {
  assert.throws(fn, (error) => {
    assert.ok(error instanceof FontFormatError, `expected FontFormatError, got ${error}`);
    assert.equal(error.message, message);
    return true;
  });
}

test("detectFormat reads magic bytes, not names", () => {
  assert.equal(detectFormat(bytesOf(BOLD_URL)), "mcm");
  assert.equal(detectFormat(bytesOf(HD_36_URL)), "png");
  assert.equal(detectFormat(new TextEncoder().encode("hello world")), "unknown");
  assert.equal(detectFormat(new Uint8Array(0)), "unknown");
  assert.equal(detectFormat(new Uint8Array([0x4d, 0x41])), "unknown");
  // Signature alone is enough for detection; the parser reports the details.
  assert.equal(detectFormat(new TextEncoder().encode("MAX7456")), "mcm");
  assert.equal(detectFormat(new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a])), "png");
});

test("readFont rejects unknown files with a clear message", async () => {
  await assert.rejects(
    readFont(new TextEncoder().encode("hello world")),
    (error) => {
      assert.ok(error instanceof FontFormatError);
      assert.equal(error.message, UNKNOWN_FORMAT_MESSAGE);
      assert.equal(
        UNKNOWN_FORMAT_MESSAGE,
        "Expected a MAX7456 .mcm font or an msp-osd/Walksnail PNG sheet.",
      );
      return true;
    },
  );
});

test("readFont surfaces mcm and PNG validation errors", async () => {
  await assert.rejects(
    readFont(new TextEncoder().encode("MAX7456\n")),
    (error) => {
      assert.ok(error instanceof FontFormatError);
      assert.equal(
        error.message,
        "Expected 16384 glyph lines after the header, found 0.",
      );
      return true;
    },
  );
  const wrongDims = await encodePngRgba({
    width: 24,
    height: 100,
    data: new Uint8ClampedArray(24 * 100 * 4),
  });
  await assert.rejects(readFont(wrongDims, { decodePng: nodeDecode }), (error) => {
    assert.ok(error instanceof FontFormatError);
    assert.equal(
      error.message,
      "PNG sheet height 100 is not valid; expected 9216 (24x36 cells) or 13824 (36x54 cells).",
    );
    return true;
  });
});

test("targets have fixed labels, cells and download filenames", () => {
  assert.deepEqual(targetFor("mcm"), TARGETS.mcm);
  assert.equal(TARGETS.mcm.cell[0], 12);
  assert.equal(TARGETS.mcm.cell[1], 18);
  assert.equal(TARGETS.mcm.filename, "converted.mcm");
  assert.equal(TARGETS.mcm.mime, "application/octet-stream");
  assert.deepEqual(TARGETS["png-36x54"].cell, [36, 54]);
  assert.equal(TARGETS["png-36x54"].filename, "converted-36x54.png");
  assert.equal(TARGETS["png-36x54"].mime, "image/png");
  assert.deepEqual(TARGETS["png-24x36"].cell, [24, 36]);
  assert.equal(TARGETS["png-24x36"].filename, "converted-24x36.png");
  assert.equal(TARGETS["png-24x36"].mime, "image/png");
  assert.throws(() => targetFor("bmp"), /Unknown output target/);
  assert.throws(() => targetFor("__proto__"), /Unknown output target/);
});

test("sourceLabel describes mcm and PNG sources", () => {
  assert.equal(
    sourceLabel({ format: "mcm", cellWidth: 12, cellHeight: 18, pages: 1 }),
    "MAX7456 .mcm, 12×18, 1 page",
  );
  assert.equal(
    sourceLabel({ format: "png", cellWidth: 36, cellHeight: 54, pages: 4 }),
    "PNG sheet, 36×54, 4 pages",
  );
});

test("conversionNotices explain scaling, lossiness and page dropping", () => {
  const mcm = { format: "mcm", cellWidth: 12, cellHeight: 18, pages: 1 };
  const hd36 = { format: "png", cellWidth: 36, cellHeight: 54, pages: 4 };
  const hd36one = { format: "png", cellWidth: 36, cellHeight: 54, pages: 1 };
  const hd24 = { format: "png", cellWidth: 24, cellHeight: 36, pages: 1 };

  const mcmTo36 = conversionNotices(mcm, "png-36x54");
  assert.deepEqual(mcmTo36.warnings, []);
  assert.equal(mcmTo36.notes.length, 1);
  assert.match(mcmTo36.notes[0], /12×18.*×3.*36×54/);

  const mcmTo24 = conversionNotices(mcm, "png-24x36");
  assert.deepEqual(mcmTo24.warnings, []);
  assert.match(mcmTo24.notes[0], /×2.*24×36/);

  const hdToMcm = conversionNotices(hd36, "mcm");
  assert.equal(hdToMcm.warnings.length, 2);
  assert.match(hdToMcm.warnings[0], /HD to analog.*colour and detail are lost/);
  assert.match(hdToMcm.warnings[0], /12×18/);
  assert.match(hdToMcm.warnings[1], /Only page 1.*3 extra pages are dropped/);
  assert.deepEqual(hdToMcm.notes, []);

  const onePageToMcm = conversionNotices(hd36one, "mcm");
  assert.equal(onePageToMcm.warnings.length, 1);
  assert.match(onePageToMcm.warnings[0], /HD to analog/);

  const hdTo24 = conversionNotices(hd36, "png-24x36");
  assert.deepEqual(hdTo24.warnings, []);
  assert.equal(hdTo24.notes.length, 2);
  assert.match(hdTo24.notes[0], /resampled from 36×54 to 24×36/);
  assert.match(hdTo24.notes[1], /All 4 pages are kept/);

  const same24 = conversionNotices(hd24, "png-24x36");
  assert.deepEqual(same24.warnings, []);
  assert.match(same24.notes[0], /Cell size unchanged/);
  assert.equal(same24.notes.length, 1);

  const mcmToMcm = conversionNotices(mcm, "mcm");
  assert.deepEqual(mcmToMcm.warnings, []);
  assert.match(mcmToMcm.notes[0], /Re-encoded as a MAX7456/);
});

test("MCM -> PNG 36x54 -> pixels are an exact x3 enlargement", async () => {
  const original = bytesOf(BOLD_URL);
  const source = await readFont(original);
  assert.equal(source.format, "mcm");
  assert.equal(source.cellWidth, 12);
  assert.equal(source.cellHeight, 18);
  assert.equal(source.pages, 1);

  const result = await convertFont(source, "png-36x54");
  assert.equal(result.filename, "converted-36x54.png");
  assert.equal(result.mime, "image/png");
  assert.deepEqual(result.warnings, []);
  assert.match(result.notes[0], /×3/);

  const decoded = nodeDecode(result.bytes);
  assert.equal(decoded.width, 36);
  assert.equal(decoded.height, 13824);
  const sheet = parsePngSheet(decoded.width, decoded.height, decoded.data);
  assert.equal(sheet.pages.length, 1);

  const srcGlyph = source.font.pages[0][65];
  const dstGlyph = sheet.pages[0][65];
  for (let sy = 0; sy < 18; sy++) {
    for (let sx = 0; sx < 12; sx++) {
      const expected = pixel(srcGlyph, sx, sy);
      for (let dy = 0; dy < 3; dy++) {
        for (let dx = 0; dx < 3; dx++) {
          assert.deepEqual(pixel(dstGlyph, sx * 3 + dx, sy * 3 + dy), expected);
        }
      }
    }
  }

  // Back to MCM preserves every visible pixel.
  assert.deepEqual(writeMcm(sheet), writeMcm(parseMcm(original)));
});

test("MCM -> PNG 24x36 -> pixels are an exact x2 enlargement", async () => {
  const source = await readFont(bytesOf(BOLD_URL));
  const result = await convertFont(source, "png-24x36");
  assert.equal(result.filename, "converted-24x36.png");
  assert.equal(result.mime, "image/png");
  assert.match(result.notes[0], /×2/);

  const decoded = nodeDecode(result.bytes);
  assert.equal(decoded.width, 24);
  assert.equal(decoded.height, 9216);
  const sheet = parsePngSheet(decoded.width, decoded.height, decoded.data);
  for (let code = 0; code < 256; code++) {
    const srcGlyph = source.font.pages[0][code];
    const dstGlyph = sheet.pages[0][code];
    for (let sy = 0; sy < 18; sy++) {
      for (let sx = 0; sx < 12; sx++) {
        const expected = pixel(srcGlyph, sx, sy);
        for (let dy = 0; dy < 2; dy++) {
          for (let dx = 0; dx < 2; dx++) {
            assert.deepEqual(pixel(dstGlyph, sx * 2 + dx, sy * 2 + dy), expected);
          }
        }
      }
    }
  }
});

test("MCM -> MCM re-encodes with the same visible pixels", async () => {
  const original = bytesOf(BOLD_URL);
  const source = await readFont(original);
  const result = await convertFont(source, "mcm");
  assert.equal(result.filename, "converted.mcm");
  assert.equal(result.mime, "application/octet-stream");
  assert.deepEqual(result.warnings, []);
  assert.deepEqual(result.bytes, writeMcm(parseMcm(original)));
});

test("36x54 PNG -> MCM warns about colour loss and quantises", async () => {
  const raw = bytesOf(HD_36_URL);
  const source = await readFont(raw, { decodePng: nodeDecode });
  assert.equal(source.format, "png");
  assert.equal(source.cellWidth, 36);
  assert.equal(source.cellHeight, 54);
  assert.equal(source.pages, 1);

  const result = await convertFont(source, "mcm");
  assert.equal(result.filename, "converted.mcm");
  assert.equal(result.mime, "application/octet-stream");
  assert.equal(result.warnings.length, 1);
  assert.match(result.warnings[0], /HD to analog/);
  assert.deepEqual(result.notes, []);

  const expected = writeMcm({ pages: [source.font.pages[0]] });
  assert.deepEqual(result.bytes, expected);
  assert.equal(new TextDecoder().decode(result.bytes.slice(0, 7)), "MAX7456");
  const parsed = parseMcm(result.bytes);
  assert.equal(parsed.pages.length, 1);
  assert.deepEqual(writeMcm(parsed), expected);
});

test("PNG -> PNG resampling matches the sheet layout", async () => {
  const source36 = await readFont(bytesOf(HD_36_URL), { decodePng: nodeDecode });
  assert.equal(source36.pages, 1);
  const to24 = await convertFont(source36, "png-24x36");
  assert.equal(to24.filename, "converted-24x36.png");
  assert.equal(to24.mime, "image/png");
  assert.deepEqual(to24.warnings, []);
  assert.match(to24.notes[0], /resampled from 36×54 to 24×36/);
  const decoded24 = nodeDecode(to24.bytes);
  assert.equal(decoded24.width, 24);
  assert.equal(decoded24.height, 9216);
  const expected24 = encodePngSheet(source36.font, 24, 36);
  assert.deepEqual(decoded24.data, expected24.data);

  const source24 = await readFont(bytesOf(HD_24_URL), { decodePng: nodeDecode });
  assert.equal(source24.format, "png");
  assert.equal(source24.cellWidth, 24);
  assert.equal(source24.pages, 1);
  const to36 = await convertFont(source24, "png-36x54");
  assert.equal(to36.filename, "converted-36x54.png");
  assert.match(to36.notes[0], /resampled from 24×36 to 36×54/);
  const decoded36 = nodeDecode(to36.bytes);
  assert.equal(decoded36.width, 36);
  assert.equal(decoded36.height, 13824);
  const expected36 = encodePngSheet(source24.font, 36, 54);
  assert.deepEqual(decoded36.data, expected36.data);

  const same = await convertFont(source24, "png-24x36");
  assert.equal(same.filename, "converted-24x36.png");
  assert.match(same.notes[0], /Cell size unchanged/);
  const decodedSame = nodeDecode(same.bytes);
  assert.deepEqual(decodedSame.data, encodePngSheet(source24.font, 24, 36).data);
});

test("multi-page sheets keep every page for PNG and warn when written as MCM", async () => {
  const twoPages = {
    pages: [Array.from({ length: 256 }, () => createGlyph(36, 54)),
            Array.from({ length: 256 }, () => createGlyph(36, 54))],
  };
  twoPages.pages[1][65].data.fill(255);
  const sheet = await writePngSheet(twoPages, 36, 54);
  const source = await readFont(sheet, { decodePng: nodeDecode });
  assert.equal(source.pages, 2);

  const toMcm = await convertFont(source, "mcm");
  assert.equal(toMcm.warnings.length, 2);
  assert.match(toMcm.warnings[1], /1 extra page is dropped/);
  assert.deepEqual(toMcm.bytes, writeMcm({ pages: [source.font.pages[0]] }));

  const toPng = await convertFont(source, "png-36x54");
  assert.match(toPng.notes[1], /All 2 pages are kept/);
  assert.equal(nodeDecode(toPng.bytes).width, 72);
});

test("PNG -> MCM quantisation uses alpha and luminance thresholds", async () => {
  const font = solidFont({
    0: [255, 255, 255, 127], // alpha below 128 -> transparent
    1: [255, 255, 255, 128], // alpha 128, bright -> white
    2: [128, 128, 128, 255], // luma exactly 128 -> white
    3: [127, 127, 127, 255], // luma 127 -> black
    4: [255, 0, 0, 255], // red luma 76.2 -> black
    5: [0, 255, 0, 255], // green luma 149.7 -> white
    6: [0, 0, 255, 255], // blue luma 29.1 -> black
    7: [255, 255, 255, 200], // straight alpha >= 128 -> white opaque
  });
  const sheet = encodePngSheet(font, 24, 36);
  const png = await writePngSheet(font, 24, 36);
  const source = await readFont(png, { decodePng: nodeDecode });
  assert.equal(source.pages, 1);
  assert.deepEqual(encodePngSheet(source.font, 24, 36).data, sheet.data);

  const result = await convertFont(source, "mcm");
  const parsed = parseMcm(result.bytes);
  const expected = {
    0: [0, 0, 0, 0],
    1: [255, 255, 255, 255],
    2: [255, 255, 255, 255],
    3: [0, 0, 0, 255],
    4: [0, 0, 0, 255],
    5: [255, 255, 255, 255],
    6: [0, 0, 0, 255],
    7: [255, 255, 255, 255],
  };
  for (const [code, rgba] of Object.entries(expected)) {
    const glyph = parsed.pages[0][Number(code)];
    assert.equal(glyph.width, 12);
    assert.equal(glyph.height, 18);
    assert.deepEqual(pixel(glyph, 0, 0), rgba, `glyph ${code}`);
    assert.deepEqual(pixel(glyph, 11, 17), rgba, `glyph ${code}`);
    // Unused glyphs stay transparent.
    assert.deepEqual(pixel(parsed.pages[0][Number(code) + 10], 0, 0), [0, 0, 0, 0]);
  }
});
