"""Simulated OSD screen previews rendered from the internal font model.

Analog previews use a 30x16 Betaflight SD grid, scaled 2x with nearest
neighbour to 720x576. HD previews (added with PNG sheet support) use a 53x20
grid at native cell size.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image

from osdlib import MCM_CELL, Glyph, OsdFont, parse_mcm, resample_glyph

BACKGROUND = (32, 32, 32)

# (row, left, centre, right); row 0 is the top row of the grid.
ANALOG_ROWS = [
    (2, "ARM  ACRO", None, "LQ 100"),
    (3, "BAT 15.8V", None, "MAH 1240"),
    (5, "RSSI 98", None, "ALT 42M"),
    (6, "SPD 68KPH", None, "HOME 120M"),
    (8, "GPS 12 SAT", None, "DIS 310M"),
    (9, "FLY 04:32", None, "THR 62%"),
    (11, "MODE ANGLE", None, "TEMP 31C"),
    (12, "POWER 420W", None, "AMP 26A"),
]
ANALOG_COLS = 30
ANALOG_ROWS_COUNT = 16
ANALOG_SCALE = 2


def _text_columns(text: str, align: str, cols: int) -> int:
    if align == "left":
        return 1
    if align == "right":
        return cols - 1 - len(text)
    return (cols - len(text)) // 2


def _draw_text(
    canvas: bytearray,
    width: int,
    height: int,
    page: list[Glyph],
    cell: tuple[int, int],
    col: int,
    row: int,
    text: str,
) -> None:
    cw, ch = cell
    for offset, char in enumerate(text):
        code = ord(char)
        if code == 32:
            continue
        if not 33 <= code <= 126:
            raise ValueError(f"Preview text must be printable ASCII, got {char!r}.")
        x0 = (col + offset) * cw
        y0 = row * ch
        if x0 < 0 or x0 + cw > width or y0 < 0 or y0 + ch > height:
            raise ValueError(f"Preview text {text!r} does not fit the grid.")
        glyph = page[code]
        if (glyph.width, glyph.height) != cell:
            glyph = resample_glyph(glyph, cw, ch)
        gd = glyph.data
        for py in range(ch):
            for px in range(cw):
                si = (py * cw + px) * 4
                a = gd[si + 3]
                if a == 0:
                    continue
                di = ((y0 + py) * width + (x0 + px)) * 4
                if a == 255:
                    canvas[di : di + 4] = gd[si : si + 4]
                    canvas[di + 3] = 255
                else:
                    inv = 255 - a
                    canvas[di] = (gd[si] * a + canvas[di] * inv + 127) // 255
                    canvas[di + 1] = (gd[si + 1] * a + canvas[di + 1] * inv + 127) // 255
                    canvas[di + 2] = (gd[si + 2] * a + canvas[di + 2] * inv + 127) // 255
                    canvas[di + 3] = 255


def render_osd_screen(
    page: list[Glyph],
    cell: tuple[int, int],
    cols: int,
    rows: int,
    layout: list[tuple[int, str | None, str | None, str | None]],
    scale: int = 1,
    background: tuple[int, int, int] = BACKGROUND,
) -> Image.Image:
    """Compose page glyphs onto a flat OSD-style screen and return an RGB image."""
    cw, ch = cell
    width, height = cols * cw, rows * ch
    canvas = bytearray(bytes((*background, 255)) * (width * height))

    for row, left, centre, right in layout:
        for align, text in (("left", left), ("centre", centre), ("right", right)):
            if not text:
                continue
            col = _text_columns(text, align, cols)
            _draw_text(canvas, width, height, page, cell, col, row, text)

    image = Image.frombytes("RGBA", (width, height), bytes(canvas)).convert("RGB")
    if scale != 1:
        image = image.resize((width * scale, height * scale), Image.Resampling.NEAREST)
    return image


def render_analog_preview(font: OsdFont) -> Image.Image:
    if not font.pages:
        raise ValueError("Font has no pages.")
    return render_osd_screen(
        font.pages[0],
        MCM_CELL,
        ANALOG_COLS,
        ANALOG_ROWS_COUNT,
        ANALOG_ROWS,
        scale=ANALOG_SCALE,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render a simulated OSD preview from a font file.")
    parser.add_argument("input", help="path to a font file")
    parser.add_argument("output", help="path of the PNG preview to write")
    args = parser.parse_args(argv)

    data = Path(args.input).read_bytes()
    font = parse_mcm(data)
    image = render_analog_preview(font)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out, format="PNG", optimize=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
