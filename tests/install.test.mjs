import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const html = readFileSync(path.join(ROOT, "install.html"), "utf8");

const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map((match) => match[1]);
const idSet = new Set(ids);

test("installation guide has unique anchors and all local links resolve", () => {
  assert.equal(idSet.size, ids.length, "duplicate installation anchor");

  const requiredAnchors = [
    "betaflight-max7456",
    "betaflight-walksnail",
    "betaflight-wtfos",
    "betaflight-hdzero",
    "betaflight-tinkerglass",
    "inav-max7456",
    "inav-walksnail",
    "inav-wtfos",
    "inav-tinkerglass",
    "ardupilot-max7456",
    "ardupilot-walksnail",
    "ardupilot-wtfos",
    "tinkerglass",
    "walksnail",
    "hdzero",
    "analog",
    "msp-osd",
  ];
  for (const anchor of requiredAnchors) {
    assert.ok(idSet.has(anchor), `missing stable anchor #${anchor}`);
  }

  for (const [, href] of html.matchAll(/\bhref="#([^"]+)"/g)) {
    assert.ok(idSet.has(href), `local link #${href} has no target`);
  }

  for (const [, href] of html.matchAll(/\bhref="([^"]+)"/g)) {
    if (href.startsWith("#")) continue;
    if (/^https?:/i.test(href)) {
      assert.match(href, /^https:\/\//i, `external link must use HTTPS: ${href}`);
      continue;
    }
    const localPath = href.split(/[?#]/, 1)[0];
    assert.ok(existsSync(path.join(ROOT, localPath)), `local link ${href} has no file`);
  }
});

test("each documented procedure separates upstream, registry, and hardware status", () => {
  const procedures = [...html.matchAll(/<article class="install-procedure">([\s\S]*?)<\/article>/g)];
  assert.ok(procedures.length >= 10, "expected the documented firmware/display routes");

  for (const [index, [, procedure]] of procedures.entries()) {
    assert.match(procedure, /Upstream documented:/, `procedure ${index + 1} lacks upstream status`);
    assert.match(procedure, /FPVFonts mapping:/, `procedure ${index + 1} lacks registry status`);
    assert.match(procedure, /Hardware tested:/, `procedure ${index + 1} lacks hardware status`);
  }
});

test("the guide does not enable conversion or recommend unpublished Material OSD files", () => {
  const main = html.match(/<main\b[\s\S]*?<\/main>/)?.[0] ?? "";
  assert.ok(main, "installation landing page main element is missing");
  assert.doesNotMatch(main, /href="convert\.html"/);
  assert.match(html, /Material OSD artifacts are unavailable pending publication review/);
});
