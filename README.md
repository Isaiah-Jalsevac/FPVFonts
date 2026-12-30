# FPVFonts

A free, static site for browsing, previewing and downloading open source FPV OSD fonts in
Betaflight's symbol layout. Plain HTML, CSS and JavaScript on GitHub Pages:
no framework, no build step, no server, no tracking.

Live site: <https://isaiah-jalsevac.github.io/FPVFonts/>

The analog gallery (`index.html`), HD gallery (`hd.html`) and in-browser
converter (`convert.html`) are live. See [CONTRIBUTING.md](CONTRIBUTING.md) to
add a font or improve the site.

## Fonts and licences

| Collection | Fonts | Licence | Source |
|---|---|---|---|
| `betaflight` | 10 stock MAX7456 `.mcm` fonts | GPL-3.0-or-later | `betaflight/betaflight-app` at commit `1e9958d` |
| `cc0` | 6 curated analog fonts | CC0 1.0 (letters + icons) | CC0 fonts from `rotordeck/osd-fonts` at commit `1a4353c` |
| `material` | Material OSD (36×54 and 24×36 PNG sheets) | CC-BY-SA 4.0 | `Knifa/material-osd` release `v0.0.4` |
| `vanta` | Vanta and Vanta Cyan (36×54 PNG sheets) | GPL-3.0-or-later | Isaiah Jalsevac (in this repo) |

Each font's metadata (`fonts/<collection>/<id>.json`) records its exact source
commit, licence parts and source pages. Licence texts live in `licenses/`.
The CC0 source files and provenance notes are in `sources/cc0/`; Vanta's
supplied generator scripts and provenance notes are in `sources/vanta/`;
Material OSD's provenance notes are in `sources/material-osd/`.

Fonts keep their own licences; the site code is [MIT licensed](LICENSE).

## Repository layout

```
index.html              Analog gallery
hd.html                 HD gallery
convert.html            In-browser .mcm / PNG sheet converter
css/site.css            Site styles
js/gallery.js           Gallery: loads data/fonts.json, renders cards, search, preview popup
js/theme.js             Dark/light theme toggle (stored in localStorage)
js/convert.js           Converter page: file input, warnings, download
js/png.js               PNG encode/decode helpers (CompressionStream / canvas)
js/osd/                 Shared OSD glyph model, .mcm and PNG sheet I/O, conversion
fonts/<collection>/     Font files + one <id>.json metadata file per font
previews/<collection>/  Generated simulated-OSD preview PNGs (cover + scenes)
assets/backgrounds/     Backdrops for previews (default.jpg is shared)
assets/logos/           Logo SVG options (the header uses the reticle mark)
data/fonts.json         Generated index (do not edit)
install.html            How to install fonts on each video system
font/                   Generated page per font (do not edit)
licenses/               Licence texts
sources/cc0/            Pinned CC0 source files used to build fonts/cc0/
sources/vanta/          Vanta source scripts and provenance notes
sources/material-osd/   Material OSD provenance notes
scripts/                Offline Python tools (Pillow required)
tests/                  Python and Node tests
.github/                CI workflow (validate.yml) and PR template
CONTRIBUTING.md         How to contribute fonts and code
```

All paths are relative, so the site works under the `/FPVFonts/` subpath.

## Local development

Requirements: Python 3.10 or newer with Pillow for the scripts; Node 20 or
newer for the JavaScript tests (no npm packages to install).

```sh
# run the tests
python3 -m unittest discover -s tests
node --test tests/*.test.mjs

# validate metadata + fonts, regenerate previews and data/fonts.json
python3 scripts/build_site.py
python3 scripts/build_site.py --check

# rebuild the CC0 fonts from pinned sources (only if changing the importer)
python3 scripts/import_cc0.py
python3 scripts/import_cc0.py --check

# view the site locally
python3 -m http.server 8000
```

Previews are generated for every font: one cover specimen plus three OSD scenes
(`Cruise`, `Long range`, `Race`), each using the font's own glyphs, colours and
symbols. Previews use the shared backdrop `assets/backgrounds/default.jpg`
(dimmed so the glyphs stay readable), which can be replaced per scene — see the
README there.

The site is dark by default; the single sun/moon icon button at the top right
switches to the light theme and remembers the choice in `localStorage`
(`fpvfonts-theme-v2`).

The same tests and `build_site.py --check` run in GitHub Actions on every push
to `main` and every pull request (`.github/workflows/validate.yml`).

## Adding a font

1. Put the font file(s) directly in `fonts/<collection>/` and the licence text
   in `licenses/`.
2. Add `fonts/<collection>/<id>.json` following the schema in
   [PLAN.md](PLAN.md#2-font-metadata-format). Record the exact source URL and
   pinned commit, and licence proof (original page or upstream licence file).
3. Run `python3 scripts/build_site.py` to validate and regenerate previews and
   `data/fonts.json`, then run the tests.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full metadata rules, licence
proof requirements, local checks and review process.
