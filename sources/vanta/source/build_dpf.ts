// usage: node build_dpf.ts <path to tinkerglass-mod-osd-fonts>
import { readFileSync, writeFileSync } from "node:fs";
import { resolve, join } from "node:path";
import { pathToFileURL } from "node:url";
const repo = resolve(process.argv[2]);
const load = (p: string) => import(pathToFileURL(join(repo, p)).href);
const { buildFcFile, sheetGlyphs, rebuildFcFile } = await load("web/atlas.ts");
const { decodePng } = await load("web/png.ts");
const { sources } = await load("presets.ts");
const out = join(import.meta.dirname, "out");
for (const name of ["vanta", "vanta_cyan"]) {
  const sheets = [[36, 54], [44, 66]].map(([cw, ch]) => {
    const img = decodePng(readFileSync(join(out, `${name}_atlas_${cw}x${ch}.png`)));
    return { name: "v", cw, ch, cols: 16, rows: img.h / ch, w: img.w, h: img.h, rgba: img.rgba };
  });
  const mine = sheetGlyphs(sheets, false, 0);
  const files = { [`${name}_betaflight.dpf`]: buildFcFile("bf", mine),
                  [`${name}_inav.dpf`]: buildFcFile("inav", sources(repo).inav(), mine) };
  for (const [f, bytes] of Object.entries(files)) {
    rebuildFcFile(f.includes("inav") ? "inav" : "bf", bytes);   // the app's own upload validation
    writeFileSync(join(out, f), bytes);
    console.log(f, (bytes.length / 1024).toFixed(0), "KB");
  }
}
