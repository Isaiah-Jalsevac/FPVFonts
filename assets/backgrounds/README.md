# Preview backgrounds

Optional backdrop images for the OSD scene previews rendered by
`scripts/previews.py` and `scripts/build_site.py`.

- `default.jpg` is the shared backdrop used by every scene. It is dimmed to
  50% brightness when composited so glyphs stay readable.
- To give one scene its own backdrop, name a file after the scene id: `cruise`,
  `long-range` or `race`. A gallery-specific file (`<scene>-analog.png`,
  `<scene>-hd.png`) wins over the shared one.
- Lookup order: `<scene>-<gallery>`, `<scene>`, `default`.
- Supported formats: PNG, JPEG or WebP.
- Backdrops are centre-cropped to the preview size: 720×576 for analog,
  1272×720 for 24×36 HD sheets and 1908×1080 for 36×54 HD sheets.
- The cover preview never uses a backdrop; it stays on the flat dark panel.
- After adding or changing a backdrop, run `python3 scripts/build_site.py` and
  commit the regenerated previews.

These files are only used by the offline preview generator; the pages load the
generated PNGs under `previews/`.
