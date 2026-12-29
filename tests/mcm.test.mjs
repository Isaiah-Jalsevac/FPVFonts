import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  MCM_MAX_BYTES,
  MCM_PAD_LINE,
  parseMcm,
  writeMcm,
} from "../js/osd/mcm.js";
import {
  FontFormatError,
  PIX_BLACK,
  PIX_TRANSPARENT,
  PIX_WHITE,
  createGlyph,
  quantiseRgba,
  resampleGlyph,
} from "../js/osd/model.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const STOCK_DIR = path.join(ROOT, "fonts", "betaflight");
const STOCK_FONTS = readdirSync(STOCK_DIR)
  .filter((name) => name.endsWith(".mcm"))
  .sort();

const CLEAR = [0, 0, 0, 0];
const BLACK = [0, 0, 0, 255];
const WHITE = [255, 255, 255, 255];

// Pixels of 'A' (glyph 65) in the stock "bold" font, from top-left (0, 0).
const BOLD_A_PIXELS = [
  [5, 3, BLACK],
  [6, 3, BLACK],
  [3, 5, BLACK],
  [4, 5, WHITE],
  [7, 5, WHITE],
  [8, 5, BLACK],
  [0, 0, CLEAR],
  [11, 17, CLEAR],
];

const encoder = new TextEncoder();
const decoder = new TextDecoder();

function loadStock(name = "bold.mcm") {
  return new Uint8Array(readFileSync(path.join(STOCK_DIR, name)));
}

function stockText(name = "bold.mcm") {
  return decoder.decode(loadStock(name));
}

function dataLines(text) {
  const lines = text.split("\n");
  return lines[0] === "MAX7456" ? lines.slice(1) : lines;
}

function fontText(bytes) {
  return decoder.decode(bytes);
}

function glyphFont(glyph) {
  const glyphs = Array.from({ length: 256 }, () => createGlyph(12, 18));
  glyphs[0] = glyph;
  return { pages: [glyphs] };
}

function setPx(glyph, x, y, rgba) {
  glyph.data.set(rgba, (y * glyph.width + x) * 4);
}

function getPx(glyph, x, y) {
  const i = (y * glyph.width + x) * 4;
  return Array.from(glyph.data.slice(i, i + 4));
}

function expectFormatError(fn, message) {
  assert.throws(fn, (err) => {
    assert.equal(err.name, "FontFormatError");
    assert.equal(err.message, message);
    return true;
  });
}

test("all 10 stock fonts are present", () => {
  assert.equal(STOCK_FONTS.length, 10);
});

test("parse stock fonts", () => {
  for (const name of STOCK_FONTS) {
    const font = parseMcm(loadStock(name));
    assert.equal(font.pages.length, 1, name);
    const page = font.pages[0];
    assert.equal(page.length, 256, name);
    for (const glyph of page) {
      assert.equal(glyph.width, 12, name);
      assert.equal(glyph.height, 18, name);
      assert.equal(glyph.data.length, 12 * 18 * 4, name);
      const alphas = new Set();
      for (let i = 3; i < glyph.data.length; i += 4) alphas.add(glyph.data[i]);
      for (const a of alphas) assert.ok(a === 0 || a === 255, name);
    }
  }
});

test("bold glyph 'A' has the expected orientation", () => {
  const font = parseMcm(loadStock("bold.mcm"));
  const glyph = font.pages[0][65];
  for (const [x, y, expected] of BOLD_A_PIXELS) {
    assert.deepEqual(getPx(glyph, x, y), expected, `pixel ${x},${y}`);
  }
});

test("mcm -> model -> mcm round trip preserves all visible pixels for every stock font", () => {
  for (const name of STOCK_FONTS) {
    const raw = readFileSync(path.join(STOCK_DIR, name));
    const rawLines = raw.toString("ascii").split("\n").slice(1);
    const original = parseMcm(raw);
    const written = writeMcm(original);
    assert.equal(written.length, 147463, name);
    assert.notEqual(written[written.length - 1], 0x0a, name);

    const reparsed = parseMcm(written);
    for (let code = 0; code < 256; code++) {
      assert.deepEqual(reparsed.pages[0][code].data, original.pages[0][code].data, `${name} glyph ${code}`);
    }

    // Visible pixels (black/white) match the source file exactly; transparent
    // pixels are written as "01".
    const outLines = dataLines(fontText(written));
    for (let code = 0; code < 256; code++) {
      for (let lineIndex = 0; lineIndex < 54; lineIndex++) {
        const src = rawLines[code * 64 + lineIndex];
        const dst = outLines[code * 64 + lineIndex];
        assert.equal(dst.length, 8);
        for (let i = 0; i < 8; i += 2) {
          const sp = src.slice(i, i + 2);
          const dp = dst.slice(i, i + 2);
          if (sp === "00" || sp === "10") assert.equal(dp, sp, `${name} g${code} l${lineIndex}`);
          else assert.equal(dp, "01", `${name} g${code} l${lineIndex}`);
        }
      }
    }
  }
});

test("round trip writes canonical padding and 01 for transparency", () => {
  const raw = stockText("bold.mcm");
  const written = fontText(writeMcm(parseMcm(loadStock())));
  const outLines = dataLines(written);
  for (let code = 0; code < 256; code++) {
    for (let lineIndex = 54; lineIndex < 64; lineIndex++) {
      assert.equal(outLines[code * 64 + lineIndex], MCM_PAD_LINE);
    }
  }
  assert.ok(raw.includes("11"), "stock bold font should contain 11 transparency codes");
});

test("accepts CRLF line endings and a trailing newline", () => {
  const raw = stockText();
  const variants = [
    raw.replaceAll("\n", "\r\n"),
    raw + "\n",
    raw.replaceAll("\n", "\r\n") + "\r\n",
  ];
  const expected = parseMcm(loadStock()).pages[0][65].data;
  for (const variant of variants) {
    assert.deepEqual(parseMcm(encoder.encode(variant)).pages[0][65].data, expected);
  }
});

test("padding lines are ignored", () => {
  const lines = dataLines(fontText(writeMcm(parseMcm(loadStock()))));
  for (let lineIndex = 54; lineIndex < 64; lineIndex++) {
    lines[5 * 64 + lineIndex] = "00000000";
  }
  const mutated = encoder.encode("MAX7456\n" + lines.join("\n"));
  const a = parseMcm(mutated).pages[0];
  const b = parseMcm(writeMcm(parseMcm(loadStock()))).pages[0];
  for (let code = 0; code < 256; code++) assert.deepEqual(a[code].data, b[code].data);
});

test("11 is read as transparent and rewritten as 01", () => {
  const lines = dataLines(fontText(writeMcm(parseMcm(loadStock()))));
  lines[0] = "11111111";
  const mutated = encoder.encode("MAX7456\n" + lines.join("\n"));
  const font = parseMcm(mutated);
  for (let x = 0; x < 4; x++) {
    assert.deepEqual(getPx(font.pages[0][0], x, 0), CLEAR);
  }
  const rewritten = dataLines(fontText(writeMcm(font)));
  assert.equal(rewritten[0], "01010101");
});

test("rejects a bad header", () => {
  const raw = encoder.encode(stockText().replace("MAX7456", "MAX7455"));
  expectFormatError(() => parseMcm(raw), 'Line 1: expected header "MAX7456".');
});

test("rejects an empty file", () => {
  expectFormatError(() => parseMcm(new Uint8Array(0)), 'Line 1: expected header "MAX7456".');
  expectFormatError(() => parseMcm(encoder.encode("\n")), 'Line 1: expected header "MAX7456".');
});

test("rejects non-ASCII bytes", () => {
  expectFormatError(
    () => parseMcm(new Uint8Array([0x4d, 0x41, 0x58, 0xff])),
    "File is not ASCII text; expected a MAX7456 .mcm font.",
  );
});

test("rejects an oversized file", () => {
  const raw = new Uint8Array(MCM_MAX_BYTES + 1).fill(0x30);
  expectFormatError(() => parseMcm(raw), "File is too large to be a MAX7456 .mcm font.");
});

test("rejects too few lines", () => {
  const lines = dataLines(stockText());
  for (const removed of [1, 10, 64]) {
    const raw = encoder.encode("MAX7456\n" + lines.slice(0, -removed).join("\n"));
    expectFormatError(
      () => parseMcm(raw),
      `Expected 16384 glyph lines after the header, found ${16384 - removed}.`,
    );
  }
});

test("rejects too many lines", () => {
  const lines = dataLines(stockText());
  const raw = encoder.encode("MAX7456\n" + [...lines, "01010101"].join("\n"));
  expectFormatError(() => parseMcm(raw), "Expected 16384 glyph lines after the header, found 16385.");
});

test("rejects an extra blank line", () => {
  const raw = encoder.encode(stockText() + "\n\n");
  expectFormatError(() => parseMcm(raw), "Expected 16384 glyph lines after the header, found 16385.");
});

test("rejects short/long lines and invalid characters with line numbers", () => {
  const base = dataLines(stockText());

  const short = [...base];
  short[99] = short[99].slice(0, 7); // data line 100 -> file line 101
  expectFormatError(
    () => parseMcm(encoder.encode("MAX7456\n" + short.join("\n"))),
    "Line 101: expected 8 binary digits (0 or 1).",
  );

  const long = [...base];
  long[0] = "010101010";
  expectFormatError(
    () => parseMcm(encoder.encode("MAX7456\n" + long.join("\n"))),
    "Line 2: expected 8 binary digits (0 or 1).",
  );

  for (const bad of ["0101010X", "0101010 ", "01010102", "        "]) {
    const lines = [...base];
    lines[500] = bad;
    expectFormatError(
      () => parseMcm(encoder.encode("MAX7456\n" + lines.join("\n"))),
      "Line 502: expected 8 binary digits (0 or 1).",
    );
  }

  const padding = [...base];
  padding[63] = "0101010x";
  expectFormatError(
    () => parseMcm(encoder.encode("MAX7456\n" + padding.join("\n"))),
    "Line 65: expected 8 binary digits (0 or 1).",
  );
});

test("quantisation thresholds", () => {
  const cases = [
    [[255, 255, 255, 255], WHITE],
    [[0, 0, 0, 255], BLACK],
    [[255, 255, 255, 0], CLEAR],
    [[255, 255, 255, 127], CLEAR],
    [[255, 255, 255, 128], WHITE],
    [[255, 0, 0, 255], BLACK],
    [[0, 255, 0, 255], WHITE],
    [[0, 0, 255, 255], BLACK],
    [[255, 255, 0, 255], WHITE],
    [[128, 128, 128, 255], WHITE],
    [[127, 127, 127, 255], BLACK],
    [[10, 10, 10, 255], BLACK],
  ];
  const glyph = createGlyph(12, 18);
  cases.forEach(([rgba], i) => setPx(glyph, i, 0, rgba));
  const out = parseMcm(writeMcm(glyphFont(glyph))).pages[0][0];
  cases.forEach(([rgba, expected], i) => {
    assert.deepEqual(getPx(out, i, 0), expected, `rgba ${rgba}`);
  });

  assert.equal(quantiseRgba(255, 255, 255, 127), PIX_TRANSPARENT);
  assert.equal(quantiseRgba(255, 255, 255, 128), PIX_WHITE);
  assert.equal(quantiseRgba(128, 128, 128, 255), PIX_WHITE);
  assert.equal(quantiseRgba(127, 127, 127, 255), PIX_BLACK);
});

test("writeMcm places pixels in row-major order", () => {
  const glyph = createGlyph(12, 18);
  setPx(glyph, 5, 3, WHITE); // index 41 -> line 10, pair 1
  setPx(glyph, 0, 0, BLACK); // index 0 -> line 0, pair 0
  setPx(glyph, 11, 17, WHITE); // index 215 -> line 53, pair 3
  const lines = dataLines(fontText(writeMcm(glyphFont(glyph))));
  assert.equal(lines[0], "00010101");
  assert.equal(lines[10], "01100101");
  assert.equal(lines[53].slice(6, 8), "10");
  for (let i = 54; i < 64; i++) assert.equal(lines[i], MCM_PAD_LINE);
});

test("all-transparent glyph is written canonically", () => {
  const lines = dataLines(fontText(writeMcm(glyphFont(createGlyph(12, 18)))));
  for (let i = 0; i < 54; i++) assert.equal(lines[i], "01010101");
});

test("writeMcm resamples a larger glyph", () => {
  const big = createGlyph(24, 36);
  for (let y = 0; y < 36; y++) {
    for (let x = 0; x < 24; x++) setPx(big, x, y, WHITE);
  }
  const out = parseMcm(writeMcm(glyphFont(big))).pages[0][0];
  assert.equal(out.width, 12);
  assert.equal(out.height, 18);
  for (let y = 0; y < 18; y++) {
    for (let x = 0; x < 12; x++) assert.deepEqual(getPx(out, x, y), WHITE);
  }
});

test("writeMcm rejects an invalid font", () => {
  assert.throws(() => writeMcm({ pages: [] }));
  assert.throws(() => writeMcm({ pages: [[createGlyph(12, 18)]] }));
  assert.throws(() => writeMcm({ pages: [Array.from({ length: 255 }, () => createGlyph(12, 18))] }));
});

function patternGlyph(w, h) {
  const glyph = createGlyph(w, h);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) setPx(glyph, x, y, [x, y, (x + y) % 256, 255]);
  }
  return glyph;
}

test("resampleGlyph: same size copies", () => {
  const src = patternGlyph(12, 18);
  const out = resampleGlyph(src, 12, 18);
  assert.deepEqual(out.data, src.data);
  assert.notEqual(out.data, src.data);
});

test("resampleGlyph: analog to 24x36 and 36x54 is exact integer scaling", () => {
  const src = patternGlyph(12, 18);
  for (const [tw, th, factor] of [[24, 36, 2], [36, 54, 3]]) {
    const out = resampleGlyph(src, tw, th);
    for (let y = 0; y < th; y++) {
      for (let x = 0; x < tw; x++) {
        assert.deepEqual(getPx(out, x, y), getPx(src, Math.floor(x / factor), Math.floor(y / factor)));
      }
    }
  }
});

test("resampleGlyph: upscale is centred", () => {
  const src = createGlyph(12, 18);
  setPx(src, 0, 0, WHITE);
  const out = resampleGlyph(src, 26, 38); // factor 2 -> 24x36, 1 px border
  for (let y = 0; y < 38; y++) {
    for (let x = 0; x < 26; x++) {
      const expected = x >= 1 && x <= 2 && y >= 1 && y <= 2 ? WHITE : CLEAR;
      assert.deepEqual(getPx(out, x, y), expected, `${x},${y}`);
    }
  }
});

test("resampleGlyph: 24x36 to 36x54 uses integer scale centred", () => {
  const src = patternGlyph(24, 36);
  const out = resampleGlyph(src, 36, 54); // factor 1, offset (6, 9)
  for (let y = 0; y < 54; y++) {
    for (let x = 0; x < 36; x++) {
      const expected = x >= 6 && x < 30 && y >= 9 && y < 45 ? getPx(src, x - 6, y - 9) : CLEAR;
      assert.deepEqual(getPx(out, x, y), expected, `${x},${y}`);
    }
  }
});

test("resampleGlyph: downscale samples nearest pixel centres", () => {
  const src24 = patternGlyph(24, 36);
  const out12 = resampleGlyph(src24, 12, 18);
  for (let y = 0; y < 18; y++) {
    for (let x = 0; x < 12; x++) {
      assert.deepEqual(getPx(out12, x, y), getPx(src24, 2 * x + 1, 2 * y + 1));
    }
  }

  const src36 = patternGlyph(36, 54);
  const outFrom36 = resampleGlyph(src36, 12, 18);
  for (let y = 0; y < 18; y++) {
    for (let x = 0; x < 12; x++) {
      assert.deepEqual(getPx(outFrom36, x, y), getPx(src36, 3 * x + 1, 3 * y + 1));
    }
  }

  const out24 = resampleGlyph(src36, 24, 36);
  for (let y = 0; y < 36; y++) {
    for (let x = 0; x < 24; x++) {
      const sx = Math.floor(((2 * x + 1) * 36) / (2 * 24));
      const sy = Math.floor(((2 * y + 1) * 54) / (2 * 36));
      assert.deepEqual(getPx(out24, x, y), getPx(src36, sx, sy));
    }
  }
});

test("FontFormatError is an Error subclass", () => {
  const err = new FontFormatError("bad");
  assert.ok(err instanceof Error);
  assert.equal(err.name, "FontFormatError");
});
