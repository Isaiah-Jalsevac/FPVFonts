"""Shared OSD font model and format readers/writers.

Internal model:
  Glyph: width, height and a row-major RGBA bytearray (straight alpha).
  OsdFont: pages, each a list of 256 Glyph objects (glyph code = list index).

MAX7456 .mcm (analog, 12x18) lives here. PNG sheet support is added separately.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

GLYPH_COUNT = 256

MCM_HEADER = "MAX7456"
MCM_CELL = (12, 18)
MCM_GLYPHS = 256
MCM_LINES_PER_GLYPH = 64
MCM_GLYPH_LINES = 54
MCM_DATA_LINES = MCM_GLYPHS * MCM_LINES_PER_GLYPH
MCM_PAD_LINE = "01010101"
MCM_MAX_BYTES = 1024 * 1024

# Internal MCM pixel codes.
PIX_BLACK = 0
PIX_TRANSPARENT = 1
PIX_WHITE = 2

_MCM_CODE_PAIRS = {PIX_BLACK: "00", PIX_TRANSPARENT: "01", PIX_WHITE: "10"}


class FontFormatError(ValueError):
    """Raised when an input file is not a valid font in its detected format."""


@dataclass
class Glyph:
    width: int
    height: int
    data: bytearray = field(repr=False)


@dataclass
class OsdFont:
    pages: list[list[Glyph]]


def create_glyph(width: int, height: int) -> Glyph:
    return Glyph(width, height, bytearray(width * height * 4))


def quantise_rgba(r: int, g: int, b: int, a: int) -> int:
    """Map one RGBA pixel to an MCM pixel code (alpha 128, Rec.601 luminance 128)."""
    if a < 128:
        return PIX_TRANSPARENT
    if 299 * r + 587 * g + 114 * b >= 128000:
        return PIX_WHITE
    return PIX_BLACK


def resample_glyph(glyph: Glyph, target_width: int, target_height: int) -> Glyph:
    """Fit a glyph into a target cell, centred, using nearest-neighbour sampling.

    Upscaling uses integer pixel replication (floor of the fit scale), so an
    analog 12x18 glyph becomes exact 2x2 or 3x3 blocks in an HD cell. Downscaling
    samples the nearest source pixel for each target pixel centre.
    """
    sw, sh = glyph.width, glyph.height
    if target_width < 1 or target_height < 1:
        raise ValueError("Target cell dimensions must be positive.")
    if target_width == sw and target_height == sh:
        return Glyph(sw, sh, bytearray(glyph.data))

    scale = min(target_width / sw, target_height / sh)
    out = bytearray(target_width * target_height * 4)
    src = glyph.data

    if scale >= 1:
        factor = int(math.floor(scale))
        out_w, out_h = sw * factor, sh * factor
        off_x = (target_width - out_w) // 2
        off_y = (target_height - out_h) // 2
        for y in range(out_h):
            sy = y // factor
            for x in range(out_w):
                sx = x // factor
                si = (sy * sw + sx) * 4
                di = ((off_y + y) * target_width + (off_x + x)) * 4
                out[di : di + 4] = src[si : si + 4]
    else:
        out_w = max(1, int(math.floor(sw * scale + 0.5)))
        out_h = max(1, int(math.floor(sh * scale + 0.5)))
        off_x = (target_width - out_w) // 2
        off_y = (target_height - out_h) // 2
        for y in range(out_h):
            sy = min(sh - 1, ((2 * y + 1) * sh) // (2 * out_h))
            for x in range(out_w):
                sx = min(sw - 1, ((2 * x + 1) * sw) // (2 * out_w))
                si = (sy * sw + sx) * 4
                di = ((off_y + y) * target_width + (off_x + x)) * 4
                out[di : di + 4] = src[si : si + 4]

    return Glyph(target_width, target_height, out)


def _mcm_lines(data: bytes) -> list[str]:
    if len(data) > MCM_MAX_BYTES:
        raise FontFormatError("File is too large to be a MAX7456 .mcm font.")
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError:
        raise FontFormatError("File is not ASCII text; expected a MAX7456 .mcm font.") from None

    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    lines = [line[:-1] if line.endswith("\r") else line for line in lines]
    if not lines:
        raise FontFormatError('Line 1: expected header "MAX7456".')
    return lines


def parse_mcm(data: bytes) -> OsdFont:
    """Parse a MAX7456 .mcm file into the internal model (one page, 12x18)."""
    lines = _mcm_lines(data)

    if lines[0] != MCM_HEADER:
        raise FontFormatError('Line 1: expected header "MAX7456".')

    found = len(lines) - 1
    if found != MCM_DATA_LINES:
        raise FontFormatError(
            f"Expected {MCM_DATA_LINES} glyph lines after the header, found {found}."
        )

    for index, line in enumerate(lines[1:], start=2):
        if len(line) != 8 or line.strip("01"):
            raise FontFormatError(
                f"Line {index}: expected 8 binary digits (0 or 1)."
            )

    width, height = MCM_CELL
    glyphs: list[Glyph] = []
    for code in range(MCM_GLYPHS):
        base = 1 + code * MCM_LINES_PER_GLYPH
        rgba = bytearray(width * height * 4)
        pos = 0
        for line in lines[base : base + MCM_GLYPH_LINES]:
            for i in (0, 2, 4, 6):
                pair = line[i : i + 2]
                if pair == "00":
                    rgba[pos : pos + 4] = b"\x00\x00\x00\xff"
                elif pair == "10":
                    rgba[pos : pos + 4] = b"\xff\xff\xff\xff"
                else:  # 01 or 11: transparent
                    rgba[pos : pos + 4] = b"\x00\x00\x00\x00"
                pos += 4
        glyphs.append(Glyph(width, height, rgba))

    return OsdFont(pages=[glyphs])


def write_mcm(font: OsdFont) -> bytes:
    """Write page 1 of a font as a MAX7456 .mcm file.

    Glyphs are resampled to 12x18 if needed, then quantised to black, white or
    transparent. Unused lines are written as 01010101.
    """
    if not font.pages:
        raise ValueError("Font has no pages.")
    page = font.pages[0]
    if len(page) != MCM_GLYPHS:
        raise ValueError(f"An MCM font needs {MCM_GLYPHS} glyphs.")

    out: list[str] = [MCM_HEADER]
    width, height = MCM_CELL
    pixel_count = width * height

    for glyph in page:
        src = glyph if (glyph.width, glyph.height) == (width, height) else resample_glyph(glyph, width, height)
        codes = [0] * pixel_count
        data = src.data
        for i in range(pixel_count):
            p = i * 4
            codes[i] = quantise_rgba(data[p], data[p + 1], data[p + 2], data[p + 3])
        for line_index in range(MCM_GLYPH_LINES):
            start = line_index * 4
            out.append(
                "".join(_MCM_CODE_PAIRS[codes[start + k]] for k in range(4))
            )
        out.extend([MCM_PAD_LINE] * (MCM_LINES_PER_GLYPH - MCM_GLYPH_LINES))

    return "\n".join(out).encode("ascii")
