"""Simulated OSD screen previews rendered from the internal font model.

Every font gets a standard cover preview plus three realistic OSD scene
previews (Cruise, Long range, Race). Analog fonts use the 30x16 Betaflight SD
grid scaled 2x with nearest-neighbour to 720x576; HD fonts use a 53x20 grid at
native cell size (36x54 -> 1908x1080, 24x36 -> 1272x720).

Glyphs are drawn with their own pixels and alpha, so colours in HD PNG sheets
(and symbols in analog fonts) are preserved. Previews are composited over
optional backdrop images in assets/backgrounds/ (a flat dark panel is used
when no backdrop is present).
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps

from osdlib import (
    MCM_CELL,
    PNG_CELL_SIZES,
    Glyph,
    OsdFont,
    parse_mcm,
    parse_png_sheet,
    resample_glyph,
)

BACKGROUND = (32, 32, 32)
BACKGROUND_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")
# Backdrops are dimmed so the font's own glyphs stay readable over them.
BACKDROP_BRIGHTNESS = 0.5
DEFAULT_BACKDROP_STEM = "default"

ANALOG_COLS = 30
ANALOG_ROWS_COUNT = 16
ANALOG_SCALE = 2
ANALOG_MARGIN = 1

HD_COLS = 53
HD_ROWS_COUNT = 20
HD_MARGIN = 2

# Betaflight symbol codes (src/main/drivers/osd_symbols.h). These work in every
# supported font; 0x20..0x5F is the uppercase ASCII subset all fonts carry.
SYM_RSSI = "\x01"
SYM_THR = "\x04"
SYM_HOME = "\x05"
SYM_VOLT = "\x06"
SYM_MAH = "\x07"
SYM_M = "\x0c"
SYM_C = "\x0e"
SYM_HOMEFLAG = "\x11"
SYM_HEADING_N = "\x18"
SYM_HEADING_S = "\x19"
SYM_HEADING_E = "\x1a"
SYM_HEADING_W = "\x1b"
SYM_SAT_L = "\x1e"
SYM_SAT_R = "\x1f"
SYM_CHECKERED_FLAG = "\x24"
SYM_SPEED = "\x70"
SYM_DIST = "\x71"
SYM_AH_LINE = "\x72"
SYM_AH_CENTER = "\x73"
SYM_AH_LINE_R = "\x74"
SYM_TEMP = "\x7a"
SYM_ALT = "\x7f"
SYM_LAT = "\x89"
SYM_LON = "\x98"
SYM_AMP = "\x9a"
SYM_FLY_M = "\x9c"
SYM_KPH = "\x9e"


def batt(level: int) -> str:
    """Battery icon: 0 = full ... 6 = empty, 7 = critical."""
    if not 0 <= level <= 7:
        raise ValueError("Battery icon level must be 0..7.")
    return chr(0x90 + level)


CROSSHAIR = SYM_AH_LINE + SYM_AH_CENTER + SYM_AH_LINE_R
HEADING = SYM_HEADING_W + "--" + SYM_HEADING_N + "--" + SYM_HEADING_E
BATTERY_SCALE = "".join(batt(level) for level in range(8))

# Layouts are lists of (row, align, text). Rows are zero-based; left/right
# leave a small margin at the screen edge and centre is centred in the grid.
# The cover is a close-up: a small grid with large glyphs, so letterforms stay
# readable on a gallery card or a phone.
COVER_COLS = 15
COVER_ROWS_COUNT = 6
COVER_MARGIN = 1
ANALOG_COVER_SCALE = 4
HD_COVER_SCALE = 3

ANALOG_COVER = HD_COVER = [
    (0, "centre", "ABCDEFGHIJKLM"),
    (1, "centre", "NOPQRSTUVWXYZ"),
    (2, "centre", "0123456789"),
    (3, "centre", ".,:;!?+-*/=<>"),
    (5, "centre", SYM_RSSI + "98 " + batt(0) + "15.8" + SYM_VOLT),
]

ANALOG_CRUISE = [
    (1, "left", "ACRO"),
    (1, "right", SYM_RSSI + "98"),
    (3, "left", batt(0) + "15.8" + SYM_VOLT),
    (3, "right", "LQ 100"),
    (5, "left", SYM_THR + "62"),
    (5, "right", SYM_FLY_M + "04:32"),
    (7, "left", SYM_MAH + "15%"),
    (7, "right", SYM_ALT + "42" + SYM_M),
    (8, "centre", CROSSHAIR),
    (10, "left", "26.4" + SYM_AMP),
    (10, "right", SYM_SPEED + "68" + SYM_KPH),
    (12, "left", SYM_HOMEFLAG + "120" + SYM_M),
    (12, "right", SYM_SAT_L + SYM_SAT_R + "12"),
    (14, "left", "C" + SYM_TEMP + "31" + SYM_C),
    (14, "right", HEADING),
]

HD_CRUISE = [
    (1, "left", "ACRO"),
    (1, "right", SYM_RSSI + "98"),
    (3, "left", batt(0) + "15.8" + SYM_VOLT),
    (3, "right", "LQ 100"),
    (5, "left", SYM_THR + "62"),
    (5, "right", SYM_FLY_M + "04:32"),
    (7, "left", SYM_MAH + "15%"),
    (7, "right", SYM_ALT + "42" + SYM_M),
    (9, "centre", CROSSHAIR),
    (11, "left", "26.4" + SYM_AMP),
    (11, "right", SYM_SPEED + "68" + SYM_KPH),
    (13, "left", SYM_HOMEFLAG + "120" + SYM_M),
    (13, "right", SYM_SAT_L + SYM_SAT_R + "12"),
    (15, "left", "C" + SYM_TEMP + "31" + SYM_C),
    (15, "right", HEADING),
    (17, "left", SYM_MAH + "78%"),
    (17, "right", SYM_DIST + "3200" + SYM_M),
]

ANALOG_LONG_RANGE = [
    (1, "left", "POSHOLD"),
    (1, "right", SYM_RSSI + "96"),
    (3, "left", batt(3) + "14.2" + SYM_VOLT),
    (3, "right", "LQ 82"),
    (5, "left", SYM_THR + "48"),
    (5, "right", SYM_FLY_M + "12:48"),
    (7, "left", SYM_SAT_L + SYM_SAT_R + "14"),
    (7, "right", SYM_HOMEFLAG + "2410" + SYM_M),
    (9, "left", SYM_LAT + "45.52N"),
    (9, "right", SYM_LON + "122.67W"),
    (10, "centre", CROSSHAIR),
    (12, "left", SYM_SPEED + "38" + SYM_KPH),
    (12, "right", SYM_ALT + "128" + SYM_M),
    (14, "left", SYM_MAH + "20%"),
    (14, "right", SYM_DIST + "3200" + SYM_M),
]

HD_LONG_RANGE = [
    (1, "left", "POSHOLD"),
    (1, "right", SYM_RSSI + "96"),
    (3, "left", batt(3) + "14.2" + SYM_VOLT),
    (3, "right", "LQ 82"),
    (5, "left", SYM_THR + "48"),
    (5, "right", SYM_FLY_M + "12:48"),
    (7, "left", SYM_SAT_L + SYM_SAT_R + "14"),
    (7, "right", SYM_HOMEFLAG + "2410" + SYM_M),
    (9, "left", SYM_LAT + "45.52N"),
    (9, "right", SYM_LON + "122.67W"),
    (11, "centre", CROSSHAIR),
    (13, "left", SYM_SPEED + "38" + SYM_KPH),
    (13, "right", SYM_ALT + "128" + SYM_M),
    (15, "left", SYM_MAH + "20%"),
    (15, "right", SYM_DIST + "3200" + SYM_M),
    (17, "left", "C" + SYM_TEMP + "28" + SYM_C),
    (17, "right", HEADING),
]

ANALOG_RACE = [
    (1, "left", SYM_CHECKERED_FLAG + "ACRO"),
    (1, "right", SYM_FLY_M + "02:18"),
    (3, "left", batt(0) + "15.1" + SYM_VOLT),
    (3, "right", "LQ 96"),
    (5, "left", SYM_THR + "85"),
    (5, "right", SYM_SPEED + "94" + SYM_KPH),
    (7, "centre", SYM_DIST + "18.42"),
    (9, "left", "LAST 18.42"),
    (9, "right", SYM_CHECKERED_FLAG + "16.98"),
    (10, "centre", CROSSHAIR),
    (12, "left", SYM_MAH + "65%"),
    (12, "right", SYM_ALT + "12" + SYM_M),
    (14, "left", SYM_SAT_L + SYM_SAT_R + "09"),
    (14, "right", SYM_HOMEFLAG + "85" + SYM_M),
]

HD_RACE = [
    (1, "left", SYM_CHECKERED_FLAG + "ACRO"),
    (1, "right", SYM_FLY_M + "02:18"),
    (3, "left", batt(0) + "15.1" + SYM_VOLT),
    (3, "right", "LQ 96"),
    (5, "left", SYM_THR + "85"),
    (5, "right", SYM_SPEED + "94" + SYM_KPH),
    (8, "centre", SYM_DIST + "18.42"),
    (10, "left", "LAST 18.42"),
    (10, "right", SYM_CHECKERED_FLAG + "16.98"),
    (12, "centre", CROSSHAIR),
    (14, "left", SYM_MAH + "65%"),
    (14, "right", SYM_ALT + "12" + SYM_M),
    (16, "left", SYM_SAT_L + SYM_SAT_R + "09"),
    (16, "right", SYM_HOMEFLAG + "85" + SYM_M),
]

PREVIEW_SCENES = (
    {
        "id": "cover",
        "title": "Cover",
        "kind": "cover",
        "analog": ANALOG_COVER,
        "hd": HD_COVER,
    },
    {
        "id": "cruise",
        "title": "Cruise",
        "kind": "scene",
        "analog": ANALOG_CRUISE,
        "hd": HD_CRUISE,
    },
    {
        "id": "long-range",
        "title": "Long range",
        "kind": "scene",
        "analog": ANALOG_LONG_RANGE,
        "hd": HD_LONG_RANGE,
    },
    {
        "id": "race",
        "title": "Race",
        "kind": "scene",
        "analog": ANALOG_RACE,
        "hd": HD_RACE,
    },
)

SCENE_IDS = tuple(scene["id"] for scene in PREVIEW_SCENES)
SCENES_BY_ID = {scene["id"]: scene for scene in PREVIEW_SCENES}


def _column(align: str, text: str, cols: int, margin: int = 1) -> int:
    if align == "left":
        return margin
    if align == "right":
        return cols - margin - len(text)
    if align == "centre":
        return (cols - len(text)) // 2
    raise ValueError(f"Unknown alignment {align!r}.")


def _draw_text(
    overlay: bytearray,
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
        if code > 255:
            raise ValueError(f"Preview text contains unsupported character {char!r}.")
        if code == 32:
            continue
        x0 = (col + offset) * cw
        y0 = row * ch
        if x0 < 0 or x0 + cw > width or y0 < 0 or y0 + ch > height:
            raise ValueError(f"Preview text {text!r} does not fit the grid.")
        glyph = page[code]
        if (glyph.width, glyph.height) != cell:
            glyph = resample_glyph(glyph, cw, ch)
        gd = glyph.data
        for py in range(ch):
            src = py * cw * 4
            dst = ((y0 + py) * width + x0) * 4
            overlay[dst : dst + cw * 4] = gd[src : src + cw * 4]


def _scene_layout(scene: dict, gallery: str) -> list[tuple[int, str, str]]:
    if gallery not in ("analog", "hd"):
        raise ValueError(f"Unknown gallery {gallery!r}.")
    return scene[gallery]


def validate_layout(
    layout: list[tuple[int, str, str]],
    cols: int,
    rows: int,
    margin: int = 1,
) -> None:
    """Raise ValueError if a preview element sits outside the grid."""
    for row, align, text in layout:
        if not 0 <= row < rows:
            raise ValueError(f"Preview row {row} is outside the {rows}-row grid.")
        col = _column(align, text, cols, margin)
        if col < 0 or col + len(text) > cols:
            raise ValueError(f"Preview text {text!r} does not fit the {cols}-column grid.")
        if col < margin or col + len(text) > cols - margin:
            raise ValueError(f"Preview text {text!r} does not respect the {margin}-column margin.")
        if any(ord(char) > 255 for char in text):
            raise ValueError(f"Preview text {text!r} contains an unsupported character.")


def render_osd_screen(
    page: list[Glyph],
    cell: tuple[int, int],
    cols: int,
    rows: int,
    layout: list[tuple[int, str, str]],
    scale: int = 1,
    background: tuple[int, int, int] = BACKGROUND,
    margin: int = 1,
    background_image: Image.Image | None = None,
    canvas_size: tuple[int, int] | None = None,
) -> Image.Image:
    """Compose glyphs onto an OSD-style screen and return an RGB image."""
    cw, ch = cell
    width, height = cols * cw, rows * ch
    overlay = bytearray(width * height * 4)

    for row, align, text in layout:
        col = _column(align, text, cols, margin)
        _draw_text(overlay, width, height, page, cell, col, row, text)

    image = Image.frombytes("RGBA", (width, height), bytes(overlay))
    if scale != 1:
        image = image.resize((width * scale, height * scale), Image.Resampling.NEAREST)
    if canvas_size is not None and canvas_size != image.size:
        canvas = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
        canvas.paste(image, ((canvas_size[0] - image.width) // 2, (canvas_size[1] - image.height) // 2))
        image = canvas

    if background_image is not None:
        base = ImageOps.fit(
            background_image.convert("RGB"),
            image.size,
            method=Image.Resampling.LANCZOS,
        )
    else:
        base = Image.new("RGB", image.size, background)
    composed = base.convert("RGBA")
    composed.alpha_composite(image)
    return composed.convert("RGB")


def find_background(
    background_dir: str | Path | None,
    scene_id: str,
    gallery: str,
) -> Path | None:
    """Find an optional backdrop: <scene>-<gallery>.*, <scene>.*, default.*."""
    if background_dir is None:
        return None
    directory = Path(background_dir)
    if not directory.is_dir():
        return None
    for stem in (f"{scene_id}-{gallery}", scene_id, DEFAULT_BACKDROP_STEM):
        for ext in BACKGROUND_EXTENSIONS:
            candidate = directory / f"{stem}{ext}"
            if candidate.is_file():
                return candidate
    return None


def _load_background(path: Path | None) -> Image.Image | None:
    if path is None:
        return None
    with Image.open(path) as image:
        return ImageEnhance.Brightness(image.convert("RGB")).enhance(BACKDROP_BRIGHTNESS)


def render_preview(
    font: OsdFont,
    gallery: str,
    scene_id: str,
    background_dir: str | Path | None = None,
) -> Image.Image:
    """Render one named preview for a font in the analog or hd gallery."""
    if not font.pages:
        raise ValueError("Font has no pages.")
    if scene_id not in SCENES_BY_ID:
        raise ValueError(f"Unknown preview scene {scene_id!r}.")
    if gallery == "analog":
        page = font.pages[0]
        cell = MCM_CELL
        cols, rows, scale, margin = (ANALOG_COLS, ANALOG_ROWS_COUNT, ANALOG_SCALE, ANALOG_MARGIN)
    elif gallery == "hd":
        page = font.pages[0]
        cell = (page[0].width, page[0].height)
        if cell not in PNG_CELL_SIZES:
            raise ValueError(f"Unsupported HD preview cell size {cell[0]}x{cell[1]}.")
        cols, rows, scale, margin = (HD_COLS, HD_ROWS_COUNT, 1, HD_MARGIN)
    else:
        raise ValueError(f"Unknown gallery {gallery!r}.")
    scene = SCENES_BY_ID[scene_id]
    canvas_size = None
    if scene["kind"] == "cover":
        # Same image size as the scenes, with bigger glyphs centred in it.
        canvas_size = (cols * cell[0] * scale, rows * cell[1] * scale)
        cols, rows, margin = (COVER_COLS, COVER_ROWS_COUNT, COVER_MARGIN)
        scale = ANALOG_COVER_SCALE if gallery == "analog" else HD_COVER_SCALE
    background = _load_background(find_background(background_dir, scene_id, gallery))
    return render_osd_screen(
        page,
        cell,
        cols,
        rows,
        _scene_layout(scene, gallery),
        scale=scale,
        margin=margin,
        background_image=background,
        canvas_size=canvas_size,
    )


def render_previews(
    font: OsdFont,
    gallery: str,
    background_dir: str | Path | None = None,
) -> list[tuple[dict, Image.Image]]:
    """Render the cover and all scene previews for a font."""
    return [
        (scene, render_preview(font, gallery, scene["id"], background_dir))
        for scene in PREVIEW_SCENES
    ]


def render_analog_preview(
    font: OsdFont,
    scene_id: str = "cover",
    background_dir: str | Path | None = None,
) -> Image.Image:
    return render_preview(font, "analog", scene_id, background_dir)


def render_hd_preview(
    font: OsdFont,
    scene_id: str = "cover",
    background_dir: str | Path | None = None,
) -> Image.Image:
    return render_preview(font, "hd", scene_id, background_dir)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render a simulated OSD preview from a font file.")
    parser.add_argument("input", help="path to a .mcm or PNG sheet font file")
    parser.add_argument("output", help="path of the PNG preview to write")
    parser.add_argument("--scene", choices=SCENE_IDS, default="cover", help="preview scene to render")
    parser.add_argument(
        "--backgrounds",
        default=str(Path(__file__).resolve().parent.parent / "assets" / "backgrounds"),
        help="optional directory of backdrop images",
    )
    args = parser.parse_args(argv)

    data = Path(args.input).read_bytes()
    if data.startswith(b"MAX7456"):
        image = render_analog_preview(parse_mcm(data), args.scene, args.backgrounds)
    else:
        image = render_hd_preview(parse_png_sheet(data), args.scene, args.backgrounds)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out, format="PNG", optimize=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
