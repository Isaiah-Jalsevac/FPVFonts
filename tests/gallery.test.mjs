import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  DataError,
  loadGalleryData,
  normalizeGalleryData,
} from "../js/core/data-adapter.js";
import {
  activeFilterCount,
  emptyFilterState,
  filterFonts,
  matchesCompatibilityFilters,
  normalizeFilterState,
  parseFilterState,
  serializeFilterState,
} from "../js/core/filter.js";
import {
  formatBytes,
  formatCellSize,
  hostLabel,
  isHttpsUrl,
  isSafeRelativePath,
  shortFormatLabel,
} from "../js/core/format.js";
import { profileStatusInfo, verificationInfo } from "../js/core/status.js";
import { applyLightboxImage } from "../js/components/preview-image.js";
import { renderFontCard } from "../js/components/font-card.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

function readJson(relativePath) {
  return JSON.parse(readFileSync(path.join(ROOT, relativePath), "utf8"));
}

const FONT_DOCUMENT = readJson("data/fonts-v2.json");
const PROFILES = FONT_DOCUMENT.profiles;
const GALLERY_IMAGES = readJson("data/gallery-images.json");

function snapshot(overrides = {}) {
  return normalizeGalleryData(FONT_DOCUMENT, PROFILES, {
    galleryImages: GALLERY_IMAGES,
    ...overrides,
  });
}

class GalleryElement {
  constructor(tagName) {
    this.tagName = tagName.toUpperCase();
    this.children = [];
    this.attributes = {};
    this.dataset = {};
    this.className = "";
    this.listeners = new Map();
    this.classList = {
      add: (...names) => {
        const current = new Set(this.className.split(/\s+/).filter(Boolean));
        for (const name of names) current.add(name);
        this.className = [...current].join(" ");
      },
      contains: (name) => this.className.split(/\s+/).includes(name),
    };
  }

  append(...children) {
    this.children.push(...children.filter((child) => child !== null && child !== undefined));
  }

  setAttribute(name, value) {
    this.attributes[name] = String(value);
  }

  hasAttribute(name) {
    return Object.hasOwn(this.attributes, name);
  }

  addEventListener(type, listener) {
    this.listeners.set(type, listener);
  }

  descendants() {
    return this.children.flatMap((child) =>
      child.tagName ? [child, ...child.descendants()] : [],
    );
  }
}

test("normalizes the production v2 index without inventing claims", () => {
  const data = snapshot();
  assert.equal(data.schemaVersion, 2);
  assert.equal(data.fonts.length, 19);
  assert.equal(data.meta.claimedFontCount, 16);

  const byId = new Map(data.fonts.map((font) => [font.id, font]));
  for (const id of ["material-osd", "vanta", "vanta-cyan"]) {
    const font = byId.get(id);
    assert.equal(font.activeClaims.length, 0, `${id} must not have a display claim`);
    assert.equal(font.claims.length, 0, `${id} has no compatibility profile reference`);
    assert.equal(font.firmwareTargets[0].id, "firmware-betaflight");
    assert.equal(font.hasLocalDownloads, id !== "material-osd");
    assert.equal(font.externalOnly, false);
  }
  const material = byId.get("material-osd");
  assert.equal(material.artifacts.length, 2);
  assert.deepEqual(
    material.artifacts.map((artifact) => artifact.kind),
    ["unavailable", "unavailable"],
  );
  assert.equal(material.localArtifacts.length, 0);
  assert.equal(material.previews.length, 0);
  assert.equal(material.suppressedPreviewCount, 4);
  assert.equal(material.publicationReview.status, "review-required");

  for (const font of data.fonts) {
    if (["material-osd", "vanta", "vanta-cyan"].includes(font.id)) continue;
    assert.equal(font.activeClaims.length, 1, font.id);
    const claim = font.activeClaims[0];
    assert.equal(claim.id, "compat-betaflight-max7456");
    assert.equal(claim.enabled, true);
    assert.equal(claim.verification.level, "format-verified");
    assert.equal(claim.firmware.id, "firmware-betaflight");
    assert.equal(claim.display.id, "display-max7456-analog");
    assert.equal(font.localArtifacts.length, 1);
    assert.equal(font.externalArtifacts.length, 0);
  }

  const facets = Object.fromEntries(data.facets.firmware.map((facet) => [facet.id, facet]));
  assert.equal(facets["firmware-betaflight"].claimCount, 16);
  assert.equal(facets["firmware-inav"].claimCount, 0);
  assert.equal(facets["firmware-inav"].status, "provisional");
  const displays = Object.fromEntries(data.facets.display.map((facet) => [facet.id, facet]));
  assert.equal(displays["display-max7456-analog"].claimCount, 16);
  for (const id of [
    "display-hdzero-compact",
    "display-hdzero-spaced",
    "display-walksnail-avatar",
    "display-dji-wtfos",
    "display-dji-tinkerglass",
  ]) {
    assert.equal(displays[id].claimCount, 0, `${id} must not inherit claims from PNGs`);
  }
});

test("all 19 fonts render a production gallery card", () => {
  const originalDocument = globalThis.document;
  globalThis.document = {
    createElement: (tag) => new GalleryElement(tag),
    createTextNode: (text) => ({ textContent: String(text) }),
  };
  try {
    const data = snapshot();
    assert.equal(data.fonts.length, 19);
    for (const font of data.fonts) {
      const card = renderFontCard(font, { onOpenPreview() {} });
      assert.equal(card.dataset.fontId, font.id);
      assert.equal(
        card.descendants().filter((node) => node.tagName === "IMG").length,
        font.previews.length ? 4 : 0,
        `${font.id} gallery previews`,
      );
      assert.equal(
        card.descendants().filter((node) => node.tagName === "A" && node.hasAttribute("download")).length,
        font.localArtifacts.length,
        `${font.id} published downloads`,
      );
    }
  } finally {
    if (originalDocument === undefined) delete globalThis.document;
    else globalThis.document = originalDocument;
  }
});

test("gallery previews have generated responsive WebP variants on disk", () => {
  const data = snapshot();
  let previewCount = 0;
  let variantCount = 0;
  for (const font of data.fonts) {
    for (const preview of font.previews) {
      previewCount += 1;
      assert.ok(preview.media.variants.length >= 2, preview.path);
      for (const variant of preview.media.variants) {
        variantCount += 1;
        assert.ok(isSafeRelativePath(variant.path), variant.path);
        assert.ok(existsSync(path.join(ROOT, variant.path)), `missing ${variant.path}`);
        assert.ok(variant.width <= preview.width);
        assert.equal(variant.type, "image/webp");
        const ratio = variant.width / preview.width;
        assert.ok(Math.abs(variant.height / preview.height - ratio) < 0.01);
      }
      const widths = preview.media.variants.map((variant) => variant.width);
      assert.deepEqual(widths, [...widths].sort((a, b) => a - b));
      const largest = preview.media.variants[preview.media.variants.length - 1];
      assert.equal(largest.width, preview.width);
    }
  }
  assert.equal(previewCount, 72);
  assert.equal(variantCount, 224);
});

test("checks the supported document version and protects rendered asset URLs", () => {
  const badVersion = structuredClone(FONT_DOCUMENT);
  badVersion.schemaVersion = 1;
  assert.throws(
    () => normalizeGalleryData(badVersion, PROFILES),
    (error) => error instanceof DataError && /schemaVersion/.test(error.message),
  );

  const badRegistryVersion = structuredClone(PROFILES);
  badRegistryVersion.schemaVersion = 3;
  assert.throws(
    () => normalizeGalleryData(FONT_DOCUMENT, badRegistryVersion),
    (error) => error instanceof DataError && /schemaVersion/.test(error.message),
  );

  const missingRef = structuredClone(FONT_DOCUMENT);
  missingRef.fonts[0].compatibilityProfileIds = ["compat-does-not-exist"];
  const incomplete = normalizeGalleryData(missingRef, PROFILES);
  assert.equal(incomplete.fonts[0].claims.length, 0);
  assert.equal(incomplete.fonts[0].activeClaims.length, 0);

  const unsafePath = structuredClone(FONT_DOCUMENT);
  unsafePath.fonts[0].artifacts[0].path = "../escape.mcm";
  assert.throws(
    () => normalizeGalleryData(unsafePath, PROFILES),
    (error) => error instanceof DataError && /invalid repository-relative path/.test(error.message),
  );
});

test("disabled compatibility profiles do not create active claims or filter matches", () => {
  const profiles = structuredClone(PROFILES);
  const compat = profiles.compatibilityProfiles.find((item) => item.id === "compat-betaflight-max7456");
  compat.enabled = false;
  const data = normalizeGalleryData(FONT_DOCUMENT, profiles, { galleryImages: GALLERY_IMAGES });
  assert.equal(data.meta.claimedFontCount, 0);
  for (const font of data.fonts) {
    assert.equal(font.activeClaims.length, 0);
    for (const claim of font.claims) {
      assert.equal(claim.enabled, false);
    }
  }
  const filtered = filterFonts(data.fonts, {
    ...emptyFilterState(),
    firmwareIds: ["firmware-betaflight"],
  });
  assert.equal(filtered.length, 0);
});

test("artifact states distinguish local, external-only and unavailable artifacts", () => {
  const bothFonts = structuredClone(FONT_DOCUMENT);
  const material = bothFonts.fonts.find((font) => font.id === "material-osd");
  material.artifacts[0].path = null;
  material.artifacts[0].availability = "external";
  material.artifacts.forEach((artifact) => {
    artifact.published = true;
  });
  material.artifacts[0].externalUrl = "https://example.com/material-osd.zip";
  material.artifacts[0].externalLabel = "Publisher download";
  const mixed = normalizeGalleryData(bothFonts, PROFILES, { galleryImages: GALLERY_IMAGES });
  const mixedFont = mixed.fonts.find((font) => font.id === "material-osd");
  assert.equal(mixedFont.externalArtifacts.length, 1);
  assert.equal(mixedFont.localArtifacts.length, 1);
  assert.equal(mixedFont.externalOnly, false);
  assert.equal(mixedFont.externalArtifacts[0].url, "https://example.com/material-osd.zip");
  assert.equal(mixedFont.externalArtifacts[0].host, "example.com");

  const externalFonts = structuredClone(FONT_DOCUMENT);
  const vanta = externalFonts.fonts.find((font) => font.id === "vanta");
  vanta.artifacts[0].path = null;
  vanta.artifacts[0].availability = "external";
  vanta.artifacts[0].externalUrl = "https://example.com/vanta.png";
  const externalOnly = normalizeGalleryData(externalFonts, PROFILES, { galleryImages: GALLERY_IMAGES });
  const vantaView = externalOnly.fonts.find((font) => font.id === "vanta");
  assert.equal(vantaView.externalOnly, true);
  assert.equal(vantaView.hasLocalDownloads, false);
  assert.equal(vantaView.externalArtifacts[0].url, "https://example.com/vanta.png");

  const unavailableFonts = structuredClone(FONT_DOCUMENT);
  const cyan = unavailableFonts.fonts.find((font) => font.id === "vanta-cyan");
  cyan.artifacts[0].path = null;
  const unavailable = normalizeGalleryData(unavailableFonts, PROFILES, { galleryImages: GALLERY_IMAGES });
  const cyanView = unavailable.fonts.find((font) => font.id === "vanta-cyan");
  assert.equal(cyanView.localArtifacts.length, 0);
  assert.equal(cyanView.externalArtifacts.length, 0);
  assert.equal(cyanView.unavailableArtifacts.length, 1);
  assert.equal(cyanView.externalOnly, false);
  // The font's source.url must never be recycled into a download link.
  assert.equal(cyanView.unavailableArtifacts[0].url, undefined);

  const insecure = structuredClone(FONT_DOCUMENT);
  const insecureFont = insecure.fonts.find((font) => font.id === "vanta");
  insecureFont.artifacts[0].path = null;
  insecureFont.artifacts[0].availability = "external";
  insecureFont.artifacts[0].externalUrl = "http://example.com/vanta.png";
  const insecureView = normalizeGalleryData(insecure, PROFILES, { galleryImages: GALLERY_IMAGES });
  assert.equal(insecureView.fonts.find((font) => font.id === "vanta").unavailableArtifacts.length, 1);
});

test("search matches names, creators and supplied metadata, all tokens required", () => {
  const { fonts } = snapshot();
  const ids = (state) => filterFonts(fonts, state).map((font) => font.id);

  assert.equal(ids({ query: "knifa" }).includes("material-osd"), true);
  assert.deepEqual(ids({ query: "pictogrammers" }), ["material-osd"]);
  assert.deepEqual(ids({ query: "vanta cyan" }), ["vanta-cyan"]);
  assert.deepEqual(ids({ query: "vanta" }).sort(), ["vanta", "vanta-cyan"]);
  assert.deepEqual(ids({ query: "devurandom" }).sort(), ["cc0-hoshi", "cc0-kagesans"]);
  assert.deepEqual(ids({ query: "justin case" }), []);
  assert.equal(ids({ query: "  BOLD  " }).sort().join(","), "betaflight-bold,cc0-boxy-bold");
  assert.equal(ids({ query: "gpl" }).length, 12);
  assert.equal(ids({ query: "" }).length, 19);
});

test("firmware and display filters OR within a group and AND across groups", () => {
  const { fonts } = snapshot();
  const state = (patch) => normalizeFilterState({ ...emptyFilterState(), ...patch });

  const betaflight = filterFonts(fonts, state({ firmwareIds: ["firmware-betaflight"] }));
  assert.equal(betaflight.length, 16);
  assert.ok(betaflight.every((font) => font.activeClaims.length > 0));

  // No font has a recorded inav or ardupilot claim yet.
  assert.equal(filterFonts(fonts, state({ firmwareIds: ["firmware-inav"] })).length, 0);
  assert.equal(filterFonts(fonts, state({ firmwareIds: ["firmware-ardupilot"] })).length, 0);
  // OR within firmware group.
  assert.equal(
    filterFonts(
      fonts,
      state({ firmwareIds: ["firmware-betaflight", "firmware-inav"] }),
    ).length,
    16,
  );

  const analog = filterFonts(fonts, state({ displayIds: ["display-max7456-analog"] }));
  assert.equal(analog.length, 16);

  // HD displays are provisional with no compatibility claims yet; PNG files do not imply support.
  for (const displayId of [
    "display-hdzero-compact",
    "display-walksnail-avatar",
    "display-dji-wtfos",
    "display-dji-tinkerglass",
  ]) {
    assert.equal(filterFonts(fonts, state({ displayIds: [displayId] })).length, 0, displayId);
  }
  // OR within display group, AND across groups.
  assert.equal(
    filterFonts(
      fonts,
      state({ displayIds: ["display-max7456-analog", "display-dji-wtfos"] }),
    ).length,
    16,
  );
  assert.equal(
    filterFonts(
      fonts,
      state({
        firmwareIds: ["firmware-betaflight"],
        displayIds: ["display-max7456-analog"],
      }),
    ).length,
    16,
  );
  assert.equal(
    filterFonts(
      fonts,
      state({
        firmwareIds: ["firmware-betaflight"],
        displayIds: ["display-hdzero-compact"],
      }),
    ).length,
    0,
  );
  assert.equal(
    filterFonts(
      fonts,
      state({
        firmwareIds: ["firmware-inav"],
        displayIds: ["display-max7456-analog"],
      }),
    ).length,
    0,
  );

  const material = fonts.find((font) => font.id === "material-osd");
  assert.equal(
    matchesCompatibilityFilters(material, state({ firmwareIds: ["firmware-betaflight"] })),
    false,
  );
  assert.equal(
    matchesCompatibilityFilters(material, state({ displayIds: ["display-max7456-analog"] })),
    false,
  );
  assert.equal(matchesCompatibilityFilters(material, emptyFilterState()), true);
});

test("filter URL state round-trips and drops unknown facet ids", () => {
  const data = snapshot();
  const parsed = parseFilterState(
    "?q=bold&fw=firmware-betaflight,firmware-inav,unknown&fw=firmware-inav&display=display-max7456-analog,display-nope",
    data.facets,
  );
  assert.equal(parsed.query, "bold");
  assert.deepEqual(parsed.firmwareIds, ["firmware-betaflight", "firmware-inav"]);
  assert.deepEqual(parsed.displayIds, ["display-max7456-analog"]);
  assert.equal(activeFilterCount(parsed), 4);
  assert.equal(
    serializeFilterState(parsed),
    "?q=bold&fw=firmware-betaflight%2Cfirmware-inav&display=display-max7456-analog",
  );
  assert.equal(serializeFilterState(emptyFilterState()), "");
  assert.equal(activeFilterCount(emptyFilterState()), 0);
  assert.equal(parseFilterState("?q=%20%20", data.facets).query.trim(), "");
});

test("status and format helpers preserve unknown values without upgrading them", () => {
  assert.equal(verificationInfo("format-verified").label, "Format verified");
  assert.equal(verificationInfo("documented").label, "Documented");
  assert.equal(verificationInfo("unverified").label, "Unverified");
  assert.equal(verificationInfo("experimental-future").label, "experimental-future");
  assert.equal(verificationInfo(undefined).level, "unknown");
  assert.equal(profileStatusInfo("provisional").label, "Provisional");
  assert.equal(profileStatusInfo(null).status, "unknown");

  assert.equal(formatBytes(512), "512 B");
  assert.equal(formatBytes(78543), "77 KB");
  assert.equal(formatBytes(2 * 1024 * 1024), "2.0 MB");
  assert.equal(formatBytes(-1), "");
  assert.equal(formatCellSize([36, 54]), "36×54");
  assert.equal(formatCellSize([36]), "");
  assert.equal(shortFormatLabel({ extensions: [".mcm"], cellSize: [12, 18] }), "12×18 MCM");
  assert.equal(shortFormatLabel({ extensions: [".png"], cellSize: [36, 54] }), "36×54 PNG");
  assert.equal(hostLabel("https://www.example.com/a/b"), "example.com");
  assert.equal(hostLabel("not a url"), "");

  assert.equal(isHttpsUrl("https://example.com/file"), true);
  assert.equal(isHttpsUrl("http://example.com/file"), false);
  assert.equal(isHttpsUrl("javascript:alert(1)"), false);
  assert.equal(isSafeRelativePath("fonts/cc0/boxy-bold.mcm"), true);
  assert.equal(isSafeRelativePath("../secret"), false);
  assert.equal(isSafeRelativePath("/etc/passwd"), false);
  assert.equal(isSafeRelativePath("fonts\\bold.mcm"), false);
  assert.equal(isSafeRelativePath("fonts/./bold.mcm"), false);
});

test("lightbox image uses the WebP source and PNG fallback", () => {
  const { fonts } = snapshot();
  const preview = fonts[0].previews[0];
  const image = {
    src: "",
    width: 0,
    height: 0,
    removeAttribute(name) {
      if (name === "srcset") this.srcset = undefined;
    },
  };
  const source = {
    srcset: "",
    sizes: "",
    removeAttribute(name) {
      this[name] = undefined;
    },
  };
  applyLightboxImage(image, preview, source);
  assert.equal(image.src, preview.path);
  assert.equal(image.width, preview.width);
  assert.equal(image.height, preview.height);
  assert.equal(image.srcset, undefined);
  assert.ok(source.srcset.includes("-360w.webp 360w"));
  assert.ok(source.srcset.includes(`${preview.width}w`));
  assert.match(source.sizes, /max-width/);
});

test("loader uses only the production index and embedded profile registry", async () => {
  const requested = [];
  const responses = new Map([
    ["/site/data/fonts-v2.json", { status: 200, body: FONT_DOCUMENT }],
    ["/site/data/gallery-images.json", { status: 200, body: GALLERY_IMAGES }],
  ]);
  const fetchImpl = async (url) => {
    const parsed = new URL(url);
    requested.push(parsed.pathname);
    const entry = responses.get(parsed.pathname);
    if (!entry) return { ok: false, status: 404 };
    if (entry.status !== 200) return { ok: false, status: entry.status };
    return {
      ok: true,
      status: 200,
      json: async () => structuredClone(entry.body),
    };
  };
  const data = await loadGalleryData({
    baseUrl: "https://example.test/site/",
    fetchImpl,
  });
  assert.equal(data.meta.sourcePath, "data/fonts-v2.json");
  assert.equal(data.fonts.length, 19);
  assert.deepEqual(requested, [
    "/site/data/fonts-v2.json",
    "/site/data/gallery-images.json",
  ]);
  assert.ok(data.fonts[0].previews[0].media.variants.length > 0);

  requested.length = 0;
  const noProductionIndex = async (url) => {
    const parsed = new URL(url);
    requested.push(parsed.pathname);
    return { ok: false, status: 404 };
  };
  await assert.rejects(
    loadGalleryData({ baseUrl: "https://example.test/site/", fetchImpl: noProductionIndex }),
    (error) => error instanceof DataError && /HTTP 404/.test(error.message),
  );
  assert.deepEqual(requested, ["/site/data/fonts-v2.json"]);

  const failure = async () => ({ ok: false, status: 500, json: async () => ({}) });
  await assert.rejects(
    loadGalleryData({ baseUrl: "https://example.test/site/", fetchImpl: failure }),
    (error) => error instanceof DataError && /HTTP 500/.test(error.message),
  );
});
