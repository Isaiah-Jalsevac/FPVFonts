"""Validate the v1 sources, generate their previews and write data/fonts.json.

Run from the repository root:
    python3 scripts/build_site.py           # regenerate previews + index
    python3 scripts/build_site.py --check   # fail if generated files are stale

The Core-generated data/fonts-v2.json is read only to honor publication flags
in the static page fallback and Open Graph metadata. This script still writes
the v1 index and its previews.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
from pathlib import Path

from PIL import Image

from osdlib import FontFormatError, MCM_CELL, OsdFont, parse_mcm, parse_png_sheet
from previews import render_previews

ROOT = Path(__file__).resolve().parent.parent

ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
COLLECTION_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FONT_PATH_RE = re.compile(r"^[a-z0-9][a-z0-9._/-]*$")
LICENSE_PATH_RE = re.compile(r"^licenses/[A-Za-z0-9][A-Za-z0-9._/-]*$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")

ALLOWED_FIRMWARE = {"betaflight"}
ALLOWED_LAYOUTS = {"betaflight"}
ALLOWED_FORMATS = {"mcm", "png"}
ALLOWED_PARTS = {"whole", "letters", "icons"}

TOP_KEYS = {"id", "name", "collection", "author", "firmware", "layout", "source", "licenses", "files"}


class ValidationError(Exception):
    """Raised when metadata or font files are invalid."""


def _require_keys(obj: object, where: str, required: set[str], optional: set[str] = set()) -> dict:
    if not isinstance(obj, dict):
        raise ValidationError(f"{where}: expected a JSON object.")
    keys = set(obj)
    missing = sorted(required - keys)
    if missing:
        raise ValidationError(f"{where}: missing field(s): {', '.join(missing)}.")
    unknown = sorted(keys - required - optional)
    if unknown:
        raise ValidationError(f"{where}: unknown field(s): {', '.join(unknown)}.")
    return obj


def _check_text(value: object, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{where}: expected a non-empty string.")
    return value


def _check_url(value: object, where: str) -> str:
    url = _check_text(value, where)
    if not url.startswith("https://"):
        raise ValidationError(f"{where}: expected an https:// URL.")
    return url


def _check_relative_path(value: object, where: str, regex: re.Pattern[str]) -> str:
    path = _check_text(value, where)
    if not regex.fullmatch(path):
        raise ValidationError(f"{where}: invalid path {path!r}.")
    if ".." in path.split("/") or "//" in path or path.endswith("/"):
        raise ValidationError(f"{where}: path must stay inside the repository: {path!r}.")
    return path


def _validate_source(source: object, where: str) -> dict:
    source = _require_keys(source, where, {"label", "url"}, {"commit"})
    _check_text(source["label"], f"{where}.label")
    url = _check_url(source["url"], f"{where}.url")
    if "commit" in source:
        commit = _check_text(source["commit"], f"{where}.commit")
        if not COMMIT_RE.fullmatch(commit):
            raise ValidationError(f"{where}.commit: expected a 40-character lowercase hex commit.")
        if commit not in url:
            raise ValidationError(f"{where}.url: must link to the pinned commit.")
    return source


def _validate_license(license_entry: object, where: str, root: Path) -> dict:
    license_entry = _require_keys(license_entry, where, {"part", "spdx", "name", "file", "source"})
    part = _check_text(license_entry["part"], f"{where}.part")
    if part not in ALLOWED_PARTS:
        raise ValidationError(f"{where}.part: expected one of whole, letters, icons.")
    _check_text(license_entry["spdx"], f"{where}.spdx")
    _check_text(license_entry["name"], f"{where}.name")
    file_path = _check_relative_path(license_entry["file"], f"{where}.file", LICENSE_PATH_RE)
    if not (root / file_path).is_file():
        raise ValidationError(f"{where}.file: licence text not found: {file_path}.")
    _check_url(license_entry["source"], f"{where}.source")
    return license_entry


def _validate_licenses(licenses: object, where: str, root: Path) -> list[dict]:
    if not isinstance(licenses, list) or not licenses:
        raise ValidationError(f"{where}: expected a non-empty list.")
    result = []
    parts = set()
    for index, entry in enumerate(licenses):
        checked = _validate_license(entry, f"{where}[{index}]", root)
        part = checked["part"]
        if part in parts:
            raise ValidationError(f"{where}: duplicate licence part {part!r}.")
        parts.add(part)
        result.append(checked)
    if "whole" in parts and len(parts) > 1:
        raise ValidationError(f"{where}: 'whole' cannot be combined with other licence parts.")
    return result


def _validate_files(files: object, where: str, collection: str, root: Path) -> list[dict]:
    if not isinstance(files, list) or not files:
        raise ValidationError(f"{where}: expected a non-empty list.")
    prefix = f"fonts/{collection}/"
    result = []
    seen = set()
    for index, entry in enumerate(files):
        entry_where = f"{where}[{index}]"
        entry = _require_keys(entry, entry_where, {"path", "format"})
        path = _check_relative_path(entry["path"], f"{entry_where}.path", FONT_PATH_RE)
        if not path.startswith(prefix) or path == prefix:
            raise ValidationError(f"{entry_where}.path: must be inside {prefix}.")
        if path in seen:
            raise ValidationError(f"{entry_where}.path: duplicate file {path}.")
        seen.add(path)
        fmt = _check_text(entry["format"], f"{entry_where}.format")
        if fmt not in ALLOWED_FORMATS:
            raise ValidationError(f"{entry_where}.format: expected 'mcm' or 'png'.")
        if not (root / path).is_file():
            raise ValidationError(f"{entry_where}.path: font file not found: {path}.")
        result.append(entry)
    return result


def _validate_font(meta: object, where: str, root: Path) -> dict:
    meta = _require_keys(meta, where, TOP_KEYS)
    font_id = _check_text(meta["id"], f"{where}.id")
    if not ID_RE.fullmatch(font_id):
        raise ValidationError(f"{where}.id: expected lowercase letters, digits and hyphens.")
    _check_text(meta["name"], f"{where}.name")
    collection = _check_text(meta["collection"], f"{where}.collection")
    if not COLLECTION_RE.fullmatch(collection):
        raise ValidationError(f"{where}.collection: expected lowercase letters, digits and hyphens.")
    _check_text(meta["author"], f"{where}.author")

    firmware = meta["firmware"]
    if not isinstance(firmware, list) or not firmware:
        raise ValidationError(f"{where}.firmware: expected a non-empty list.")
    if len(set(firmware)) != len(firmware):
        raise ValidationError(f"{where}.firmware: duplicate entries.")
    for item in firmware:
        if item not in ALLOWED_FIRMWARE:
            raise ValidationError(
                f"{where}.firmware: unsupported firmware {item!r} (supported: betaflight)."
            )

    if meta["layout"] not in ALLOWED_LAYOUTS:
        raise ValidationError(f"{where}.layout: expected 'betaflight'.")

    _validate_source(meta["source"], f"{where}.source")
    _validate_licenses(meta["licenses"], f"{where}.licenses", root)
    _validate_files(meta["files"], f"{where}.files", collection, root)
    return meta


def load_fonts(root: Path) -> list[dict]:
    """Load and validate all metadata files under fonts/<collection>/."""
    fonts_dir = root / "fonts"
    if not fonts_dir.is_dir():
        raise ValidationError("fonts/ directory not found.")
    metas: list[dict] = []
    seen_ids: set[str] = set()
    seen_paths: set[str] = set()
    referenced_files: set[str] = set()

    for entry in sorted(fonts_dir.iterdir()):
        if entry.name.startswith("."):
            continue
        if not entry.is_dir():
            raise ValidationError(f"fonts/{entry.name}: unexpected file; expected collection directories.")
        collection = entry.name
        if not COLLECTION_RE.fullmatch(collection):
            raise ValidationError(f"fonts/{collection}: invalid collection directory name.")
        json_files = sorted(entry.glob("*.json"))
        if not json_files:
            raise ValidationError(f"fonts/{collection}: no metadata files found.")
        if any(p.is_dir() for p in entry.iterdir()):
            raise ValidationError(f"fonts/{collection}: nested directories are not allowed.")
        for meta_path in json_files:
            rel = meta_path.relative_to(root).as_posix()
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ValidationError(f"{rel}: invalid JSON: {exc}.") from None
            _validate_font(meta, rel, root)
            if meta["collection"] != collection:
                raise ValidationError(
                    f"{rel}: collection {meta['collection']!r} does not match directory {collection!r}."
                )
            if meta_path.name != f"{meta['id']}.json":
                raise ValidationError(f"{rel}: file name must match id ({meta['id']}.json).")
            if meta["id"] in seen_ids:
                raise ValidationError(f"{rel}: duplicate font id {meta['id']!r}.")
            seen_ids.add(meta["id"])
            for file_entry in meta["files"]:
                path = file_entry["path"]
                if path in seen_paths:
                    raise ValidationError(f"{rel}: file {path} is listed by more than one font.")
                seen_paths.add(path)
                referenced_files.add(path)
            metas.append(meta)

        for child in sorted(entry.iterdir()):
            if child.name.endswith(".json"):
                continue
            rel = child.relative_to(root).as_posix()
            if rel not in referenced_files:
                raise ValidationError(f"{rel}: font file is not referenced by any metadata file.")

    metas.sort(key=lambda item: item["id"])
    return metas


def _preview_path(file_path: str, gallery: str, scene_id: str) -> str:
    path = Path(file_path)
    return f"previews/{path.parent.name}/{path.stem}-{gallery}-{scene_id}.png"


def build_index(root: Path) -> tuple[dict, dict[str, Image.Image]]:
    """Validate fonts and build the generated index plus rendered previews."""
    metas = load_fonts(root)
    fonts: list[dict] = []
    previews: dict[str, Image.Image] = {}
    background_dir = root / "assets" / "backgrounds"

    def add_previews(rel: str, parsed: OsdFont, gallery: str) -> list[dict]:
        entries = []
        for scene, image in render_previews(parsed, gallery, background_dir):
            preview_path = _preview_path(rel, gallery, scene["id"])
            previews[preview_path] = image
            entries.append(
                {
                    "id": scene["id"],
                    "title": scene["title"],
                    "kind": scene["kind"],
                    "gallery": gallery,
                    "path": preview_path,
                    "width": image.width,
                    "height": image.height,
                }
            )
        return entries

    for meta in metas:
        collection = meta["collection"]
        files = []
        galleries: list[str] = []
        font_previews: list[dict] = []
        analog_candidate: tuple[str, OsdFont] | None = None
        hd_candidates: list[tuple[int, int, str, OsdFont]] = []
        for entry in meta["files"]:
            rel = entry["path"]
            raw = (root / rel).read_bytes()
            if entry["format"] == "mcm":
                try:
                    parsed: OsdFont = parse_mcm(raw)
                except FontFormatError as exc:
                    raise ValidationError(f"{rel}: invalid .mcm font: {exc}") from None
                encoding = {"kind": "mcm", "cell": list(MCM_CELL), "pages": 1}
                if "analog" not in galleries:
                    galleries.append("analog")
                if analog_candidate is None:
                    analog_candidate = (rel, parsed)
            else:
                try:
                    parsed = parse_png_sheet(raw)
                except FontFormatError as exc:
                    raise ValidationError(f"{rel}: invalid PNG font sheet: {exc}") from None
                cell_w = parsed.pages[0][0].width
                cell_h = parsed.pages[0][0].height
                encoding = {
                    "kind": "png",
                    "cell": [cell_w, cell_h],
                    "pages": len(parsed.pages),
                }
                if "hd" not in galleries:
                    galleries.append("hd")
                hd_candidates.append((cell_w, cell_h, rel, parsed))
            files.append(
                {
                    "path": rel,
                    "format": entry["format"],
                    "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "encoding": encoding,
                }
            )

        if analog_candidate is not None:
            rel, parsed = analog_candidate
            font_previews.extend(add_previews(rel, parsed, "analog"))

        if hd_candidates:
            # Use the largest cell size available for the gallery previews.
            cell_w, cell_h, rel, parsed = max(hd_candidates, key=lambda item: item[0])
            font_previews.extend(add_previews(rel, parsed, "hd"))
        fonts.append(
            {
                "id": meta["id"],
                "name": meta["name"],
                "collection": collection,
                "author": meta["author"],
                "firmware": meta["firmware"],
                "layout": meta["layout"],
                "source": meta["source"],
                "licenses": meta["licenses"],
                "files": files,
                "galleries": galleries,
                "previews": font_previews,
            }
        )
    return {"schema": 1, "fonts": fonts}, previews


def serialize_index(index: dict) -> str:
    return json.dumps(index, indent=2, ensure_ascii=False) + "\n"


GALLERY_PAGES = {"all": "index.html"}
SITE_URL = "https://isaiah-jalsevac.github.io/FPVFonts/"
STATIC_RE = re.compile(r"(<!-- fonts:start -->\n).*?(<!-- fonts:end -->)", re.DOTALL)


def load_v2_publication_data(root: Path) -> dict | None:
    """Read Core's generated publication flags for the v2-served page shells."""
    path = root / "data" / "fonts-v2.json"
    if not path.is_file():
        return None
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationError(f"data/fonts-v2.json: invalid JSON: {exc}.") from None
    if document.get("schemaVersion") != 2 or not isinstance(document.get("fonts"), list):
        raise ValidationError("data/fonts-v2.json: expected a production v2 font index.")

    published_paths: set[str] = set()
    published_previews: set[str] = set()
    reviews: dict[str, str] = {}
    for font in document["fonts"]:
        artifact_publication = {
            artifact.get("id"): artifact.get("published") is True
            for artifact in font.get("artifacts", [])
            if isinstance(artifact, dict)
        }
        for artifact in font.get("artifacts", []):
            if artifact.get("published") is True and isinstance(artifact.get("path"), str):
                published_paths.add(artifact["path"])
        for preview in font.get("previews", []):
            artifact_ids = preview.get("artifactIds", [])
            if not artifact_ids or all(artifact_publication.get(artifact_id, False) for artifact_id in artifact_ids):
                if isinstance(preview.get("path"), str):
                    published_previews.add(preview["path"])
        review = font.get("publicationReview")
        if isinstance(review, dict) and isinstance(review.get("status"), str):
            reviews[font.get("id", "")] = review["status"]
    return {
        "artifactPaths": published_paths,
        "previewPaths": published_previews,
        "reviews": reviews,
    }


def render_static_list(index: dict, gallery: str, publication_data: dict | None = None) -> str:
    """Plain HTML list of a gallery's fonts, for crawlers and no-script visitors."""
    items = []
    for font in index["fonts"]:
        if gallery != "all" and gallery not in font["galleries"]:
            continue
        links = []
        for entry in font["files"]:
            if (
                publication_data is not None
                and entry["path"] not in publication_data["artifactPaths"]
            ):
                continue
            cell_w, cell_h = entry["encoding"]["cell"]
            label = ".mcm" if entry["format"] == "mcm" else f"{cell_w}×{cell_h} PNG"
            links.append(f'<a href="{html.escape(entry["path"])}" download>{label}</a>')
        download_text = ", ".join(links)
        if not download_text:
            review = (publication_data or {}).get("reviews", {}).get(font["id"])
            download_text = (
                "Downloads withheld pending publication review."
                if review and review != "cleared"
                else "No downloadable artifact is recorded."
            )
        items.append(
            '<li><a href="font/{}.html">{}</a> by {}: {}</li>\n'.format(
                font["id"], html.escape(font["name"]), html.escape(font["author"]), download_text
            )
        )
    return '<ul class="static-fonts">\n' + "".join(items) + "</ul>\n"


def _page_parts(index_html: str) -> tuple[str, str, str]:
    """Reuse the theme script, header and footer of index.html one level down."""
    parts = []
    for pattern in (r"  <script>.*?</script>\n", r"  <header.*?</header>\n", r"  <footer.*?</footer>\n"):
        match = re.search(pattern, index_html, re.DOTALL)
        if match is None:
            raise ValidationError("index.html: missing theme script, header or footer.")
        block = match.group(0).replace(' aria-current="page"', "")
        parts.append(re.sub(r'href="([a-z]+\.html)"', r'href="../\1"', block))
    return parts[0], parts[1], parts[2]


def render_font_page(
    font: dict,
    parts: tuple[str, str, str],
    published_preview_paths: set[str] | None = None,
) -> str:
    """Render the static shell for a v2-driven font detail page."""
    script, header, footer = parts
    esc = html.escape
    font_id = font["id"]
    name = font["name"]
    url = f"{SITE_URL}font/{font_id}.html"
    title = f"{name} — FPVFonts"
    previews = font["previews"]
    if published_preview_paths is not None:
        previews = [preview for preview in previews if preview["path"] in published_preview_paths]
    description = (
        f"Details, compatibility records, licences and previews for {name}."
        if previews
        else f"Details, recorded compatibility information and licensing for {name}."
    )
    cover = next((p for p in previews if p["kind"] == "cover"), None)
    og_image = (
        f'  <meta property="og:image" content="{esc(SITE_URL + cover["path"])}">\n'
        if cover is not None
        else ""
    )
    return f"""<!doctype html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
  <link rel="canonical" href="{esc(url)}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:url" content="{esc(url)}">
{og_image}  <meta name="twitter:card" content="summary_large_image">
  <meta name="theme-color" content="#191713">
  <link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="../css/site.css?v=11">
{script}</head>
<body data-page="font" data-font-id="{esc(font_id)}">
  <a class="skip-link" href="#main">Skip to content</a>
{header}  <main id="main" class="wrap font-detail">
    <div id="font-detail">
      <p id="font-detail-loading" class="count">Loading font details…</p>
    </div>
    <noscript>
      <p class="alert">Font details and previews need JavaScript. <a href="../index.html">Return to the gallery</a>.</p>
    </noscript>
  </main>
{footer}  <div id="preview-dialog" class="preview-dialog" role="dialog" aria-modal="true" aria-labelledby="preview-title" hidden>
    <div class="preview-dialog-panel">
      <div class="preview-dialog-header">
        <h2 id="preview-title" class="preview-dialog-title"></h2>
        <button id="preview-close" class="preview-control" type="button">Close</button>
      </div>
      <figure class="preview-figure">
        <picture class="preview-picture">
          <source id="preview-image-source" type="image/webp">
          <img id="preview-image" class="preview-dialog-image" alt="" decoding="async">
        </picture>
        <figcaption class="preview-dialog-footer">
          <span id="preview-count" class="preview-count" aria-live="polite"></span>
          <span class="preview-nav">
            <button id="preview-prev" class="preview-control" type="button">Previous</button>
            <button id="preview-next" class="preview-control" type="button">Next</button>
          </span>
        </figcaption>
      </figure>
    </div>
  </div>

  <script type="module" src="../js/theme.js?v=3"></script>
  <script type="module" src="../js/font-page.js?v=4"></script>
</body>
</html>
"""

def render_sitemap(index: dict) -> str:
    paths = ["", "convert.html", "install.html"]
    paths += [f"font/{font['id']}.html" for font in index["fonts"]]
    urls = "".join(f"  <url>\n    <loc>{SITE_URL}{path}</loc>\n  </url>\n" for path in paths)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n"
    )


def build_pages(root: Path, index: dict) -> dict[str, str]:
    """Return the expected text of every generated or partly generated page."""
    pages = {}
    publication_data = load_v2_publication_data(root)
    for gallery, name in GALLERY_PAGES.items():
        path = root / name
        if not path.is_file():
            continue
        block = render_static_list(index, gallery, publication_data)
        pages[name] = STATIC_RE.sub(
            lambda m: m.group(1) + block + m.group(2), path.read_text(encoding="utf-8")
        )
    if "index.html" in pages:
        parts = _page_parts(pages["index.html"])
        published_preview_paths = (
            publication_data["previewPaths"] if publication_data is not None else None
        )
        for font in index["fonts"]:
            pages[f"font/{font['id']}.html"] = render_font_page(
                font,
                parts,
                published_preview_paths,
            )
        pages["sitemap.xml"] = render_sitemap(index)
    return pages


def _read(path: Path) -> str | None:
    return path.read_text(encoding="utf-8") if path.is_file() else None


def write_outputs(root: Path, index: dict, previews: dict[str, Image.Image]) -> list[str]:
    """Write previews and data/fonts.json; return the paths that changed."""
    changed: list[str] = []
    for rel, image in sorted(previews.items()):
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            try:
                with Image.open(target) as existing:
                    same = (
                        existing.size == image.size
                        and existing.convert("RGB").tobytes() == image.tobytes()
                    )
            except OSError:
                same = False
        else:
            same = False
        if not same:
            image.save(target, format="PNG", optimize=True)
            changed.append(rel)

    data_rel = "data/fonts.json"
    index_text = serialize_index(index)
    data_path = root / data_rel
    data_path.parent.mkdir(parents=True, exist_ok=True)
    if not data_path.exists() or data_path.read_text(encoding="utf-8") != index_text:
        data_path.write_text(index_text, encoding="utf-8")
        changed.append(data_rel)
    for rel, text in build_pages(root, index).items():
        if _read(root / rel) != text:
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text, encoding="utf-8")
            changed.append(rel)
    return changed


def check_outputs(root: Path, index: dict, previews: dict[str, Image.Image]) -> list[str]:
    """Return a list of problems with generated previews and data/fonts.json."""
    problems: list[str] = []
    expected_previews = set(previews)
    for rel, image in sorted(previews.items()):
        target = root / rel
        if not target.is_file():
            problems.append(f"{rel}: missing preview (run python3 scripts/build_site.py).")
            continue
        try:
            with Image.open(target) as existing:
                if existing.size != image.size or existing.convert("RGB").tobytes() != image.tobytes():
                    problems.append(f"{rel}: preview is stale (run python3 scripts/build_site.py).")
        except OSError as exc:
            problems.append(f"{rel}: unreadable preview: {exc}.")

    previews_dir = root / "previews"
    if previews_dir.is_dir():
        for path in sorted(previews_dir.rglob("*.png")):
            rel = path.relative_to(root).as_posix()
            if rel not in expected_previews:
                problems.append(f"{rel}: preview is not generated by any font metadata.")

    data_rel = "data/fonts.json"
    data_path = root / data_rel
    expected = serialize_index(index)
    if not data_path.is_file():
        problems.append(f"{data_rel}: missing generated index (run python3 scripts/build_site.py).")
    elif data_path.read_text(encoding="utf-8") != expected:
        problems.append(f"{data_rel}: generated index is stale (run python3 scripts/build_site.py).")
    pages = build_pages(root, index)
    for rel, text in pages.items():
        if _read(root / rel) != text:
            problems.append(f"{rel}: generated page is stale (run python3 scripts/build_site.py).")
    for path in sorted((root / "font").glob("*.html")):
        if f"font/{path.name}" not in pages:
            problems.append(f"font/{path.name}: no font metadata for this page; delete it.")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate fonts and build generated site files.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify previews and data/fonts.json are up to date instead of writing them",
    )
    args = parser.parse_args(argv)
    try:
        index, previews = build_index(ROOT)
    except ValidationError as exc:
        print(f"Validation error: {exc}", file=sys.stderr)
        return 1

    if args.check:
        problems = check_outputs(ROOT, index, previews)
        if problems:
            for problem in problems:
                print(problem, file=sys.stderr)
            return 1
        print(f"OK: {len(index['fonts'])} fonts, {len(previews)} previews, data/fonts.json up to date.")
        return 0

    changed = write_outputs(ROOT, index, previews)
    print(f"Validated {len(index['fonts'])} fonts, {len(previews)} previews.")
    if changed:
        for rel in changed:
            print(f"Updated {rel}")
    else:
        print("Generated files already up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
