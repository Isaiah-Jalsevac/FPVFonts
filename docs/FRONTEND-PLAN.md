# FPVFonts Frontend Audit and v2 Implementation Plan

Status: planning document for Stage 2B. No application code, metadata, schema,
registry, dependency or test has been changed by this plan.

Repository state audited: worktree `~/Projects/FPVFonts-UI`, branch
`feature/ui-v2`, at commit `c018704` plus untracked `WORKSPACE.md`.

Baseline verification performed before writing this plan:

- `python3 -m unittest discover -s tests`: 90 tests passed.
- `node --test tests/*.test.mjs`: 51 tests passed.
- `python3 scripts/build_site.py --check`: OK, 19 fonts, 76 previews,
  `data/fonts.json` up to date.
- Site payload observed: `previews/` is 67 MiB (76 PNGs, 66 MiB), `fonts/` is
  2.8 MiB, `data/fonts.json` is about 45 KiB. The three largest HD cover images
  are 2.5–2.7 MiB each.

Throughout this document:

- **Existing** means present in the audited branch today.
- **Proposed** means a design recommendation for v2, not implemented.
- **Assumption** means something not verified and requiring confirmation,
  usually from the Core worktree or hardware/docs verification.

---

## 1. Audit of the existing frontend

### 1.1 Architecture, build integration and documentation

**Existing architecture**

- Fully static site intended for GitHub Pages under the `/FPVFonts/` subpath.
  All page links and asset paths are relative. No runtime framework, no server,
  no external requests, no web fonts, no analytics.
- Pages:
  - `index.html` — analog gallery (home).
  - `hd.html` — HD gallery.
  - `convert.html` — in-browser converter.
  - `install.html` — installation instructions as prose.
  - `font/<id>.html` — 19 generated per-font detail pages.
  - `404.html` — minimal not-found page using absolute site URLs for its CSS
    and links (works only at the production path).
- Client JavaScript is native ES modules with no dependencies:
  - `js/theme.js` — dark/light toggle, storage key `fpvfonts-theme-v2`.
    An inline script in each generated/hand-authored page applies the theme
    before first paint.
  - `js/gallery.js` — fetches `data/fonts.json`, builds cards for the gallery
    named by `<body data-gallery="analog|hd">`, implements client-side search
    and the preview modal.
  - `js/font-page.js` — preview carousel and single-image lightbox for
    generated font pages.
  - `js/convert.js` — converter page controller.
  - `js/png.js` — browser PNG decode via `createImageBitmap` + canvas and PNG
    encode via `CompressionStream("deflate")`.
  - `js/osd/{model,mcm,pngsheet,convert}.js` — DOM-free shared font model,
    `.mcm` and PNG sheet codecs and conversion orchestration, also tested in
    Node.
- Styling is a single 1033-line `css/site.css`: CSS custom properties for both
  themes, responsive grid, square corners, 1px borders, one accent, system
  fonts, visible focus outlines, skip link, `prefers-reduced-motion` rule.
- Offline Python tooling: `scripts/osdlib.py`, `scripts/previews.py`,
  `scripts/import_cc0.py`, `scripts/build_site.py`. `package.json` only sets
  `"type": "module"`; there is no npm install/build step.
- `build_site.py`:
  - Validates `fonts/<collection>/<id>.json` against a strict v1 schema
    (unknown fields rejected) and validates each font file by parsing it.
  - Generates 4 simulated-OSD previews per font gallery (cover, cruise,
    long-range, race) with Pillow, over backdrops in `assets/backgrounds/`.
  - Writes `data/fonts.json` (schema 1) with copied metadata plus computed
    `bytes`, `sha256`, `encoding`, `galleries`, `previews`.
  - Injects a no-script `<ul class="static-fonts">` into `index.html` and
    `hd.html` between `<!-- fonts:start/end -->` markers.
  - Generates every `font/<id>.html` and `sitemap.xml`. Font pages reuse the
    theme script, header and footer extracted from `index.html` with regular
    expressions.
- Documentation: `README.md` (overview, font/licence table, layout, local
  commands, adding a font), `CONTRIBUTING.md` (licence proof, file formats,
  metadata schema, local checks, code guidelines), `PLAN.md` (original v1
  design and format facts), `WORKSPACE.md` (workspace split with Core).
- CI (`.github/workflows/validate.yml`): Python tests, Node tests,
  `build_site.py --check`. There are no DOM/browser tests; UI is checked
  manually.

**Existing metadata (v1)**

- 19 fonts in four collections: 10 Betaflight `.mcm`, 6 CC0 `.mcm`,
  Material OSD (two PNG sheets: 36×54 and 24×36) and Vanta/Vanta Cyan
  (36×54 PNG).
- Top-level fields: `id`, `name`, `collection`, `author`, `firmware`
  (only `["betaflight"]` allowed), `layout` (only `"betaflight"` allowed),
  `source` (`label`, `url`, optional 40-hex `commit`), `licenses`
  (`whole` or `letters`/`icons`, `spdx`, `name`, `file`, `source`), `files`
  (`path`, `format` in `mcm|png`).
- There is no display-system field, no verification/tested status, no evidence
  record, no external-hosted artifact representation and no redistribution
  flag.

### 1.2 Gallery loading, filtering and search

**Existing**

- `gallery.js` fetches `data/fonts.json` with `cache: "no-cache"`, rejects
  anything where `data.schema !== 1`, then picks fonts whose `galleries` array
  contains the `body[data-gallery]` value. `analog` and `hd` are separate HTML
  pages and separate filtered collections.
- Cards render cover image plus three scene thumbnails, each a `<button>`
  wrapping an `<img>` with `loading="lazy"`, `decoding="async"`, explicit
  width/height. Clicking a preview opens a shared modal (`role="dialog"`,
  `aria-modal="true"`) with Previous/Next, ArrowLeft/ArrowRight, Escape,
  backdrop click to close, focus restore to the trigger and a basic Tab trap.
  All previews for that font/gallery are available inside the modal.
- Card content: linked font name (to `font/<id>.html`), "by author", licence
  list with links to licence text, source link with short commit hash, format
  labels from `files[].format`/`encoding`, and one direct `download` link per
  file with size.
- Search is a single live text input. Search tokens are split on whitespace
  and every token must be a case-insensitive substring of one concatenated
  haystack: name, author, collection, firmware ids, licence part/SPDX/name and
  source label. There are no filters (firmware, display, availability,
  verification), no sorting control, no URL query state and no result
  pagination. Empty/search-exhausted states exist.
- Without JavaScript, both gallery pages show a generated static list of font
  links and direct download links; previews and search are unavailable.

### 1.3 Font detail pages and previews

**Existing**

- One generated static page per font at `font/<id>.html` (URL preserved for
  SEO). Includes title/meta/OG/Twitter tags, canonical URL, theme script,
  shared header/footer, h1, scroll-snap preview carousel, summary paragraph,
  direct download links, a link to `install.html`, a definition list
  (author, compatibility, layout, formats, licence, source) and a "More ...
  fonts" link back to the gallery.
- Carousel: CSS `scroll-snap` horizontal track, previous/next buttons,
  ArrowLeft/ArrowRight on the track, caption and "n / total" status with
  `aria-live="polite"`, first image eager and others `loading="lazy"`.
  Clicking a slide opens a modal containing one large image; the modal has only
  a Close button (no Previous/Next inside the lightbox, Tab is trapped on
  Close, Escape/backdrop close, focus restored). The lightbox image is the same
  full-size PNG as the card (HD previews are ~2.5–2.7 MiB each).
- All `previews` for a font are put into the carousel regardless of gallery.
  Today every font has only one gallery, so this is latent, but the page treats
  the font as "Analog" if *any* MCM file exists (`kind` based on
  `"analog" in font["galleries"]`), even if it also has HD files.
- Detail metadata is purely derived from v1 fields: summary, compatibility,
  install anchor, and labels are constructed in `build_site.py`, not read from
  a structured compatibility/verification record.

### 1.4 Converter

**Existing**

- Single form: file input (`.mcm,.png,image/png`), hint that format is detected
  from content (magic bytes), source summary (format, cell size, pages), one
  **radio** choice among `MAX7456 .mcm (12×18)`, `PNG 36×54`, `PNG 24×36`,
  warnings/notes block, Convert button, result summary and single download link
  with fixed filename (`converted.mcm`, `converted-36x54.png`,
  `converted-24x36.png`). Errors appear in a `role="alert"` block.
- Entirely client-side; files are never uploaded. `readFont` detects
  MCM/PNG from bytes, validates strictly, then `convertFont` converts to one
  target using shared JS codecs. `conversionNotices` produces warnings/notes
  from source format, cell size, page count and target cell.
- **Existing conversion rules are format-only and hard-coded**:
  - Any detected source can target all three outputs; there is no firmware or
    display-system selection or gating.
  - PNG→MCM always warns about colour/detail loss and dropped pages beyond
    page 1; MCM→PNG notes integer scaling; PNG→PNG notes resampling. Any
    36×54/24×36 cell combination is allowed.
  - No unsupported-glyph detection; no multi-output selection; no ZIP; no
    registry.

### 1.5 Installation documentation

**Existing**

- `install.html` is hand-written prose with five sections: Betaflight analog
  (`.mcm`), DJI Goggles 3 with TinkerGlass, DJI goggles with WTFOS (msp-osd),
  Walksnail Avatar, and HDZero (not supported; BMP fonts).
- Each section is a short ordered list. Unverified sections are explicitly
  marked *Not yet tested.*; TinkerGlass notes Vanta was tested on goggles by
  its author, other fonts not tested.
- Installation instructions are not tied to per-font metadata or artifact
  records; detail pages link to `#analog` or `#msp-osd` solely based on whether
  the font has an MCM file.
- No structured organisation by firmware × display × artifact type; no
  firmware-version matrix; no per-artifact applicability; no link to licence
  obligations.

### 1.6 Places where file format is treated as proof of firmware/display compatibility

These are the specific problems to remove in v2:

1. **Derived galleries from container format.**
   `scripts/build_site.py` computes `galleries` as `analog` for any `mcm` file
   and `hd` for any `png` file (`build_index`). `index.html`/`hd.html` then
   present these as display categories ("Analog FPV fonts" vs "HD digital
   video"). File format is evidence of encoding, not of which display system
   or firmware supports the font.

2. **Generated detail-page compatibility statements are inferred.**
   `render_font_page` sets `analog = "analog" in font["galleries"]`, then emits
   compatibility as `f"{firmware} · analog OSD (MAX7456 .mcm)"` or
   `f"{firmware} · HD OSD (PNG sheet)"`, plus summaries such as "A PNG font
   sheet for HD digital FPV in Betaflight's symbol layout". This turns
   "format is PNG" into "works as HD OSD", and "firmware list contains
   betaflight" into "compatible with Betaflight".

3. **Detail-page install routing is format-based.**
   Every font with an MCM links to `install.html#analog`; every font without
   one links to `install.html#msp-osd` (WTFOS). Vanta is documented on
   `install.html` as tested on TinkerGlass, yet its detail page links to WTFOS
   instructions.

4. **Converter treats outputs as universal.** `TARGETS` and
   `conversionNotices` are keyed only by format/cell/page count. The UI offers
   `MAX7456 .mcm`, `PNG 36×54`, `PNG 24×36` from every source, and messages
   call PNG sources "HD" and equate all 36×54/24×36 PNG sheets with
   msp-osd/Walksnail (`UNKNOWN_FORMAT_MESSAGE`,
   `conversionNotices`). Matching a container/dimension does not establish a
   supported firmware/display conversion.

5. **Schema cannot represent the distinction.** v1 has `firmware` and
   `layout` but no independent display-system concept, no per-combination
   support, no verification status/evidence, no hosted-vs-local artifact
   distinction. `build_site.py` only accepts `firmware: ["betaflight"]` and
   `layout: "betaflight"`, so all "Betaflight" claims are global collection
   assertions rather than validated combinations.

6. **Gallery previews collapse format and display.** Preview entries have a
   `gallery` of `analog`/`hd` derived from file format; a font with both
   formats would get mixed previews in one carousel but an "Analog" page title
   and compatibility. Display association of a preview is not recorded
   separately from encoding.

### 1.7 Existing components and functionality worth preserving

- Static, dependency-free HTML/CSS/ES-modules architecture with relative paths,
  no external requests, works on GitHub Pages subpath.
- Shared DOM-free OSD core in `js/osd/` and matching Python parser in
  `scripts/osdlib.py`; content-based format detection; strict validation with
  line-numbered errors; local-only conversion; fixed download names and
  `textContent`-only insertion of untrusted strings.
- Generated/checked pipeline: one source of truth per font, `--check` in CI,
  tests for core and generated outputs. Keep the idea of generated data, but
  the v2 generator/schema is owned by Core.
- Preview renderer and scene catalogue (cover, cruise, long range, race),
  backdrops, explicit width/height, lazy loading, semantic figure/caption.
- Theme toggle with pre-paint application, CSS custom-property theme, visible
  focus outlines, skip link, reduced-motion handling.
- Static no-script download list pattern and generated static detail pages
  (crawlable, linkable, work without JS).
- Accessible-dialog groundwork already present in `gallery.js` (focus restore,
  Escape, arrows, Tab containment) and scroll-snap carousel keyboard support.
- Font metadata strengths to carry into v2: pinned source commits/releases,
  separate letter/icon licence parts, licence text files, source proof URLs,
  hashes and byte counts.
- Honest "not yet tested" labelling on `install.html`; distinguish verified
  from untested instead of asserting support.

---

## 2. Unified font gallery design (proposed)

### 2.1 Page and URL structure

- `index.html` becomes the single unified gallery containing all fonts from the
  unified database. No separate analog/HD datasets or `body[data-gallery]`
  partition.
- Keep `hd.html` as a compatibility entry point only: a static alias that
  loads the unified gallery with the relevant display filter preselected (or a
  no-JS meta-refresh/link page to `index.html`; choose after checking SEO and
  existing inbound links). It must not maintain a second card renderer or a
  second source of filter truth. `sitemap.xml` lists `index.html` as canonical
  and either omits `hd.html` or marks redirect behavior appropriately.
- `font/<id>.html` remains the dedicated detail URL (see section 3).
- Navigation simplifies to Gallery, Converter, Install, Contribute, GitHub,
  theme toggle. Existing nav targets remain reachable.

### 2.2 Layout and interactions

- Intro: concise explanation of the unified catalogue and a legend for
  verification/availability labels (short, collapsible or link to section).
- Control bar above results:
  - Search field: searches name, creator/author, collection/series, aliases if
    Core supplies them, licence SPDX/name, firmware/display names and other
    supplied searchable metadata. Tokenized, case-insensitive substring match
    as today, but computed from an explicit searchable-text field supplied by
    the data adapter, not ad hoc assumptions about field names.
  - Filter panel with separate `fieldset`/`legend` groups:
    - **Firmware family**: multi-select checkboxes (OR within firmware, e.g.
      Betaflight OR INAV). Options come from the generated registry/derived
      font index, never a hard-coded list in JS.
    - **Display system**: multi-select checkboxes, independent of firmware
      (e.g. analog MAX7456, Walksnail, DJI WTFOS/msp-osd, TinkerGlass, ... —
      exact IDs/labels from Core). Within display group, OR; between filter
      groups, AND (matches a font that has at least one compatibility claim
      for one selected firmware AND one selected display system).
    - Optional toggles that are useful without overwhelming: **Availability**
      (has downloadable artifact / externally hosted only) and **Verification**
      (verified/tested only or include unverified). Keep these off by default.
    - "Clear filters" button; active-filter count. On small screens groups
      collapse behind a "Filters" disclosure with the result count and applied
      chips visible. Do not rely on hover-only controls.
  - Result summary uses `role="status" aria-live="polite"` (e.g. "12 of 19
    fonts"), empty state explains which filters are active and offers clear.
  - Persist search/filter state in the URL query string (e.g. `?q=&fw=&display=`)
    through `history.replaceState` where supported, so result views are
    shareable; initial load reads and validates params against available
    options. No router needed; plain query parameters on `index.html`.
- Result display: responsive CSS grid. Card width adapts to preview aspect
  ratio (instead of `body[data-gallery="hd"]` CSS special-casing). When a font
  has both analog and HD previews, the card shows a single representative
  cover and a count/indicator; all previews open in the lightbox.
- No-result and data-error states remain explicit and accessible. Search/filter
  runs client-side over the generated index (index is small; no server).

### 2.3 Card content: compatibility, verification, artifacts

The card must be scannable and must not assert unverified support as fact.

- Preview: cover image (lazy, async, width/height, thumbnail variant) with
  small scene thumbnails or a "4 previews" button. Clicking a preview opens
  the lightbox at that preview with all previews for the font; the lightbox
  includes a link to the detail page. The font name and an explicit "Details"
  link are normal links to `font/<id>.html` (never require JS to reach the
  page).
- Header: linked name, creator/attribution line.
- Compatibility summary:
  - Render only from Core-provided claims grouped as firmware family × display
    system, with the verification status attached to the claim and optionally
    to the artifact.
  - Display short badges/labels, e.g. firmware badge + display badge + status
    word/icon. Status is always conveyed in text, not colour alone. If a
    combination is "declared/reported/unverified", the card says so explicitly
    ("Unverified" or the Core-defined label) and does not use definitive
    "Works with" wording. Unknown/unmapped statuses show neutrally as provided.
  - If many combinations exist, show the first one or two plus "+N more";
    detail page lists all.
  - Never derive a badge from file format in the frontend.
- Artifacts/download area:
  - Local downloadable artifacts: grouped direct `download` links with format
    label and cell size (only factual file properties) and size.
  - Externally hosted fonts/artifacts: an explicit external-link button/label
    ("Open on <host>" with an external-link indicator, `target="_blank"`,
    `rel="noopener noreferrer"`), visually/formally distinguished from local
    downloads; never use `download` for cross-origin links, never label as
    hosted here. If a font has only external artifacts, card shows "Hosted
    externally" and no local download control. Fonts with both show both
    groups clearly.
  - Formally distinguish "download" (local artifact) and "visit source/external
    download" in markup and text.
- Licence summary (existing multi-part rendering logic is reusable) and link to
  detail page for full licensing/redistribution/evidence.

### 2.4 Filtering logic and derived facets

- The adapter builds, from the generated v2 index, only:
  - available firmware filter options, display filter options, availability
    values and verification values (from records actually present, plus
    registry labels if supplied);
  - per-font normalized claims, artifacts (local vs external), search text and
    previews.
- Compatibility-filter semantics are explicitly defined against *claims*, not
  artifacts: selecting firmware F and display D matches fonts having a claim
  with firmware F and display D (with or without local artifact; the
  availability filter then narrows). If a future Core model expresses claims on
  artifacts, the adapter translates to font-level facts without inventing
  support.
- No frontend list of supported firmware/display/format ids is hard-coded.

---

## 3. Font detail pages and preview lightbox (proposed)

### 3.1 Detail page information architecture

Keep `font/<id>.html` generated statically (crawlable, works without JS; JS
only enhances carousel/lightbox). Suggested order:

1. **Header/intro**: font name, creator/attribution, collection/series if
   meaningful, short description supplied by metadata (no template sentence
   asserting compatibility), verification summary badge(s).
2. **Preview gallery/carousel**: all previews for the font, grouped/labelled by
   display system (and/or artifact) when more than one display exists, because
   a preview shows that display's rendering; each slide has a descriptive alt
   from metadata (or generated factual alt "Cover preview rendered using
   <font> in <display> layout"). Clicking opens the shared accessible lightbox
   at the chosen index; Prev/Next and keyboard scroll through all previews of
   the font. Caption shows preview title, display system and position; link to
   detail anchor if relevant. Provide a visible list of thumbnail buttons below
   or alongside for direct access.
3. **Supported compatibility table/matrix**: rows = firmware family × display
   system combinations from Core claims. Columns: firmware (name, maybe
   version notes), display system, status/verification, evidence summary/link,
   available artifacts for that combination, install guide link (only if
   documented for that combination/artifact). A combination with no artifact or
   unverified status is still shown honestly with its label; do not imply
   support from format. Multiple evidence items can be a short list or
   disclosure.
4. **Available artifacts**:
   - Downloadable artifacts: format/container, display system, firmware
     applicability if artifact-specific, cell size/pages, byte size, optional
     sha256, direct download link(s); warn if an artifact is lossy? (artifact
     itself is not a conversion; warnings belong to converter). Group by
     format/cell so Material's 36×54 and 24×36 are distinct.
   - External hosted fonts: host/source, link out with `rel`, note that the
     artifact is not hosted here, available format details only if known.
5. **Licensing and redistribution**: each licence part (whole or letters/icons),
   SPDX/name, link to licence text, source proof link, attribution/notice text
   when supplied (e.g. CC-BY-SA attribution/ShareAlike info), and any
   redistribution status supplied by Core. Never invent licence conclusions.
6. **Source and attribution**: source label, pinned commit/release, attribution
   URLs, collection/provenance.
7. **Verification and evidence**: explanation of status taken from Core's
   controlled vocabulary; list testers/methods/hardware/firmware versions/date/
   issue links supplied by Core. If evidence is absent, say "No evidence
   provided" rather than hiding the status. Frontend maps statuses to neutral
   visual treatments via a central table; unknown codes display verbatim.
8. **Installation link(s)**: link to the matching section(s) of the
   restructured install documentation keyed by firmware + display + artifact;
   omit or show "No guide yet" rather than falling back to an unrelated system
   (fixes Vanta → WTFOS).
9. **Back to gallery** preserving a relevant filter link (e.g. gallery filtered
   by the font's display system where possible).

Semantic HTML: h1 once, h2 per section, real `dl`/tables with headers or
definition lists, `figure`/`figcaption`, no fake buttons for links. Mobile:
single-column layout, tables become stacked definition lists or horizontally
scrollable region with accessible label; preview carousel adapts; download
targets are large enough; no hover-only disclosure.

### 3.2 Shared preview presentation and lightbox

Create one reusable preview component used by both gallery pages and detail
pages, replacing duplicated dialog code (`gallery.js` + `font-page.js`).

- **Presentation**:
  - Gallery and detail carousels display a single preview at a time (or a
    thumbnail rail) with scroll-snap; each preview is a `<button>` with an
    accessible name ("Open Cruise preview larger").
  - Lightbox is a modal using the native `<dialog>` element via `showModal()`
    (dependency-free, built-in focus containment and Escape support; verify
    browser baseline), or the existing `role="dialog"` fallback if browser
    support requires it. Use `aria-labelledby` on the title/caption.
  - Lightbox contents: header with font name — preview title, optional display
    label/status note, Close button; large image; footer with Previous/Next
    buttons, "n / total" counter, horizontally scrollable/thumbnail strip to
    jump directly, link to detail page. Prev/Next wrap or disable at ends
    consistently (decide and keep one behavior; currently gallery wraps and
    detail carousel wraps). Support ArrowLeft/ArrowRight, Home/End, Escape;
    focus moves to Close (or dialog) on open and is restored to the exact
    invoking preview button on close. Background scroll locked while open;
    background inert via native dialog. Touch: swipe/scroll within image strip
    if using scroll-snap, respecting reduced motion (`auto` behavior when
    `prefers-reduced-motion: reduce`).
  - Alt text: descriptive, factual per preview, from metadata or generated
    from font name + preview title + display system. Avoid redundant "image of".
  - Gallery opens lightbox with all previews for that font (across display
    systems), ordered consistently with metadata; detail carousel uses same
    collection and can optionally open at clicked index.
- **Performance**:
  - Generate small card/thumbnail variants at build time (e.g. ~480–640 px
    wide cover/card and ~240 px thumbnails, WebP or optimized PNG depending on
    tooling policy; keep full previews for detail/lightbox). Current gallery
    cards download full 720×576 and 1908×1080 (~2.7 MiB) PNGs for every preview
    and every thumbnail reuse the same full image. Use explicit dimensions or
    `aspect-ratio`, `srcset`/`sizes` where available, `loading="lazy"` for
    offscreen cards/thumbs, `fetchpriority="high"` only for above-the-fold
    cover if needed.
  - Only the current lightbox image (and optionally next preloaded when idle)
    is loaded at full size. Preload adjacent image on open/navigation only when
    data/connection permits; revoke/clear none needed for static. Keep
    `decoding="async"`.
  - Thumbnail URLs/paths and dimensions come from generated preview records
    (Core/UI generator agreement).
- **Accessibility**:
  - All previews keyboard reachable; no pointer-only swipe requirement.
  - Focus trap handled by `<dialog>` or existing explicit trap; focus restored;
    Escape closes; backdrop click closes; `aria-modal` semantics preserved;
    heading/caption updates announced via `aria-live="polite"` counter, not
    entire image description.
  - Do not move focus unexpectedly on carousel scroll; status updates are
    polite.
  - Tests/manual checklist for keyboard-only, screen reader labels, zoom/reflow
    at 320 px width.

---

## 4. Converter interface design (proposed)

No conversion logic is designed or implemented here. Rules must come from the
same registry used by the backend and shared with the frontend; do not infer
support from dimensions or extensions.

### 4.1 Layout and controls

A single form, top to bottom:

1. **Source**
   - File input accepting `.mcm`/`.png` content (format detected from bytes as
     today), optional drag-and-drop with keyboard-accessible fallback. Hint that
     files stay on the device.
   - After parsing, source summary shows factual detected properties (container
     format, cell size, pages, and any source/firmware/display identification
     only if supplied by the registry/parser). Never display inferred
     compatibility as fact. Parse errors in a clear alert and `aria-live`.
2. **Firmware target (exactly one)**
   - Single-select radio group (or radio cards) listing firmware targets from
     the registry. Exactly one selected before conversion; could start
     unselected so users don't accidentally target Betaflight, or preset only
     if the source is confidently identified and the registry defines a
     default — to be decided after Core interface; either way only one target
     can be active. Changing firmware clears output selections, warnings and
     any previous result.
3. **Display system (independent)**
   - Separate single-select or multi-select? Requirement says "Display system
     selected independently" — design as an independent selection control
     (single-select per conversion run unless Core rules allow multiple
     displays simultaneously; make control type driven by capability: one
     display selection, or if one run may bundle outputs for multiple displays,
     revisit with Core). Default unselected; options from registry, filtered or
     annotated by relevance to source/firmware but not silently omitted.
   - Selecting display recalculates output options and notices; changing it
     clears selections/results.
4. **Outputs (multiple checkboxes)**
   - Group by output artifact/format (e.g. format name, cell size, pages,
     container) from registry for the current source + firmware + display.
   - Each option is a checkbox. Supported conversions are enabled. Genuinely
     unsupported conversions remain visible but disabled with a concise,
     visible reason and accessible description (`aria-describedby` linking to
     reason text); do not hide them silently. A disabled option with no
     reason must not occur.
   - Mark lossy outputs with an inline text marker ("Lossy" / warning icon +
     text) and show a consolidated warnings area for currently selected
     outputs. "Select all available outputs" convenience is optional and only
     checks supported options.
   - If no outputs are supported for the chosen source/firmware/display, show an
     explicit explanation and keep Convert disabled.
5. **Warnings, notes and unsupported glyphs**
   - Per-selection and consolidated panels, announced politely. Distinguish
     warnings (lossy conversion, dropped pages, unsupported glyphs, reduced
     colour, display limitations) from informational notes (resampling,
     re-encoding, dimensions changed). Messages come from rule/registry data or
     backend-provided message IDs/text; frontend only formats/numbering.
   - Unsupported-glyph detection: engine/registry must provide a capability to
     determine which glyphs cannot be represented (if the rule requires glyph
     inventory or layout knowledge). UI lists count and sample/range or
     expandable detail when supplied; if the capability is unavailable for a
     conversion, the UI must not claim the output is complete/verified — show
     the limitation from rule metadata. Exact computation belongs to shared
     engine/backend, not this plan.
6. **Convert and result**
   - Convert button disabled without source, exactly one firmware, display if
     required by rules, and at least one supported checked output. While
     working, show busy state (`aria-busy`, disabled controls).
   - Converts all selected outputs locally, then bundles into **one ZIP
     archive** with a single download link. Result lists each included file
     (fixed safe filenames from registry/engine, sizes), which output each
     corresponds to, notes/warnings, and the ZIP total size. ZIP name fixed and
     safe (not derived from uploaded filename). Errors shown as alert; partial
     failure handling (all-or-nothing or list failed outputs) must be decided
     with engine API but must never produce a half-labelled ZIP.
   - Any change to source, firmware, display or output checkboxes invalidates
     the previous result and revokes object URLs; stale async results ignored
     (keep current token pattern).
   - No conversion logic in the UI layer; UI calls a registry-driven adapter and
     conversion engine.

### 4.2 Accessibility and responsive behavior

- Fieldsets with legends for firmware/outputs; labels tied to inputs; disabled
  reasons in visible and programmatically associated text; warnings
  `aria-live="polite"`, errors `role="alert"`.
- Keyboard-operable checkbox/radio cards if styled as cards (use native inputs,
  not clickable divs). Mobile: stacked controls, no hover-only details,
  touch-sized targets, result download prominent.
- Preserve current visual language (square corners, accent, monospace labels);
  no new colour-only status encoding.
- Decision on multi-display selection and display selection cardinality should
  follow Core conversion rules; the UI should not assume one display can be
  combined with another unless rules define output combinations.

### 4.3 Eventual frontend/backend interface contract (requirements only)

The exact data contract is unresolved and owned by Core. Requirements to agree:

- **Registry output**: a generated, versioned JSON artifact (or equivalent)
  that the static frontend can fetch locally, produced from the same source of
  truth as backend conversion rules, containing:
  - firmware targets (ids, display names, optional version/notes),
  - display systems (ids, names, descriptions/grouping),
  - source formats/specs the parser can detect,
  - for a given source profile + firmware target + display system, the list of
    output formats/artifacts with: stable output id, label, container/extension,
    MIME type, cell/pages/dimensions if applicable, filename pattern (fixed,
    safe), availability, machine-readable unsupported reason, warnings/lossiness
    metadata, notes metadata, and identifiers linking to operations the JS
    engine can perform (so registry and engine capabilities cannot drift);
  - rule identity/version and rules for which conversions are genuinely
    supported; no matching-dimension fallback inferred by frontend.
- **Conversion engine API**: a JS-callable operation layer (same semantics as
  backend; ideally generated/shared or tested against backend fixtures) that:
  - parses source bytes (already evidenced by JS core for current formats),
  - resolves applicable outputs/rules for source + firmware + display,
  - reports warnings, notes, unsupported glyphs/glyph limitations as structured
    data plus message identifiers/text,
  - converts one selected output to bytes and provides fixed metadata
    (`filename`, `mime`, warnings/notes), and supports producing all outputs
    for a ZIP without UI-level codec knowledge;
  - exposes capability checks so UI can disable conversions that the browser
    engine cannot actually perform even if the registry lists them (reason
    supplied), avoiding the current implicit "everything is convertible".
- **ZIP packaging**: either a small dependency-free JS ZIP writer (store method
  + existing CRC32 knowledge) or an agreed engine export; no external library
  or network. ZIP contents/file names from engine metadata only.
- **Unsupported glyph reporting**: engine/registry contract must define how
  glyphs are identified (code points/indices/labels) and how warnings surface;
  frontend only displays. Do not infer from cell dimensions.
- **Timestamp/version check**: frontend checks registry/index version and
  fails gracefully with a "registry/index unavailable or incompatible" message
  rather than guessing fields.
- **Performance**: loading the registry and engine modules should be deferred
  to converter page only; gallery/detail pages should not import converter
  code.

---

## 5. Installation documentation restructuring plan

### 5.1 Proposed organisation

Replace the current single mixture of systems with a hub plus structured
per-combination sections (static HTML is fine; if generated from structured
data, keep the same information hierarchy):

1. **Firmware family** first (e.g. Betaflight; future INAV/ArduPilot profiles
   from Core). Each family section explains only firmware-specific entry points
   (Configurator/App menus, version constraints), not display steps.
2. **Display system** within each firmware, independently named (e.g. Analog
   MAX7456; DJI goggles with WTFOS/msp-osd; DJI Goggles 3 with TinkerGlass;
   Walksnail Avatar; HDZero marked unsupported/out of scope). Display systems
   are not tied to firmware where instructions are actually shared — where
   identical steps apply across firmware families, structure can present a
   shared display procedure and state applicability explicitly rather than
   duplicating. Keep the three-level navigation understandable:
   firmware → display → artifact.
3. **Artifact/format** per display procedure:
   - container/format id and label (`.mcm` 12×18, PNG 36×54, PNG 24×36, etc.),
   - required file naming/folder locations, page/cell requirements,
   - when a size is missing, link to converter only if registry rules confirm
     the conversion is supported (no manual instruction to "make it with the
     converter" as a guarantee),
   - lossy caveats (e.g. converted artifacts) without inventing behavior.
4. **Per-procedure metadata block** (visible): applies to firmware/display/
   artifact ids, firmware version notes, last verified date, verification
   status (tested/untested), tested hardware/tester/evidence link, known
   limitations, related font/artifact examples if supplied. Use the same
   verification vocabulary as font metadata where applicable, but do not
   conflate font verification with procedure verification.
5. **Stable anchors** keyed by registry/profile ids (e.g.
   `#<firmware>-<display>-<artifact>` or a generated mapping), used by detail
   pages. Keep old `#analog`, `#msp-osd`, `#tinkerglass`, `#walksnail`,
   `#hdzero` anchors as compatibility landmarks/redirects so external links do
   not break.

### 5.2 Existing content: outdated, ambiguous or missing verification

Do not invent replacement procedures; mark each item for verification by a
person with hardware/upstream docs:

- **Detail-page routing**: current links select `#analog` for MCM and
  `#msp-osd` for every PNG. Vanta's author-tested system is TinkerGlass, but the
  page sends users to WTFOS. Fix by linking only documented firmware × display
  × artifact combinations; mark missing guides explicitly.
- **Betaflight analog**: title conflates firmware and display ("Betaflight
  analog"). Steps reference "Betaflight Configurator or the Betaflight App" —
  verify current menu labels/paths (Font Manager in OSD tab) and whether both
  apps match; note MAX7456 or compatible chip requirement. No firmware version
  scope given.
- **TinkerGlass**: claims both `.png` or `.mcm` upload work in step 3. Verify
  which artifact formats/cell sizes the TinkerGlass OSD Fonts mod accepts, and
  whether `.mcm` upload is valid for all fonts or only some; "Vanta tested on
  goggles by its author" needs explicit font + artifact + hardware/software
  version/evidence for v2 status records; other fonts unverified. Verify current
  mod link and app workflow.
- **WTFOS/msp-osd**: instructions rename 36×54 to `font_btfl.png` and 24×36 to
  `font_btfl_hd.png`; claims "Betaflight 4.4 or newer" for the HD canvas.
  Verify exact filenames, whether both files are required, where they go, and
  the version claim against current `fpv-wtf/msp-osd` docs; the page already
  links upstream. "If a font only has 36×54, make the 24×36 sheet with the
  converter" depends on future registry support being available. Section says
  not yet tested.
- **Walksnail Avatar**: `userfont` folder, naming `yourfont_36.png` /
  `yourfont_24.png`, and copying `font_update.ini` from an existing pack are
  unverified placeholders. Verify naming conventions, ini format/requirement,
  display menu path and whether both sizes are mandatory with current firmware.
- **HDZero**: "uses BMP fonts, which this site does not provide" — verify
  accuracy/current scope; likely remains an explicit unsupported display
  system in Core profile data; avoid static claims that could drift without a
  last-checked note.
- **Converter links inside install docs**: must be conditional on the
  conversion registry supporting that source→target under the relevant
  firmware/display; currently the prose asserts it generically.
- **Missing information**: per-font/per-artifact verification (vs whole group
  "not yet tested"), firmware versions, goggle/hardware models, exact
  file/folder names, whether files can be combined, lossiness effects on OSD
  legibility symbols, and where licence obligations affect modification/
  redistribution of installed fonts. Add only after verification.
- **Licensing/attribution**: installation docs should not repeat licence
  conclusions; link to font detail licence section where relevant.

---

## 6. Technical recommendations

### 6.1 Retain static HTML/CSS/JS; no frontend framework

- Keep plain HTML, CSS custom properties, native ES modules and GitHub Pages.
  The current feature set (filtering 20–100 records, static detail pages,
  modal previews, local file conversion) does not justify a framework, bundler
  or runtime dependency. Converters remain dependency-free; `package.json`
  stays test/type-module only.
- Keep the offline Python generator (`build_site.py`) and `--check` in CI, but
  transition its input/metadata handling to Core's v2 schema/registry once
  provided. Do not duplicate parsing/compatibility rules in frontend JS.
- Replace the fragile regex extraction of header/footer from `index.html` with
  a single page-shell template in the generator (Python string/template module
  or small static template files) so all pages share navigation/footer/theme
  script and generated detail pages cannot drift. This is a generator change to
  coordinate with Core because Core may own build integration/shared generator.

### 6.2 Frontend module and component structure

DOM-free logic separate from DOM factories so Node tests can cover behavior
without a browser framework:

```
js/
  core/
    data-adapter.js      # validates generated v2 index, normalizes to frontend view models;
                         # maps statuses/labels; no hard-coded firmware/display/format support
    registry.js          # loads/validates generated conversion/profile registry (converter only)
    filter.js            # pure search/filter/facet functions over view models
    format.js            # display formatting: bytes, labels, safe URL/filename rules
    status.js            # central status vocabulary mapping (unknown statuses pass through)
    zip.js               # (later, converter only) dependency-free ZIP writer if not in engine
  components/
    page-shell/          # generated HTML, not client JS
    font-card.js         # card DOM for gallery
    filter-panel.js      # accessible filter fields, chips, clear
    preview-gallery.js   # shared carousel/grid + trigger wiring
    lightbox.js          # accessible dialog/lightbox (one implementation)
    artifact-list.js     # local downloads vs external links, shared display
    licence-list.js      # multi-part licence rendering
    status-badge.js      # text + neutral styling, no unsupported assertions
    compatibility-summary.js # reusable claims table/badges
  pages/
    gallery.js
    font.js
    convert.js
    theme.js
  osd/                   # existing shared codecs/model/conversion (contract with Core; evolve per registry)
  png.js                 # existing browser PNG helpers
```

- Use a tiny shared DOM helper (`el(tag, class, text)`) rather than a framework;
  continue `textContent`-only insertion of metadata/untrusted strings and fixed
  download names. Keep no `innerHTML` for data.
- Pages are thin controllers importing only the components they need. Gallery
  and detail pages do not import converter/registry/PNG-encode modules. Native
  modules give caching without a bundler; keep existing `?v=` cache-busting
  approach or move to content-hash filenames in generator (no dependency).
- Preserve `js/osd/` DOM-free contract and add Node tests for new pure
  modules (adapter, filter semantics, status mapping, converter selection state,
  ZIP contents as feasible with current Node test setup).

### 6.3 Routing to dedicated font pages without dependencies

- Generate static `font/<id>.html` pages at build time from v2 data; all
  gallery/detail links are ordinary relative anchors. No client router, no
  hash routing, no SPA shell. This preserves crawlability, no-JS access, share
  links, and GitHub Pages behavior.
- Detail page is static and complete without JS; only the carousel/lightbox
  enhance it. This avoids layout shift, loading spinner dependency, and keeps
  per-font metadata/OG tags per page.
- Gallery filter state lives in `index.html?...#` query params only for
  convenience and shareability; do not route previews or fonts through query
  parameters. Lightbox state is component-local, not a URL requirement.
- Keep existing `font/<id>.html` IDs stable across migration; if Core renames
  ids, provide redirect/alias policy in coordination with Core (unknown yet).
- Preserve `hd.html` as a compatibility alias as described above.
- `404.html`: make paths relative to root/subpath or keep production absolute;
  no client-side dependency. Optional improvement while touching shell.

### 6.4 Lightweight and performant site

- **Images are the main cost**: generate derived thumbnail/card sizes and
  modern formats at build time if policy permits (Pillow supports WebP/AVIF
  depending on install; at minimum smaller PNG variants). Serve thumbnails in
  cards/carousel, full previews only in lightbox/full view; keep
  `width`/`height`, `loading="lazy"`, `decoding="async"`, `srcset`/`sizes`.
  Avoid the current 2.7 MiB full HD PNG downloads per card. Preload only the
  active lightbox image; do not eagerly load all slides.
- Keep the generated font index lean (gallery data only; detail pages static).
  Consider splitting heavy registry/conversion engine loading to
  `convert.html` only. `data/fonts.json` at 45 KiB is fine; watch growth.
- Defer non-critical JS via `type="module"` and page-specific imports; avoid
  third-party code, fonts, trackers and polyfills. Use CSS for layout/responsive
  behavior; avoid JS layout work.
- Keep filter/search linear over small client arrays with a cached normalized
  search string; debounce input only if data grows large; avoid re-rendering all
  card images unnecessarily (toggle hidden/aria or render once and filter).
- Static no-script lists and generated detail pages keep first content
  available without JS; script loading should not block main content.
- CI budget: continue `--check` and tests; add link/anchor consistency check for
  install anchors and generated pages if docs become structured.

### 6.5 Generated data and avoiding duplicated compatibility logic

- Single source of truth: Core defines v2 data schema/profile registry/
  conversion-rule registry and migration; UI build consumes it and generates
  the frontend-facing index/registry artifact (exact ownership of
  `data/fonts.json` vs a new file to be agreed with Core). Do not hard-code
  compatibility tables, firmware/display lists, conversion rules or
  "mcm implies analog"/"png implies HD" in frontend or generator.
- Frontend should receive explicit structured facts from Core:
  compatibility claims with verification/evidence, artifact applicability and
  availability, preview associations with display systems, licence and
  redistribution info, conversion rules. The UI adapter only validates versions
  and maps to view models; if a field/status is absent or unknown, display a
  neutral "unknown/unavailable" rather than infer.
- `build_site.py` should not derive support from `files[].format`. It may still
  validate files using shared codecs and generate previews/thumbnails, but
  compatibility/galleries/filter facets must come from Core metadata.
- Preview rendering needs to know which display/artifact to simulate from
  metadata (explicit association), not infer "analog vs hd" from container.
- Conversion registry consumes one generated JSON shared with backend; add a
  check in CI comparing registry version/entries and JS engine supported
  operations (from Core) so UI cannot offer operations the engine/backend
  doesn't support.
- Keep tests asserting no UI inference regressions: e.g. a font with PNG
  artifact must not gain HD display badges unless metadata claims it; an
  unsupported format combination cannot be checked; detail install link must
  target the claim's documented combination. Test fixtures should come from
  Core-owned test data or clearly non-published test fixtures once schema is
  known; do not create published mock compatibility claims.

---

## 7. Staged implementation plan

Dependencies refer to Core's v2 schema/registry/migration deliverables. Do not
start stages that depend on an unresolved contract by guessing fields; stage 1
can start on generator/shell refactor and UI logic tests independent of field
names, with data integration blocked until Core's contract is frozen.

### Stage 0 — Contract coordination and adapter boundary (blocked on Core)

- **Dependencies**: Core v2 font schema + profile/display/firmware registry +
  conversion-rule registry shape (at least a published draft) and sample
  generated output/test fixtures.
- **Work**: meet/record interface requirements from section 4.3 and section 8;
  agree ownership of generated frontend index/registry and versioning; define
  status vocabulary and evidence fields; define external artifact
  representation; define display/firmware ids and labels; identify preview
  thumbnail generation policy.
- **Acceptance**: one documented data flow from Core source → generated
  frontend artifacts → frontend adapter with version field; no frontend code
  hard-codes support; Core test fixture available; conversion engine
  capability-negotiation approach agreed.

### Stage 1 — Frontend data adapter and shared shell foundation

- **Dependencies**: Stage 0 contract draft; existing tests/CI.
- **Work**: introduce DOM-free data adapter/view-model module and validation;
  status mapping with unknown passthrough; shared DOM helpers and reusable
  licence/source/artifact/status components; generated page shell to replace
  regex header/footer extraction; keep current pages working behind adapter or
  isolated parallel modules; add Node unit tests for adapter/filter pure
  functions using Core-provided fixtures (or no real compatibility claims until
  fixtures exist).
- **Acceptance**: `python3 -m unittest discover -s tests`,
  `node --test tests/*.test.mjs`, `build_site.py --check` pass; adapter rejects
  incompatible schema versions gracefully; view model contains no inferred
  compatibility; all generated pages share one shell; no external
  dependencies added.

### Stage 2 — Unified gallery and filters

- **Dependencies**: Stage 1 adapter; Core index with firmware/display claims
  and artifacts.
- **Work**: unify `index.html` gallery; implement multi-select firmware +
  independent display filters, search over adapter-provided search text,
  availability/verification toggles if supported, URL query state, result
  count/empty states, no-script list; implement new font card with explicit
  compatibility/status labels, local vs external artifact distinction,
  representative preview + lightbox trigger + detail link; adapt `hd.html` as
  compatibility alias; remove format-derived gallery filtering; ensure preview
  thumbnails from generated data (or full images until thumbnail stage); add
  filter/status/artifact pure tests.
- **Acceptance**: all unified fonts appear on one page; selecting multiple
  firmware/display combinations behaves per defined OR/AND semantics; a font
  never gets a display/firmware badge not present in metadata; external-only
  fonts have no local download attribute; keyboard-only filtering works; mobile
  layout at 320–375 px; no-script list present; tests and `--check` pass.

### Stage 3 — Detail pages, compatibility/verification presentation, accessible preview lightbox

- **Dependencies**: Stage 2 shared components; Core claims/evidence/licence
  metadata + preview-display association; thumbnail generation decision.
- **Work**: new generated detail page template with sections in section 3.1;
  compatibility matrix and verification/evidence display; local/external
  artifacts; licence/redistribution; install links by matching keys only;
  shared accessible lightbox using all previews across displays, with
  Prev/Next/keyboard/focus restore/scroll lock/captions/thumbnails; detail
  carousel enhanced with shared component; thumbnail/card image variants and
  lightbox lazy loading; remove format-based `kind`, compatibility and install
  anchor derivation from generator.
- **Acceptance**: detail pages work with JS disabled for all text/downloads;
  lightbox opens at clicked preview, cycles all font previews via buttons,
  arrows, Home/End; Escape/backdrop close and focus returns to trigger; focus
  is trapped; screen-reader labels/counter meaningful; mobile lightbox usable;
  no page asserts compatibility from file format; Vanta/detail install links
  only target documented matching procedure (or show no guide); performance:
  gallery card does not load multi-MiB full preview for every thumbnail (once
  thumbnail pipeline lands).

### Stage 4 — Converter interface and registry/engine integration

- **Dependencies**: Stage 0/1, Core conversion-rule registry and shared engine
  contract + capability reporting; decision on ZIP writer location; final
  display selection cardinality; unsupported glyph mechanism.
- **Work**: rebuild converter UI with source summary, one firmware radio
  target, independent display selection, multi-checkbox outputs driven by
  registry/engine, disabled unsupported outputs with visible reasons,
  warnings/notes/unsupported glyph display, invalidation behavior, single ZIP
  download; implement/confirm pure selection-state module and ZIP packaging
  (no external dependency); add Node tests for selection/disable/warning state
  and ZIP contents using Core/engine fixtures; ensure converter JS is not
  loaded on gallery/detail pages.
- **Acceptance**: exactly one firmware target always; display independently
  selectable; changing target/display/source clears incompatible selections and
  results; only rule-supported conversions are selectable/checked; every
  disabled option shows a reason; warnings and unsupported glyph reports come
  from registry/engine; multiple checked outputs produce one ZIP whose entries
  match selected outputs and fixed names; failures do not download partial ZIP;
  a11y/keyboard/mobile/aria-live checks pass; no hard-coded conversion matrix
  in frontend; existing `js/osd` tests remain green and new converter tests
  pass.

### Stage 5 — Installation documentation restructure

- **Dependencies**: Stage 3 matching keys/anchor scheme; Core profile ids;
  verification of existing instructions by hardware-knowledgeable maintainer
  (blocking for removing "not yet tested" or changing steps).
- **Work**: rewrite `install.html` into firmware → display → artifact sections
  with applicability/verification metadata blocks, new stable anchors and old
  anchor compatibility; classify existing instructions into verified /
  unverified / missing (section 5.2) and record open verification items; link
  detail pages to matching documented guides only; mark converter links
  conditional; add anchor/link consistency test.
- **Acceptance**: navigation by firmware, display and artifact is clear;
  every instruction block states what it applies to and its verification
  status/evidence; no new procedures invented; old anchors still resolve;
  detail-page install links match metadata keys or show no guide; no broken
  internal anchors; documentation tests/CI pass.

### Stage 6 — Polish, performance and cleanup

- **Dependencies**: Stages 2–5.
- **Work**: generated thumbnail/srcset pipeline if not done in Stage 3;
  measure payload (gallery initial load, index/registry sizes); clean up
  obsolete code (`gallery.js` analog/hd split, duplicated dialogs, old
  template regex), update README/CONTRIBUTING/plan docs to v2 architecture and
  new module layout, update sitemap/404, check no-dead-links and legacy URL
  behavior, verify `--check` and all tests.
- **Acceptance**: all tests and `--check` pass; no stale format-as-compatibility
  language in generated pages/docs; gallery/detail pages load only needed
  thumbnails; converter registry loads only on converter page; manual
  accessibility/responsive pass recorded; documentation matches behavior.

---

## 8. Frontend/backend data requirements to coordinate with Core

All item shapes/names below are **unresolved requirements**, not a proposed
schema; Core may name/group them differently. Frontend needs to know semantic
meaning and stable ids, not guess structure.

1. **Generated frontend artifact(s) and ownership**
   - Which file(s) the UI consumes (`data/fonts.json` or new
     `data/fonts-v2.json`/registry files), who generates them, schema version
     field, and whether UI generator consumes Core metadata directly.
   - Version negotiation/failure behavior and migration/alias policy for font
     ids and old URLs during v2 transition.
2. **Font identity and searchable metadata**
   - Stable id/slug, name, creator/attribution (name + optional URL),
     collection/series, canonical detail path, description/aliases/tags if
     supplied, searchable fields to include in search.
3. **Firmware registry**
   - Firmware family ids, display names, descriptions, version constraints or
     notes, ordering, external profile links; how frontend knows available
     firmware filter options (only those present vs full registry).
4. **Display-system registry**
   - Independent display system ids, labels, grouping/descriptions, which
     display systems are supported/experimental/out-of-scope, ordering.
5. **Supported-combination records**
   - Explicit claims/links between font, firmware family, display system and
     artifacts; support level/status per combination; ability for one font to
     have multiple combinations and per-artifact applicability; how "no claim"
     differs from "known unsupported".
6. **Verification status and evidence**
   - Controlled vocabulary (labels, definitions, whether verified/tested/
     unverified/experimental), scope of verification (font vs artifact vs
     firmware/display combo), evidence records (method/tester/hardware/
     firmware version/date/source URL or issue/PR), and unknown-status
     behavior.
7. **Artifacts: downloadable vs externally hosted**
   - Local artifacts: path, format/container id, cell size/pages/dimensions,
     byte size, SHA-256, MIME/extension, provenance/source, downloadable flag.
   - External hosted artifacts/fonts: url, host/attribution, advertised
     format/details (if known), relation to claims, whether previews exist,
     `rel`/external handling, no download attribute.
   - Multiple artifacts per font/combination (e.g. Material 36×54 + 24×36),
     stable artifact ids/labels, fixed safe download naming rules.
8. **Format/encoding registry**
   - Canonical format ids/labels/descriptions, container metadata (cell sizes,
     pages, glyph counts), which formats the JS/Python codecs can parse/write;
     no display-system implication attached to a format id.
9. **Licensing/redistribution/attribution**
   - Existing parts/SPDX/name/licence text path/source proof; redistribution
     status or restrictions if known; required attribution text/notice for
     CC-BY-SA etc.; mapping licence parts to artifacts if applicable.
10. **Previews**
    - Association of each preview with font, display system and (if relevant)
      artifact/format; ordered preview ids/titles/kinds/alt text; full-size
      path/dimensions; generated thumbnail/card paths/dimensions/format (or
      frontend-generator ownership); whether externally hosted fonts have
      previews; placeholder/missing-preview behavior.
11. **Conversion registry and engine**
    - Shared, versioned, machine-readable rules from the same source as
      backend: firmware targets, display systems, source detection profiles,
      supported target outputs and for each: labels, output format/specs, fixed
      filename/MIME, support? reason if not, lossiness/warning/note metadata,
      unsupported-glyph handling, engine operation/capability id.
    - Capability handshake: how frontend discovers which listed rules the
      browser JS engine can execute; no silent mismatch.
    - Structured warnings/notes/unsupported-glyph result shape (stable
      codes/messages, counts/glyph identifiers); ZIP packaging ownership
      (engine provides archive bytes or UI uses pure JS store writer).
12. **Installation guide mapping**
    - Stable guide section keys/anchors per firmware × display × artifact,
      displayed verification status/applicability, and which combinations have
      guides; detail pages need to link to matching guide(s) without
      format-based fallback.
13. **Status/label presentation hints**
    - Optional display labels/order/description for statuses and availability
      flags; frontend can map known vocabulary but must not upgrade unknown
      statuses to verified. Decide whether wording/messages come from
      Core/registry or frontend presentation layer.
14. **Preview/generation integration**
    - Whether Core or UI generator owns preview rendering and thumbnails,
      display-aware preview layout parameters, stored data for preview
      association; CI `--check` ownership; font file validation codec sharing.
15. **External font preview fallback**
    - Behavior when an externally hosted font has no previews/artifacts: card
      and detail page placeholders, external-link affordances, and whether
      external assets may be embedded or only linked (static/no-external-
      requests policy suggests link only unless policy changes).

---

## 9. Unresolved questions

1. **Core contract**: What exact v2 schema, profile registry, display system
   taxonomy and conversion-rule registry will Core provide, and when is a draft
   contract stable enough to implement the adapter? Who owns generated
   `data/fonts.json` (or replacement) and generated pages/previews in the split
   workspace?
2. **Display systems vs formats**: Which display systems are in scope for v2
   (analog MAX7456, Walksnail Avatar, DJI WTFOS/msp-osd, TinkerGlass, HDZero,
   others?), and are they modeled as one independent axis or with sub-profiles
   (goggle/app vs OSD source)? Is "HD" a user-facing category, a display system
   id, or only a grouping derived from display systems?
3. **Firmware families**: Which firmware families/versions appear in v2
   (Betaflight, INAV, ArduPilot, ...), and are version constraints part of
   compatibility claims or informational notes?
4. **Verification vocabulary and evidence**: What statuses exist, who may
   assert "verified/tested", what minimum evidence is required, and how should
   author-tested (e.g. Vanta/TinkerGlass) differ from untested? How should
   missing/unknown evidence render?
5. **External hosted fonts/artifacts**: How will they be represented, what
   counts as redistribution allowed, should the gallery include external-only
   fonts, and how are previews/licensing/attribution shown for them?
6. **Conversion rules and engine**: Which conversions are genuinely supported
   per firmware/display/format in v2? What are the exact registry and JS engine
   interfaces, capability reporting, unsupported-glyph definition, and warning/
   note text ownership? Is frontend display selection single or multiple per
   run? What ZIP approach is chosen (pure JS store writer vs engine export), and
   is a ZIP dependency-free implementation approved?
7. **Preview/thumbnail pipeline**: May the build generate WebP/AVIF or resized
   PNG thumbnails (Pillow availability/version, committed storage impact), or
   must all previews remain full-size PNG? Who generates them, does Core
   preview rendering need display-system metadata per preview, and what is the
   acceptable `previews/` repository size?
8. **Installation procedures**: Which existing instructions are accurate per
   current upstream docs/hardware (especially TinkerGlass `.mcm`/`.png` upload,
   WTFOS filenames and Betaflight 4.4+ claim, Walksnail naming/`font_update.ini`,
   HDZero BMP support)? Who will verify and date each procedure, and should
   install docs be structured/generated or hand-authored with stable anchors?
9. **URL/SEO migration**: Confirm keeping `font/<id>.html` paths and ids,
   whether `hd.html` should redirect or act as a filtered alias, and desired
   behavior for old anchors (`#analog`, `#msp-osd`, etc.). How should sitemap/
   404/metadata be updated for a unified gallery?
10. **Filter state and scope**: Is URL query persistence desired? Should
    verification/availability filters exist in the first release? Should
    filters show only facets present in current data or all registry options?
11. **Browser baseline**: Is use of native `<dialog>`, `CompressionStream`,
    `createImageBitmap`, ES modules and CSS `:has`/scroll-snap acceptable for
    target browsers (including mobile Safari)? What fallback is required for
    older browsers (especially PNG encode/decode and lightbox)?
12. **Migration and legacy pages**: Does Core preserve v1 `firmware`/`layout`/
    `galleries` compatibility in generated output during migration, or is there
    a flag day? How should the site behave if index/registry versions mismatch?
13. **Generated pages ownership**: Since `build_site.py` currently generates
    font pages, static lists, sitemap and `data/fonts.json`, will UI workspace
    own changing that generator/templates after Core exposes v2 data, or will
    Core own generator integration? This affects all implementation stages.
14. **Licensing detail**: Should redistribution/attribution obligations (e.g.
    CC-BY-SA notice text) be displayed in cards or only detail pages, and who
    supplies the authoritative attribution text?

---

## 10. Deliverable summary

- **Audit**: static dependency-free site; split analog/HD galleries derived
  from file format; format- and firmware-derived compatibility/install claims
  in generated detail pages; format-only converter with single output;
  flat install docs with mixed firmware/display and several unverified steps;
  66 MiB of previews with full-size images used for cards.
- **Proposed architecture**: keep static HTML/CSS/ES modules; one unified
  gallery with independent multimodal firmware/display filters; generated static
  detail pages with explicit claims/verification/evidence and local vs external
  artifacts; one shared accessible lightbox/carousel; registry-driven
  single-firmware, independent-display, multi-checkbox converter outputting one
  ZIP; restructured install docs by firmware → display → artifact; Core-owned
  schema/registry/generated data with a thin frontend adapter.
- **No implementation started**: only this planning document was added.
