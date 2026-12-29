import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from osdlib import OsdFont, create_glyph, parse_mcm, write_png_sheet  # noqa: E402
from previews import (  # noqa: E402
    ANALOG_COLS,
    ANALOG_ROWS,
    ANALOG_SCALE,
    BACKGROUND,
    HD_COLS,
    HD_ROWS,
    HD_ROWS_COUNT,
    main as previews_main,
    render_analog_preview,
    render_hd_preview,
    render_osd_screen,
)

STOCK_DIR = ROOT / "fonts" / "betaflight"


def set_px(glyph, x, y, rgba):
    i = (y * glyph.width + x) * 4
    glyph.data[i : i + 4] = bytes(rgba)


def font_with_a(pattern):
    """Font where 'A' is filled according to pattern(x, y) -> rgba or None."""
    page = [create_glyph(12, 18) for _ in range(256)]
    glyph = page[65]
    for y in range(18):
        for x in range(12):
            rgba = pattern(x, y)
            if rgba is not None:
                set_px(glyph, x, y, rgba)
    return OsdFont(pages=[page])


class PreviewTests(unittest.TestCase):
    def test_analog_preview_size_and_mode(self):
        font = parse_mcm((STOCK_DIR / "bold.mcm").read_bytes())
        image = render_analog_preview(font)
        self.assertEqual(image.mode, "RGB")
        self.assertEqual(image.size, (ANALOG_COLS * 12 * ANALOG_SCALE, 16 * 18 * ANALOG_SCALE))
        self.assertEqual(image.size, (720, 576))

    def test_all_stock_fonts_render(self):
        for path in sorted(STOCK_DIR.glob("*.mcm")):
            with self.subTest(font=path.name):
                image = render_analog_preview(parse_mcm(path.read_bytes()))
                self.assertEqual(image.size, (720, 576))

    def test_text_is_drawn_at_layout_position(self):
        # 'A' is all white, everything else transparent.
        font = font_with_a(lambda x, y: (255, 255, 255, 255))
        image = render_analog_preview(font)

        # "ARM  ACRO" sits at col 1 of the first layout row; the first 'A' is
        # drawn there. Check the middle of its first 2x2 scaled block.
        row = ANALOG_ROWS[0][0]
        x = (1 * 12 + 5) * ANALOG_SCALE
        y = (row * 18 + 9) * ANALOG_SCALE
        self.assertEqual(image.getpixel((x, y)), (255, 255, 255))
        # One cell to the left of the text is background.
        self.assertEqual(image.getpixel((0 * 12 * ANALOG_SCALE, y)), BACKGROUND)
        # A later 'A' in the same text is drawn too ("ARM  ACRO", 5 cells right).
        x2 = (1 * 12 + 5 * 12 + 5) * ANALOG_SCALE
        self.assertEqual(image.getpixel((x2, y)), (255, 255, 255))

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
        image = render_analog_preview(font)
        row = ANALOG_ROWS[0][0]
        base_x = (1 * 12 + 0) * ANALOG_SCALE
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
        image = render_analog_preview(font)
        row = ANALOG_ROWS[0][0]
        base_x = (1 * 12) * ANALOG_SCALE
        base_y = (row * 18) * ANALOG_SCALE
        expected = (255 * 128 + BACKGROUND[0] * 127 + 127) // 255
        self.assertEqual(image.getpixel((base_x, base_y))[0], expected)

    def test_layout_text_fits_grid(self):
        # Every sample string must fit its 30-column analog grid.
        for row, left, centre, right in ANALOG_ROWS:
            self.assertLess(row, 16)
            for text in (left, centre, right):
                if not text:
                    continue
                self.assertTrue(all(32 <= ord(c) <= 126 for c in text), text)
                width = len(text)
                if left:
                    self.assertLessEqual(1 + len(left), ANALOG_COLS - 1 - (len(right) if right else 0))

    def test_cli_writes_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "nested" / "bold.png"
            rc = previews_main([str(STOCK_DIR / "bold.mcm"), str(out)])
            self.assertEqual(rc, 0)
            with Image.open(out) as image:
                self.assertEqual(image.format, "PNG")
                self.assertEqual(image.size, (720, 576))

    def test_text_overflow_is_rejected(self):
        page = [create_glyph(12, 18) for _ in range(256)]
        with self.assertRaises(ValueError):
            render_osd_screen(page, (12, 18), 5, 1, [(0, "TOOLONG", None, None)])
        with self.assertRaises(ValueError):
            render_osd_screen(page, (12, 18), 10, 1, [(0, "A", None, None), (0, None, "A", "BBBBBBBBBB")])


def hd_font(width, height):
    page = [create_glyph(width, height) for _ in range(256)]
    data = page[65].data
    for i in range(0, len(data), 4):
        data[i : i + 4] = b"\xff\xff\xff\xff"
    return OsdFont(pages=[page])


class HdPreviewTests(unittest.TestCase):
    def test_hd_preview_sizes(self):
        for cell, expected in (((36, 54), (1908, 1080)), ((24, 36), (1272, 720))):
            with self.subTest(cell=cell):
                image = render_hd_preview(hd_font(*cell))
                self.assertEqual(image.mode, "RGB")
                self.assertEqual(image.size, expected)
                self.assertEqual(image.size, (HD_COLS * cell[0], HD_ROWS_COUNT * cell[1]))

    def test_hd_text_drawn_at_layout_position(self):
        cell = (36, 54)
        image = render_hd_preview(hd_font(*cell))
        row = HD_ROWS[0][0]
        x = 1 * cell[0] + 5
        y = row * cell[1] + 5
        self.assertEqual(image.getpixel((x, y)), (255, 255, 255))
        self.assertEqual(image.getpixel((0, y)), BACKGROUND)

    def test_hd_layout_text_fits_grid(self):
        for row, left, centre, right in HD_ROWS:
            self.assertLess(row, HD_ROWS_COUNT)
            texts = [t for t in (left, centre, right) if t]
            for text in texts:
                self.assertTrue(all(32 <= ord(c) <= 126 for c in text), text)
            left_text = left or ""
            right_text = right or ""
            self.assertLessEqual(1 + len(left_text), HD_COLS - 1 - len(right_text))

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
