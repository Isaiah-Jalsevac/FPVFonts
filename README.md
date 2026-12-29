# FPVFonts

A free, static site for browsing, previewing and downloading FPV OSD fonts in
Betaflight's symbol layout. Plain HTML, CSS and JavaScript on GitHub Pages:
no framework, no build step, no server, no tracking.

Live site: <https://isaiah-jalsevac.github.io/FPVFonts/>

The Analog and HD galleries (`index.html`, `hd.html`) and the in-browser
converter (`convert.html`) are live. Contribution docs are planned in
[PLAN.md](PLAN.md).

## Fonts and licences

| Collection | Fonts | Licence | Source |
|---|---|---|---|
| `betaflight` | 10 stock MAX7456 `.mcm` fonts | GPL-3.0-or-later | `betaflight/betaflight-app` at commit `1e9958d` |
| `betaflight` | Unify Europa HD (36×54 and 24×36 PNG sheets, 4 pages) | GPL-3.0-only | `fpv-wtf/msp-osd` at commit `ef9d906` |
| `cc0` | 6 curated analog fonts | CC0 1.0 (letters + icons) | CC0 fonts from `rotordeck/osd-fonts` at commit `1a4353c` |

Each font's metadata (`fonts/<collection>/<id>.json`) records its exact source
commit, licence parts and source pages. Licence texts live in `licenses/`.
The CC0 source files and provenance notes are in `sources/cc0/`.

Fonts keep their own licences; the site code is [MIT licensed](LICENSE).

## Repository layout

```
index.html              Analog gallery
hd.html                 HD gallery
convert.html            In-browser .mcm / PNG sheet converter
css/site.css            Site styles
js/gallery.js           Gallery: loads data/fonts.json, renders cards, search
js/convert.js           Converter page: file input, warnings, download
js/png.js               PNG encode/decode helpers (CompressionStream / canvas)
js/osd/                 Shared OSD glyph model, .mcm and PNG sheet I/O, conversion
fonts/<collection>/     Font files + one <id>.json metadata file per font
previews/<collection>/  Generated simulated-OSD preview PNGs
data/fonts.json         Generated index (do not edit)
licenses/               Licence texts
sources/cc0/            Pinned CC0 source files used to build fonts/cc0/
scripts/                Offline Python tools (Pillow required)
tests/                  Python and Node tests
```

All paths are relative, so the site works under the `/FPVFonts/` subpath.

## Local development

Requirements: Python 3 with Pillow for the scripts; Node (no npm packages) for
the JavaScript tests.

```sh
# run the tests
python3 -m unittest discover -s tests
node --test tests/

# validate metadata + fonts, regenerate previews and data/fonts.json
python3 scripts/build_site.py
python3 scripts/build_site.py --check

# rebuild the CC0 fonts from pinned sources (only if changing the importer)
python3 scripts/import_cc0.py
python3 scripts/import_cc0.py --check

# view the site locally
python3 -m http.server 8000
```

## Adding a font

1. Put the font file in `fonts/<collection>/` and the licence text in `licenses/`.
2. Add `fonts/<collection>/<id>.json` following the schema in
   [PLAN.md](PLAN.md#2-font-metadata-format). Record the exact source URL and
   commit, and licence proof (original page or upstream licence file).
3. Run `python3 scripts/build_site.py` to validate and regenerate previews and
   `data/fonts.json`, then the tests.

Full contribution guidance is planned for a later milestone.
