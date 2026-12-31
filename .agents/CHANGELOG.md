# FPVFonts — Changelog

Significant project changes, newest first. Entries record date, change
description, relevant branch/commit where known, and architectural implications.
Future significant changes should be added here per
[AGENT_ROLES.md](AGENT_ROLES.md).

| Date | Change | Branch / commit | Architectural implications |
|---|---|---|---|
| 2026-12-31 | Integrated the Core and UI v2 implementation into `main`, including the unified gallery, explicit firmware/display compatibility filters, detail pages, responsive preview assets, v2 validation/index generation and unpublished Material asset exclusions. | `main` merge `36f4f7c`; release push `42d3853` | `index.html` now loads the v2 frontend index; compatibility is based on explicit registry claims. The v1 converter/build pipeline remains available, and GitHub Pages excludes unpublished Material font/preview paths. Local validation and release audits passed; the Pages deployment for `42d3853` succeeded and live route/source checks passed. Interactive browser/mobile visual testing was unavailable. |
| 2026-12-30 | Introduced shared multi-agent documentation under `.agents/` (`PROJECT_STATE.md`, `ARCHITECTURE.md`, `AGENT_ROLES.md`, `CURRENT_TASKS.md`, `CHANGELOG.md`). | `main` (this documentation commit) | Documentation-only; establishes persistent source of truth and maintenance rules across agent sessions. No application/architecture change. |
| 2026-12-30 | Font detail pages reworked with preview carousel/lightbox; header nav and mobile tap highlight fixes. | `main` `c018704` | Added `js/font-page.js` and carousel/lightbox markup/styles; generated font pages still built by `scripts/build_site.py`. |
| 2026-12-30 | Improved headings/font-page text, added site name data and 404 page. | `main` `4972d64` (PR #3 `0c7f7d2`) | Static 404 page; generated font pages updated. |
| 2026-12-29 | Added install guide, per-font generated pages, larger covers, link preview tags and `sitemap.xml`. | `main` `0a455d1` (PR #2 `6000b27`) | Build pipeline now generates `font/<id>.html` and `sitemap.xml`; header/footer/theme block extracted from `index.html` via regex. |
| 2026-12-29 | Added validation workflow, PR template and contribution guide; improved static no-script font list and spacing/footer. | `main` `2b9a25d`, `1e769ad`, `efc6810`, `fd771f7` | CI enforces Python tests, Node tests and `build_site.py --check` on pushes to `main` and PRs. |
| 2026-12-29 | Added in-browser converter page and content-detected conversion core with tests. | `main` `9f020e9`, `d44f303`, `45a69e7` | Client-side conversion using shared DOM-free `js/osd/` codecs and `js/png.js`; no upload/server. |
| 2026-12-29 | Added PNG-sheet read/write, HD preview renderer, HD gallery and Vanta HD fonts; Material OSD replaced Unify Europa later in the day. | `main` `458cfa9`, `1676ad0`, `5b86cdd`, `91b1954`, `373adf6` | Internal font model extended to multi-page/high-resolution PNG sheets (24×36 and 36×54); galleries derived from file format. |
| 2026-12-29 | Added static Analog gallery, metadata validation, generated `data/fonts.json` and preview outputs. | `main` `5e65e87`, `9cb655e` | Established single-source-of-truth metadata and generated-file pipeline; `build_site.py` writes previews/index/pages. |
| 2026-12-29 | Added CC0 importer, pinned CC0 sources/licences and six CC0 fonts; added simulated OSD preview renderer. | `main` `6cdfbc8`, `f1acc0c`, `df43fc1` | `sources/cc0/` pinned inputs feed `scripts/import_cc0.py`; previews rendered offline by Pillow. |
| 2026-12-29 | Added MCM converter core, Betaflight stock `.mcm` fonts at pinned commit, and Python/Node tests. | `main` `cb4b1fe`, `1399932` | Shared glyph model and `.mcm` codec with matching Python/JS behavior and test coverage. |
| 2026-12-29 | Initial plan and MIT licence. | `main` `dd7eea4` | Defined static, no-framework, no-build-step, no-tracking site constraints and font licence separation. |
