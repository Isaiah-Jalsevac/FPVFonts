# Vanta OSD font sources

Vanta is an angular HD FPV OSD font generated from the scripts in
[`source/`](source/) and supplied by its author, Isaiah Jalsevac, on
2026-12-29. The supplied [`README.txt`](README.txt) notes that all Betaflight
glyphs and symbols are original.

- Author / credit: Isaiah Jalsevac
- Licence: GPL-3.0-or-later (chosen by the author; see
  [`licenses/GPL-3.0.txt`](../../licenses/GPL-3.0.txt))
- Source: <https://github.com/Isaiah-Jalsevac/FPVFonts>

## Published fonts

The files in `fonts/vanta/` are byte-identical copies of the supplied Betaflight
36×54 PNG sheets (256 glyphs per page, one page):

| Published file | Supplied file | SHA-256 |
|---|---|---|
| `fonts/vanta/vanta-36x54.png` | `vanta_bf_36x54.png` | `aa5bb8f85af8d5f82217ca1c517bad7351eb5f2ac0e96bb7e25ee269471e4429` |
| `fonts/vanta/vanta-cyan-36x54.png` | `vanta_cyan_bf_36x54.png` | `a555bc314d35becf49d318ae211f9d0d2159c6fd89bec21ccbe71885652ab4ac` |

## Copied source files

`README.txt` and the three files in `source/` are copied unchanged from the
supplied folder. `source/vanta.py` generates the Vanta glyph sheets and needs
Pillow and shapely; `source/build_ttf.py` builds the letters-only TTF;
`source/build_dpf.ts` builds the TinkerGlass `.dpf` files and needs a local
`tinkerglass-mod-osd-fonts` clone.

## Excluded from the site

The supplied `.dpf` and `.ofa` files use TinkerGlass-specific formats outside
v1 of this site, `VantaOSD.ttf` is letters-only, and the INAV `.dpf` files were
excluded as agreed (their README notes that they keep INAV's stock GPL-3.0
symbols).
