import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { DataError, normalizeGalleryData } from "../js/core/data-adapter.js";
import { renderFontDetail } from "../js/components/font-detail.js";
import { createPreviewLightbox } from "../js/components/preview-lightbox.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

function readJson(relativePath) {
  return JSON.parse(readFileSync(path.join(ROOT, relativePath), "utf8"));
}

const FONT_DOCUMENT = readJson("data/fonts-v2.json");
const PROFILES = FONT_DOCUMENT.profiles;
const GALLERY_IMAGES = readJson("data/gallery-images.json");

// Small DOM shim so component rendering and dialog events can be tested in
// Node without adding a browser test dependency.
class FakeElement {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.attributes = {};
    this.children = [];
    this.listeners = new Map();
    this.dataset = {};
    this.className = "";
    this.textContent = "";
    this.hidden = false;
    this.disabled = false;
    this.classList = {
      add: (...names) => {
        const current = new Set(this.className.split(/\s+/).filter(Boolean));
        for (const name of names) current.add(name);
        this.className = [...current].join(" ");
      },
      remove: (...names) => {
        const current = new Set(this.className.split(/\s+/).filter(Boolean));
        for (const name of names) current.delete(name);
        this.className = [...current].join(" ");
      },
      contains: (name) => this.className.split(/\s+/).includes(name),
    };
  }

  get firstChild() {
    return this.children[0] ?? null;
  }

  setAttribute(name, value) {
    this.attributes[name] = String(value);
  }

  getAttribute(name) {
    return Object.hasOwn(this.attributes, name) ? this.attributes[name] : null;
  }

  hasAttribute(name) {
    if (name === "hidden") return this.hidden;
    if (name === "disabled") return this.disabled;
    return Object.hasOwn(this.attributes, name);
  }

  removeAttribute(name) {
    delete this.attributes[name];
    if (name === "src") delete this.src;
    if (name === "srcset") delete this.srcset;
    if (name === "sizes") delete this.sizes;
  }

  append(...children) {
    for (const child of children) {
      if (child === null || child === undefined) continue;
      if (child.isFragment) {
        this.children.push(...child.children);
      } else {
        this.children.push(child);
      }
    }
  }

  removeChild(child) {
    const index = this.children.indexOf(child);
    if (index >= 0) this.children.splice(index, 1);
  }

  addEventListener(type, listener) {
    if (!this.listeners.has(type)) this.listeners.set(type, []);
    this.listeners.get(type).push(listener);
  }

  dispatch(type, event = {}) {
    event.target ??= this;
    event.defaultPrevented ??= false;
    event.preventDefault ??= function preventDefault() {
      this.defaultPrevented = true;
    };
    for (const listener of this.listeners.get(type) ?? []) listener(event);
    return event;
  }

  click() {
    this.dispatch("click", { target: this });
  }

  focus() {
    this.focusCalls = (this.focusCalls ?? 0) + 1;
    if (globalThis.document) globalThis.document.activeElement = this;
  }

  contains(node) {
    if (node === this) return true;
    return this.children.some((child) => child.contains?.(node));
  }

  descendants() {
    const result = [];
    for (const child of this.children) {
      if (!child.tagName) continue;
      result.push(child, ...(child.descendants?.() ?? []));
    }
    return result;
  }

  matchesSimple(selector) {
    if (selector.startsWith(".")) return this.classList.contains(selector.slice(1));
    return this.tagName === selector.toUpperCase();
  }

  querySelector(selector) {
    return this.descendants().find((node) => node.matchesSimple(selector)) ?? null;
  }

  querySelectorAll(selector) {
    if (selector.includes("button:not([disabled])")) {
      return this.descendants().filter(
        (node) =>
          (node.tagName === "BUTTON" && !node.disabled) ||
          (node.tagName === "A" && node.hasAttribute("href")) ||
          (node.hasAttribute("tabindex") && node.getAttribute("tabindex") !== "-1"),
      );
    }
    return this.descendants().filter((node) => node.matchesSimple(selector));
  }
}

const documentListeners = new Map();

const bodyClassList = {
  values: new Set(),
  add(name) {
    this.values.add(name);
  },
  remove(name) {
    this.values.delete(name);
  },
  contains(name) {
    return this.values.has(name);
  },
};

const fakeDocument = {
  activeElement: null,
  body: { classList: bodyClassList },
  createElement: (tag) => new FakeElement(tag),
  createTextNode: (text) => ({ textContent: String(text) }),
  createDocumentFragment: () => {
    const fragment = {
      isFragment: true,
      children: [],
      append(...children) {
        this.children.push(...children.filter((child) => child !== null && child !== undefined));
      },
    };
    return fragment;
  },
  addEventListener(type, listener) {
    if (!documentListeners.has(type)) documentListeners.set(type, []);
    documentListeners.get(type).push(listener);
  },
};

globalThis.document = fakeDocument;

function dispatchDocumentKey(key, options = {}) {
  const event = {
    key,
    shiftKey: options.shiftKey === true,
    defaultPrevented: false,
    preventDefault() {
      this.defaultPrevented = true;
    },
  };
  for (const listener of documentListeners.get("keydown") ?? []) listener(event);
  return event;
}

function snapshotDocument(document = FONT_DOCUMENT) {
  return normalizeGalleryData(document, document.profiles ?? PROFILES, {
    galleryImages: GALLERY_IMAGES,
  });
}

function renderDetail(font) {
  const root = new FakeElement("div");
  const opened = [];
  const lightbox = {
    open(target, index, trigger) {
      opened.push({ font: target, index, trigger });
    },
  };
  renderFontDetail(root, font, { lightbox });
  return { root, opened };
}

function textOf(root) {
  const strings = [];
  const walk = (node) => {
    if (!node) return;
    if (node.textContent && !node.tagName && !node.children) {
      strings.push(node.textContent);
      return;
    }
    if (node.textContent && node.children?.length === 0) strings.push(node.textContent);
    for (const child of node.children ?? []) walk(child);
  };
  walk(root);
  return strings.join(" ");
}

function findAll(root, predicate) {
  return root.descendants ? root.descendants().filter(predicate) : [];
}

test("production v2 index resolves preview display associations and attribution credits", () => {
  assert.equal(FONT_DOCUMENT.schemaVersion, 2);
  assert.equal(FONT_DOCUMENT.fonts.length, 19);
  const data = snapshotDocument();
  const byId = new Map(data.fonts.map((font) => [font.id, font]));

  const bold = byId.get("betaflight-bold");
  assert.equal(bold.previews.length, 4);
  for (const preview of bold.previews) {
    assert.deepEqual(
      preview.displayProfiles.map((profile) => profile.id),
      ["display-max7456-analog"],
    );
    assert.equal(preview.displayProfiles[0].name, "Analog MAX7456");
  }

  const material = byId.get("material-osd");
  assert.equal(material.previews.length, 0);
  assert.equal(material.suppressedPreviewCount, 4);
  assert.equal(material.localArtifacts.length, 0);
  assert.equal(material.unavailableArtifacts.length, 2);
  assert.equal(material.publicationReview.status, "review-required");
  assert.equal(material.attribution.additionalCreditSources.length, 1);
  assert.equal(
    material.attribution.additionalCreditSources[0].name,
    "Material Design Icons by Pictogrammers",
  );
  assert.equal(
    material.attribution.additionalCreditSources[0].url,
    "https://pictogrammers.com/license/",
  );
  assert.match(material.searchText, /pictogrammers/);

  const bad = structuredClone(FONT_DOCUMENT);
  const badMaterial = bad.fonts.find((font) => font.id === "material-osd");
  badMaterial.attribution.additionalCreditSources[0].url = "http://insecure.example/credit";
  assert.throws(
    () => normalizeGalleryData(bad, bad.profiles, { galleryImages: GALLERY_IMAGES }),
    (error) => error instanceof DataError && /expected an https URL/.test(error.message),
  );

});

test("detail page renders claims, evidence, downloads, licences and all previews", () => {
  const data = snapshotDocument();
  const bold = data.fonts.find((font) => font.id === "betaflight-bold");
  const { root, opened } = renderDetail(bold);
  const text = textOf(root);

  const heading = findAll(root, (node) => node.tagName === "H1")[0];
  assert.equal(heading.textContent, "Bold");
  assert.match(text, /by Betaflight/);
  assert.match(text, /Collection/);
  assert.match(text, /betaflight/);
  assert.match(text, /Attribution and source/);
  assert.match(text, /Licensing/);
  assert.match(text, /GPL-3\.0-or-later/);
  assert.match(text, /Downloads and external links/);

  const sourceLink = findAll(
    root,
    (node) => node.tagName === "A" && node.href?.includes("github.com"),
  )[0];
  assert.ok(sourceLink);
  assert.equal(sourceLink.target, "_blank");
  assert.equal(sourceLink.rel, "noopener noreferrer");

  const download = findAll(
    root,
    (node) => node.tagName === "A" && node.hasAttribute("download"),
  )[0];
  assert.ok(download);
  assert.equal(download.href, "../fonts/betaflight/bold.mcm");
  assert.match(text, /MAX7456 MCM/);
  assert.match(text, /12×18/);
  assert.match(text, /SHA-256/);
  assert.match(text, /977cd0df/);

  assert.match(text, /Firmware compatibility/);
  assert.match(text, /Display-system compatibility/);
  assert.match(text, /Analog MAX7456/);
  assert.match(text, /Format verified/);
  assert.match(text, /The source MCM bytes have the MAX7456 header/);
  assert.match(text, /It does not verify installation or operation on hardware/);

  const previewButtons = findAll(
    root,
    (node) => node.tagName === "BUTTON" && node.classList.contains("preview-open"),
  );
  assert.equal(previewButtons.length, 4);
  assert.deepEqual(
    previewButtons.map((button) => button.dataset.previewIndex),
    ["0", "1", "2", "3"],
  );
  for (const button of previewButtons) {
    const picture = button.querySelector("picture");
    const source = picture.children.find((node) => node.tagName === "SOURCE");
    const image = picture.children.find((node) => node.tagName === "IMG");
    assert.match(source.srcset, /^\.\.\/assets\/gallery\/.+ 360w, .+ 480w, .+ 720w$/);
    assert.match(image.src, /^\.\.\/previews\/betaflight\/bold-analog-/);
    assert.equal(image.loading, button === previewButtons[0] ? "eager" : "lazy");
    assert.match(image.alt, /Bold — .*Analog MAX7456.* OSD preview/);
  }
  assert.equal(
    previewButtons.filter((button) => button.querySelector("img").loading === "lazy").length,
    3,
  );
  assert.equal((text.match(/Analog MAX7456/g) ?? []).length >= 4, true);

  previewButtons[2].click();
  assert.equal(opened.length, 1);
  assert.equal(opened[0].font.id, "betaflight-bold");
  assert.equal(opened[0].index, 2);
  assert.equal(opened[0].trigger, previewButtons[2]);
});

test("detail page does not infer compatibility for PNG fonts and shows attribution credits", () => {
  const data = snapshotDocument();
  const material = data.fonts.find((font) => font.id === "material-osd");
  const { root } = renderDetail(material);
  const text = textOf(root);

  assert.match(text, /No compatibility claims recorded/);
  assert.match(text, /A missing compatibility claim is not evidence of incompatibility/);
  assert.doesNotMatch(text, /Hardware tested/);
  assert.doesNotMatch(text, /Display-system compatibility/);
  assert.match(text, /CC-BY-SA-4\.0/);
  assert.match(text, /Publication review required/);
  assert.match(text, /Review the exact Material Design Icons source\/license scope/);
  assert.match(text, /Preview images are withheld pending publication review/);
  assert.match(text, /Material Design Icons by Pictogrammers/);
  const credit = findAll(
    root,
    (node) =>
      node.tagName === "A" && node.href === "https://pictogrammers.com/license/",
  )[0];
  assert.ok(credit);
  assert.equal(credit.target, "_blank");
  assert.equal(credit.rel, "noopener noreferrer");

  const downloads = findAll(
    root,
    (node) => node.tagName === "A" && node.hasAttribute("download"),
  );
  assert.equal(downloads.length, 0);
});

test("all 19 production fonts render through their v2 detail routes", () => {
  const data = snapshotDocument();
  assert.equal(data.fonts.length, 19);

  for (const font of data.fonts) {
    const pagePath = path.join(ROOT, "font", `${font.id}.html`);
    assert.ok(existsSync(pagePath), `${font.id} has a detail page`);
    const source = readFileSync(pagePath, "utf8");
    assert.match(source, new RegExp(`data-font-id="${font.id}"`));
    assert.match(source, /js\/font-page\.js/);

    const { root } = renderDetail(font);
    const heading = findAll(root, (node) => node.tagName === "H1")[0];
    assert.equal(heading?.textContent, font.name, `${font.id} heading`);
    assert.equal(
      findAll(root, (node) => node.tagName === "BUTTON" && node.classList.contains("preview-open")).length,
      font.previews.length,
      `${font.id} preview gallery`,
    );
    assert.equal(
      findAll(root, (node) => node.tagName === "A" && node.hasAttribute("download")).length,
      font.localArtifacts.length,
      `${font.id} published local downloads`,
    );
  }

  const materialPage = readFileSync(path.join(ROOT, "font", "material-osd.html"), "utf8");
  assert.doesNotMatch(materialPage, /og:image[^>]*previews\/material\//);
});

test("external and unavailable artifact states render honestly", () => {
  const externalDoc = structuredClone(FONT_DOCUMENT);
  const vanta = externalDoc.fonts.find((font) => font.id === "vanta");
  Object.assign(vanta.artifacts[0], {
    availability: "external",
    path: null,
    externalUrl: "https://example.com/vanta.png",
    externalLabel: "Publisher PNG",
    bytes: null,
    sha256: null,
  });
  const external = snapshotDocument(externalDoc).fonts.find((font) => font.id === "vanta");
  const externalView = renderDetail(external);
  const externalText = textOf(externalView.root);
  assert.match(externalText, /External links/);
  assert.match(externalText, /Hosted externally/);
  assert.match(externalText, /Publisher PNG/);
  assert.doesNotMatch(externalText, /Local downloads/);
  const externalLinkNode = findAll(
    externalView.root,
    (node) => node.tagName === "A" && node.classList.contains("external-link"),
  )[0];
  assert.ok(externalLinkNode);
  assert.equal(externalLinkNode.href, "https://example.com/vanta.png");
  assert.equal(externalLinkNode.target, "_blank");
  assert.equal(externalLinkNode.rel, "noopener noreferrer");
  assert.equal(externalLinkNode.hasAttribute("download"), false);

  const unavailableDoc = structuredClone(FONT_DOCUMENT);
  const cyan = unavailableDoc.fonts.find((font) => font.id === "vanta-cyan");
  Object.assign(cyan.artifacts[0], { path: null, bytes: null, sha256: null });
  const unavailable = snapshotDocument(unavailableDoc).fonts.find(
    (font) => font.id === "vanta-cyan",
  );
  const unavailableText = textOf(renderDetail(unavailable).root);
  assert.match(unavailableText, /Unavailable/);
  assert.match(unavailableText, /Artifact is marked local but no usable local path is recorded/);
  assert.match(unavailableText, /No compatibility claims recorded/);
});

test("shared lightbox handles keyboard, touch, focus trap and cleanup", () => {
  const dialog = new FakeElement("div");
  dialog.hidden = true;
  const surface = new FakeElement("figure");
  surface.className = "preview-figure";
  const title = new FakeElement("h2");
  const close = new FakeElement("button");
  const image = new FakeElement("img");
  const source = new FakeElement("source");
  const count = new FakeElement("span");
  const previous = new FakeElement("button");
  const next = new FakeElement("button");
  const detailLink = new FakeElement("a");
  detailLink.setAttribute("href", "");
  dialog.append(surface, title, close, image, source, count, previous, next, detailLink);

  const body = fakeDocument.body;
  const lightbox = createPreviewLightbox({
    dialog,
    title,
    closeButton: close,
    image,
    imageSource: source,
    count,
    previous,
    next,
    detailLink,
    assetPrefix: "../",
  });

  const data = snapshotDocument();
  const bold = data.fonts.find((font) => font.id === "betaflight-bold");
  const trigger = new FakeElement("button");
  lightbox.open(bold, 1, trigger);

  assert.equal(dialog.hidden, false);
  assert.equal(body.classList.contains("preview-open"), true);
  assert.equal(fakeDocument.activeElement, close);
  assert.equal(title.textContent, "Bold — Cruise");
  assert.equal(count.textContent, "Cruise (Analog MAX7456) · 2 / 4");
  assert.match(image.src, /^\.\.\/previews\/betaflight\/bold-analog-cruise\.png$/);
  assert.match(source.srcset, /^\.\.\/assets\/gallery\/.+ 360w, .+ 480w, .+ 720w$/);
  assert.match(source.sizes, /1120px/);
  assert.equal(detailLink.href, "font/betaflight-bold.html");

  next.click();
  assert.equal(title.textContent, "Bold — Long range");
  assert.equal(count.textContent, "Long range (Analog MAX7456) · 3 / 4");
  dispatchDocumentKey("ArrowRight");
  assert.equal(count.textContent, "Race (Analog MAX7456) · 4 / 4");
  dispatchDocumentKey("ArrowRight");
  assert.equal(count.textContent, "Cover (Analog MAX7456) · 1 / 4");
  dispatchDocumentKey("ArrowLeft");
  assert.equal(count.textContent, "Race (Analog MAX7456) · 4 / 4");
  dispatchDocumentKey("Home");
  assert.equal(count.textContent, "Cover (Analog MAX7456) · 1 / 4");
  dispatchDocumentKey("End");
  assert.equal(count.textContent, "Race (Analog MAX7456) · 4 / 4");

  fakeDocument.activeElement = detailLink;
  const trapped = dispatchDocumentKey("Tab");
  assert.equal(trapped.defaultPrevented, true);
  assert.equal(fakeDocument.activeElement, close);

  surface.dispatch("touchstart", { touches: [{ clientX: 200, clientY: 100 }] });
  surface.dispatch("touchend", { changedTouches: [{ clientX: 100, clientY: 100 }] });
  assert.equal(count.textContent, "Cover (Analog MAX7456) · 1 / 4");
  surface.dispatch("touchstart", { touches: [{ clientX: 100, clientY: 100 }] });
  surface.dispatch("touchend", { changedTouches: [{ clientX: 180, clientY: 100 }] });
  assert.equal(count.textContent, "Race (Analog MAX7456) · 4 / 4");

  const escape = dispatchDocumentKey("Escape");
  assert.equal(escape.defaultPrevented, true);
  assert.equal(dialog.hidden, true);
  assert.equal(body.classList.contains("preview-open"), false);
  assert.equal(trigger.focusCalls, 1);
  assert.equal(image.src, undefined);
  assert.equal(source.srcset, undefined);

  const backdrop = dialog.dispatch("click", { target: dialog });
  assert.equal(backdrop.defaultPrevented, false);
});
