import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import osdlib  # noqa: E402
from osdlib import (  # noqa: E402
    MCM_DATA_LINES,
    MCM_MAX_BYTES,
    MCM_PAD_LINE,
    FontFormatError,
    OsdFont,
    create_glyph,
    parse_mcm,
    quantise_rgba,
    resample_glyph,
    write_mcm,
)

STOCK_DIR = ROOT / "fonts" / "betaflight"
STOCK_FONTS = sorted(STOCK_DIR.glob("*.mcm"))
CLEAR = (0, 0, 0, 0)
BLACK = (0, 0, 0, 255)
WHITE = (255, 255, 255, 255)

# Pixels of 'A' (glyph 65) in the stock "bold" font, from top-left (0, 0).
BOLD_A_PIXELS = [
    (5, 3, BLACK),
    (6, 3, BLACK),
    (3, 5, BLACK),
    (4, 5, WHITE),
    (7, 5, WHITE),
    (8, 5, BLACK),
    (0, 0, CLEAR),
    (11, 17, CLEAR),
]


def load_stock(name="bold.mcm"):
    return (STOCK_DIR / name).read_bytes()


def glyph_font(glyph):
    """A one-page font whose glyph 0 is `glyph`; the rest are blank 12x18."""
    glyphs = [create_glyph(12, 18) for _ in range(256)]
    glyphs[0] = glyph
    return OsdFont(pages=[glyphs])


def set_px(glyph, x, y, rgba):
    i = (y * glyph.width + x) * 4
    glyph.data[i : i + 4] = bytes(rgba)


def get_px(glyph, x, y):
    i = (y * glyph.width + x) * 4
    return tuple(glyph.data[i : i + 4])


def mcm_data_lines(raw: bytes):
    """Data lines of a canonical (LF, no trailing newline) MCM file."""
    return raw.decode("ascii").split("\n")[1:]


class StockFontTests(unittest.TestCase):
    def test_ten_stock_fonts_present(self):
        self.assertEqual(len(STOCK_FONTS), 10)

    def test_parse_stock_fonts(self):
        for path in STOCK_FONTS:
            with self.subTest(font=path.name):
                font = parse_mcm(path.read_bytes())
                self.assertEqual(len(font.pages), 1)
                page = font.pages[0]
                self.assertEqual(len(page), 256)
                for glyph in page:
                    self.assertEqual((glyph.width, glyph.height), (12, 18))
                    self.assertEqual(len(glyph.data), 12 * 18 * 4)
                    alphas = set(glyph.data[3::4])
                    self.assertLessEqual(alphas, {0, 255})

    def test_bold_glyph_a_orientation(self):
        font = parse_mcm(load_stock("bold.mcm"))
        glyph = font.pages[0][65]
        for x, y, expected in BOLD_A_PIXELS:
            with self.subTest(x=x, y=y):
                self.assertEqual(get_px(glyph, x, y), expected)

    def test_round_trip_preserves_visible_pixels(self):
        for path in STOCK_FONTS:
            with self.subTest(font=path.name):
                original = parse_mcm(path.read_bytes())
                written = write_mcm(original)
                self.assertEqual(len(written), 147463)
                self.assertFalse(written.endswith(b"\n"))
                reparsed = parse_mcm(written)
                for code, (a, b) in enumerate(
                    zip(original.pages[0], reparsed.pages[0])
                ):
                    self.assertEqual(a.data, b.data, f"glyph {code}")

                # Visible pixels (non-transparent) match the source file too.
                raw = path.read_bytes()
                raw_lines = raw.decode("ascii").split("\n")[1:]
                out_lines = mcm_data_lines(written)
                for code in range(256):
                    for line_index in range(54):
                        src = raw_lines[code * 64 + line_index]
                        dst = out_lines[code * 64 + line_index]
                        for i in range(0, 8, 2):
                            sp = src[i : i + 2]
                            dp = dst[i : i + 2]
                            if sp in ("00", "10"):
                                self.assertEqual(dp, sp)
                            else:
                                self.assertEqual(dp, "01")

    def test_round_trip_normalises_padding_and_transparent(self):
        raw = load_stock("bold.mcm")
        written = write_mcm(parse_mcm(raw))
        out_lines = mcm_data_lines(written)
        for code in range(256):
            for line_index in range(54, 64):
                self.assertEqual(out_lines[code * 64 + line_index], MCM_PAD_LINE)
        # At least one stock glyph uses "11" for transparency.
        self.assertIn("11", raw.decode("ascii"))

    def test_accepts_crlf_and_trailing_newline(self):
        raw = load_stock()
        variants = [
            raw.replace(b"\n", b"\r\n"),
            raw + b"\n",
            raw.replace(b"\n", b"\r\n") + b"\r\n",
        ]
        expected = parse_mcm(raw)
        for variant in variants:
            self.assertEqual(parse_mcm(variant).pages[0][65].data, expected.pages[0][65].data)


class McmReadTests(unittest.TestCase):
    def test_padding_lines_are_ignored(self):
        raw = write_mcm(parse_mcm(load_stock()))
        lines = mcm_data_lines(raw)
        # Scribble over glyph 5's ten padding lines.
        for line_index in range(54, 64):
            lines[5 * 64 + line_index] = "00000000"
        mutated = ("MAX7456\n" + "\n".join(lines)).encode("ascii")
        self.assertEqual(parse_mcm(mutated).pages[0], parse_mcm(raw).pages[0])

    def test_11_is_transparent(self):
        raw = write_mcm(parse_mcm(load_stock()))
        lines = mcm_data_lines(raw)
        lines[0] = "11111111"  # glyph 0, first line = pixels (0,0)..(3,0)
        mutated = ("MAX7456\n" + "\n".join(lines)).encode("ascii")
        font = parse_mcm(mutated)
        for x in range(4):
            self.assertEqual(get_px(font.pages[0][0], x, 0), CLEAR)
        rewritten = mcm_data_lines(write_mcm(font))
        self.assertEqual(rewritten[0], "01010101")

    def test_rejects_bad_header(self):
        raw = load_stock().replace(b"MAX7456", b"MAX7455", 1)
        with self.assertRaises(FontFormatError) as ctx:
            parse_mcm(raw)
        self.assertEqual(str(ctx.exception), 'Line 1: expected header "MAX7456".')

    def test_rejects_empty_file(self):
        with self.assertRaises(FontFormatError) as ctx:
            parse_mcm(b"")
        self.assertEqual(str(ctx.exception), 'Line 1: expected header "MAX7456".')

    def test_rejects_non_ascii(self):
        with self.assertRaises(FontFormatError) as ctx:
            parse_mcm(b"MAX7456\n\xff\xfe\n")
        self.assertEqual(
            str(ctx.exception),
            "File is not ASCII text; expected a MAX7456 .mcm font.",
        )

    def test_rejects_oversized_file(self):
        with self.assertRaises(FontFormatError) as ctx:
            parse_mcm(b"0" * (MCM_MAX_BYTES + 1))
        self.assertEqual(
            str(ctx.exception), "File is too large to be a MAX7456 .mcm font."
        )

    def test_rejects_too_few_lines(self):
        lines = mcm_data_lines(load_stock())
        for removed in (1, 10, 64):
            raw = ("MAX7456\n" + "\n".join(lines[:-removed])).encode("ascii")
            with self.assertRaises(FontFormatError) as ctx:
                parse_mcm(raw)
            self.assertEqual(
                str(ctx.exception),
                f"Expected {MCM_DATA_LINES} glyph lines after the header, "
                f"found {MCM_DATA_LINES - removed}.",
            )

    def test_rejects_too_many_lines(self):
        lines = mcm_data_lines(load_stock())
        raw = ("MAX7456\n" + "\n".join(lines + ["01010101"])).encode("ascii")
        with self.assertRaises(FontFormatError) as ctx:
            parse_mcm(raw)
        self.assertEqual(
            str(ctx.exception),
            f"Expected {MCM_DATA_LINES} glyph lines after the header, found {MCM_DATA_LINES + 1}.",
        )

    def test_rejects_extra_blank_line(self):
        raw = load_stock() + b"\n\n"
        with self.assertRaises(FontFormatError) as ctx:
            parse_mcm(raw)
        self.assertEqual(
            str(ctx.exception),
            f"Expected {MCM_DATA_LINES} glyph lines after the header, found {MCM_DATA_LINES + 1}.",
        )

    def test_rejects_short_line_with_line_number(self):
        lines = mcm_data_lines(load_stock())
        lines[99] = lines[99][:7]  # data line 100 -> file line 101
        raw = ("MAX7456\n" + "\n".join(lines)).encode("ascii")
        with self.assertRaises(FontFormatError) as ctx:
            parse_mcm(raw)
        self.assertEqual(
            str(ctx.exception), "Line 101: expected 8 binary digits (0 or 1)."
        )

    def test_rejects_long_line(self):
        lines = mcm_data_lines(load_stock())
        lines[0] = "010101010"
        raw = ("MAX7456\n" + "\n".join(lines)).encode("ascii")
        with self.assertRaises(FontFormatError) as ctx:
            parse_mcm(raw)
        self.assertEqual(
            str(ctx.exception), "Line 2: expected 8 binary digits (0 or 1)."
        )

    def test_rejects_invalid_characters(self):
        lines = mcm_data_lines(load_stock())
        for bad in ("0101010X", "0101010 ", "01010102", "        "):
            lines[500] = bad
            raw = ("MAX7456\n" + "\n".join(lines)).encode("ascii")
            with self.assertRaises(FontFormatError) as ctx:
                parse_mcm(raw)
            self.assertEqual(
                str(ctx.exception), "Line 502: expected 8 binary digits (0 or 1)."
            )

    def test_rejects_padding_line_with_bad_characters(self):
        lines = mcm_data_lines(load_stock())
        lines[63] = "0101010x"
        raw = ("MAX7456\n" + "\n".join(lines)).encode("ascii")
        with self.assertRaises(FontFormatError) as ctx:
            parse_mcm(raw)
        self.assertEqual(
            str(ctx.exception), "Line 65: expected 8 binary digits (0 or 1)."
        )


class McmWriteTests(unittest.TestCase):
    def test_quantisation_thresholds(self):
        cases = [
            ((255, 255, 255, 255), (255, 255, 255, 255)),
            ((0, 0, 0, 255), (0, 0, 0, 255)),
            ((255, 255, 255, 0), CLEAR),
            ((255, 255, 255, 127), CLEAR),
            ((255, 255, 255, 128), WHITE),
            ((255, 0, 0, 255), BLACK),
            ((0, 255, 0, 255), WHITE),
            ((0, 0, 255, 255), BLACK),
            ((255, 255, 0, 255), WHITE),
            ((128, 128, 128, 255), WHITE),
            ((127, 127, 127, 255), BLACK),
            ((10, 10, 10, 255), BLACK),
        ]
        glyph = create_glyph(12, 18)
        for i, (rgba, _expected) in enumerate(cases):
            set_px(glyph, i, 0, rgba)
        font = parse_mcm(write_mcm(glyph_font(glyph)))
        out = font.pages[0][0]
        for i, (rgba, expected) in enumerate(cases):
            with self.subTest(rgba=rgba):
                self.assertEqual(get_px(out, i, 0), expected)

    def test_quantise_rgba_boundaries(self):
        self.assertEqual(quantise_rgba(255, 255, 255, 127), osdlib.PIX_TRANSPARENT)
        self.assertEqual(quantise_rgba(255, 255, 255, 128), osdlib.PIX_WHITE)
        self.assertEqual(quantise_rgba(128, 128, 128, 255), osdlib.PIX_WHITE)
        self.assertEqual(quantise_rgba(127, 127, 127, 255), osdlib.PIX_BLACK)

    def test_pixel_order_in_file(self):
        glyph = create_glyph(12, 18)
        set_px(glyph, 5, 3, WHITE)  # pixel index 41 -> line 10, pair 1
        set_px(glyph, 0, 0, BLACK)  # pixel index 0 -> line 0, pair 0
        set_px(glyph, 11, 17, WHITE)  # pixel index 215 -> line 53, pair 3
        lines = mcm_data_lines(write_mcm(glyph_font(glyph)))
        self.assertEqual(lines[0], "00010101")
        self.assertEqual(lines[10], "01100101")
        self.assertEqual(lines[53][6:8], "10")
        for i in range(54, 64):
            self.assertEqual(lines[i], MCM_PAD_LINE)

    def test_all_transparent_glyph_is_canonical(self):
        lines = mcm_data_lines(write_mcm(glyph_font(create_glyph(12, 18))))
        for i in range(54):
            self.assertEqual(lines[i], "01010101")

    def test_write_resamples_larger_glyph(self):
        big = create_glyph(24, 36)
        for y in range(36):
            for x in range(24):
                set_px(big, x, y, WHITE)
        font = glyph_font(big)
        out = parse_mcm(write_mcm(font)).pages[0][0]
        self.assertEqual((out.width, out.height), (12, 18))
        for y in range(18):
            for x in range(12):
                self.assertEqual(get_px(out, x, y), WHITE)

    def test_write_rejects_bad_font(self):
        with self.assertRaises(ValueError):
            write_mcm(OsdFont(pages=[]))
        with self.assertRaises(ValueError):
            write_mcm(OsdFont(pages=[[create_glyph(12, 18)]]))
        with self.assertRaises(ValueError):
            write_mcm(OsdFont(pages=[[create_glyph(12, 18)] * 255]))


class ResampleTests(unittest.TestCase):
    def _pattern(self, w, h):
        glyph = create_glyph(w, h)
        for y in range(h):
            for x in range(w):
                set_px(glyph, x, y, (x, y, (x + y) % 256, 255))
        return glyph

    def test_same_size_copies(self):
        src = self._pattern(12, 18)
        out = resample_glyph(src, 12, 18)
        self.assertEqual(out.data, src.data)
        self.assertIsNot(out.data, src.data)

    def test_analog_to_24x36_is_exact_2x(self):
        src = self._pattern(12, 18)
        out = resample_glyph(src, 24, 36)
        for y in range(36):
            for x in range(24):
                self.assertEqual(get_px(out, x, y), get_px(src, x // 2, y // 2))

    def test_analog_to_36x54_is_exact_3x(self):
        src = self._pattern(12, 18)
        out = resample_glyph(src, 36, 54)
        for y in range(54):
            for x in range(36):
                self.assertEqual(get_px(out, x, y), get_px(src, x // 3, y // 3))

    def test_upscale_is_centred(self):
        src = create_glyph(12, 18)
        set_px(src, 0, 0, WHITE)
        out = resample_glyph(src, 26, 38)  # factor 2 -> 24x36, 1 px border
        for y in range(38):
            for x in range(26):
                expected = WHITE if (1 <= x <= 2 and 1 <= y <= 2) else CLEAR
                self.assertEqual(get_px(out, x, y), expected, (x, y))

    def test_24x36_to_36x54_uses_integer_scale_centred(self):
        src = self._pattern(24, 36)
        out = resample_glyph(src, 36, 54)  # factor 1, offset (6, 9)
        for y in range(54):
            for x in range(36):
                expected = CLEAR
                if 6 <= x < 30 and 9 <= y < 45:
                    expected = get_px(src, x - 6, y - 9)
                self.assertEqual(get_px(out, x, y), expected, (x, y))

    def test_downscale_uses_nearest_centre(self):
        # 24x36 -> 12x18: each output pixel is the centre of a 2x2 block.
        src = self._pattern(24, 36)
        out = resample_glyph(src, 12, 18)
        for y in range(18):
            for x in range(12):
                self.assertEqual(get_px(out, x, y), get_px(src, 2 * x + 1, 2 * y + 1))

        # 36x54 -> 12x18: 3x3 blocks, centre sample.
        src = self._pattern(36, 54)
        out = resample_glyph(src, 12, 18)
        for y in range(18):
            for x in range(12):
                self.assertEqual(get_px(out, x, y), get_px(src, 3 * x + 1, 3 * y + 1))

        # 36x54 -> 24x36: nearest at target pixel centres.
        src = self._pattern(36, 54)
        out = resample_glyph(src, 24, 36)
        for y in range(36):
            for x in range(24):
                sx = ((2 * x + 1) * 36) // (2 * 24)
                sy = ((2 * y + 1) * 54) // (2 * 36)
                self.assertEqual(get_px(out, x, y), get_px(src, sx, sy))


if __name__ == "__main__":
    unittest.main()
