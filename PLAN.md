# FPVFonts — Plan

A free, open-source, fully static site for browsing, previewing, downloading and
converting FPV OSD fonts. Betaflight symbol layout only in v1. Plain HTML/CSS/JS,
no framework, no build step, no server, no tracking.

## 0. State of play (checked 2026-12-29)

- `/home/isaiah/Projects/FPVFonts` is empty and not a git repository.
- `Isaiah-Jalsevac/FPVFonts` does not exist on GitHub yet (nothing to preserve).
- `gh` is authenticated as `Isaiah-Jalsevac` (GitHub user id `190971868`).
- `git config user.email` is currently `isaiahjalsevac@gmail.com`, **not** a GitHub
  noreply address. Needs to be changed before the first commit.
- `python3` 3.14.10 and Node 26 are installed. Pillow is **not** installed;
  `python-pillow 13.0.0-1` is in the `extra` repo. No browser is installed for
  headless UI tests (Node tests cover the shared JS core).

### Format facts verified against upstream files

- **Betaflight source:** `betaflight/betaflight-configurator` now redirects to
  `betaflight/betaflight-app` (default branch `master`, GPL-3.0). `resources/osd/1/`
  holds 10 `.mcm` fonts: betaflight, bold, clarity, default, digital, extra_large,
  impact, impact_mini, large, vision. We pin the exact commit in metadata and links.
- **`.mcm` layout:** header `MAX7456`, then 16384 lines (256 glyphs × 64), each line
  8 binary digits = 4 pixels, leftmost pair first. The 54 glyph lines are a flat
  **row-major pixel stream** (3 lines of 4 px = one 12 px row; 54 × 4 = 216 = 12 × 18).
  Lines 54–63 are unused padding. NF stock files have LF endings and no final newline;
  parser accepts LF or CRLF and an optional single trailing newline, writer emits the
  stock style (`01010101` padding, no final newline).
- **msp-osd / Walksnail PNG sheets:** 256 glyphs stacked vertically per page column,
  extra pages to the right. Verified on msp-osd bundled fonts: `font_btfl.png` is
  144×13824 = 4 pages × 36×54, `font_btfl_hd.png` is 96×9216 = 4 pages × 24×36, both
  8-bit RGBA PNG. `msp-osd` reads width as `pages × cellW`, height must equal
  `256 × cellH`. Cell sizes in scope: **36×54** and **24×36**.
- **Hex, binary, and Betaflight's `.mcm` parser** confirm the pixel codes: `00` black
  (opaque), `10` white (opaque), `01` / `11` transparent.

## 1. File structure

```
/
├── index.html                  Analog gallery (home)
├── hd.html                     HD gallery
├── convert.html                In-browser converter
├── css/site.css
├── js/
│   ├── osd/
│   │   ├── model.js            glyph model + RGBA quantise/resample helpers
│   │   ├── mcm.js              .mcm read/write
│   │   ├── pngsheet.js         PNG sheet read (RGBA in) / write (RGBA sheet out)
│   │   └── convert.js          format detection, conversion orchestration, warnings
│   ├── png.js                  browser PNG encode/decode (canvas / CompressionStream)
│   ├── gallery.js              fetch data/fonts.json, render cards, search, popup
│   ├── theme.js                dark/light theme toggle (localStorage)
│   └── convert.js              convert.html controller (file input, download)
├── data/fonts.json             generated index (do not hand-edit)
├── data/profiles.json          v2 profile registry
├── data/font-records-v2.json   v2 font-record source
├── data/v2-migration-proposal.json  dry-run migration output
├── data/fonts-v2.json          generated v2 browser index (do not hand-edit)
├── schemas/fpvfonts-v2.schema.json  v2 Draft 2020-12 schema
├── fonts/
│   └── <collection>/           font files + one <id>.json metadata file each
├── previews/<collection>/      generated simulated-OSD preview PNGs (cover + scenes)
├── assets/backgrounds/         preview backdrop images (default.jpg is shared)
├── assets/logos/               logo SVG options
├── licenses/                   licence texts (GPL-3.0, CC0, CC-BY-SA-4.0, Vanta, ...)
├── sources/                    pinned upstream sources + provenance notes
├── scripts/
│   ├── osdlib.py               Python read/write for .mcm and PNG sheets
│   ├── previews.py             simulated-OSD preview renderer
│   └── build_site.py           validate all fonts, write previews + data/fonts.json
├── tests/
│   ├── test_osdlib.py          Python unit tests
│   ├── test_site.py            metadata / generated-file validation
│   └── *.test.mjs              Node tests for js/osd (node --test, no deps)
├── .github/workflows/validate.yml
├── package.json                {"type":"module","private":true} only — no deps, no scripts
├── CONTRIBUTING.md
├── README.md
├── LICENSE                     site code licence (to be chosen)
└── PLAN.md
```

All page URLs, assets, downloads and data paths are relative so the site works at
`https://isaiah-jalsevac.github.io/FPVFonts/`. No external requests (no CDNs, no
web fonts, no analytics). The site's own code and font files are licensed separately.

## 2. Font metadata format

Source of truth: one hand-edited `fonts/<collection>/<id>.json` per font, next to its
font files. `scripts/build_site.py` validates every entry and every font file, then
generates previews and `data/fonts.json`. The generated index embeds the metadata and
adds computed fields.

### Source metadata (hand-edited)

```json
{
  "id": "betaflight-bold",
  "name": "Bold",
  "collection": "betaflight",
  "author": "Betaflight",
  "firmware": ["betaflight"],
  "layout": "betaflight",
  "source": {
    "label": "betaflight/betaflight-app",
    "url": "https://github.com/betaflight/betaflight-app/blob/<commit>/resources/osd/1/bold.mcm",
    "commit": "<40-hex-commit>"
  },
  "licenses": [
    {
      "part": "whole",
      "spdx": "GPL-3.0-only",
      "name": "GNU General Public License v3.0",
      "file": "licenses/GPL-3.0.txt",
      "source": "https://github.com/betaflight/betaflight-app/blob/<commit>/LICENSE"
    }
  ],
  "files": [
    { "path": "fonts/betaflight/bold.mcm", "format": "mcm" }
  ]
}
```

- `firmware`: list of firmware ids the font targets (v1: `["betaflight"]`; ids can
  later include `inav`, `ardupilot`, ...). `layout` records the symbol layout and is
  `"betaflight"` for everything in v1.
- `licenses`: one or more parts. `part` is `"whole"`, `"letters"` or `"icons"`.
  A CC0-letter font with Betaflight icons has two entries (`letters`: CC0-1.0,
  `icons`: GPL-3.0-only) and the gallery labels both. Only label a font CC0 as a
  whole when both letters and icons are confirmed CC0.
- `files[].format`: `"mcm"` or `"png"`. An entry may carry several files (e.g. an
  HD font with 36×54 and 24×36 PNGs, or a font with both analog and HD files).
- IDs are lowercase `[a-z0-9-]` and unique; paths are lowercase `[a-z0-9._/-]`
  and must stay inside the font's collection directory.

### Generated index (`data/fonts.json`, not hand-edited)

```json
{
  "schema": 1,
  "fonts": [
    {
      "id": "betaflight-bold",
      "name": "Bold",
      "collection": "betaflight",
      "author": "Betaflight",
      "firmware": ["betaflight"],
      "layout": "betaflight",
      "source": { "...": "copied from metadata" },
      "licenses": ["...copied from metadata..."],
      "files": [
        {
          "path": "fonts/betaflight/bold.mcm",
          "format": "mcm",
          "bytes": 147463,
          "sha256": "<hex>",
          "encoding": { "kind": "mcm", "cell": [12, 18], "pages": 1 }
        }
      ],
      "galleries": ["analog"],
      "previews": [
        { "id": "cover", "title": "Cover", "kind": "cover", "gallery": "analog",
          "path": "previews/betaflight/bold-analog-cover.png",
          "width": 720, "height": 576 },
        { "id": "cruise", "title": "Cruise", "kind": "scene", "gallery": "analog",
          "path": "previews/betaflight/bold-analog-cruise.png",
          "width": 720, "height": 576 }
      ]
    }
  ]
}
```

- `galleries` is derived: `analog` if an `mcm` file exists, `hd` if a `png` file exists.
- `encoding` is derived from the file itself: PNG sheets carry `cell` (`[36,54]` or
  `[24,36]`) and `pages`; `.mcm` carries `[12,18]` and 1 page.

### v2 browser index (`data/fonts-v2.json`)

The v2 data pipeline is implemented alongside v1 while the UI migration is in
progress. Its inputs are the Draft 2020-12 schema at
`schemas/fpvfonts-v2.schema.json`, `data/profiles.json`, and the v2 font records
in `data/font-records-v2.json`. The Stage 2B dry-run output and report remain at
`data/v2-migration-proposal.json` and `data/v2-migration-report.json` as
migration evidence; the frontend build does not consume that proposal.

Run `python3 scripts/validate_v2.py` to validate record shapes and cross-record
rules. Run `python3 scripts/build_v2_index.py` to create the deterministic,
static-hostable `data/fonts-v2.json`, or pass `--check` in CI to detect missing
or stale output. This build does not modify `data/fonts.json`, previews, font
files, or legacy metadata.

The index has this top-level shape (the angle-bracket values describe JSON
objects/arrays whose exact keys are defined by the schema):

```text
{
  "schemaVersion": 2,
  "profiles": <complete profileRegistry object>,
  "fonts": <array of complete fontRecord objects>
}
```

Each font record includes source and attribution links, license references,
publication review status, local or external artifact records, explicit
`preview.fontId` / `preview.artifactIds` links, and explicit display and
compatibility profile IDs. Local artifact records carry repository `path`,
size and SHA-256 metadata; external records carry `externalUrl` and
`externalLabel` with a null local path. Compatibility claims come from record
IDs and are never inferred from extension, dimensions, or legacy preview
gallery. `preview.gallery` remains only as the legacy renderer category.

The font record keys are `id`, `name`, `collection`, `attribution`, `source`,
`legacyMetadata`, `firmwareProfileIds`, `compatibilityProfileIds`,
`publicationReview`, `licenseRefs`, `artifacts`, `previews`, and `variants`.
Artifact keys include `id`, `availability`, `path`, `externalUrl`,
`externalLabel`, `role`, `formatProfileId`, `glyphMapId`, `bytes`, `sha256`,
`derivedFromArtifactId`, `conversionRuleId`, `licenseIds`, and `published`.
Preview keys include `id`, `fontId`, `artifactIds`, `displayProfileIds`,
`compatibilityProfileIds`, `title`, `kind`, `gallery`, `path`, `width`, and
`height`.

The profile registry is included in the same JSON document so a browser can
resolve IDs without fetching a second versioned data file. A page can load the
same-origin relative path `data/fonts-v2.json`; the generated bytes contain no
build timestamp and are stable for unchanged inputs. Resolve compatibility IDs
against `profiles.compatibilityProfiles` and display their `status` and
`verificationLevel` explicitly. Show conversions as unavailable while their
`enabled` flag is false; do not infer a route from matching formats.
Conversion rules remain disabled until implementation and verification
requirements are met.
Material OSD has `publicationReview.status: "review-required"` and its local
artifacts are unpublished while attribution and license scope are unresolved;
the validator blocks publishing its artifacts and generated variants.
`data/fonts.json` remains the v1 contract until the UI migration is approved.

## 3. Internal font model and conversion rules

One model everywhere (Python and JS): `Glyph = { width, height, rgba }` where `rgba`
is a row-major `Uint8ClampedArray`/`bytearray` of `width*height*4` bytes, top-left
origin, straight (non-premultiplied) alpha. A font is glyph code (0–255) → glyph.
Formats are only I/O around that model.

- **MCM read:** validate strictly; then 54 lines × 4 pixels → 12×18 row-major grid;
  `00` → RGBA(0,0,0,255), `10` → RGBA(255,255,255,255), `01`/`11` → RGBA(0,0,0,0).
- **MCM write:** pixel quantise: alpha < 128 → transparent (`01`), else luminance
  ≥ 128 → white (`10`), else black (`00`). 3 lines per 12 px row; 10 padding lines
  `01010101`. Writes one page (glyph 0–255).
- **PNG sheet read:** decode to RGBA, validate dimensions, split into
  `pages = width / cellW` pages × 256 glyphs of `cellW × cellH`. Cell size comes from
  the dimensions: height `256*36` with width a multiple of 24 → 24×36; height
  `256*54` with width a multiple of 36 → 36×54. Anything else is rejected with the
  expected dimensions in the message.
- **PNG sheet write:** RGBA PNG, 8 bits/channel, colour type 6 (truecolour + alpha);
  pages side by side, glyphs top to bottom. A source with N pages writes N pages;
  an MCM source writes 1 page.
- **Cell resampling:** onto a different cell size, fit and centre:
  - upscale with integer nearest-neighbour replication (`12×18→24×36` is ×2,
    `12×18→36×54` is ×3; `24×36→36×54` is ×1, centred);
  - downscale with nearest-neighbour sampling at target pixel centres
    (`24×36→12×18` is ÷2, `36×54→12×18` is ÷3, `36×54→24×36` is ÷1.5).
- **Lossiness:** PNG→MCM quantises to three states (transparent/black/white) —
  colour and detail are lost. PNG→MCM also keeps only page 1. Both are reported as
  warnings in the UI (and as notes in the conversion result).

### Malformed input (clear error messages, no HTML injection)

- MCM: header must be `MAX7456`; exactly 16384 data lines; each line exactly 8 chars
  of `0`/`1`. Errors name the line number and the problem. Cap input size (1 MiB).
- PNG: must decode as PNG; dimensions must match one of the two sheet shapes; cap
  size (e.g. 8 pages, 4096 px wide). Errors state what was found and what was expected.
- Unknown files: "Expected a MAX7456 .mcm font or an msp-osd/Walksnail PNG sheet."
- Untrusted strings (file name, error details) reach the DOM only via `textContent`.
  Download names are fixed (`converted.mcm`, `converted-36x54.png`,
  `converted-24x36.png`), never derived from the uploaded file name.

### In-browser I/O

- Decoding PNG: browser `createImageBitmap` → canvas `getImageData` (handles palette,
  greyscale, interlaced, any valid PNG). Encoding PNG: shared pure-JS RGBA PNG writer
  using `CompressionStream("deflate")` in the browser and `node:zlib` in tests, so the
  bytes are produced and tested by our own code. Node test helper includes a small
  PNG decoder for the 8-bit RGBA fixtures.
- Nothing is uploaded; conversion uses local `File.arrayBuffer()` and object URLs.

## 4. Preview rendering

Generated by `scripts/previews.py` (Pillow) from the same parser used for validation.
Every font gets four simulated OSD previews per gallery: a standard cover specimen
(alphabet, digits, punctuation, symbols, battery icons) and three realistic OSD
scenes — `Cruise`, `Long range` and `Race` — with layouts matching 30×16 analog or
53×20 HD OSDs.

- Analog (`.mcm`, 12×18): 30×16 grid, ×2 nearest-neighbour → 720×576 PNG.
- HD (PNG sheet): 53×20 grid at native cell size (`36×54` → 1908×1080,
  `24×36` → 1272×720 PNG).
- Glyph pixels are composited with their own colour and alpha, so HD colours and
  symbols are shown. Analog glyphs are monochrome white/black/transparent.
- Layouts use Betaflight symbols (RSSI, battery, voltage, altitude, speed, timer,
  throttle, home, satellites, crosshair, ...) plus the uppercase ASCII every font
  carries. Text is validated against all fonts in the repo.
- Previews composite over backdrops in `assets/backgrounds/`:
  `<scene>-<gallery>.<ext>` takes priority over `<scene>.<ext>`, then `default.<ext>`
  (PNG/JPEG/WebP), centre-cropped to the preview size and dimmed to 50% brightness
  so glyphs stay readable. `default.jpg` is the shared backdrop; without one the
  panel is flat `#202020`.
- Preview files are committed; `build_site.py --check` fails in CI if they are stale.
- Gallery cards show the cover image (`<img>`, lazy-loaded) plus three scene
  thumbnails; clicking any opens an accessible popup with Previous/Next, arrow keys,
  Escape, backdrop click to close and focus restore. No runtime canvas rendering.

## 5. Pages and interface

- **Shared header:** reticle logo mark + `FPVFonts` wordmark (monospace), links:
  Analog, HD, Convert, Contribute (GitHub `CONTRIBUTING.md`), GitHub, and a
  single sun/moon icon theme toggle at the top right (sun in dark mode, moon in
  light mode). Larger padding and type than v1; relative links, wraps on small
  screens. Alternative clean marks (pixel-cell F, signal
  bars) live in `assets/logos/`.
- **`index.html` — Analog gallery:** search field (filters on name, author, licence,
  firmware; case-insensitive, live), list of analog fonts. Each card: cover image
  plus three clickable scene thumbnails, name (monospace), author, licence label(s),
  source link (exact commit for Betaflight), download link(s), and for multi-format
  fonts the format label.
- **`hd.html` — HD gallery:** same, for PNG-sheet fonts; downloads list the cell
  size (e.g. `36×54 PNG`, `24×36 PNG`).
- **`convert.html` — converter:**
  1. file input (`.mcm` / `.png`); format detected from content;
  2. source summary (detected format, cell size, pages);
  3. output choice: `MAX7456 .mcm (12×18)` / `PNG 36×54` / `PNG 24×36`;
  4. warnings shown before converting (e.g. HD→analog colour/detail loss; only page 1
     kept for PNG→MCM);
  5. Convert → result summary + download link. Errors are shown in a plain alert box.
- **Styling:** system sans-serif body, monospace headings/font names; dark theme by
  default (warm near-black background, warm off-white text) with a light theme from
  the header toggle, stored in `localStorage` and applied before first paint; muted
  earthy palette with one accent colour; 1px borders; square corners; no gradients,
  glows, glass, shadows, scanlines, emoji or hero section. Responsive CSS
  grid for cards; visible focus outlines; semantic landmarks; labels tied to inputs;
  results/warnings announced with `aria-live="polite"`.
- **Fonts included:**
  - Betaflight stock `.mcm` set (GPL-3.0, licence text in `licenses/`, source link
    pinned to one commit);
  - a small curated set of CC0 fonts, only after confirming CC0 on each original
    source page; letters/icons licence recorded separately;
  - Material OSD (CC-BY-SA 4.0, generated fonts from `Knifa/material-osd` release
    `v0.0.4`, provenance in `sources/material-osd/`);
  - Vanta, supplied by you (betaflight files only, INAV files excluded).

## 6. Tests

- Python (`python3 -m unittest discover -s tests`) and Node (`node --test tests/`)
  cover the shared core with the same cases:
  - `.mcm` parse: valid stock files, CRLF, with/without trailing newline, wrong
    header, wrong line count, wrong line length, invalid characters, line-numbered
    errors;
  - `.mcm` → model → `.mcm` round trip: all 10 stock fonts preserve every visible
    pixel. (Stock files use both `01` and `11` for transparent inside glyph data,
    so the writer normalises transparent to `01`; output is not byte-identical.)
  - MCM → PNG 36×54 / 24×36 → MCM: all visible pixels preserved; integer scaling
    and centring verified on synthetic glyphs;
  - PNG sheet parse/write: page order, cell sizes, invalid dimensions, multi-page
    preservation;
  - PNG → MCM quantisation thresholds (alpha, luminance, colour loss), page-1-only
    warning.
- `test_site.py`: metadata schema, ids/paths, licence files exist, previews and
  `data/fonts.json` up to date, sha256 matches files.
- No DOM test framework; UI is checked manually in a browser by you at each milestone
  (I'll give a short checklist).

## 7. Milestones

Each milestone ends with local tests, small commits, a push (once the repo exists),
a live-site check, and a short list of what you should check. I stop and wait.

1. **MCM core, previews, tests.** `scripts/osdlib.py` (MCM), `scripts/previews.py`,
   `js/osd/{model,mcm}.js`, Python + Node tests. Fetch Betaflight stock fonts at a
   pinned commit with licence text. No public site yet (repo creation/push held for
   milestone 2 unless you prefer earlier).
2. **Analog gallery, live on GitHub Pages.** Metadata for Betaflight + verified CC0
   fonts, `build_site.py`, `data/fonts.json`, previews, `index.html`, CSS, gallery
   search, README. Create public repo, `main`, Pages from root; verify the live URL.
3. **HD gallery.** PNG-sheet read/write in Python and JS + tests, HD previews,
   `hd.html` + search, Vanta entry (from files you supply), any HD files for other
   fonts.
4. **Conversion page.** `convert.html` + `js/convert.js`, browser PNG adapters,
   warnings, errors, downloads, end-to-end converter tests in Node.
5. **Contribution docs and automated validation.** `CONTRIBUTING.md` (PR steps,
   metadata, licence proof, local checks, review), `validate.yml` CI (Python tests,
   Node tests, `build_site.py --check`), PR template, final README pass.

Other formats (HDZero, DJI, TinkerGlass) are **not** in v1. They will be considered
only after MCM and PNG-sheet conversion work and after checking their real specs.

## 8. Git and publishing

- Before the first commit: confirm/set a GitHub `noreply` identity.
- Small commits, one feature each. Never force-push or rewrite history. Never commit
  secrets or personal information.
- `main` is published from the repository root. After every push, check the live page
  (`https://isaiah-jalsevac.github.io/FPVFonts/`) and confirm assets load under the
  `/FPVFonts/` subpath.

## 9. Open questions (blocking)

1. **Repo:** OK to create public `Isaiah-Jalsevac/FPVFonts`, branch `main`, GitHub
   Pages from root?
2. **Git identity:** current email is `isaiahjalsevac@gmail.com`. OK to set the repo
   (or global?) identity to `Isaiah-Jalsevac <190971868+Isaiah-Jalsevac@users.noreply.github.com>`?
3. **Site code licence:** my suggestion is MIT (`Copyright (c) 2026 Isaiah Jalsevac`),
   with font licences kept separate in `licenses/`. Which licence do you want?
4. **Vanta:** where are the files, what licence should be shown (name + licence text
   or link), what source URL/author credit, which firmware are these files for
   (Betaflight only?), and which formats/cell sizes will you supply?
5. **CC0 fonts:** OK to source a handful from the `rotordeck/osd-fonts` CC0 collection
   and verify CC0 on each original OpenGameArt/source page? Should I include only
   whole-CC0 fonts (CC0 letters + CC0 icons), or also CC0 letters + Betaflight GPL
   icons labelled separately?
6. **Pillow:** OK to run `omarchy pkg add python-pillow` (graphical polkit prompt)?

Non-blocking default I'll assume unless you object: `index.html` is the Analog
gallery itself (no separate landing page), and HD previews use the 53×20 grid.
