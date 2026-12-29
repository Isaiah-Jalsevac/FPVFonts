# Preview backgrounds

Optional backdrop images for the OSD previews rendered by `scripts/previews.py`
and `scripts/build_site.py`.

- Name a file after a preview scene id: `cover`, `cruise`, `long-range` or
  `race`.
- Supported formats: PNG, JPEG or WebP.
- `<scene>.png` applies to every gallery. For a gallery-specific backdrop use
  `<scene>-analog.png` or `<scene>-hd.png` (it takes priority).
- Backdrops are centre-cropped to the preview size: 720×576 for analog,
  1272×720 for 24×36 HD sheets and 1908×1080 for 36×54 HD sheets.
- Without a matching file, previews are drawn over the flat dark panel.
- After adding or changing a backdrop, run `python3 scripts/build_site.py` and
  commit the regenerated previews.

These files are only used by the offline preview generator; the pages load the
generated PNGs under `previews/`.
