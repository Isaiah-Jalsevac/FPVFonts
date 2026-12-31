import copy
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_site  # noqa: E402
import import_cc0  # noqa: E402
from build_site import ValidationError, build_index, check_outputs, write_outputs  # noqa: E402
from osdlib import parse_mcm, parse_png_sheet  # noqa: E402


def make_site(root: Path) -> dict:
    """Create a minimal valid site tree in root and return its metadata dict."""
    (root / "licenses").mkdir(parents=True)
    shutil.copy(ROOT / "licenses" / "GPL-3.0.txt", root / "licenses" / "GPL-3.0.txt")
    font_dir = root / "fonts" / "betaflight"
    font_dir.mkdir(parents=True)
    shutil.copy(ROOT / "fonts" / "betaflight" / "bold.mcm", font_dir / "bold.mcm")
    meta = json.loads((ROOT / "fonts" / "betaflight" / "betaflight-bold.json").read_text())
    write_meta(root, meta)
    return meta


def write_meta(root: Path, meta: dict, collection: str = "betaflight", filename: str | None = None) -> None:
    directory = root / "fonts" / collection
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (filename or f"{meta['id']}.json")
    path.write_text(json.dumps(meta))


class RepoSiteTests(unittest.TestCase):
    def test_repository_index_is_valid_and_current(self):
        index, previews = build_index(ROOT)
        self.assertEqual(index["schema"], 1)
        fonts = index["fonts"]
        self.assertEqual(len(fonts), 19)
        ids = [font["id"] for font in fonts]
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(check_outputs(ROOT, index, previews), [])

        collections = {font["collection"] for font in fonts}
        self.assertEqual(collections, {"betaflight", "cc0", "material", "vanta"})
        for font in fonts:
            with self.subTest(font=font["id"]):
                self.assertEqual(font["firmware"], ["betaflight"])
                self.assertEqual(font["layout"], "betaflight")
                kinds = [entry["format"] for entry in font["files"]]
                expected_galleries = []
                if "mcm" in kinds:
                    expected_galleries.append("analog")
                if "png" in kinds:
                    expected_galleries.append("hd")
                self.assertEqual(font["galleries"], expected_galleries)
                for file_entry in font["files"]:
                    raw = (ROOT / file_entry["path"]).read_bytes()
                    self.assertEqual(file_entry["bytes"], len(raw))
                    self.assertEqual(file_entry["sha256"], hashlib.sha256(raw).hexdigest())
                    if file_entry["format"] == "mcm":
                        parse_mcm(raw)
                        self.assertEqual(
                            file_entry["encoding"],
                            {"kind": "mcm", "cell": [12, 18], "pages": 1},
                        )
                    else:
                        parsed = parse_png_sheet(raw)
                        cell = [parsed.pages[0][0].width, parsed.pages[0][0].height]
                        self.assertIn(tuple(cell), ((24, 36), (36, 54)))
                        self.assertEqual(
                            file_entry["encoding"],
                            {"kind": "png", "cell": cell, "pages": len(parsed.pages)},
                        )
                self.assertEqual(len(font["previews"]), 4 * len(expected_galleries))
                self.assertEqual({p["gallery"] for p in font["previews"]}, set(expected_galleries))
                self.assertEqual(
                    [p["id"] for p in font["previews"]],
                    ["cover", "cruise", "long-range", "race"] * len(expected_galleries),
                )
                for preview in font["previews"]:
                    self.assertEqual(preview["kind"], "cover" if preview["id"] == "cover" else "scene")
                    self.assertTrue(preview["title"])
                    self.assertTrue((ROOT / preview["path"]).is_file())
                    with Image.open(ROOT / preview["path"]) as image:
                        self.assertEqual(image.size, (preview["width"], preview["height"]))
                    if preview["gallery"] == "analog":
                        self.assertEqual((preview["width"], preview["height"]), (720, 576))
                    else:
                        self.assertIn(
                            (preview["width"], preview["height"]),
                            ((1908, 1080), (1272, 720)),
                        )
                for licence in font["licenses"]:
                    self.assertTrue((ROOT / licence["file"]).is_file())
                    self.assertTrue(licence["source"].startswith("https://"))
                if "commit" in font["source"]:
                    self.assertIn(font["source"]["commit"], font["source"]["url"])
                else:
                    # A release-pinned source (no source commit in the URL).
                    self.assertIn("/releases/tag/", font["source"]["url"])

        betaflight = [f for f in fonts if f["collection"] == "betaflight"]
        self.assertEqual(len(betaflight), 10)
        self.assertTrue(all(f["galleries"] == ["analog"] for f in betaflight))
        for font in betaflight:
            licences = font["licenses"]
            self.assertEqual(len(licences), 1)
            self.assertEqual(licences[0]["part"], "whole")
            self.assertEqual(licences[0]["spdx"], "GPL-3.0-or-later")

        material = [f for f in fonts if f["collection"] == "material"]
        self.assertEqual([f["id"] for f in material], ["material-osd"])
        material_osd = material[0]
        self.assertEqual(material_osd["author"], "Dan (Knifa)")
        self.assertEqual(material_osd["galleries"], ["hd"])
        self.assertEqual(material_osd["licenses"][0]["spdx"], "CC-BY-SA-4.0")
        encodings = sorted(entry["encoding"]["cell"] for entry in material_osd["files"])
        self.assertEqual(encodings, [[24, 36], [36, 54]])
        for entry in material_osd["files"]:
            self.assertEqual(entry["encoding"]["pages"], 1)
        self.assertEqual(
            [p["path"] for p in material_osd["previews"]],
            [
                "previews/material/material-osd-36x54-hd-cover.png",
                "previews/material/material-osd-36x54-hd-cruise.png",
                "previews/material/material-osd-36x54-hd-long-range.png",
                "previews/material/material-osd-36x54-hd-race.png",
            ],
        )

        vanta = [f for f in fonts if f["collection"] == "vanta"]
        self.assertEqual([f["id"] for f in vanta], ["vanta", "vanta-cyan"])
        self.assertEqual([f["name"] for f in vanta], ["Vanta", "Vanta Cyan"])
        for font in vanta:
            self.assertEqual(font["author"], "Isaiah Jalsevac")
            self.assertEqual(font["firmware"], ["betaflight"])
            self.assertEqual(font["layout"], "betaflight")
            self.assertEqual(font["galleries"], ["hd"])
            self.assertEqual(len(font["files"]), 1)
            self.assertEqual(font["files"][0]["format"], "png")
            self.assertEqual(font["files"][0]["encoding"], {"kind": "png", "cell": [36, 54], "pages": 1})
            self.assertEqual(len(font["previews"]), 4)
            self.assertEqual([p["id"] for p in font["previews"]], ["cover", "cruise", "long-range", "race"])
            preview = font["previews"][0]
            self.assertEqual(preview["gallery"], "hd")
            self.assertEqual(preview["kind"], "cover")
            self.assertEqual((preview["width"], preview["height"]), (1908, 1080))
            licences = font["licenses"]
            self.assertEqual(len(licences), 1)
            self.assertEqual(licences[0]["part"], "whole")
            self.assertEqual(licences[0]["spdx"], "GPL-3.0-or-later")
            self.assertIn(font["source"]["commit"], font["source"]["url"])

        cc0 = [f for f in fonts if f["collection"] == "cc0"]
        self.assertEqual(len(cc0), 6)
        for font in cc0:
            parts = {l["part"]: l for l in font["licenses"]}
            self.assertEqual(set(parts), {"letters", "icons"})
            self.assertEqual(parts["letters"]["spdx"], "CC0-1.0")
            self.assertEqual(parts["icons"]["spdx"], "CC0-1.0")

    def test_cli_check_passes(self):
        self.assertEqual(build_site.main(["--check"]), 0)

    def test_static_v1_fallback_respects_v2_publication_flags(self):
        index, _ = build_index(ROOT)
        publication_data = build_site.load_v2_publication_data(ROOT)
        self.assertIsNotNone(publication_data)
        static_list = build_site.render_static_list(index, "all", publication_data)
        self.assertIn("Downloads withheld pending publication review.", static_list)
        self.assertNotIn('href="fonts/material/material-osd-36x54.png"', static_list)
        self.assertNotIn('href="fonts/material/material-osd-24x36.png"', static_list)

        pages = build_site.build_pages(ROOT, index)
        material_page = pages["font/material-osd.html"]
        self.assertNotIn("og:image", material_page)
        self.assertIn("Details, recorded compatibility information and licensing for Material OSD.", material_page)

    def test_github_pages_excludes_unpublished_material_assets(self):
        config = json.loads((ROOT / "_config.yml").read_text(encoding="utf-8"))
        self.assertEqual(set(config["exclude"]), {"fonts/material", "previews/material"})
        document = json.loads((ROOT / "data" / "fonts-v2.json").read_text(encoding="utf-8"))
        material = next(font for font in document["fonts"] if font["id"] == "material-osd")
        self.assertTrue(all(artifact["published"] is False for artifact in material["artifacts"]))

    def test_sitemap_omits_legacy_redirect_and_lists_all_detail_pages(self):
        index, _ = build_index(ROOT)
        sitemap = ET.fromstring(build_site.build_pages(ROOT, index)["sitemap.xml"])
        locations = {
            node.text
            for node in sitemap.findall("{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc")
        }
        expected = {
            build_site.SITE_URL,
            build_site.SITE_URL + "convert.html",
            build_site.SITE_URL + "install.html",
            *(build_site.SITE_URL + f"font/{font['id']}.html" for font in index["fonts"]),
        }
        self.assertEqual(locations, expected)
        self.assertNotIn(build_site.SITE_URL + "hd.html", locations)

    def test_cc0_import_matches_committed_fonts(self):
        self.assertEqual(import_cc0.main(["--check"]), 0)


class TempSiteTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.meta = make_site(self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def assertInvalid(self, meta: dict, fragment: str, **kwargs):
        write_meta(self.root, self.meta)
        write_meta(self.root, meta, **kwargs)
        # Remove the original valid metadata when writing a differently named one.
        with self.assertRaises(ValidationError) as ctx:
            build_index(self.root)
        self.assertIn(fragment, str(ctx.exception))

    def test_write_and_check_round_trip(self):
        index, previews = build_index(self.root)
        changed = write_outputs(self.root, index, previews)
        self.assertIn("data/fonts.json", changed)
        self.assertIn("previews/betaflight/bold-analog-cover.png", changed)
        self.assertIn("previews/betaflight/bold-analog-cruise.png", changed)
        self.assertEqual(check_outputs(self.root, index, previews), [])
        self.assertEqual(write_outputs(self.root, index, previews), [])

    def test_background_changes_generated_previews(self):
        index, previews = build_index(self.root)
        write_outputs(self.root, index, previews)
        cruise = self.root / "previews" / "betaflight" / "bold-analog-cruise.png"
        cover = self.root / "previews" / "betaflight" / "bold-analog-cover.png"
        before_cruise = cruise.read_bytes()
        before_cover = cover.read_bytes()
        backgrounds = self.root / "assets" / "backgrounds"
        backgrounds.mkdir(parents=True)
        Image.new("RGB", (64, 64), (1, 2, 3)).save(backgrounds / "cruise.png")
        Image.new("RGB", (64, 64), (4, 5, 6)).save(backgrounds / "default.png")
        index2, previews2 = build_index(self.root)
        problems = check_outputs(self.root, index2, previews2)
        self.assertTrue(any("bold-analog-cruise.png" in p and "stale" in p for p in problems))
        self.assertTrue(any("bold-analog-cover.png" in p and "stale" in p for p in problems))
        write_outputs(self.root, index2, previews2)
        self.assertNotEqual(before_cruise, cruise.read_bytes())
        self.assertNotEqual(before_cover, cover.read_bytes())
        self.assertEqual(check_outputs(self.root, index2, previews2), [])

    def test_check_detects_stale_index(self):
        index, previews = build_index(self.root)
        write_outputs(self.root, index, previews)
        data_path = self.root / "data" / "fonts.json"
        data_path.write_text(data_path.read_text() + " ")
        problems = check_outputs(self.root, index, previews)
        self.assertTrue(any("data/fonts.json" in p and "stale" in p for p in problems))

    def test_check_detects_missing_and_altered_preview(self):
        index, previews = build_index(self.root)
        write_outputs(self.root, index, previews)
        preview_path = self.root / "previews" / "betaflight" / "bold-analog-cover.png"
        with Image.open(preview_path) as image:
            changed = image.copy()
        changed.putpixel((0, 0), (1, 2, 3))
        changed.save(preview_path)
        problems = check_outputs(self.root, index, previews)
        self.assertTrue(any("stale" in p for p in problems))
        preview_path.unlink()
        problems = check_outputs(self.root, index, previews)
        self.assertTrue(any("missing preview" in p for p in problems))

    def test_check_detects_extra_preview(self):
        index, previews = build_index(self.root)
        write_outputs(self.root, index, previews)
        extra = self.root / "previews" / "betaflight" / "old-analog.png"
        extra.write_bytes((self.root / "previews" / "betaflight" / "bold-analog-cover.png").read_bytes())
        problems = check_outputs(self.root, index, previews)
        self.assertTrue(any("old-analog.png" in p and "not generated" in p for p in problems))

    def test_missing_field_rejected(self):
        meta = copy.deepcopy(self.meta)
        del meta["author"]
        self.assertInvalid(meta, "missing field")

    def test_unknown_field_rejected(self):
        meta = copy.deepcopy(self.meta)
        meta["extra"] = 1
        self.assertInvalid(meta, "unknown field")

    def test_bad_id_rejected(self):
        meta = copy.deepcopy(self.meta)
        meta["id"] = "Betaflight-Bold"
        self.assertInvalid(meta, "id", filename="Betaflight-Bold.json")

    def test_filename_must_match_id(self):
        meta = copy.deepcopy(self.meta)
        self.assertInvalid(meta, "file name must match id", filename="wrong.json")

    def test_commit_must_match_url(self):
        meta = copy.deepcopy(self.meta)
        meta["source"]["commit"] = "0" * 40
        self.assertInvalid(meta, "pinned commit")

    def test_license_file_must_exist(self):
        meta = copy.deepcopy(self.meta)
        meta["licenses"][0]["file"] = "licenses/missing.txt"
        self.assertInvalid(meta, "licence text not found")

    def test_whole_license_cannot_mix_with_parts(self):
        meta = copy.deepcopy(self.meta)
        meta["licenses"].append({"part": "icons", "spdx": "CC0-1.0", "name": "CC0",
                                 "file": "licenses/GPL-3.0.txt", "source": "https://example.com"})
        self.assertInvalid(meta, "cannot be combined")

    def test_duplicate_license_part_rejected(self):
        meta = copy.deepcopy(self.meta)
        entry = copy.deepcopy(meta["licenses"][0])
        entry["part"] = "letters"
        meta["licenses"] = [entry, copy.deepcopy(entry)]
        self.assertInvalid(meta, "duplicate licence part")

    def test_file_outside_collection_rejected(self):
        meta = copy.deepcopy(self.meta)
        meta["files"][0]["path"] = "fonts/cc0/bold.mcm"
        self.assertInvalid(meta, "must be inside fonts/betaflight/")

    def test_uppercase_path_rejected(self):
        meta = copy.deepcopy(self.meta)
        meta["files"][0]["path"] = "fonts/betaflight/Bold.mcm"
        self.assertInvalid(meta, "invalid path")

    def test_unreferenced_font_file_rejected(self):
        shutil.copy(self.root / "fonts" / "betaflight" / "bold.mcm",
                    self.root / "fonts" / "betaflight" / "stray.mcm")
        with self.assertRaises(ValidationError) as ctx:
            build_index(self.root)
        self.assertIn("not referenced", str(ctx.exception))

    def test_invalid_mcm_rejected(self):
        (self.root / "fonts" / "betaflight" / "bold.mcm").write_text("not a font")
        with self.assertRaises(ValidationError) as ctx:
            build_index(self.root)
        self.assertIn("invalid .mcm font", str(ctx.exception))

    def test_unsupported_firmware_rejected(self):
        meta = copy.deepcopy(self.meta)
        meta["firmware"] = ["inav"]
        self.assertInvalid(meta, "unsupported firmware")

    def test_collection_must_match_directory(self):
        write_meta(self.root, self.meta, collection="cc0")
        with self.assertRaises(ValidationError) as ctx:
            build_index(self.root)
        self.assertIn("does not match directory", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
