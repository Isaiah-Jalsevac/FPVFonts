import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from osdlib import MCM_CELL, OsdFont, create_glyph, parse_mcm, write_png_sheet  # noqa: E402
from previews import (  # noqa: E402
    ANALOG_COLS,
    ANALOG_COVER,
    ANALOG_MARGIN,
    ANALOG_ROWS_COUNT,
    ANALOG_SCALE,
    BACKGROUND,
    BACKDROP_BRIGHTNESS,
    HD_COLS,
    HD_COVER,
    HD_MARGIN,
    HD_ROWS_COUNT,
    PREVIEW_SCENES,
    SCENE_IDS,
    find_background,
    main as previews_main,
    render_analog_preview,
    render_hd_preview,
    render_osd_screen,
    render_previews,
    validate_layout,
)

STOCK_DIR = ROOT / "fonts" / "betaflight"


def set_px(glyph, x, y, rgba):
    i = (y * glyph.width + x) * 4
    glyph.data[i : i + 4] = bytes(rgba)


def font_with_a(pattern, cell=(12, 18)):
    """Font where 'A' is filled according to pattern(x, y) -> rgba or None."""
    page = [create_glyph(*cell) for _ in range(256)]
    glyph = page[65]
    for y in range(cell[1]):
        for x in range(cell[0]):
            rgba = pattern(x, y)
            if rgba is not None:
                set_px(glyph, x, y, rgba)
    return OsdFont(pages=[page])


def dimmed(colour):
    """A backdrop colour after the generator dims it for readability."""
    base = Image.new("RGB", (1, 1), colour)
    return ImageEnhance.Brightness(base).enhance(BACKDROP_BRIGHTNESS).getpixel((0, 0))


def column_for(align, text, cols, margin):
    if align == "left":
        return margin
    if align == "right":
        return cols - margin - len(text)
    return (cols - len(text)) // 2


class PreviewTests(unittest.TestCase):
    def test_analog_preview_sizes_and_scene_set(self):
        font = parse_mcm((STOCK_DIR / "bold.mcm").read_bytes())
        rendered = render_previews(font, "analog")
        self.assertEqual([scene["id"] for scene, _ in rendered], list(SCENE_IDS))
        self.assertEqual(len(rendered), 4)
        for scene, image in rendered:
            self.assertEqual(image.mode, "RGB")
            self.assertEqual(image.size, (ANALOG_COLS * 12 * ANALOG_SCALE, 16 * 18 * ANALOG_SCALE))
            self.assertEqual(image.size, (720, 576))
            if scene["id"] == "cover":
                self.assertEqual(scene["kind"], "cover")
            else:
                self.assertEqual(scene["kind"], "scene")

    def test_all_stock_fonts_render_every_scene(self):
        for path in sorted(STOCK_DIR.glob("*.mcm")):
            font = parse_mcm(path.read_bytes())
            for scene_id in SCENE_IDS:
                with self.subTest(font=path.name, scene=scene_id):
                    image = render_analog_preview(font, scene_id)
                    self.assertEqual(image.size, (720, 576))

    def test_text_is_drawn_at_layout_position(self):
        # 'A' is all white, everything else transparent.
        font = font_with_a(lambda x, y: (255, 255, 255, 255))
        image = render_analog_preview(font, "cover")

        row, align, text = next(
            item for item in ANALOG_COVER if item[2] == "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        )
        col = column_for(align, text, ANALOG_COLS, ANALOG_MARGIN)
        x = (col * 12 + 5) * ANALOG_SCALE
        y = (row * 18 + 9) * ANALOG_SCALE
        self.assertEqual(image.getpixel((x, y)), (255, 255, 255))
        # One cell to the left of the text is background.
        self.assertEqual(image.getpixel(((col - 1) * 12 * ANALOG_SCALE + 5, y)), BACKGROUND)
        # The next 'B' cell is empty in this font (only 'A' was filled).
        self.assertEqual(image.getpixel(((col + 1) * 12 * ANALOG_SCALE + 5, y)), BACKGROUND)

    def test_symbols_are_drawn(self):
        page = [create_glyph(12, 18) for _ in range(256)]
        for y in range(18):
            for x in range(12):
                set_px(page[0x90], x, y, (255, 255, 255, 255))
        font = OsdFont(pages=[page])
        image = render_analog_preview(font, "cover")
        row, align, text = next(item for item in ANALOG_COVER if len(item[2]) == 8 and item[2][0] == "\x90")
        col = column_for(align, text, ANALOG_COLS, ANALOG_MARGIN)
        x = (col * 12 + 5) * ANALOG_SCALE
        y = (row * 18 + 9) * ANALOG_SCALE
        self.assertEqual(image.getpixel((x, y)), (255, 255, 255))

    def test_compositing_black_white_and_transparency(self):
        def pattern(x, y):
            if y != 0:
                return None
            if x == 0:
                return (0, 0, 0, 255)  # opaque black
            if x == 1:
                return None  # transparent -> background shows through
            if x == 2:
                return (255, 255, 255, 255)  # opaque white
            return None

        font = font_with_a(pattern)
        image = render_analog_preview(font, "cover")
        row, align, text = next(
            item for item in ANALOG_COVER if item[2] == "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        )
        col = column_for(align, text, ANALOG_COLS, ANALOG_MARGIN)
        base_x = (col * 12 + 0) * ANALOG_SCALE
        base_y = (row * 18 + 0) * ANALOG_SCALE
        self.assertEqual(image.getpixel((base_x, base_y)), (0, 0, 0))
        self.assertEqual(image.getpixel((base_x + 1, base_y + 1)), (0, 0, 0))
        self.assertEqual(image.getpixel((base_x + 1 * ANALOG_SCALE, base_y)), BACKGROUND)
        self.assertEqual(image.getpixel((base_x + 2 * ANALOG_SCALE, base_y)), (255, 255, 255))
        self.assertEqual(image.getpixel((base_x + 3 * ANALOG_SCALE, base_y)), BACKGROUND)

    def test_semi_transparent_pixel_blends_over_background(self):
        def pattern(x, y):
            if x == 0 and y == 0:
                return (255, 255, 255, 128)
            return None

        font = font_with_a(pattern)
        image = render_analog_preview(font, "cover")
        row, align, text = next(
            item for item in ANALOG_COVER if item[2] == "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        )
        col = column_for(align, text, ANALOG_COLS, ANALOG_MARGIN)
        base_x = (col * 12) * ANALOG_SCALE
        base_y = (row * 18) * ANALOG_SCALE
        expected = (255 * 128 + BACKGROUND[0] * 127 + 127) // 255
        pixel = image.getpixel((base_x, base_y))
        self.assertLessEqual(abs(pixel[0] - expected), 1)
        self.assertEqual(pixel[0], pixel[1])
        self.assertEqual(pixel[1], pixel[2])

    def test_layouts_fit_grids_and_do_not_overlap(self):
        for scene in PREVIEW_SCENES:
            for gallery, cols, rows, margin in (
                ("analog", ANALOG_COLS, ANALOG_ROWS_COUNT, ANALOG_MARGIN),
                ("hd", HD_COLS, HD_ROWS_COUNT, HD_MARGIN),
            ):
                with self.subTest(scene=scene["id"], gallery=gallery):
                    validate_layout(scene[gallery], cols, rows, margin)
                    used: dict[int, set[int]] = {}
                    for row, align, text in scene[gallery]:
                        col = column_for(align, text, cols, margin)
                        cells = set(range(col, col + len(text)))
                        overlap = used.get(row, set()) & cells
                        self.assertFalse(overlap, f"overlap on row {row}: {text!r}")
                        used.setdefault(row, set()).update(cells)

    def test_text_overflow_is_rejected(self):
        page = [create_glyph(12, 18) for _ in range(256)]
        with self.assertRaises(ValueError):
            render_osd_screen(page, (12, 18), 5, 1, [(0, "left", "TOOLONG")])
        with self.assertRaises(ValueError):
            render_osd_screen(
                page,
                (12, 18),
                10,
                1,
                [(0, "left", "BBBBBBBBBB"), (0, "right", "A")],
            )
        with self.assertRaises(ValueError):
            render_osd_screen(page, (12, 18), 10, 1, [(1, "left", "A")])
        with self.assertRaises(ValueError):
            validate_layout([(0, "left", "ABCDE")], 5, 1, margin=1)
        with self.assertRaises(ValueError):
            validate_layout([(1, "left", "A")], 5, 1, margin=1)

    def test_cli_writes_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "nested" / "bold.png"
            rc = previews_main([str(STOCK_DIR / "bold.mcm"), str(out)])
            self.assertEqual(rc, 0)
            with Image.open(out) as image:
                self.assertEqual(image.format, "PNG")
                self.assertEqual(image.size, (720, 576))
            out2 = Path(tmp) / "cruise.png"
            self.assertEqual(
                previews_main([str(STOCK_DIR / "bold.mcm"), str(out2), "--scene", "cruise"]),
                0,
            )
            with Image.open(out2) as image:
                self.assertEqual(image.size, (720, 576))


class BackgroundTests(unittest.TestCase):
    def test_find_background_priority_and_formats(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self.assertIsNone(find_background(directory, "cruise", "analog"))
            (directory / "cruise.png").write_bytes(b"")
            self.assertEqual(find_background(directory, "cruise", "analog"), directory / "cruise.png")
            (directory / "cruise-analog.jpg").write_bytes(b"")
            self.assertEqual(find_background(directory, "cruise", "analog"), directory / "cruise-analog.jpg")
            self.assertEqual(find_background(directory, "race", "analog"), None)
            self.assertIsNone(find_background(directory / "missing", "cruise", "analog"))

    def test_default_backdrop_covers_every_scene(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "default.webp").write_bytes(b"")
            for scene_id in ("cruise", "long-range", "race"):
                with self.subTest(scene=scene_id):
                    self.assertEqual(
                        find_background(directory, scene_id, "analog"),
                        directory / "default.webp",
                    )

    def test_background_composites_behind_glyphs(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            Image.new("RGB", (320, 240), (20, 120, 200)).save(directory / "cruise.png")
            font = parse_mcm((STOCK_DIR / "bold.mcm").read_bytes())
            image = render_analog_preview(font, "cruise", directory)
            # Top-left corner has no glyphs, so the dimmed backdrop shows through.
            expected = dimmed((20, 120, 200))
            self.assertEqual(image.getpixel((0, 0)), expected)
            self.assertLess(expected[0], 20)
            # A white pixel from 'A' (row 1, left margin) is drawn over the backdrop.
            glyph = font.pages[0][ord("A")]
            for y in range(glyph.height):
                for x in range(glyph.width):
                    i = (y * glyph.width + x) * 4
                    if glyph.data[i : i + 4] == b"\xff\xff\xff\xff":
                        px = (1 * 12 + x) * ANALOG_SCALE
                        py = (1 * 18 + y) * ANALOG_SCALE
                        self.assertEqual(image.getpixel((px, py)), (255, 255, 255))
                        return
            self.fail("stock 'A' glyph has no opaque white pixel")

    def test_gallery_specific_background_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            Image.new("RGB", (160, 90), (200, 10, 10)).save(directory / "cruise.png")
            Image.new("RGB", (160, 90), (10, 200, 10)).save(directory / "cruise-hd.png")
            font = hd_font(36, 54)
            image = render_hd_preview(font, "cruise", directory)
            self.assertEqual(image.getpixel((0, 0)), dimmed((10, 200, 10)))

    def test_default_backdrop_is_used_for_scenes(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            Image.new("RGB", (160, 90), (40, 160, 40)).save(directory / "default.png")
            font = parse_mcm((STOCK_DIR / "bold.mcm").read_bytes())
            for scene_id in ("cruise", "long-range", "race"):
                with self.subTest(scene=scene_id):
                    image = render_analog_preview(font, scene_id, directory)
                    self.assertEqual(image.getpixel((0, 0)), dimmed((40, 160, 40)))

    def test_cover_without_background_stays_flat(self):
        font = parse_mcm((STOCK_DIR / "bold.mcm").read_bytes())
        image = render_analog_preview(font, "cover")
        self.assertEqual(image.getpixel((0, 0)), BACKGROUND)

    def test_cover_ignores_backdrops(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            Image.new("RGB", (160, 90), (200, 30, 30)).save(directory / "default.png")
            font = parse_mcm((STOCK_DIR / "bold.mcm").read_bytes())
            image = render_analog_preview(font, "cover", directory)
            self.assertEqual(image.getpixel((0, 0)), BACKGROUND)


def hd_font(width, height, colour=(255, 255, 255, 255)):
    page = [create_glyph(width, height) for _ in range(256)]
    data = page[65].data
    for i in range(0, len(data), 4):
        data[i : i + 4] = bytes(colour)
    return OsdFont(pages=[page])


class HdPreviewTests(unittest.TestCase):
    def test_hd_preview_sizes(self):
        for cell, expected in (((36, 54), (1908, 1080)), ((24, 36), (1272, 720))):
            with self.subTest(cell=cell):
                font = hd_font(*cell)
                for scene_id in SCENE_IDS:
                    image = render_hd_preview(font, scene_id)
                    self.assertEqual(image.mode, "RGB")
                    self.assertEqual(image.size, expected)
                    self.assertEqual(image.size, (HD_COLS * cell[0], HD_ROWS_COUNT * cell[1]))

    def test_hd_text_drawn_at_layout_position(self):
        cell = (36, 54)
        image = render_hd_preview(hd_font(*cell), "cover")
        row, align, text = next(
            item for item in HD_COVER if item[2] == "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        )
        col = column_for(align, text, HD_COLS, HD_MARGIN)
        x = col * cell[0] + 5
        y = row * cell[1] + 5
        self.assertEqual(image.getpixel((x, y)), (255, 255, 255))
        self.assertEqual(image.getpixel(((col - 1) * cell[0] + 5, y)), BACKGROUND)

    def test_hd_glyph_colour_is_preserved(self):
        cell = (36, 54)
        colour = (240, 40, 200, 255)
        image = render_hd_preview(hd_font(*cell, colour=colour), "cover")
        row, align, text = next(
            item for item in HD_COVER if item[2] == "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        )
        col = column_for(align, text, HD_COLS, HD_MARGIN)
        self.assertEqual(image.getpixel((col * cell[0] + 5, row * cell[1] + 5)), colour[:3])

    def test_cli_auto_detects_png_sheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "sheet.png"
            source.write_bytes(write_png_sheet(hd_font(36, 54), (36, 54)))
            out = Path(tmp) / "preview.png"
            self.assertEqual(previews_main([str(source), str(out)]), 0)
            with Image.open(out) as image:
                self.assertEqual(image.size, (1908, 1080))


if __name__ == "__main__":
    unittest.main()
