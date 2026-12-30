# FPVFonts — Project State

> Snapshot date: 2026-12-30
> Verified baseline: `main` at commit `c018704` ("Rework font pages with preview
> carousel, fix header nav and mobile tap highlight").
> See [ARCHITECTURE.md](ARCHITECTURE.md) for how the system works,
> [CURRENT_TASKS.md](CURRENT_TASKS.md) for task tracking and
> [CHANGELOG.md](CHANGELOG.md) for history.

## Purpose and objectives

FPVFonts is a free, open-source, fully static website for browsing, previewing,
downloading and converting FPV OSD fonts. The current v1 scope is Betaflight's
symbol layout and two font formats: MAX7456 `.mcm` (analog) and msp-osd /
Walksnail PNG sheets (`36×54` and `24×36` cells).

Core product constraints (verified in [README.md](../README.md) and
[PLAN.md](../PLAN.md)):

- Plain HTML, CSS and native JavaScript ES modules on GitHub Pages.
- No framework, no build step, no server, no tracking, no external runtime
  requests (no CDNs or web fonts).
- Works under the `/FPVFonts/` GitHub Pages subpath using relative paths.
- Fonts keep their own licences; site code is MIT licensed.
- Font metadata records pinned sources and licence evidence; generated files are
  checked in CI.

## Current implementation status

The v1 site is implemented and published at
<https://isaiah-jalsevac.github.io/FPVFonts/>.

Verified on `main` at `c018704`:

| Check | Result |
|---|---|
| `python3 -m unittest discover -s tests` | 90 tests passed |
| `node --test tests/*.test.mjs` | 51 tests passed |
| `python3 scripts/build_site.py --check` | OK: 19 fonts, 76 previews, `data/fonts.json` up to date |

There is no automated browser/DOM test suite; UI behavior is checked manually.

### Font catalogue (19 fonts, 4 collections)

| Collection | Fonts | Format | Licence (as recorded in metadata) |
|---|---|---|---|
| `betaflight` | 10 stock fonts | `.mcm` 12×18 | GPL-3.0-or-later |
| `cc0` | 6 curated fonts | `.mcm` 12×18 | CC0 1.0 (letters and icons recorded separately) |
| `material` | Material OSD | PNG 36×54 and 24×36 | CC-BY-SA 4.0 |
| `vanta` | Vanta and Vanta Cyan | PNG 36×54 | GPL-3.0-or-later |

All 19 fonts are recorded with `firmware: ["betaflight"]` and `layout:
"betaflight"`. The 16 `.mcm` fonts appear in the Analog gallery; the 3 PNG-sheet
fonts appear in the HD gallery.

## Existing functionality

Verified from source and generated files on `main`:

- **Analog gallery (`index.html`)**: loads `data/fonts.json`, renders cards with
  cover image and three scene thumbnails, client-side search (name, author,
  collection, firmware, licence fields, source label), preview popup with
  previous/next, keyboard navigation and focus handling, and a no-script static
  font/download list.
- **HD gallery (`hd.html`)**: same gallery/search/preview behavior for PNG-sheet
  fonts.
- **Generated font detail pages (`font/<id>.html`)**: one page per font with
  metadata/OG tags, preview carousel, single-image lightbox, download links,
  compatibility/licence/source details, and install guide link.
- **In-browser converter (`convert.html`)**: content-based `.mcm`/PNG detection,
  source summary, conversion to `.mcm` 12×18, PNG 36×54 or PNG 24×36, lossiness
  and dropped-page warnings, local-only processing and fixed download names.
- **Install guide (`install.html`)**: hand-written sections for Betaflight
  analog, DJI Goggles 3 with TinkerGlass, DJI goggles with WTFOS/msp-osd,
  Walksnail Avatar, and HDZero (marked not supported).
- **Previews**: four generated previews per font (cover, Cruise, Long range,
  Race) composited over backdrops in `assets/backgrounds/`.
- **Theming**: dark by default with a light/dark toggle stored under
  `fpvfonts-theme-v2`.
- **Offline tooling**: `scripts/osdlib.py`, `scripts/previews.py`,
  `scripts/build_site.py`, `scripts/import_cc0.py`.
- **Documentation and CI**: `README.md`, `CONTRIBUTING.md`, `PLAN.md`,
  `.github/workflows/validate.yml`, PR template, `sitemap.xml`, `404.html`.
- **Licences/provenance**: licence texts in `licenses/`; CC0, Material OSD and
  Vanta source/provenance notes in `sources/`.

## Completed development milestones

Verified from the `main` commit history (all dated 2026-12-29 to 2026-12-30):

1. Project plan, MIT licence and pinned Betaflight `.mcm` fonts.
2. Shared `.mcm` model/parser/writer and preview renderer with Python and Node
   tests.
3. Curated CC0 font importer and six CC0 fonts.
4. Static Analog gallery, font metadata, `data/fonts.json` build pipeline.
5. PNG sheet read/write support, HD preview renderer, HD gallery, Vanta fonts
   (Material OSD replaced the earlier Unify Europa entry).
6. In-browser converter page and conversion core.
7. Contribution guide, validation workflow, PR template.
8. Per-font detail pages, install guide, larger covers, SEO/link-preview tags,
   404 page, sitemap.
9. Preview carousel and lightbox on font pages; header/mobile fixes.
10. Shared multi-agent documentation infrastructure in `.agents/` (this change;
    documentation only).

## Outstanding work

The following work is **not implemented on `main`**. It exists only as
uncommitted/untracked files in feature worktrees and must not be treated as
shipped functionality:

- **Core v2 draft** in `~/Projects/FPVFonts-Core` (`feature/core-v2`, Codex):
  untracked v2 JSON schema (`schemas/fpvfonts-v2.schema.json`), profile registry
  (`data/profiles.json`), dry-run migration script and outputs, validator and
  tests (`tests/test_v2.py`). The worktree's Python suite reported 104 tests
  passing. Nothing from this worktree is committed or merged into `main`.
- **UI v2 audit/plan** in `~/Projects/FPVFonts-UI` (`feature/ui-v2`):
  untracked `docs/FRONTEND-PLAN.md` describing an audit and proposed staged
  implementation. The document explicitly states no implementation has started
  and stage 0 is blocked on a Core-owned v2 contract.

Other outstanding work reflected in existing documentation:

- Verify installation guide instructions for Betaflight analog, WTFOS/msp-osd,
  and Walksnail on hardware/upstream docs; only Vanta on TinkerGlass is
  documented as author-tested.
- HDZero BMP support is explicitly out of current scope.
- No automated browser/UI tests exist.
- TinkerGlass `.dpf`/`.ofa` files, Vanta INAV files, and letters-only TTF are
  intentionally excluded from the v1 site.

## Known bugs and limitations

Verified limitations on `main`:

- **Lossy conversion**: PNG → `.mcm` quantises glyphs to transparent/black/white
  and keeps only page 1; both are warned in the converter UI.
- **Font format limit**: only MAX7456 `.mcm` and PNG sheets (`24×36`, `36×54`,
  up to 8 pages) are supported.
- **Format-derived compatibility**: `build_site.py` and the frontend derive
  `analog`/`hd` galleries from file format (`.mcm` vs PNG), and generated font
  pages derive compatibility/install links from format and firmware fields.
  This is documented as a design problem in the UI audit and is not fixed on
  `main`.
- **Install routing mismatch**: generated font pages route every non-analog font
  to `install.html#msp-osd`, while `install.html` states Vanta was tested on
  TinkerGlass. Verified in `scripts/build_site.py` and `install.html`.
- **Large preview payload**: `previews/` is about 67 MiB; gallery cards and
  thumbnails load full-size preview PNGs (up to roughly 2.7 MiB each for HD
  covers). No smaller thumbnail variants are generated.
- **404 page uses absolute production URLs** (`https://isaiah-jalsevac.github.io/FPVFonts/...`),
  so it is not subpath/local-server portable.
- **No UI automation**: converter and preview/dialog behavior are covered only
  by manual browser checks, though shared codecs/conversion logic have Node
  tests.
- **Documentation drift**: `PLAN.md` contains a historical "State of play"
  section saying the repository is empty at an earlier point in time; treat it
  as original planning context, not current state.

### Unverified items

- GitHub Pages deployment settings are not defined in the repository (no Pages
  workflow is present); deployment from `main` root is documented in README and
  PLAN, but the live site was not re-tested as part of this documentation task.
- Hardware compatibility/install status beyond what `install.html` states was
  not verified.
- Worktree v2 files were inspected read-only; their completeness/readiness for
  merge is unverified and requires the coordination/review process.

## Current development priorities

No formal roadmap is tracked in the repository beyond the original v1 plan and
the untracked worktree documents. Observed active direction (derived from the
worktrees, not an owner-approved directive):

1. Establish a shared v2 data contract: Core schema, profile registry (firmware
   × display × format × glyph map), validation and migration proposal.
2. Agree the Core/UI interface and generated-data ownership before UI v2
   implementation begins.
3. Keep `main` stable and passing existing validation while v2 work remains
   isolated in `feature/core-v2` and `feature/ui-v2`.

## Local repository notes

- `DEVELOPMENT.md` exists as an **untracked** file on `main` and describes the
  Git worktree workflow. It is not committed; preserve it unless the owner
  decides otherwise.
- Worktrees:
  - `~/Projects/FPVFonts` — `main` (integration)
  - `~/Projects/FPVFonts-Core` — `feature/core-v2` (Codex / Core)
  - `~/Projects/FPVFonts-UI` — `feature/ui-v2` (UI workspace; recorded as
    OpenCode in existing worktree docs)
- See [AGENT_ROLES.md](AGENT_ROLES.md) for the role model and maintenance rules.
