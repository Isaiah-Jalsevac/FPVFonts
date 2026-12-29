// Internal OSD font model shared by the browser site and the Node tests.
//
// Glyph: { width, height, data } where data is a row-major Uint8ClampedArray of
// width * height * 4 RGBA bytes (straight alpha, top-left origin).
// Font:  { pages: [ [glyph x 256], ... ] } with glyph code = list index.

export const GLYPH_COUNT = 256;

export const PIX_BLACK = 0;
export const PIX_TRANSPARENT = 1;
export const PIX_WHITE = 2;

export class FontFormatError extends Error {
  constructor(message) {
    super(message);
    this.name = "FontFormatError";
  }
}

export function createGlyph(width, height) {
  return { width, height, data: new Uint8ClampedArray(width * height * 4) };
}

// Map one RGBA pixel to an MCM pixel code (alpha threshold 128, Rec.601
// luminance threshold 128, matching scripts/osdlib.py).
export function quantiseRgba(r, g, b, a) {
  if (a < 128) return PIX_TRANSPARENT;
  if (299 * r + 587 * g + 114 * b >= 128000) return PIX_WHITE;
  return PIX_BLACK;
}

// Fit a glyph into a target cell, centred, using nearest-neighbour sampling.
// Upscaling uses integer pixel replication (floor of the fit scale) so analog
// 12x18 glyphs become exact 2x2 or 3x3 blocks in an HD cell. Downscaling samples
// the nearest source pixel for each target pixel centre.
export function resampleGlyph(glyph, targetWidth, targetHeight) {
  const sw = glyph.width;
  const sh = glyph.height;
  if (targetWidth < 1 || targetHeight < 1) {
    throw new Error("Target cell dimensions must be positive.");
  }
  if (targetWidth === sw && targetHeight === sh) {
    return { width: sw, height: sh, data: new Uint8ClampedArray(glyph.data) };
  }

  const scale = Math.min(targetWidth / sw, targetHeight / sh);
  const src = glyph.data;
  const out = new Uint8ClampedArray(targetWidth * targetHeight * 4);

  let outW;
  let outH;
  let offX;
  let offY;

  if (scale >= 1) {
    const factor = Math.floor(scale);
    outW = sw * factor;
    outH = sh * factor;
    offX = Math.floor((targetWidth - outW) / 2);
    offY = Math.floor((targetHeight - outH) / 2);
    for (let y = 0; y < outH; y++) {
      const sy = Math.floor(y / factor);
      for (let x = 0; x < outW; x++) {
        const sx = Math.floor(x / factor);
        const si = (sy * sw + sx) * 4;
        const di = ((offY + y) * targetWidth + (offX + x)) * 4;
        out[di] = src[si];
        out[di + 1] = src[si + 1];
        out[di + 2] = src[si + 2];
        out[di + 3] = src[si + 3];
      }
    }
  } else {
    outW = Math.max(1, Math.floor(sw * scale + 0.5));
    outH = Math.max(1, Math.floor(sh * scale + 0.5));
    offX = Math.floor((targetWidth - outW) / 2);
    offY = Math.floor((targetHeight - outH) / 2);
    for (let y = 0; y < outH; y++) {
      const sy = Math.min(sh - 1, Math.floor(((2 * y + 1) * sh) / (2 * outH)));
      for (let x = 0; x < outW; x++) {
        const sx = Math.min(sw - 1, Math.floor(((2 * x + 1) * sw) / (2 * outW)));
        const si = (sy * sw + sx) * 4;
        const di = ((offY + y) * targetWidth + (offX + x)) * 4;
        out[di] = src[si];
        out[di + 1] = src[si + 1];
        out[di + 2] = src[si + 2];
        out[di + 3] = src[si + 3];
      }
    }
  }

  return { width: targetWidth, height: targetHeight, data: out };
}
