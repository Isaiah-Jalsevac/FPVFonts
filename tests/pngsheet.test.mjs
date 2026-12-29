import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  PNG_MAX_BYTES,
  encodePngSheet,
  parsePngSheet,
  pngSheetLayout,
  readPngSheet,
  writePngSheet,
} from "../js/osd/pngsheet.js";
import { encodePngRgba } from "../js/png.js";
import { FontFormatError, createGlyph } from "../js/osd/model.js";
import { parseMcm, writeMcm } from "../js/osd/mcm.js";
import { decodeRgbaPng } from "./png_helper.mjs";

const STOCK_DIR = new URL("../fonts/betaflight/", import.meta.url);

function makeFont(pages = 1, width = 24, height = 36) {
  const result = [];
  for (let page = 0; page < pages; page++) {
    const glyphs = [];
    for (let code = 0; code < 256; code++) {
      const glyph = createGlyph(width, height);
      const data = glyph.data;
      data[0] = code;
      data[1] = page;
      data[2] = (code * 3 + page) % 256;
      data[3] = 255;
      const last = (width * height - 1) * 4;
      data[last] = 255 - code;
      data[last + 1] = 255 - page;
      data[last + 2] = 7;
      data[last + 3] = 200;
      glyphs.push(glyph);
    }
    result.push(glyphs);
  }
  return { pages: result };
}

function solidGlyphFont(width, height, code = 65, rgba = [10, 20, 30, 255]) {
  const glyphs = [];
  for (let i = 0; i < 256; i++) glyphs.push(createGlyph(width, height));
  const data = glyphs[code].data;
  for (let p = 0; p < data.length; p += 4) {
    data.set(rgba, p);
  }
  return { pages: [glyphs] };
}

function expectFormatError(fn, message) {
  assert.throws(fn, (error) => {
    assert.ok(error instanceof FontFormatError, `expected FontFormatError, got ${error}`);
    assert.equal(error.message, message);
    return true;
  });
}

function pngBytesWithSize(width, height) {
  return encodePngRgba({
    width,
    height,
    data: new Uint8ClampedArray(width * height * 4),
  });
}

test("pngSheetLayout accepts valid sheet shapes", () => {
  assert.deepEqual(pngSheetLayout(24, 9216), { cellWidth: 24, cellHeight: 36, pages: 1 });
  assert.deepEqual(pngSheetLayout(96, 9216), { cellWidth: 24, cellHeight: 36, pages: 4 });
  assert.deepEqual(pngSheetLayout(144, 13824), { cellWidth: 36, cellHeight: 54, pages: 4 });
  assert.deepEqual(pngSheetLayout(288, 13824), { cellWidth: 36, cellHeight: 54, pages: 8 });
});

test("pngSheetLayout rejects invalid dimensions with clear messages", () => {
  expectFormatError(
    () => pngSheetLayout(24, 100),
    "PNG sheet height 100 is not valid; expected 9216 (24x36 cells) or 13824 (36x54 cells).",
  );
  expectFormatError(
    () => pngSheetLayout(25, 9216),
    "PNG sheet width 25 must be a multiple of 24 for 24x36 cells.",
  );
  expectFormatError(
    () => pngSheetLayout(100, 13824),
    "PNG sheet width 100 must be a multiple of 36 for 36x54 cells.",
  );
  expectFormatError(
    () => pngSheetLayout(216, 9216),
    "PNG sheet has 9 pages; at most 8 are supported.",
  );
  expectFormatError(
    () => pngSheetLayout(324, 13824),
    "PNG sheet has 9 pages; at most 8 are supported.",
  );
});

test("encodePngSheet lays out RGBA pixels and parsePngSheet reads them back", () => {
  const font = makeFont(1, 24, 36);
  const sheet = encodePngSheet(font, 24, 36);
  assert.equal(sheet.width, 24);
  assert.equal(sheet.height, 9216);
  const parsed = parsePngSheet(sheet.width, sheet.height, sheet.data);
  assert.equal(parsed.pages.length, 1);
  assert.equal(parsed.pages[0].length, 256);
  for (let code = 0; code < 256; code++) {
    const glyph = parsed.pages[0][code];
    assert.equal(glyph.width, 24);
    assert.equal(glyph.height, 36);
    assert.deepEqual(Array.from(glyph.data), Array.from(font.pages[0][code].data));
  }
});

test("writePngSheet emits 8-bit RGBA PNG and multipage sheets survive", async () => {
  const font = makeFont(3, 24, 36);
  const png = await writePngSheet(font, 24, 36);
  assert.deepEqual(Array.from(png.slice(0, 8)), [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  const decoded = decodeRgbaPng(png);
  assert.equal(decoded.width, 72);
  assert.equal(decoded.height, 9216);
  assert.equal(decoded.bitDepth, 8);
  assert.equal(decoded.colorType, 6);
  assert.equal(decoded.interlace, 0);
  const parsed = parsePngSheet(decoded.width, decoded.height, decoded.data);
  assert.equal(parsed.pages.length, 3);
  for (let page = 0; page < 3; page++) {
    for (let code = 0; code < 256; code++) {
      assert.deepEqual(
        Array.from(parsed.pages[page][code].data),
        Array.from(font.pages[page][code].data),
      );
    }
  }
});

test("24x36 to 36x54 is centred without scaling", () => {
  const font = solidGlyphFont(24, 36);
  const sheet = encodePngSheet(font, 36, 54);
  const parsed = parsePngSheet(sheet.width, sheet.height, sheet.data);
  const glyph = parsed.pages[0][65];
  assert.equal(glyph.width, 36);
  assert.equal(glyph.height, 54);
  const pixel = (x, y) => Array.from(glyph.data.subarray((y * 36 + x) * 4, (y * 36 + x) * 4 + 4));
  assert.deepEqual(pixel(6, 9), [10, 20, 30, 255]);
  assert.deepEqual(pixel(29, 44), [10, 20, 30, 255]);
  assert.deepEqual(pixel(5, 9), [0, 0, 0, 0]);
  assert.deepEqual(pixel(30, 9), [0, 0, 0, 0]);
  assert.deepEqual(pixel(6, 8), [0, 0, 0, 0]);
  assert.deepEqual(pixel(6, 45), [0, 0, 0, 0]);
  assert.ok(Array.from(parsed.pages[0][66].data).every((v) => v === 0));
});

test("writePngSheet rejects invalid cells, pages and glyph counts", async () => {
  const font = makeFont(1, 24, 36);
  await assert.rejects(writePngSheet(font, 12, 18), /cell size/);
  await assert.rejects(
    writePngSheet({ pages: Array(9).fill(font.pages[0]) }, 24, 36),
    /at most 8 pages/,
  );
  await assert.rejects(
    writePngSheet({ pages: [font.pages[0].slice(0, 255)] }, 24, 36),
    /256 glyphs/,
  );
});

test("MCM -> PNG -> MCM preserves visible pixels for both cell sizes", async () => {
  for (const name of ["bold", "digital", "vision"]) {
    const original = new Uint8Array(readFileSync(new URL(`${name}.mcm`, STOCK_DIR)));
    const parsed = parseMcm(original);
    const expected = writeMcm(parsed);
    for (const [cellW, cellH] of [
      [24, 36],
      [36, 54],
    ]) {
      const png = await writePngSheet(parsed, cellW, cellH);
      const decoded = decodeRgbaPng(png);
      const back = parsePngSheet(decoded.width, decoded.height, decoded.data);
      assert.equal(back.pages.length, 1);
      assert.deepEqual(writeMcm(back), expected, `${name} ${cellW}x${cellH}`);
    }
  }
});

test("parsePngSheet checks pixel data length", () => {
  assert.throws(() => parsePngSheet(24, 9216, new Uint8Array(10)), /length/);
});

test("readPngSheet rejects non-PNG and too-large input before decoding", async () => {
  await assert.rejects(readPngSheet(new TextEncoder().encode("not a png")), (error) => {
    assert.ok(error instanceof FontFormatError);
    assert.equal(error.message, "File is not a valid PNG image.");
    return true;
  });
  const tooLarge = new Uint8Array(PNG_MAX_BYTES + 1);
  await assert.rejects(readPngSheet(tooLarge), (error) => {
    assert.ok(error instanceof FontFormatError);
    assert.equal(error.message, "File is too large to be a PNG font sheet.");
    return true;
  });
});

test("readPngSheet validates sheet dimensions before decoding pixels", async () => {
  const wrongHeight = await pngBytesWithSize(24, 9217);
  await assert.rejects(readPngSheet(wrongHeight), (error) => {
    assert.ok(error instanceof FontFormatError);
    assert.equal(
      error.message,
      "PNG sheet height 9217 is not valid; expected 9216 (24x36 cells) or 13824 (36x54 cells).",
    );
    return true;
  });
  const wrongWidth = await pngBytesWithSize(25, 9216);
  await assert.rejects(readPngSheet(wrongWidth), (error) => {
    assert.ok(error instanceof FontFormatError);
    assert.equal(error.message, "PNG sheet width 25 must be a multiple of 24 for 24x36 cells.");
    return true;
  });
  const tooMany = await pngBytesWithSize(216, 9216);
  await assert.rejects(readPngSheet(tooMany), (error) => {
    assert.ok(error instanceof FontFormatError);
    assert.equal(error.message, "PNG sheet has 9 pages; at most 8 are supported.");
    return true;
  });
});

test("encodePngRgba output has valid CRCs and validates inputs", async () => {
  const png = await encodePngRgba({
    width: 2,
    height: 2,
    data: new Uint8ClampedArray([255, 0, 0, 255, 0, 255, 0, 128, 0, 0, 255, 0, 1, 2, 3, 4]),
  });
  const decoded = decodeRgbaPng(png);
  assert.equal(decoded.width, 2);
  assert.equal(decoded.height, 2);
  assert.deepEqual(Array.from(decoded.data), [255, 0, 0, 255, 0, 255, 0, 128, 0, 0, 255, 0, 1, 2, 3, 4]);
  await assert.rejects(encodePngRgba({ width: 0, height: 2, data: new Uint8Array(0) }), /dimensions/);
  await assert.rejects(
    encodePngRgba({ width: 2, height: 2, data: new Uint8Array(4) }),
    /length/,
  );
});
