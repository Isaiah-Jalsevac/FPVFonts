"""Build the curated CC0 fonts in fonts/cc0/ from the pinned sources in sources/cc0/.

Each font takes its letters from one CC0 bitmap/outline font and its symbols
from the CC0 icon set in rotordeck/osd-fonts (iconsets/cc0.mcm, also CC0 1.0).
See sources/cc0/README.md for provenance, hashes and licence checks.

Usage:
    python3 scripts/import_cc0.py           # write fonts/cc0/*.mcm
    python3 scripts/import_cc0.py --check   # fail if committed files differ
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from osdlib import MCM_CELL, Glyph, OsdFont, create_glyph, parse_mcm, write_mcm

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "sources" / "cc0"
OUT_DIR = ROOT / "fonts" / "cc0"

CELL_W, CELL_H = MCM_CELL
FIRST_CODE = 0x20
LAST_CODE = 0x7E
# Betaflight/rotordeck keep the checkered flag symbol at '$' from the icon set.
ICON_CODES = {0x24}

# kind "outline": TrueType pixel-outline font, rendered at its native pixel size.
# kind "sheet":   fixed grid of bitmaps, starting at first_code.
FONTS = [
    {
        "id": "public-pixel",
        "kind": "outline",
        "source": "public-pixel.ttf",
    },
    {
        "id": "m5x7",
        "kind": "outline",
        "source": "m5x7.ttf",
    },
    {
        "id": "pixel-operator-mono",
        "kind": "outline",
        "source": "pixel-operator-mono.ttf",
    },
    {
        "id": "boxy-bold",
        "kind": "sheet",
        "source": "boxy-bold.png",
        "cell": (8, 8),
        "cols": 16,
        "first_code": 0x20,
    },
    {
        "id": "hoshi",
        "kind": "sheet",
        "source": "hoshi.png",
        "cell": (9, 9),
        "cols": 95,
        "first_code": 0x21,
    },
    {
        "id": "kagesans",
        "kind": "sheet",
        "source": "kagesans.png",
        "cell": (9, 9),
        "cols": 64,
        "first_code": 0x21,
    },
]


def _crop_common(glyphs: dict[int, list[list[bool]]]) -> dict[int, list[list[bool]]]:
    """Crop every glyph (including blanks) to the shared ink box across all glyphs."""
    min_x = min_y = 10**9
    max_x = max_y = -1
    for rows in glyphs.values():
        for y, row in enumerate(rows):
            for x, ink in enumerate(row):
                if ink:
                    min_x = min(min_x, x)
                    min_y = min(min_y, y)
                    max_x = max(max_x, x + 1)
                    max_y = max(max_y, y + 1)
    if max_x < 0:
        raise ValueError("Source font has no ink pixels.")
    return {
        code: [row[min_x:max_x] for row in rows[min_y:max_y]]
        for code, rows in glyphs.items()
    }


def _outline_pixel_size(path: Path) -> int:
    """Find the size at which the outline font renders as clean 1-bit pixels."""
    sample = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    for size in range(5, 33):
        try:
            font = ImageFont.truetype(str(path), size)
        except OSError:
            continue
        image = Image.new("L", (size * len(sample) * 2, size * 3), 0)
        ImageDraw.Draw(image).text((size, size), sample, font=font, fill=255)
        pixels = image.tobytes()
        ink = sum(1 for value in pixels if value > 0)
        grey = sum(1 for value in pixels if 30 < value < 225)
        if ink and grey / ink < 0.01:
            return size
    raise ValueError(f"No clean pixel size found for {path.name}.")


def read_outline(path: Path) -> dict[int, list[list[bool]]]:
    size = _outline_pixel_size(path)
    font = ImageFont.truetype(str(path), size)
    images: dict[int, Image.Image] = {}
    min_x = min_y = 10**9
    max_x = max_y = -1
    for code in range(FIRST_CODE, LAST_CODE + 1):
        image = Image.new("1", (size * 3, size * 3), 0)
        draw = ImageDraw.Draw(image)
        draw.fontmode = "1"
        draw.text((size, size * 2), chr(code), font=font, fill=1, anchor="ls")
        images[code] = image
        box = image.getbbox()
        if box:
            min_x = min(min_x, box[0])
            min_y = min(min_y, box[1])
            max_x = max(max_x, box[2])
            max_y = max(max_y, box[3])
    if max_x < 0:
        raise ValueError(f"{path.name} has no ink pixels.")
    glyphs: dict[int, list[list[bool]]] = {}
    for code, image in images.items():
        rows = []
        for y in range(min_y, max_y):
            rows.append(
                [image.getpixel((x, y)) != 0 for x in range(min_x, max_x)]
            )
        glyphs[code] = rows
    return glyphs


def read_sheet(spec: dict) -> dict[int, list[list[bool]]]:
    """Read a grid of glyphs where bright, opaque pixels are ink."""
    image = Image.open(SOURCES / spec["source"]).convert("RGBA")
    cell_w, cell_h = spec["cell"]
    cols = spec["cols"]
    first = spec["first_code"]
    if image.width != cols * cell_w or image.height % cell_h:
        raise ValueError(
            f"{spec['source']}: unexpected sheet size {image.width}x{image.height}."
        )
    rows_count = image.height // cell_h
    available = cols * rows_count
    if available < 1:
        raise ValueError(f"{spec['source']}: sheet holds no glyphs.")
    last = min(LAST_CODE, first + available - 1)
    glyphs: dict[int, list[list[bool]]] = {}
    for code in range(first, last + 1):
        index = code - first
        x0 = (index % cols) * cell_w
        y0 = (index // cols) * cell_h
        rows: list[list[bool]] = []
        for y in range(y0, y0 + cell_h):
            row = []
            for x in range(x0, x0 + cell_w):
                r, g, b, a = image.getpixel((x, y))
                row.append(a > 0 and 299 * r + 587 * g + 114 * b >= 128000)
            rows.append(row)
        glyphs[code] = rows
    return _crop_common(glyphs)


def read_font_glyphs(spec: dict) -> dict[int, list[list[bool]]]:
    if spec["kind"] == "outline":
        return _crop_common(read_outline(SOURCES / spec["source"]))
    return read_sheet(spec)


def place_glyph(rows: list[list[bool]]) -> list[list[int]]:
    """Place ink in a 12x18 cell: double height when it still fits, centre, 1px outline."""
    if not any(any(row) for row in rows):
        return [[0] * CELL_W for _ in range(CELL_H)]
    if len(rows) * 2 + 2 <= CELL_H:
        rows = [row for row in rows for _ in (0, 1)]
    height = len(rows)
    width = len(rows[0]) if rows else 0
    if width + 2 > CELL_W or height + 2 > CELL_H:
        raise ValueError(f"Glyph {width}x{height} does not fit a 12x18 cell.")
    off_x = (CELL_W - width) // 2
    off_y = (CELL_H - height) // 2
    ink = [[False] * CELL_W for _ in range(CELL_H)]
    for y, row in enumerate(rows):
        for x, value in enumerate(row):
            if value:
                ink[off_y + y][off_x + x] = True
    cell = [[0] * CELL_W for _ in range(CELL_H)]
    for y in range(CELL_H):
        for x in range(CELL_W):
            if ink[y][x]:
                cell[y][x] = 2
            elif any(
                0 <= y + dy < CELL_H
                and 0 <= x + dx < CELL_W
                and ink[y + dy][x + dx]
                for dy in (-1, 0, 1)
                for dx in (-1, 0, 1)
            ):
                cell[y][x] = 1
    return cell


def cell_to_glyph(cell: list[list[int]]) -> Glyph:
    glyph = create_glyph(CELL_W, CELL_H)
    colours = {
        0: b"\x00\x00\x00\x00",  # transparent
        1: b"\x00\x00\x00\xff",  # black outline
        2: b"\xff\xff\xff\xff",  # white ink
    }
    for y in range(CELL_H):
        for x in range(CELL_W):
            index = (y * CELL_W + x) * 4
            glyph.data[index : index + 4] = colours[cell[y][x]]
    return glyph


def build_font(base: list[Glyph], glyphs: dict[int, list[list[bool]]]) -> OsdFont:
    page = [Glyph(g.width, g.height, bytearray(g.data)) for g in base]
    for code in range(FIRST_CODE, LAST_CODE + 1):
        if code in ICON_CODES:
            continue
        rows = glyphs.get(code)
        if rows is None and 0x61 <= code <= 0x7A:
            rows = glyphs.get(code - 0x20)
        if rows is None or not any(any(row) for row in rows):
            page[code] = create_glyph(CELL_W, CELL_H)
            continue
        page[code] = cell_to_glyph(place_glyph(rows))
    return OsdFont(pages=[page])


def build_all() -> dict[str, bytes]:
    base_font = parse_mcm((SOURCES / "iconset-cc0.mcm").read_bytes())
    base_page = base_font.pages[0]
    outputs: dict[str, bytes] = {}
    for spec in FONTS:
        font = build_font(base_page, read_font_glyphs(spec))
        outputs[f"{spec['id']}.mcm"] = write_mcm(font)
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify fonts/cc0/*.mcm match the sources instead of writing them",
    )
    args = parser.parse_args(argv)

    outputs = build_all()
    stale: list[str] = []
    for filename, data in sorted(outputs.items()):
        target = OUT_DIR / filename
        if args.check:
            if not target.exists() or target.read_bytes() != data:
                stale.append(str(target.relative_to(ROOT)))
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists() or target.read_bytes() != data:
                target.write_bytes(data)

    if stale:
        print("Out-of-date CC0 font files:", file=sys.stderr)
        for path in stale:
            print(f"  {path}", file=sys.stderr)
        print("Run: python3 scripts/import_cc0.py", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
