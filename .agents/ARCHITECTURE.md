# FPVFonts — Architecture

> Verified against the integrated `main` merge `36f4f7c` (2026-12-31). The
> production gallery now uses the v2 data contract and explicit compatibility
> profiles. Sections describing `data/fonts.json` and `build_site.py` document
> the still-used legacy pipeline; current v2 behavior is summarized in section
> 9.

## 1. Overview and technology stack

FPVFonts is a static site with an offline Python build pipeline. There is no
web server application, no runtime framework and no database service.

| Layer | Technology | Notes |
|---|---|---|
| Frontend | HTML, CSS, native ES modules | Relative paths; GitHub Pages subpath `/FPVFonts/`; no external requests |
| Shared font logic | JavaScript modules under `js/osd/`, `js/png.js` | DOM-free codecs/model used in browser and Node tests |
| Offline build | Python 3.10+ with Pillow | `scripts/osdlib.py`, `scripts/previews.py`, `scripts/build_site.py`, `scripts/import_cc0.py` |
| Tests | Python `unittest`, Node built-in `node --test` | No npm dependencies; `package.json` only sets `"type": "module"` |
| CI | GitHub Actions `.github/workflows/validate.yml` | Python 3.12 + Pillow, Node 22; runs tests and `build_site.py --check` |
| Hosting | GitHub Pages | Static files from repository root on `main` (per README/PLAN; Pages config not in repo) |

## 2. Repository structure

```text
index.html                  Production unified v2 gallery (home)
hd.html                     Legacy route to the unified gallery
convert.html                Client-side converter
install.html                Installation guide
404.html                    Not-found page (absolute production URLs)
font/<id>.html              Generated per-font detail pages (do not edit)
css/site.css                Shared styles, CSS custom properties for themes
js/theme.js                 Theme toggle (localStorage key fpvfonts-theme-v2)
js/gallery.js               Gallery loading, cards, search, preview dialog
js/font-page.js             Font page carousel and lightbox
js/convert.js               Converter page controller
js/png.js                   Browser PNG encode/decode helpers
js/osd/model.js             Shared glyph model, quantisation, resampling
js/osd/mcm.js               MAX7456 .mcm reader/writer
js/osd/pngsheet.js          PNG font sheet reader/writer
js/osd/convert.js           Format detection and conversion orchestration
data/fonts-v2.json          Generated v2 frontend index (do not hand-edit)
data/fonts.json             Legacy generated index (schema 1)
data/profiles.json          V2 firmware/display/format/compatibility registry
data/font-records-v2.json   V2 font records
data/gallery-images.json    Responsive preview asset manifest
fonts/<collection>/         Font files + hand-edited <id>.json metadata
previews/<collection>/      Generated preview PNGs (Material excluded by Pages)
assets/gallery/             Responsive WebP gallery previews
assets/backgrounds/         Preview backdrops (default.jpg shared)
assets/logos/               SVG logo options (header uses reticle mark)
licenses/                   Licence texts
sources/                    Pinned upstream/source files and provenance notes
scripts/                    Offline Python tools
tests/                      Python and Node tests
.github/workflows/validate.yml  CI validation
```

## 3. System architecture and data flow

```mermaid
flowchart LR
  subgraph Sources["Hand-edited sources"]
    Meta["fonts/<collection>/<id>.json"]
    Fonts["Font files (.mcm / .png)"]
    Backdrops["assets/backgrounds/*"]
    Licences["licenses/*"]
  end

  subgraph Build["Offline build: python3 scripts/build_site.py"]
    Validate["Validate metadata + parse fonts\n(scripts/osdlib.py)"]
    Render["Render previews\n(scripts/previews.py, Pillow)"]
    Emit["Emit generated outputs"]
  end

  subgraph Generated["Committed generated outputs"]
    Index["data/fonts.json (schema 1)"]
    Previews["previews/**/*.png"]
    Pages["font/<id>.html, sitemap.xml"]
    Static["Static font lists in\nindex.html / hd.html"]
  end

  subgraph Runtime["Static site in browser"]
    Gallery["js/gallery.js\n(index.html, hd.html)"]
    FontPage["js/font-page.js\n(font pages)"]
    Converter["js/convert.js + js/osd/*\n(convert.html)"]
  end

  Meta --> Validate
  Fonts --> Validate
  Licences --> Validate
  Validate --> Render
  Backdrops --> Render
  Validate --> Emit
  Render --> Emit
  Emit --> Index
  Emit --> Previews
  Emit --> Pages
  Emit --> Static
  Index --> Gallery
  Previews --> Gallery
  Previews --> FontPage
  Pages --> FontPage
  Index --> Converter
  UserFile["Local file chosen by user"] --> Converter
```

### Build and check pipeline

`python3 scripts/build_site.py`:

1. Loads every `fonts/<collection>/*.json`, validates metadata strictly and
   parses each listed font file with `scripts/osdlib.py`.
2. Renders four simulated-OSD previews per font gallery using
   `scripts/previews.py` (cover, cruise, long-range, race) over optional
   backdrops.
3. Writes:
   - `data/fonts.json` (schema 1),
   - `previews/<collection>/<file-stem>-<gallery>-<scene>.png`,
   - the no-script `<!-- fonts:start -->` / `<!-- fonts:end -->` lists in
     `index.html` and `hd.html`,
   - `font/<id>.html` for every font (reusing header/footer/theme script
     extracted from `index.html`),
   - `sitemap.xml`.
4. `--check` recomputes all expected outputs and fails if any generated file is
   missing, stale, or an orphan preview/font page exists.

`python3 scripts/import_cc0.py` rebuilds the CC0 `.mcm` fonts from pinned
sources in `sources/cc0/`; `--check` validates them. It is only needed when
changing the importer.

## 4. Data model and "database" design

There is no server database. The source of truth is one hand-edited JSON file per
font at `fonts/<collection>/<id>.json`, next to its font files. The generated
`data/fonts.json` is the read-only index consumed by the browser.

### Metadata schema (v1, enforced by `build_site.py`)

Required top-level fields (unknown fields are rejected):

| Field | Meaning |
|---|---|
| `id` | Lowercase `[a-z0-9-]`, unique; filename must be `<id>.json` |
| `name`, `collection`, `author` | Display/provenance metadata; `collection` must match directory |
| `firmware` | Non-empty list; only `["betaflight"]` allowed in v1 |
| `layout` | Only `"betaflight"` allowed in v1 |
| `source` | `label`, `https://` `url`, optional 40-hex `commit` that must appear in URL |
| `licenses` | Non-empty list of `{part, spdx, name, file, source}`; `part` is `whole`, `letters` or `icons`; `whole` cannot be mixed with other parts; `file` must exist under `licenses/` |
| `files` | Non-empty list of `{path, format}`; path must be inside `fonts/<collection>/`; format `mcm` or `png`; every font file in the collection must be referenced exactly once |

`firmware` and `layout` are currently global assertions on each font record;
there is no independent display-system field, verification status, evidence
record, or external-hosting concept in v1.

### Generated index (`data/fonts.json`, schema 1)

Contains `{ "schema": 1, "fonts": [...] }`, with metadata copied from each
source JSON plus computed fields:

- `files[].bytes`, `files[].sha256`;
- `files[].encoding`: `{kind: "mcm", cell: [12,18], pages: 1}` or
  `{kind: "png", cell: [w,h], pages: N}` derived from the actual file;
- `galleries`: `analog` if any `mcm` file exists, `hd` if any `png` file exists;
- `previews`: generated preview records `{id, title, kind, gallery, path, width, height}`.

`js/gallery.js` rejects any index where `schema !== 1`.

### Data flow at runtime

- Gallery pages fetch `data/fonts.json` with `cache: "no-cache"`, filter fonts
  by `galleries` matching `<body data-gallery="analog|hd">`, and render cards
  and search client-side.
- Font detail pages are static HTML generated at build time; `js/font-page.js`
  only enhances the carousel/lightbox.
- Converter pages operate entirely on bytes from a local file; nothing is
  uploaded.

```mermaid
flowchart TD
  A["fonts/<collection>/<id>.json"] --> B["build_site.py validation"]
  B --> C["data/fonts.json (schema 1)"]
  B --> D["font/<id>.html + sitemap.xml"]
  B --> E["previews/**/*.png"]
  C --> F["gallery.js: filter by galleries,\nsearch, render cards"]
  E --> F
  C --> G["font-page.js: carousel/lightbox\n(static page data)"]
  D --> G
  H["User file bytes"] --> I["js/osd/convert.js:\ndetect -> parse -> convert"]
  I --> J["Fixed-name download"]
```

## 5. Font storage, processing and conversion

### Internal font model (Python and JS)

Both `scripts/osdlib.py` and `js/osd/model.js` use the same conceptual model:

- **Glyph**: `{ width, height, data }` where `data` is a row-major RGBA byte
  array (`width * height * 4`, straight alpha, top-left origin). JS uses
  `Uint8ClampedArray`; Python uses `bytearray`.
- **Font / OsdFont**: `pages`, a list of pages where each page is a list of 256
  glyphs (glyph code = list index).
- Shared constants: `GLYPH_COUNT = 256`; MCM pixel codes black/transparent/white.

### Supported formats

**MAX7456 `.mcm` (analog, 12×18, one page)**

- Text file: header `MAX7456`, then 16,384 lines (256 glyphs × 64 lines), each
  exactly 8 binary digits = 4 pixels; the first 54 lines per glyph are a flat
  row-major 12×18 pixel stream, the last 10 lines are padding.
- Pixel pairs: `00` black opaque, `10` white opaque, `01`/`11` transparent.
- Parser accepts LF/CRLF and an optional trailing newline; rejects invalid
  headers, line counts, lengths, characters, non-ASCII and files over 1 MiB
  with line-numbered errors.
- Writer quantises RGBA to three states (alpha < 128 transparent; otherwise
  Rec.601 luminance ≥ 128 white, else black), writes padding `01010101`, no
  final newline, and only page 1.

**msp-osd / Walksnail PNG sheet (24×36 or 36×54 cells, 1–8 pages)**

- 8-bit RGBA PNG (truecolour + alpha on write). 256 glyphs stacked vertically
  per page; extra pages are columns to the right.
- Height must be `256 × 36` (9216) or `256 × 54` (13824); width must be a
  multiple of the cell width; max 8 pages; max input size 16 MiB.
- Browser decode uses `createImageBitmap` + canvas; browser encode uses a
  pure-JS PNG writer (`js/png.js`) with `CompressionStream("deflate")` and
  `node:zlib` in tests.
- Python uses Pillow for decode/encode.

### Conversion rules (`js/osd/convert.js` and `scripts/osdlib.py`)

- Format is detected from magic bytes (`MAX7456` header or PNG signature), not
  from filenames/extensions.
- Resampling fits and centres glyphs using nearest-neighbour: integer
  replication when upscaling (e.g. 12×18 → 24×36 is ×2, → 36×54 is ×3), nearest
  pixel-centre sampling when downscaling.
- Converter targets: `mcm` (12×18), `png-36x54`, `png-24x36`.
- Lossiness/warnings surfaced in the UI: PNG → MCM loses colour/detail and
  drops pages after page 1; analog → PNG notes scaling; PNG → PNG notes
  resampling or re-encoding. Download filenames are fixed
  (`converted.mcm`, `converted-36x54.png`, `converted-24x36.png`), never derived
  from the uploaded filename.
- All untrusted strings reach the DOM via `textContent`; converter processing
  is local-only.

### Previews (`scripts/previews.py`)

- Four previews per font gallery: cover, Cruise, Long range, Race.
- Analog: 30×16 grid at ×2 nearest-neighbour → 720×576.
- HD: 53×20 grid at native cell size → 1908×1080 for 36×54, 1272×720 for 24×36.
- Composite over backdrops in `assets/backgrounds/` using lookup order
  `<scene>-<gallery>` → `<scene>` → `default`, centre-cropped and dimmed to 50%
  brightness; flat `#202020` if no backdrop exists.

## 6. Legacy frontend and converter architecture

This section documents v1 pieces that remain in the repository, especially the
converter and the generated compatibility fallback. The production gallery is
the v2 UI described in section 9.

- **Shared shell**: each hand-authored page repeats the header/footer/theme
  script; generated font pages reuse these blocks extracted from `index.html`
  via regex in `build_site.py`. Styling is one file, `css/site.css`, with CSS
  custom properties for dark (default) and light themes and a
  `prefers-reduced-motion` rule.
- **Legacy gallery behavior**: the v1 generated index and no-script lists
  remain as build outputs/fallback content. `index.html` uses the v2 data
  adapter and gallery components described in section 9.
- **Font pages (`js/font-page.js`)**: scroll-snap carousel with previous/next
  buttons and arrow keys; opens a single-image lightbox with focus restore and
  Close-only focus trap.
- **Converter (`js/convert.js`)**: form controller with read/conversion tokens
  to ignore stale async results; displays source summary, warnings/notes,
  result summary and fixed-name blob download.
- **Theme (`js/theme.js`)**: dark default; inline script in page `<head>`
  applies stored theme before first paint; toggle stores choice in
  `localStorage` under `fpvfonts-theme-v2`.

The DOM-free core in `js/osd/` and `js/png.js` is intentionally separated so
the same codecs and conversion logic can run in browser and Node tests.

## 7. Important interfaces and dependencies

| Interface | Contract |
|---|---|
| Font metadata → build | Strict v1 schema above; `build_site.py` validation is authoritative |
| Build → frontend | `data/fonts.json` schema 1 + generated preview PNGs + static font pages |
| V2 records → production gallery | `font-records-v2.json` + `profiles.json` → `data/fonts-v2.json`; validated by `validate_v2.py` and `build_v2_index.py` |
| Gallery previews → responsive assets | `data/fonts-v2.json` publication states → `data/gallery-images.json` and generated WebP variants |
| Compatibility UI | Enabled `compatibilityProfileIds` resolved through the registry; file name, extension and dimensions are not compatibility evidence |
| Python ↔ JS font model | Same glyph/font model, MCM encoding, quantisation thresholds, resampling and limits; tested with matching cases in `tests/test_osdlib.py`, `tests/test_pngsheet.py`, `tests/*.test.mjs` |
| Browser ↔ converter core | `readFont`, `convertFont`, `conversionNotices`, `sourceLabel`, `targetFor`, `TARGETS` in `js/osd/convert.js`; PNG decode injection for Node tests |
| URL contract | All internal links/paths relative so the site works under `/FPVFonts/`; generated font page URLs are `font/<id>.html` |
| Runtime dependencies | None external; browser needs `fetch`, ES modules, `createImageBitmap`/canvas, `CompressionStream`, `Blob`/object URLs |
| Build/test dependencies | Python 3.10+ (CI 3.12) with Pillow; Node 20+ (CI 22); no npm packages |

## 8. Build, validation and deployment architecture

- **CI (`.github/workflows/validate.yml`)**: on pushes to `main` and all pull
  requests, installs Pillow, runs Python tests, v2 semantic validation,
  `build_v2_index.py --check`, Node tests and `build_site.py --check`, with
  read-only repository permissions. Preview manifest/responsive asset
  consistency is covered by Python and Node checks.
- **Deployment**: documented as GitHub Pages from the repository root of
  `main`, live at `https://isaiah-jalsevac.github.io/FPVFonts/`. No Pages
  deployment workflow exists in the repository; the Pages configuration itself
  is external/unverified.
- **Generated files are committed**: v2 source/index data, responsive gallery
  assets, legacy previews, font pages and `sitemap.xml` are checked in.
  Contributors run the relevant v2 and legacy checks after changes.
- **Cache busting**: static asset links use query strings such as
  `css/site.css?v=7`, `js/gallery.js?v=5`.

## 9. Current v2 data and gallery architecture

The production entry point is `index.html`, which loads `data/fonts-v2.json`
through `js/core/data-adapter.js`. The generated index combines the records in
`data/font-records-v2.json` with the registry in `data/profiles.json`; the
contract is defined by `schemas/fpvfonts-v2.schema.json`.

- `scripts/validate_v2.py` validates schema shape, references, source paths,
  publication gates and compatibility/artifact relationships.
- `scripts/build_v2_index.py --check` verifies the checked-in frontend index
  matches its source registry and records.
- `js/core/compatibility.js` exposes only enabled, explicitly recorded
  compatibility claims. Extensions, filenames, cell dimensions, preview tags
  and format profiles do not establish compatibility.
- `js/core/filter.js` applies firmware and display selections independently;
  selections within either group are ORed, and the two groups are ANDed.
- `js/components/` renders gallery cards, detail content, compatibility and
  preview lightboxes. `font/<id>.html` pages load their record by stable font
  id from the v2 index.
- `scripts/build_gallery_images.py` generates and checks the responsive WebP
  preview manifest in `data/gallery-images.json`. It omits previews tied to
  unpublished artifacts.
- `scripts/build_site.py` remains responsible for validating legacy source
  metadata, the legacy index, generated preview PNGs, static fallbacks, detail
  pages and the sitemap. The converter remains a separate client-side app and
  continues to detect input from file contents.
- `_config.yml` excludes `fonts/material` and `previews/material` from
  GitHub Pages output. Material artifacts remain unpublished in the v2 index,
  and the responsive gallery asset manifest contains no Material previews.

The Core and UI v2 work was integrated into `main` by merge `36f4f7c`. The
feature branches and their worktrees remain intact.
