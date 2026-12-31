# FPVFonts — Project State

> Integration snapshot: 2026-12-31, merged `main` commit `36f4f7c`.
> See [ARCHITECTURE.md](ARCHITECTURE.md) for the current and legacy data
> pipelines, [CURRENT_TASKS.md](CURRENT_TASKS.md) for follow-up work and
> [CHANGELOG.md](CHANGELOG.md) for milestones.

## Purpose and implementation

FPVFonts is a static site for browsing, previewing, downloading and converting
FPV OSD fonts. It uses plain HTML, CSS and native JavaScript modules on GitHub
Pages. Conversion runs locally in the browser. The v2 registry and frontend
index now power the production unified gallery at `index.html`.

V2 sources are `data/profiles.json`, `data/font-records-v2.json` and
`schemas/fpvfonts-v2.schema.json`. `scripts/validate_v2.py` checks schema and
semantic constraints; `scripts/build_v2_index.py` checks the generated
`data/fonts-v2.json`. The v1 `scripts/build_site.py` pipeline remains in use for
legacy metadata, generated font pages, `data/fonts.json`, PNG previews, static
fallback content and `sitemap.xml`.

## User-facing features

- Unified gallery with independent firmware and display-system filters. Filter
  matches come from enabled, explicit compatibility claims in the v2 registry.
  Filenames, extensions, file formats and dimensions do not establish
  compatibility.
- Generated detail pages at `font/<id>.html`, an installation guide at
  `install.html`, and a client-side converter at `convert.html`.
- Converter format detection uses file contents. It supports MAX7456 `.mcm`
  and PNG sheets and reports lossy resampling/page behavior.
- Gallery preview images use a checked manifest and responsive WebP variants.
- Material OSD artifacts remain unpublished. Its previews are omitted from the
  responsive manifest, and `_config.yml` excludes `fonts/material` and
  `previews/material` from GitHub Pages output.

## Integration verification

Checks run against the merged `main` implementation:

| Check | Result |
|---|---|
| `python3 -m unittest discover -s tests` | 114 tests passed |
| `node --test tests/*.test.mjs` | 6 test files passed; no failures |
| `python3 scripts/validate_v2.py` | Schema, registry and font records valid |
| `python3 scripts/build_v2_index.py --check` | Generated v2 index current |
| `python3 scripts/build_gallery_images.py --check` | 72 preview records and responsive manifest current |
| `python3 scripts/build_site.py --check` | 19 fonts and 76 legacy previews current |
| Local release audit | 25 HTML pages; 272 local links/assets and anchors resolve; 22 expected sitemap entries |

GitHub Actions confirmed successful validation and Pages deployment for the
integration push at `42d3853`. Live GET checks returned 200 for the gallery,
v2 index, image manifest, responsive image, detail pages, install guide and
converter. The live gallery, filter module, v2 index, stylesheet, detail page,
install guide, converter and sitemap matched their local files. Direct Material
font and preview paths returned 404. No browser binary or browser automation
was available, so interactive filter behavior and visual mobile layout were
not manually tested; local tests cover filter logic and responsive asset
generation.

## Known limits and open follow-up

- The converter supports MCM and PNG sheet formats; PNG-to-MCM conversion is
  lossy and retains only page 1, with those effects surfaced in the UI.
- Installation instructions include claims not yet hardware-verified; preserve
  their documented tested/unverified wording.
- Responsive source/variant consistency is automated, but visual mobile layout
  still requires actual browser review.
- Material OSD source files are present in the repository for internal
  validation, while unpublished font and preview paths are excluded from Pages.

## Local repository notes

- Preserve the untracked `DEVELOPMENT.md` in the integration worktree.
- Preserve the untracked `WORKSPACE.md` in the `feature/ui-v2` worktree.
- The integration did not delete or rewrite feature branches or worktrees.
