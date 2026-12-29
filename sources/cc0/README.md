# CC0 font sources

Pinned copies of the upstream files used by `scripts/import_cc0.py` to build
`fonts/cc0/*.mcm`. All are from
[rotordeck/osd-fonts](https://github.com/rotordeck/osd-fonts) at commit
`1a4353c5713b44ccd8ab9eef319545e943bb8497` (2026-10-29), except the licence text.

| Local file | Upstream path | Upstream licence | Original source page |
|---|---|---|---|
| `iconset-cc0.mcm` | `iconsets/cc0.mcm` | CC0 1.0 (declared in `iconsets/README.md`) | Drawn from scratch by `iconsets/make_cc0.py` in rotordeck/osd-fonts |
| `public-pixel.ttf` | `fonts/cc0/public-pixel/PublicPixel.ttf` | CC0 1.0 | <https://ggbot.itch.io/public-pixel-font> (page: "Creative Commons Zero v1.0 Universal") |
| `m5x7.ttf` | `fonts/cc0/m5x7/m5x7.ttf` | CC0 1.0 | <https://managore.itch.io/m5x7> (page: licence "Creative Commons Zero v1.0 Universal") |
| `pixel-operator-mono.ttf` | `fonts/cc0/pixel-operator/PixelOperatorMono.ttf` | CC0 1.0 | <https://fontlibrary.org/en/font/pixel-operator> (font metadata: "Creative Commons Zero (CC0) 1.0") |
| `boxy-bold.png` | `fonts/cc0/boxy-bold/boxy_bold_sheet.png` | CC0 1.0 | <https://opengameart.org/content/boxy-bold-font-split> (author Clint Bellanger; License(s): CC0) |
| `hoshi.png` | `fonts/cc0/grafx2-r2/Hoshi.png` | CC0 1.0 | <https://opengameart.org/content/the-collection-of-8-bit-fonts-for-grafx2-r2> (author devurandom; License(s): CC0) |
| `kagesans.png` | `fonts/cc0/grafx2-r2/KageSans.png` | CC0 1.0 | <https://opengameart.org/content/the-collection-of-8-bit-fonts-for-grafx2-r2> (author devurandom; License(s): CC0) |

The CC0 1.0 legal text is in `licenses/CC0-1.0.txt`.

## How the fonts are built

Each output font is a full 256-glyph MAX7456 font. The symbol slots (battery,
RSSI, horizon, arrows, unit labels, ...) and the `$` checkered-flag slot come
from `iconset-cc0.mcm`. ASCII text slots `0x20`–`0x7E` (except `$`) are replaced
with letters from the font listed above: outline fonts are rasterised at their
native pixel size, sheet fonts are sliced on their grid, then each glyph is
cropped to the shared ink box, doubled vertically when the result still fits a
12x18 cell with a 1px outline, centred, and given a 1px black outline.
Lowercase falls back to uppercase for uppercase-only sources.

Because both the letters and the icon set are CC0 1.0, each resulting font is
CC0 1.0 as a whole. The metadata records the letters and icons licences
separately with their sources.

## Source hashes (sha256)

```
532b42a81c19bf6acf1afc78a2a97dc07d9b0033ce8c51d25aafc91ff5580b9f  boxy-bold.png
f2588aa79da3288a06d233e3430eff1f4160eaef5ee46eca8fcf88d62decc231  hoshi.png
cf42fccf855fdef9e2348e8d2c63ed29682e4567d26c9bb4f3bba6bd153d3833  iconset-cc0.mcm
4deaf5a8eff06b2224827b3b0d07e4c833a9bc50341589c4f4e8b828362300a3  kagesans.png
47c3f0b01f0fd417b3a44c2888a71d3072f750e76f3e6e946a6a9b188d988cbf  m5x7.ttf
e171000f12d196e7a8a1a91c1a429ef3264a0ff007d5f62fa3dc44ef8df51226  pixel-operator-mono.ttf
931eb4bf9ef25a6d4bb31783b8681712a42b7408988d53971a3070a2f7443ccf  public-pixel.ttf
```

Skipped from the CC0 collection: KenPixel (OpenGameArt page says CC0, but the
TTF's embedded licence field still says CC-BY-SA 3.0) and fonts smaller than
legible on a simulated analog screen (Tom Thumb).
