# Preview Asset Optimization Audit

Status: planning/audit document for the UI workspace. No application code,
generator script, existing preview asset, font file, metadata, licence, or test
has been modified by this audit.

Repository: `~/Projects/FPVFonts-UI`, branch `feature/ui-v2`.

## 0. Scope and methodology

- Read `docs/FRONTEND-PLAN.md` first, then inspected `scripts/previews.py`,
  `scripts/build_site.py`, `tests/test_previews.py`, `tests/test_site.py`,
  `js/gallery.js`, `js/font-page.js`, `css/site.css`, `index.html`, `hd.html`,
  generated detail pages, and `data/fonts.json`.
- Measured every committed preview file (`previews/**/*.png`) read-only.
- Tested candidate encodings and resized derivatives in memory/temporary
  space only; no repository image was rewritten or added to `previews/`.
- Environment used for measurements: Python 3.14, Pillow 13.0.0 with WebP and
  AVIF support enabled (`features.check("webp") == True`,
  `features.check("avif") == True`), whose WebP backend is libwebp via Pillow.
- All sizes below use binary units (KiB = 1024 bytes, MiB = 1,048,576 bytes)
  and match committed file sizes unless explicitly labelled as an estimate.
- "Measured" means obtained from real committed files or full-corpus encoding
  runs. "Estimated" means arithmetic extrapolation or expected page-level
  savings under stated assumptions (browser viewport, DPR, caching, etc.).

## 1. Current preview generation and assets

### 1.1 Pipeline

Existing generation flow:

1. `scripts/previews.py` renders simulated OSD screens from parsed fonts.
   - Four scenes per font gallery: `cover`, `cruise`, `long-range`, `race`.
   - Analog previews: 30×16 grid, 12×18 cells, 2× nearest-neighbour scale →
     **720×576** RGB.
   - HD previews: 53×20 grid at native cell size; 36×54 cells → **1908×1080**
     RGB (24×36 cells → 1272×720 if such previews are generated; currently
     Material OSD previews are generated only from its 36×54 file).
   - Cover scene uses larger centred glyphs on the same canvas size.
   - Background lookup, in priority order: `<scene>-<gallery>`, `<scene>`,
     `default`; supported extensions PNG, JPEG, WebP. `default.jpg` is shared
     by all current previews and is dimmed to 50% brightness, then centre-cropped
     with LANCZOS and composited behind the glyphs. Result is converted to RGB.
2. `scripts/build_site.py` validates fonts and renders previews into a dict
   `{relative_path: PIL.Image}`. Paths are
   `previews/<collection>/<font-file-stem>-<gallery>-<scene>.png`.
3. `write_outputs()` saves changed previews with:
   ```python
   image.save(target, format="PNG", optimize=True)
   ```
   and compares existing files to rendered images by exact decoded pixel bytes
   (`existing.convert("RGB").tobytes() == image.tobytes()` and equal size).
4. `check_outputs()` verifies the same exact-pixel equality and flags any extra
   PNG in `previews/` that is not expected. CI runs `build_site.py --check`.
5. Generated `data/fonts.json` preview records currently contain a single
   `path`, `width`, `height`, `id`, `title`, `kind`, `gallery`. There are no
   variant/thumbnail/responsive records.
6. Detail pages embed the full preview path in the carousel; gallery cards use
   the same full preview path for cover and scene thumbnails.

Existing `previews.py` rendering/gen logic is clean to extend: it already
returns in-memory RGB Pillow images before `write_outputs()` chooses an
encoding. No rendering/layout rewrite is needed for image format/size
derivatives.

### 1.2 Current asset statistics (measured)

All 76 files are 8-bit RGB PNG written with Pillow `optimize=True`.

| Group | Files | Total size | Average per file |
|---|---:|---:|---:|
| All previews | 76 | 66.10 MiB (69,313,880 B) | 891 KiB |
| Analog (`720×576`) | 64 | 35.48 MiB | 567.6 KiB |
| HD (`1908×1080`) | 12 | 30.63 MiB | 2,613.5 KiB |

By collection:

| Collection | Files | Total | Average | Dimensions |
|---|---:|---:|---:|---|
| `betaflight` | 40 | 22.24 MiB | 569.4 KiB | 720×576 |
| `cc0` | 24 | 13.23 MiB | 564.6 KiB | 720×576 |
| `material` | 4 | 10.31 MiB | 2,638.1 KiB | 1908×1080 |
| `vanta` | 8 | 20.32 MiB | 2,601.1 KiB | 1908×1080 |

By scene (across all fonts):

| Scene | Files | Total | Average |
|---|---:|---:|---:|
| `cover` | 19 | 15.37 MiB | 828.1 KiB |
| `cruise` | 19 | 16.95 MiB | 913.3 KiB |
| `long-range` | 19 | 16.88 MiB | 909.6 KiB |
| `race` | 19 | 16.91 MiB | 911.6 KiB |

Per-font preview totals:

- Analog fonts: 4 images, roughly 2.16–2.28 MiB per font; 16 analog fonts.
- HD fonts (`material-osd`, `vanta`, `vanta-cyan`): 4 images, 10.16–10.31
  MiB per font.

Representative files (measured):

| File | Dimensions | Format / mode | Size |
|---|---|---|---:|
| `previews/betaflight/bold-analog-cover.png` | 720×576 | PNG / RGB | 525.0 KiB |
| `previews/betaflight/bold-analog-cruise.png` | 720×576 | PNG / RGB | 586.8 KiB |
| `previews/material/material-osd-36x54-hd-cover.png` | 1908×1080 | PNG / RGB | 2,546.8 KiB |
| `previews/material/material-osd-36x54-hd-cruise.png` | 1908×1080 | PNG / RGB | 2,669.7 KiB |
| `previews/vanta/vanta-36x54-hd-cover.png` | 1908×1080 | PNG / RGB | 2,441.6 KiB |
| `previews/vanta/vanta-36x54-hd-cruise.png` | 1908×1080 | PNG / RGB | 2,656.8 KiB |

Largest single file: `material-osd-36x54-hd-long-range.png` at 2,671.9 KiB.
Smallest: `betaflight-extra-large-analog-cover.png` at 481.0 KiB.

Why the files are so large: the previews composite pixel glyphs over a
photographic JPEG backdrop dimmed to 50%. PNG is lossless, so the high-frequency
photographic detail is stored with 24-bit RGB precision in every image. The
same backdrop is re-encoded into all 76 PNGs; PNG cannot exploit cross-image
redundancy, and the backdrop detail dominates file size. The glyphs themselves
are flat black/white/colour pixels and compress very efficiently; they are not
the reason for multi-megabyte files.

## 2. Where full-resolution images are loaded unnecessarily

### 2.1 Gallery cards

- `js/gallery.js` `previewButton()` sets `img.src = preview.path` for every
  cover and every scene thumbnail. All four images on a card are the full
  original resolution PNGs.
- Each card is a cover image plus three thumbnails for the same four scenes.
  Thus:
  - analog card: ~2.2 MiB of previews per card;
  - HD card: ~10.2 MiB of previews per card.
- On `hd.html`, there are only three HD fonts (12 full-size images, 30.63 MiB
  total). Two cards sit side-by-side at desktop width; the page is short enough
  that most or all of those 30.63 MiB can be requested while viewing one
  gallery page. Lazy loading merely defers images below/near the viewport; once
  loaded, each image is still 2.5–2.7 MiB.
- On `index.html`, 16 analog fonts load 64 full-size PNGs (35.48 MiB total) if
  the user scrolls the page.

### 2.2 Displayed sizes are much smaller than the files

Current CSS layout constraints (`.wrap` max-width 1180 px with 20 px side
padding; `.grid` gaps 20 px; `.card-thumbs` 3 columns with 4 px gaps/padding):

- Analog grid minimum card width 340 px ⇒ up to 3 columns at desktop width,
  roughly 367 CSS px per card. Scene thumbnails are roughly 118 CSS px wide.
- HD grid minimum card width 520 px ⇒ 2 columns at desktop width, roughly
  560 CSS px per card. Scene thumbnails are roughly 182 CSS px wide.
- Mobile (at 375 px viewport): one card ~347 CSS px wide; thumbnails ~110 CSS
  px wide.
- Detail carousel: `.font-preview-carousel` max-width **680 CSS px**; the
  displayed image is at most 680 CSS px wide.
- Lightbox: `.preview-dialog-panel` max-width 1120 px; the large image is
  `width: 100%; max-height: calc(100vh - 160px); object-fit: contain`.
- Even at 2× device pixel ratios, a card cover needs roughly 700–750 px
  (analog) / ~1120 px (HD) wide; a card thumbnail needs roughly 220–370 px
  wide; a detail carousel image needs up to ~1360 px at 2× DPR; only the
  large lightbox benefits from the full 1908 px width.

The current full-resolution PNGs are therefore 4–20× larger in pixel
dimensions than many of the slots they are displayed in, and 10–40× larger in
bytes than necessary even at full dimensions with lossy modern encoding.

### 2.3 Detail pages and lightbox

- `scripts/build_site.py` `render_font_page()` uses `preview["path"]` (full PNG)
  for every carousel slide. First slide is eager; others are `loading="lazy"`,
  but all are full resolution. On an HD font page, opening one page can load
  2.5 MiB for the first cover alone and up to ~10.5 MiB if all slides load.
- `js/font-page.js` `openLightbox()` reuses the carousel image's
  `currentSrc || src`, which is the full-size PNG. It does not request a smaller
  carousel/medium image separately from a full image for the lightbox.
- `js/gallery.js` `showPreview()` also sets the modal image to `preview.path`
  (full PNG). If a card uses a smaller cover variant, the lightbox must load
  the full asset on demand; currently there is only one asset path.

### 2.4 Missing responsive image behavior and other observations

- No `srcset`, `sizes`, `<picture>`, or `type="image/webp"` anywhere; only a
  single `img.src` per preview.
- Good existing behavior to retain: explicit `width`/`height` attributes on
  images (prevents layout shift), `loading="lazy"` and `decoding="async"` on
  card thumbnails/offscreen carousel slides, `alt` text, and no runtime canvas.
- `og:image` tags in hand-authored pages (`index.html`, `hd.html`,
  `convert.html`, `install.html`) and generated font pages point at full
  original PNGs. That does not directly add page browser bandwidth, but social
  crawlers fetch those large files. If all PNGs are retired, update OG URLs to
  an appropriate social image derivative (see compatibility section).
- No preload/prefetch of previews exists; the first detail cover is eager (and
  full-size), which is currently costly.
- `loading="lazy"` does not guarantee that horizontally offscreen carousel
  slides are skipped in every browser; assume they may load.

## 3. Encoding and resizing experiments

### 3.1 Representative single-image comparisons (measured)

Baseline is the committed PNG (`optimize=True`) size = 100%. Error is computed
against the original decoded RGB pixels (`MAE`/`RMS` are mean absolute / root
mean square per-channel pixel differences on a 0–255 scale; lower is closer to
original). These are numerical indicators, not a substitute for visual review.

| Sample | Original PNG | WebP q90 | WebP q85 | WebP q80 | AVIF q75 | JPEG q90 | WebP lossless |
|---|---:|---:|---:|---:|---:|---:|---:|
| analog cover 720×576 | 525.0 KiB | 79.7 KiB (15.2%) | 56.6 KiB (10.8%) | 43.4 KiB (8.3%) | 61.4 KiB (11.7%) | 101.2 KiB (19.3%) | 363.2 KiB (69.2%) |
| analog cruise 720×576 | 586.8 KiB | 92.2 KiB (15.7%) | 65.7 KiB (11.2%) | 50.5 KiB (8.6%) | 72.3 KiB (12.3%) | 107.1 KiB (18.2%) | 404.4 KiB (68.9%) |
| HD cover 1908×1080 | 2,546.8 KiB | 348.5 KiB (13.7%) | 254.3 KiB (10.0%) | 198.9 KiB (7.8%) | 280.4 KiB (11.0%) | 463.2 KiB (18.2%) | 1,772.9 KiB (69.6%) |
| HD cruise 1908×1080 | 2,669.7 KiB | 358.5 KiB (13.4%) | 251.1 KiB (9.4%) | 194.2 KiB (7.3%) | 283.0 KiB (10.6%) | 443.4 KiB (16.6%) | 1,849.6 KiB (69.3%) |
| Vanta HD cruise | 2,656.8 KiB | 351.1 KiB (13.2%) | 254.6 KiB (9.6%) | 195.6 KiB (7.4%) | 285.0 KiB (10.7%) | 358.5 KiB (13.5%) | 1,842.6 KiB (69.4%) |

Error observations on samples:

- JSON-like numerical details: WebP q85 had MAE ~1.9–2.24 and RMS ~2.6–3.1;
  WebP q90 had MAE ~1.5–1.7 and RMS ~2.0–2.4; WebP q80 had MAE ~2.3–2.8 and
  RMS ~3.2–4.4. Original PNG re-save had MAE/RMS 0.
- AVIF q75 (~1.5–1.9 MAE, ~2.1–2.6 RMS) and WebP q85 are in the same visual
  error range; AVIF was not dramatically smaller in this corpus. WebP q90 and
  AVIF q85 produced slightly better error numbers but WebP was smaller than
  AVIF at the compared settings here.
- WebP lossless reduces size to about 69% of PNG (a ~31% saving) with zero
  error, but is far larger than lossy WebP and does not solve the bandwidth
  problem substantially.
- JPEG (no alpha needed for RGB previews) is consistently ~25–35% larger than
  WebP at comparable quality in these samples.
- Resize tests on the HD cruise sample (1908×1080, WebP q85): 360w → ~14.8
  KiB, 480w → ~24.4 KiB, 640w → ~41.0 KiB, 960w → ~82.3 KiB, 1280w → ~135.6
  KiB, full 1908w → ~251.1 KiB. Analog cover 720×576 WebP q85: 360w → ~21.7
  KiB, 480w → ~34.7 KiB, 720w → ~56.6 KiB.
- Encode time measured locally: full-corpus WebP q90 at method=6 took about
  14 seconds for 76 images; WebP q85 method=6 sample encodings were
  ~0.1 s (analog) to ~0.4–0.5 s (HD) each. This is a build-time cost, not a
  visitor cost.

### 3.2 Full-corpus measurements (all 76 files, measured)

Encoding every existing preview at its original dimensions (details in
`/tmp` experiment only; no files committed):

| Encoding | Analog total (64) | HD total (12) | All 76 | Percentage of 66.10 MiB |
|---|---:|---:|---:|---:|
| Existing PNG `optimize=True` | 35.48 MiB | 30.63 MiB | 66.10 MiB | 100% |
| WebP q80, method=6 | 3.05 MiB | 2.32 MiB | 5.37 MiB | 8.1% |
| WebP q85, method=6 | 3.98 MiB | 2.99 MiB | 6.97 MiB | 10.5% |
| WebP q90, method=6 | 5.56 MiB | 4.17 MiB | 9.73 MiB | 14.7% |
| AVIF q75 | 4.28 MiB | 3.33 MiB | 7.61 MiB | 11.5% |
| AVIF q80 | 5.00 MiB | 3.87 MiB | 8.87 MiB | 13.4% |

Full-corpus resized WebP q85 totals (measured by encoding every preview at each
width):

| Width | Analog total (64) | HD total (12) | Average analog / HD |
|---:|---:|---:|---|
| 240w | 0.68 MiB | 0.09 MiB | 10.9 / 8.0 KiB |
| 360w | 1.33 MiB | 0.19 MiB | 21.3 / 16.1 KiB |
| 480w | 2.12 MiB | 0.30 MiB | 33.9 / 26.0 KiB |
| 640w | — (analog source is 720w) | 0.50 MiB | — / 42.5 KiB |
| 720w (analog native) | 3.98 MiB | — | 63.7 KiB / — |
| 960w | — | 0.99 MiB | — / 84.5 KiB |
| 1280w | — | 1.62 MiB | — / 138.5 KiB |
| 1908w (HD native) | — | 2.99 MiB | — / 255.3 KiB |

Note: resized values above use `LANCZOS` from the existing full-resolution
rendered previews. Height scales with the existing aspect ratio (analog 5:4;
HD 16:9 for 36×54 → e.g. 1908×1080, 1280×725, 640×362, 360×204).

## 4. Recommended image strategy

### 4.1 Separate thumbnail, medium/card, and full-resolution assets

Yes, generate separate assets — they serve distinct display slots and DPRs.
Proposed tiers (names are descriptive; actual path/schema field names must be
coordinated, not assumed):

| Tier | Purpose | Analog dimensions | HD 36×54 dimensions | Encoding recommendation |
|---|---|---|---|---|
| Thumbnail | Three scene thumbnails on gallery cards | **360×288** (optionally also 240×192 for 1× `srcset`) | **360×204** | WebP q85 (method=6), optionally q80 for very small thumbs after visual check |
| Card / medium | Gallery cover; detail carousel slides; tablet/desktop card at up to 2× DPR | **480×384** card; **720×576** detail/full available | **640×362** card; **1280×725** medium/detail | WebP q85 |
| Full | Lightbox large view, high-DPR detail fallback, optional zoom/OG source | **720×576** (native; cannot exceed source) | **1908×1080** native (1272×720 for 24×36 sources, capped at source width) | WebP q90 for high visual fidelity |

Rationale for the dimensions:

- 360w thumbnails: largest scene thumbnail slot is the HD card at ~182 CSS px
  wide; at 2× DPR that is ~364 px, so 360w is appropriate. Analog card thumbs
  at ~118 CSS px × 2 = ~236 px fit within 360w too. A single 360w thumbnail
  avoids complexity; if minimizing 1× mobile bytes further, add 240w as the
  smaller `srcset` candidate (240w total for all previews is only 0.77 MiB).
- 480w analog card and 640w HD card: cover card display widths are ~367 CSS px
  (analog) and ~560 CSS px (HD); 480w/640w cover 1× desktop with slight
  headroom. For 1.5–2× DPR cards, provide the next candidate (720w analog —
  native — or 1280w HD) via `srcset`. If repository size is a concern, 960w HD
  is a useful middle candidate (0.99 MiB total for 12 files) at ~84.5 KiB each
  and covers many 1.5× cases; screen tests can decide whether to commit it.
- 720w analog medium is the existing native width; no upscaling is useful.
- 1280w HD medium: detail carousel max-width 680 CSS px × 2 = 1360 px, so
  1280w is close to native for 1×–2× detail displays and cuts initial detail
  image cost from ~2.6 MiB to ~138.5 KiB. The full 1908w image is reserved for
  lightbox viewing (and 24×36 source native width is 1272w).
- Keep the original rendered pixel dimensions for glyph rendering before
  downscaling; never upscale beyond source width. Use high-quality `LANCZOS`
  for the full-image then resize to variants (or render at full and downscale)
  so glyph geometry/legibility stays intact.
- Do not drop below ~q80 without a visual edge check on pixel fonts; q85 is the
  measured sweet spot for smaller tiers and q90 for full/lightbox. Because
  lossy compression can slightly soften hard pixel-art edges, compare glyph
  crops and both themes at 100%/200% before finalizing q values; bump to q90
  for cards too if any unacceptable artifact appears. A modest quality lift
  still yields >80% reduction versus PNG.

### 4.2 Format and compression recommendation

**Recommend WebP (lossy, method=6, quality 85 for small/medium; quality 90
for full) as the primary and only production preview format.**

Reasons:

- Existing previews are opaque RGB; no alpha requirement, so WebP is fully
  suitable.
- WebP gives very large measured savings (full-resolution q90 alone cuts
  66.10 MiB to 9.73 MiB, 85% reduction; with tiers and smaller card sizes,
  page bandwidth falls by ~95–99%).
- Browser support is broad and mature: Chrome 32+, Firefox 65+, Edge 18+,
  Safari 14+ (macOS 11+/iOS 14+). This site already relies on ES modules,
  CSS custom properties, etc.; WebP is a practical baseline. Assets can be
  served with `<picture><source type="image/webp">` fallback strategy if a
  stricter browser baseline is required (see maintenance/compatibility).
- Pillow here supports WebP natively without adding any package; CI currently
  installs Pillow and wheels include WebP support.
- AVIF measured slightly better error per byte in some samples but was *not*
  smaller than WebP at comparable settings in this corpus (AVIF q75 = 7.61 MiB
  vs WebP q85 = 6.97 MiB full-corpus; sample error was similar). It would add
  encoding time, second format variants, tooling/CI-wheel uncertainty, and
  narrower browser support for little/no measured size benefit. Keep it as a
  future option if new backdrops/content change the trade-off, but do not
  require it for v2 preview optimization.
- PNG should be retired from normal preview delivery after migration. Keep
  lossless/PNG only if a social/OG compatibility image is needed; a dedicated
  JPEG/PNG social derivative is preferable to shipping the current 2.5 MiB
  full PNGs.
- WebP lossless is not recommended as the main optimization: ~69% of PNG size
  is too little saving for the stated goal.

If legacy browser support must include browsers without WebP, generate a PNG
fallback only for that explicit compatibility tier; note that committing PNG
fallbacks for every variant would restore much of the 66 MiB repository cost.
Alternatively use a small JPEG fallback (for RGB previews) served via
`<picture>` only to non-WebP browsers, accepting extra generation/storage.
The existing site already assumes modern JS for gallery/search/converter; the
no-JS fallback is a plain text download list, so WebP-only imagery is
reasonable.

### 4.3 Responsive loading with `srcset`/`sizes`

Use `srcset`/`sizes` (and optionally `<picture>` if fallback format added):

- Gallery cover:
  - Analog: `srcset` 480w and 720w WebP, with `sizes` reflecting card width
    (e.g. `(max-width: 520px) calc(100vw - 28px), (max-width: 760px) 50vw, 370px`).
  - HD: `srcset` 640w and 1280w (plus optional 960w), `sizes` ~`(max-width:
    520px) calc(100vw - 28px), (max-width: 1180px) 50vw, 560px`.
  - Do not use `sizes="100vw"` for cards; it causes browsers to pick a larger
    candidate than needed on desktop. Verify chosen `srcset` candidate in
    DevTools during implementation.
- Scene thumbnails: `srcset` 240w/360w WebP, `sizes` approximately
  `(max-width: 520px) 33vw, 180px` (adjust to final card widths; HD/analog
  differ via CSS but 33vw + max ~180px is a safe concise description).
- Detail carousel: `srcset` medium 640w/1280w (analog 480w/720w) plus full
  1908w candidate, `sizes` matching ~`min(100vw, 680px)`; first slide can be
  eager, the rest lazy. A 1280w medium WebP (~138 KiB HD avg) is already ~95%
  smaller than current full PNGs.
- Lightbox: use the full WebP (q90) when opened (optionally `srcset` with
  1280w/full and `sizes="(min-width: 1120px) 1120px, 100vw"`); load it on
  demand when the user opens/navigates the dialog. Do not preload all full
  images. If desired, preload only the next image when idle/user indicates
  navigation; not required for initial optimization.
- Keep explicit intrinsic `width`/`height` (or `aspect-ratio`) to avoid layout
  shift; use the original aspect ratio so both variants reserve the same box.
- Keep `decoding="async"`; keep `loading="lazy"` on offscreen card thumbnails
  and non-first carousel slides; avoid lazy-loading a genuine above-the-fold LCP
  candidate if measurement shows it delays LCP (currently all card images are
  lazy; first-row cover could be eager/`fetchpriority="high"` after measuring,
  but the much smaller bytes are the dominant win).
- Alt text/captions/aria labels stay exactly aligned with the existing preview
  records; `srcset` URLs only change asset choice, not semantics.

### 4.4 Full-resolution dimensions recommendation

- Analog: full 720×576 WebP q90; medium/card 480×384 q85; thumbnail 360×288
  q85 (optional 240×192).
- HD 36×54: full 1908×1080 WebP q90; medium 1280×725 q85; card 640×362 q85;
  thumbnail 360×204 q85 (optional 240×136). (HD 24×36 native preview would be
  1272×720; cap full at 1272×720 and medium at 1272×720 rather than upscale to
  1908.)
- Keep OG/social images separate: generate a dedicated cover-sized social
  image (e.g. ~1200 px wide, JPEG q85 and/or PNG for crawler compatibility)
  instead of pointing `og:image` at the 2.5 MiB full PNG, or at least at a
  dedicated optimized full-size JPEG/WebP after verifying target platform
  support. This is a small number of images (one per font/site) rather than
  all 76 previews.

## 5. Estimated bandwidth and repository savings (estimates vs measurements)

### 5.1 Measured facts

- Current `previews/`: 66.10 MiB across 76 files.
- Full-resolution WebP alone (all 76 images at original dimensions, no resizing):
  - q85: 6.97 MiB (**89.5% smaller** than current PNG).
  - q90: 9.73 MiB (**85.3% smaller**).
  - q80: 5.37 MiB (**91.9% smaller**).
- Measured full-corpus per-width totals: table in section 3.2.
- Per-file HD q85 at 1280w averages 138.5 KiB and at 640w 42.5 KiB; analog
  q85 at 480w averages 33.9 KiB and 360w 21.3 KiB, 1280/640/etc. measured.

### 5.2 Recommended repository footprint (arithmetic estimate from measured width totals)

Using the recommended tiers (analog: 360w thumb + 480w card + 720w full q90;
HD: 360w thumb + 640w card + 1280w medium + 1908w full q90):

- Analog: 1.33 (360w q85) + 2.12 (480w q85) + 5.56 (720w q90) = **9.01 MiB**
  vs 35.48 MiB (74.6% smaller).
- HD: 0.19 (360w q85) + 0.50 (640w q85) + 1.62 (1280w q85) + 4.17 (1908w q90)
  = **6.48 MiB** vs 30.63 MiB (78.8% smaller).
- Combined new committed previews: **~15.49 MiB** vs 66.10 MiB — an
  **estimated 76.6% repository-size reduction**, before optional 240w thumbs,
  OG social images, and manifest metadata. The sum is arithmetic over measured
  full-corpus totals for those exact widths/qualities; actual file counts may
  vary if 24×36 HD previews are added later, but the ratio should be similar.
- If full q85 were used instead of q90, the combined estimate drops to about
  12.7 MiB (~81% smaller); visual QA should decide the q90 vs q85 full trade-off.
- Note that these are committed asset sizes, not just deploy payloads. Removing
  old PNGs in a later commit reduces the working tree/pages deployment, but
  existing Git history retains old blobs unless the repository history is
  rewritten (not recommended merely for this; old data is not served by GitHub
  Pages).

### 5.3 Page-level / user-facing bandwidth estimates (estimate)

Assumptions: current CSS grid widths; one 1× browser picks the smallest/nearest
candidate unless 2× DPR selects the next; `loading="lazy"` still loads visible
cards; values are encoded image bytes only (no HTTP/TLS framing).

- Analog gallery card (cover + 3 thumbnails):
  - Current: ~2.22 MiB per card (4 full PNGs).
  - Proposed 1×: average cover 480w (33.9 KiB) + 3 × 360w thumb (3 × 21.3 =
    63.9 KiB) ≈ **97.8 KiB per card** → ~95.6% less.
  - Proposed 2×: cover uses 720w q90 (~88.9 KiB) or 480w? if card `srcset`
    includes 720w q85/full; if using 720w full q90 ~88.9 KiB + 3×360w q85
    (~63.9 KiB) ≈ **152.8 KiB** → still ~93% less than 2.22 MiB. (Exact chosen
    candidate depends on `sizes`/DPR.)
- HD gallery card:
  - Current: ~10.2 MiB per card.
  - Proposed 1×: 640w cover avg 42.5 KiB + 3 × 360w thumbs avg 3 × 16.1 =
    48.3 KiB → **~90.8 KiB per card** → ~99.1% less.
  - Proposed 2×: 1280w cover avg 138.5 KiB + 3 × 360w thumbs 48.3 KiB ≈
    **186.8 KiB per card** → still ~98.2% less than 10.2 MiB.
- Entire gallery page if every card/image is eventually loaded:
  - Analog: 16 cards × ~98 KiB (1×) ≈ 1.6 MiB vs 35.48 MiB current (~95%
    less); 2× roughly 2.4 MiB.
  - HD: 3 cards × ~91 KiB (1×) ≈ 0.27 MiB vs 30.63 MiB current (~99% less);
    2× roughly 0.56 MiB.
- Detail page initial cover:
  - Analog: current first cover ~525 KiB; proposed medium 720w q85/q90 ~64–89
    KiB (roughly 83–88% less). All four analog slides if loaded: ~0.26–0.36
    MiB vs ~2.2 MiB current.
  - HD: current first cover ~2.55 MiB; proposed medium 1280w q85 ~138.5 KiB
    (about 95% less). All four medium slides ~0.55 MiB vs ~10.3 MiB current.
  - Lightbox: full HD WebP q90 adds ~356 KiB on demand vs current full PNG
    ~2.6 MiB (already loaded on detail/card in current design, but wasteful
    there). Session total remains far lower despite the on-demand full image.
- These estimates exclude `fonts/` downloads and `data/fonts.json` (unchanged).

## 6. Proposed implementation steps

All steps are proposals; no code was changed in this audit. Field/path names
below are illustrative and must be coordinated with Core rather than assumed as
part of the future v2 schema.

1. **Agree generated preview metadata/variant shape with Core.** Decide how the
   generated index exposes variant paths/widths/format for each preview (full,
   medium/card, thumbnail), and whether the existing single `path` remains as a
   full fallback during migration. Do not hard-code an unagreed v2 schema or
   make compatibility claims from preview variants. Track preview variants as
   generated asset metadata only.
2. **Add derivative generation in the Python generator.** Keep `previews.py`
   rendering unchanged; add a helper (e.g. in `previews.py` or
   `build_site.py`) that takes each rendered RGB `PIL.Image` and produces:
   - full WebP q90 (native dimensions),
   - card/medium WebP q85 (480w analog / 640w HD,
     medium 1280w HD for detail; 720w analog native for detail/full),
   - thumbnail WebP q85 (360w).
   Use Pillow resize (`Image.Resampling.LANCZOS`) and `save(..., format="WEBP",
   quality=..., method=6)`. Verify local Pillow has WebP enabled (fail
   clearly if not). Keep existing rendering source/deterministic backgrounds.
3. **Update `build_site.py` output and staleness checks.**
   - Write the derivative files alongside/replacing PNGs with agreed naming
     (for example `<stem>-<gallery>-<scene>-360w.webp`, etc.; illustration
     only).
   - Extend `check_outputs()` to validate all expected variants and flag extra
     files. Because lossy WebP cannot be pixel-compared to the source render,
     replace exact `convert("RGB").tobytes() == image.tobytes()` staleness
     logic for lossy files with a deterministic strategy: compare stored files
     against freshly encoded bytes under a pinned Pillow/libwebp version in CI,
     or keep a generated manifest recording source/renderer/settings hashes and
     verify dimensions/existence plus manifest freshness. Do not claim exact
     pixel equality for lossy outputs.
   - Update `tests/test_site.py` expectations for preview filenames/counts and
     `tests/test_previews.py` CLI expectations (if CLI continues writing PNG
     by default, keep those tests; if it changes, update explicitly). Add
     tests for dimensions, existence, and variant width/format invariants.
4. **Update frontend rendering (`gallery.js`/generated page templates/
   `font-page.js`).** Use `<picture>`/`srcset`/`sizes` with agreed variant
   paths; cards use card/thumbnail tiers; detail carousel uses medium with
   full candidate; lightbox uses full on open/navigation. Preserve alt text,
   width/height/aspect ratio, `loading`/`decoding` behavior, keyboard/focus
   handling and no-script direct download list. Ensure no page references full
   PNG previews after migration.
5. **Migrate OG/social images.** Point `og:image` to a dedicated optimized
   social cover (JPEG/PNG or format verified by target platforms) instead of
   the 2.5 MiB full previews; keep absolute production URLs. Decide whether to
   keep any PNG at all; if not, remove old PNG previews in the same later
   migration commit and update docs/tests.
6. **Visual and performance verification.** Compare glyph crispness/readability
   across scenes, fonts, both themes, 1×/2× DPR, mobile/desktop; inspect
   network panel loading behavior; verify only appropriate variants download;
   confirm no layout shift and lazy behavior on gallery/detail/lightbox.
   Benchmark generated repo size and `build_site.py --check` time; record
   results. Update README/PLAN/background docs with the new strategy (no
   licensing/attribution changes).
7. **Optional further tuning after measurement.** Add 240w thumbnail candidate
   or 960w HD candidate only if real device profiling shows benefit; evaluate
   AVIF (`<picture><source type="image/avif">`) only if quality/size and CI
   tooling improve materially; keep PNG/JPEG fallback only if an explicit
   browser-baseline decision requires it.

## 7. Compatibility and maintenance concerns

- **WebP browser support vs PNG:** WebP is supported by all current major
  browsers and modern Safari (14+). No `<picture>` fallback is required for
  that baseline; document the baseline. If older browser support is required,
  `<picture>` with a non-WebP fallback means storing/generating fallback
  assets (restoring some repository size) and duplicating srcset logic. The
  current no-JS fallback is a plain list of download links, so even browsers
  without image/JS preview enhancements retain access to fonts.
- **OG/social crawlers:** Not all social/embed crawlers reliably consume WebP
  or AVIF for `og:image`. Use a dedicated JPEG/PNG social card (small number of
  files) or verify support before switching OG URLs. Keep canonical absolute
  URLs.
- **Pillow/WebP/AVIF tooling:** Local Pillow 13.0.0 reports WebP and AVIF
  support, but CI installs Pillow unpinned (`pip install pillow`) and AVIF
  wheel availability varies by platform/version. WebP is the safer dependency
  because the project already requires Pillow and standard wheels include
  WebP. Add a clear build-time check if WebP is expected; do not silently emit
  missing/PNG-only fallbacks that break frontend expectations.
- **Lossy staleness verification:** Current pixel-exact `tobytes()` check must
  change. Encoding bytes can vary across libwebp/Pillow versions even for
  identical input/settings, so byte-exact comparisons may cause false
  "stale" failures in CI unless Pillow is pinned or staleness is tracked via a
  manifest/hash of rendered inputs and generator version plus dimension/file
  checks. Conversely, a manifest can miss manual tampering unless file hashes
  are included; choose a documented policy and add tests.
- **Build time and determinism:** Full-corpus encoding of derivatives adds
  noticeable but modest generator time (measured full q90 run ~14 s locally
  for 76 files at method=6; cumulative variants will add more). Build only
  writes changed files; `--check` still renders all previews as today and will
  encode variants if using byte comparison. Method=4 is faster with slightly
  larger files; measure before choosing. Never re-use compressed WebP files as
  generation input — always render from font/backdrop sources to avoid
  generational quality loss.
- **HTML/CSS coupling:** `sizes` values depend on current grid/card widths.
  If the v2 unified gallery changes CSS card widths or detail panel max width,
  re-evaluate variant dimensions and `sizes`; otherwise browsers may pick
  under- or oversized candidates. Consider documenting the variant widths near
  the CSS/generator constants. Explicit `width`/`height` or `aspect-ratio`
  markup should match aspect ratios to avoid CLS.
- **Lazy/eager loading:** Preserve `loading="lazy"` for below-fold thumbnails;
  the first above-the-fold cover may benefit from eager loading once its asset
  is small, but avoid eagerly preloading all full images. Lightbox full images
  should load only when opened/navigated; keep focus/alt/caption semantics.
- **Lossy quality on pixel glyphs:** Previews contain sharp nearest-neighbour
  glyph edges over a photographic background. Validate q85/q90 visually on
  glyph edges and small text at actual display sizes; if compression softens
  edges, raise quality or use a less aggressive tier rather than accepting
  visible degradation. Keep existing generator rendering settings unchanged
  (nearest-neighbour upscale, backdrop brightness, layouts).
- **Metadata/schema coordination:** Adding variant/thumbnail/format metadata to
  `data/fonts.json` touches the same generated-data boundary as Core's v2
  schema/profile/registry work. Treat this as a UI/Core coordination item;
  do not assume field names or embed variant logic in compatibility claims.
  Preserve a fallback to a full preview if a variant is unavailable.
- **Tests and CI:** Existing tests assert `.png` paths, exact pixel checks,
  `len(previews) == 4 * len(galleries)`, and preview dimensions; migrating
  formats/variants will require updating those assertions and adding checks
  for each derivative. Keep Python/Node tests and `build_site.py --check`
  green at each step.
- **Repository history and caching:** Deleting PNGs in a later commit reduces
  the current tree and Pages payload, but old PNG blobs remain in Git history;
  do not rewrite history solely for this. WebP files use new URLs/extensions
  so caches naturally fetch them; if replacing same-path files during a
  transition, add cache-busting/versioning as needed (Pages currently serves
  static files; existing `?v=` pattern is used for CSS/JS only).
- **Licensing/attribution:** Re-encoding generated previews does not alter font
  files, source provenance, licence metadata, attribution, or download
  artifacts. Do not change those records or apply modifications to source
  fonts; derivative previews remain generated site assets.
- **Optional AVIF fallback complexity:** If AVIF is added later, a `<picture>`
  stack with AVIF and WebP sources doubles generated variants, increases CI
  encoding time/tooling assumptions, and adds browser/fallback testing for a
  measured modest quality-per-byte gain; only adopt with fresh measurements.

## 8. Bottom line

- The dominant cause of the ~66 MiB preview footprint is lossless PNG
  encoding of photographic dimmed backdrops, compounded by serving full
  resolutions in card thumbnails, card covers, and detail carousels.
- Full-resolution lossy WebP alone cuts the corpus to ~7–10 MiB (measured,
  85–90% reduction); adding 360w/480w/640w/1280w tiers and using responsive
  loading cuts gallery card payloads from ~2.2 MiB (analog) / ~10.2 MiB (HD)
  to roughly ~90–190 KiB (estimated), while retaining full-resolution WebP for
  lightbox viewing and preserving glyph visual quality with q85–q90 settings.
- The recommended implementation is dependency-free extension of the existing
  Pillow generator and static HTML/ES-module frontend, with no changes to font
  sources, licensing, or compatibility data.
- This document itself is the only change produced by this audit. At the end
  of the audit, the existing Python/Node tests and `build_site.py --check`
  should be re-run to confirm the repository remains unchanged.
