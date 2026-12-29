import io
import sys
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from osdlib import (  # noqa: E402
    FontFormatError,
    PNG_MAX_BYTES,
    OsdFont,
    create_glyph,
    parse_mcm,
    parse_png_sheet,
    png_sheet_layout,
    write_mcm,
    write_png_sheet,
)

STOCK_DIR = ROOT / "fonts" / "betaflight"


def make_font(pages=1, width=24, height=36):
    result = []
    for page_index in range(pages):
        glyphs = []
        for code in range(256):
            glyph = create_glyph(width, height)
            data = glyph.data
            data[0:4] = bytes((code, page_index, (code * 3 + page_index) % 256, 255))
            last = (width * height - 1) * 4
            data[last : last + 4] = bytes((255 - code, 255 - page_index, 7, 200))
            glyphs.append(glyph)
        result.append(glyphs)
    return OsdFont(pages=result)


def make_solid_glyph_font(width, height, code=65, rgba=(10, 20, 30, 255)):
    glyphs = [create_glyph(width, height) for _ in range(256)]
    data = glyphs[code].data
    for i in range(0, len(data), 4):
        data[i : i + 4] = bytes(rgba)
    return OsdFont(pages=[glyphs])


def png_chunks(data):
    pos = 8
    while pos + 12 <= len(data):
        length = int.from_bytes(data[pos : pos + 4], "big")
        chunk_type = data[pos + 4 : pos + 8]
        yield chunk_type, data[pos + 8 : pos + 8 + length]
        pos += 12 + length


def png_bytes_from_image(image, mode="RGBA"):
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


class PngLayoutTests(unittest.TestCase):
    def test_valid_dimensions(self):
        self.assertEqual(png_sheet_layout(24, 9216), (24, 36, 1))
        self.assertEqual(png_sheet_layout(96, 9216), (24, 36, 4))
        self.assertEqual(png_sheet_layout(144, 13824), (36, 54, 4))
        self.assertEqual(png_sheet_layout(288, 13824), (36, 54, 8))

    def test_invalid_height_message(self):
        with self.assertRaises(FontFormatError) as ctx:
            png_sheet_layout(24, 100)
        self.assertEqual(
            str(ctx.exception),
            "PNG sheet height 100 is not valid; expected 9216 (24x36 cells) or 13824 (36x54 cells).",
        )

    def test_invalid_width_message(self):
        with self.assertRaises(FontFormatError) as ctx:
            png_sheet_layout(25, 9216)
        self.assertEqual(
            str(ctx.exception),
            "PNG sheet width 25 must be a multiple of 24 for 24x36 cells.",
        )
        with self.assertRaises(FontFormatError) as ctx:
            png_sheet_layout(100, 13824)
        self.assertEqual(
            str(ctx.exception),
            "PNG sheet width 100 must be a multiple of 36 for 36x54 cells.",
        )

    def test_too_many_pages_message(self):
        with self.assertRaises(FontFormatError) as ctx:
            png_sheet_layout(216, 9216)
        self.assertEqual(
            str(ctx.exception),
            "PNG sheet has 9 pages; at most 8 are supported.",
        )
        with self.assertRaises(FontFormatError) as ctx:
            png_sheet_layout(324, 13824)
        self.assertEqual(
            str(ctx.exception),
            "PNG sheet has 9 pages; at most 8 are supported.",
        )


class PngWriteTests(unittest.TestCase):
    def test_png_header_is_8bit_rgba(self):
        png = write_png_sheet(make_font(1, 24, 36), (24, 36))
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        chunks = list(png_chunks(png))
        self.assertEqual(chunks[0][0], b"IHDR")
        ihdr = chunks[0][1]
        self.assertEqual(int.from_bytes(ihdr[0:4], "big"), 24)
        self.assertEqual(int.from_bytes(ihdr[4:8], "big"), 9216)
        self.assertEqual(ihdr[8], 8)  # bit depth
        self.assertEqual(ihdr[9], 6)  # colour type: truecolour + alpha
        self.assertEqual((ihdr[10], ihdr[11], ihdr[12]), (0, 0, 0))
        self.assertEqual(chunks[-1][0], b"IEND")

    def test_round_trip_preserves_rgba_pixels(self):
        font = make_font(1, 24, 36)
        parsed = parse_png_sheet(write_png_sheet(font, (24, 36)))
        self.assertEqual(len(parsed.pages), 1)
        self.assertEqual(len(parsed.pages[0]), 256)
        for code in range(256):
            glyph = parsed.pages[0][code]
            self.assertEqual((glyph.width, glyph.height), (24, 36))
            self.assertEqual(glyph.data, font.pages[0][code].data)

    def test_multipage_preserved(self):
        font = make_font(3, 24, 36)
        png = write_png_sheet(font, (24, 36))
        parsed = parse_png_sheet(png)
        self.assertEqual(len(parsed.pages), 3)
        for page_index in range(3):
            for code in range(256):
                self.assertEqual(
                    parsed.pages[page_index][code].data,
                    font.pages[page_index][code].data,
                )

    def test_24x36_to_36x54_is_centred_without_scaling(self):
        font = make_solid_glyph_font(24, 36)
        parsed = parse_png_sheet(write_png_sheet(font, (36, 54)))
        glyph = parsed.pages[0][65]
        self.assertEqual((glyph.width, glyph.height), (36, 54))

        def pixel(x, y):
            i = (y * 36 + x) * 4
            return tuple(glyph.data[i : i + 4])

        solid = (10, 20, 30, 255)
        transparent = (0, 0, 0, 0)
        # 24x36 centred in 36x54: 6 px left/right, 9 px top/bottom.
        self.assertEqual(pixel(6, 9), solid)
        self.assertEqual(pixel(29, 44), solid)
        self.assertEqual(pixel(5, 9), transparent)
        self.assertEqual(pixel(30, 9), transparent)
        self.assertEqual(pixel(6, 8), transparent)
        self.assertEqual(pixel(6, 45), transparent)
        # Other glyphs stay empty.
        self.assertTrue(all(v == 0 for v in parsed.pages[0][66].data))

    def test_write_rejects_invalid_cell_and_pages(self):
        font = make_font(1, 24, 36)
        with self.assertRaises(ValueError):
            write_png_sheet(font, (12, 18))
        with self.assertRaises(ValueError):
            write_png_sheet(OsdFont(pages=[font.pages[0]] * 9), (24, 36))
        short_page = OsdFont(pages=[font.pages[0][:255]])
        with self.assertRaises(ValueError):
            write_png_sheet(short_page, (24, 36))

    def test_mcm_to_png_to_mcm_preserves_visible_pixels(self):
        for name in ("bold", "digital", "vision"):
            original = (STOCK_DIR / f"{name}.mcm").read_bytes()
            parsed_mcm = parse_mcm(original)
            expected_mcm = write_mcm(parsed_mcm)
            for cell in ((24, 36), (36, 54)):
                with self.subTest(font=name, cell=cell):
                    png = write_png_sheet(parsed_mcm, cell)
                    back = parse_png_sheet(png)
                    self.assertEqual(len(back.pages), 1)
                    self.assertEqual(write_mcm(back), expected_mcm)


class PngReadTests(unittest.TestCase):
    def test_non_png_rejected(self):
        with self.assertRaises(FontFormatError) as ctx:
            parse_png_sheet(b"not a png file")
        self.assertEqual(str(ctx.exception), "File is not a valid PNG image.")

    def test_other_image_format_rejected(self):
        buf = io.BytesIO()
        Image.new("RGB", (24, 36), (10, 20, 30)).save(buf, format="BMP")
        with self.assertRaises(FontFormatError) as ctx:
            parse_png_sheet(buf.getvalue())
        self.assertEqual(str(ctx.exception), "File is not a valid PNG image.")

    def test_truncated_png_rejected(self):
        png = write_png_sheet(make_font(1, 24, 36), (24, 36))
        with self.assertRaises(FontFormatError) as ctx:
            parse_png_sheet(png[: len(png) // 2])
        self.assertEqual(str(ctx.exception), "File is not a valid PNG image.")

    def test_size_cap(self):
        with self.assertRaises(FontFormatError) as ctx:
            parse_png_sheet(b"\x89PNG\r\n\x1a\n" + b"\x00" * PNG_MAX_BYTES)
        self.assertEqual(str(ctx.exception), "File is too large to be a PNG font sheet.")

    def test_valid_png_wrong_dimensions_rejected(self):
        wrong_height = png_bytes_from_image(Image.new("RGBA", (24, 9217)))
        with self.assertRaises(FontFormatError) as ctx:
            parse_png_sheet(wrong_height)
        self.assertEqual(
            str(ctx.exception),
            "PNG sheet height 9217 is not valid; expected 9216 (24x36 cells) or 13824 (36x54 cells).",
        )
        wrong_width = png_bytes_from_image(Image.new("RGBA", (25, 9216)))
        with self.assertRaises(FontFormatError) as ctx:
            parse_png_sheet(wrong_width)
        self.assertEqual(
            str(ctx.exception),
            "PNG sheet width 25 must be a multiple of 24 for 24x36 cells.",
        )
        too_many = png_bytes_from_image(Image.new("RGBA", (216, 9216)))
        with self.assertRaises(FontFormatError) as ctx:
            parse_png_sheet(too_many)
        self.assertEqual(
            str(ctx.exception),
            "PNG sheet has 9 pages; at most 8 are supported.",
        )

    def test_pixel_positions_and_orientation(self):
        image = Image.new("RGBA", (24, 9216), (0, 0, 0, 0))
        image.putpixel((0, 0), (1, 2, 3, 4))  # glyph 0, top-left
        image.putpixel((23, 5 * 36 + 35), (10, 20, 30, 40))  # glyph 5, bottom-right
        parsed = parse_png_sheet(png_bytes_from_image(image))
        glyph0 = parsed.pages[0][0]
        glyph5 = parsed.pages[0][5]
        self.assertEqual(tuple(glyph0.data[0:4]), (1, 2, 3, 4))
        i = (35 * 24 + 23) * 4
        self.assertEqual(tuple(glyph5.data[i : i + 4]), (10, 20, 30, 40))

    def test_greyscale_png_accepted(self):
        image = Image.new("L", (24, 9216), 255)
        parsed = parse_png_sheet(png_bytes_from_image(image))
        glyph = parsed.pages[0][7]
        self.assertEqual(tuple(glyph.data[0:4]), (255, 255, 255, 255))


if __name__ == "__main__":
    unittest.main()
