// Gallery page controller: loads data/fonts.json, renders font cards for the
// gallery named in <body data-gallery="...">, and filters them with the search
// field. All font-derived strings reach the DOM through textContent.

const gallery = document.body.dataset.gallery;
const grid = document.getElementById("font-grid");
const searchInput = document.getElementById("search");
const countEl = document.getElementById("result-count");
const emptyEl = document.getElementById("empty-state");
const errorEl = document.getElementById("gallery-error");

const SPDX_LABELS = {
  "CC0-1.0": "CC0 1.0",
  "CC-BY-SA-4.0": "CC-BY-SA 4.0",
  "GPL-3.0-or-later": "GPL-3.0 or later",
  "GPL-3.0-only": "GPL-3.0 only",
};

function licenceLabel(licence) {
  return SPDX_LABELS[licence.spdx] ?? licence.name ?? licence.spdx;
}

function formatBytes(bytes) {
  if (!Number.isFinite(bytes)) return "";
  if (bytes < 1024) return `${bytes} B`;
  return `${Math.round(bytes / 1024)} KB`;
}

function fileFormatLabel(file) {
  if (file.format === "mcm") {
    return "MAX7456 .mcm, 12×18";
  }
  const [w, h] = file.encoding?.cell ?? [];
  if (w && h) {
    const pages = file.encoding?.pages ?? 1;
    return `PNG sheet, ${w}×${h}${pages > 1 ? `, ${pages} pages` : ""}`;
  }
  return "PNG sheet";
}

function downloadLabel(file) {
  if (file.format === "mcm") {
    return "Download .mcm";
  }
  const [w, h] = file.encoding?.cell ?? [];
  return w && h ? `Download ${w}×${h} PNG` : "Download PNG";
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function renderLicences(font) {
  const list = el("ul", "licence-list");
  const licences = font.licenses ?? [];
  if (!licences.length) return list;
  const allSame = licences.length > 1 && licences.every((l) => l.spdx === licences[0].spdx);
  if (allSame) {
    // One licence covering several parts: cite it once and name the parts.
    const licence = licences[0];
    const item = el("li");
    const link = el("a", "", licenceLabel(licence));
    link.href = licence.file;
    link.title = licence.name;
    item.append(link);
    const parts = licences.map((l) => l.part).join(", ");
    item.append(el("span", "licence-part", ` (${parts})`));
    list.append(item);
    return list;
  }
  for (const licence of licences) {
    const item = el("li");
    if (licence.part !== "whole") {
      const part = el("span", "licence-part", `${licence.part}: `);
      item.append(part);
    }
    const link = el("a", "", licenceLabel(licence));
    link.href = licence.file;
    link.title = licence.name;
    item.append(link);
    list.append(item);
  }
  return list;
}

function renderSource(font) {
  const source = font.source;
  const link = el("a", "", source.label);
  link.href = source.url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  const wrap = document.createElement("span");
  wrap.append(link);
  if (source.commit) {
    const commit = el("span", "muted", ` @ ${source.commit.slice(0, 7)}`);
    wrap.append(commit);
  }
  return wrap;
}

function previewButton(font, previews, index, extraClass) {
  const preview = previews[index];
  const button = el("button", extraClass ? `preview-open ${extraClass}` : "preview-open");
  button.type = "button";
  button.dataset.previewIndex = String(index);
  button.setAttribute(
    "aria-label",
    `Open ${preview.title} preview for ${font.name}`,
  );
  const img = el("img", extraClass ? "card-preview" : "");
  img.src = preview.path;
  img.width = preview.width;
  img.height = preview.height;
  img.alt = `${font.name} — ${preview.title} OSD preview`;
  img.loading = "lazy";
  img.decoding = "async";
  button.append(img);
  button.addEventListener("click", () => {
    openPreview(font, previews, index, button);
  });
  return button;
}

const dialogEl = document.getElementById("preview-dialog");
const dialogTitle = document.getElementById("preview-title");
const dialogClose = document.getElementById("preview-close");
const dialogImage = document.getElementById("preview-image");
const dialogCount = document.getElementById("preview-count");
const dialogPrev = document.getElementById("preview-prev");
const dialogNext = document.getElementById("preview-next");

const previewState = { font: null, previews: [], index: 0, trigger: null };

function showPreview(index) {
  const { font, previews } = previewState;
  if (!font || !previews.length) return;
  const count = previews.length;
  previewState.index = ((index % count) + count) % count;
  const preview = previews[previewState.index];
  dialogTitle.textContent = `${font.name} — ${preview.title}`;
  dialogImage.src = preview.path;
  dialogImage.width = preview.width;
  dialogImage.height = preview.height;
  dialogImage.alt = `${font.name} — ${preview.title} OSD preview`;
  dialogCount.textContent = `${preview.title} · ${previewState.index + 1} / ${count}`;
  const multiple = count > 1;
  dialogPrev.disabled = !multiple;
  dialogNext.disabled = !multiple;
}

function openPreview(font, previews, index, trigger) {
  if (!dialogEl || !dialogTitle || !dialogImage || !dialogCount) return;
  if (!previews.length) return;
  previewState.font = font;
  previewState.previews = previews;
  previewState.trigger = trigger ?? null;
  dialogEl.hidden = false;
  document.body.classList?.add("preview-open");
  showPreview(index);
  dialogClose?.focus();
}

function closePreview() {
  if (!dialogEl || dialogEl.hidden) return;
  dialogEl.hidden = true;
  document.body.classList?.remove("preview-open");
  dialogImage?.removeAttribute?.("src");
  const trigger = previewState.trigger;
  previewState.trigger = null;
  if (trigger && typeof trigger.focus === "function") trigger.focus();
}

function dialogFocusables() {
  if (!dialogEl) return [];
  if (typeof dialogEl.querySelectorAll === "function") {
    return Array.from(
      dialogEl.querySelectorAll(
        'button:not([disabled]), [href], [tabindex]:not([tabindex="-1"])',
      ),
    );
  }
  return [dialogClose, dialogPrev, dialogNext].filter(Boolean);
}

function bindDialog() {
  if (!dialogEl) return;
  dialogClose?.addEventListener("click", closePreview);
  dialogPrev?.addEventListener("click", () => showPreview(previewState.index - 1));
  dialogNext?.addEventListener("click", () => showPreview(previewState.index + 1));
  dialogEl.addEventListener("click", (event) => {
    if (event.target === dialogEl) closePreview();
  });
  if (typeof document.addEventListener !== "function") return;
  document.addEventListener("keydown", (event) => {
    if (dialogEl.hidden) return;
    if (event.key === "Escape") {
      event.preventDefault?.();
      closePreview();
    } else if (event.key === "ArrowLeft") {
      event.preventDefault?.();
      showPreview(previewState.index - 1);
    } else if (event.key === "ArrowRight") {
      event.preventDefault?.();
      showPreview(previewState.index + 1);
    } else if (event.key === "Tab") {
      const focusables = dialogFocusables();
      if (!focusables.length) return;
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      const active = document.activeElement;
      if (event.shiftKey && (active === first || !dialogEl.contains?.(active))) {
        event.preventDefault?.();
        last.focus();
      } else if (!event.shiftKey && (active === last || !dialogEl.contains?.(active))) {
        event.preventDefault?.();
        first.focus();
      }
    }
  });
}

bindDialog();

function renderCard(font) {
  const card = el("article", "card");
  card.dataset.id = font.id;

  const previews = (font.previews ?? []).filter((p) => p.gallery === gallery);
  if (previews.length) {
    const coverIndex = Math.max(
      0,
      previews.findIndex((p) => p.kind === "cover"),
    );
    const wrap = el("div", "card-previews");
    wrap.append(previewButton(font, previews, coverIndex, "card-preview"));
    const others = previews
      .map((preview, index) => ({ preview, index }))
      .filter(({ index }) => index !== coverIndex);
    if (others.length) {
      const thumbs = el("div", "card-thumbs");
      for (const { index } of others) {
        thumbs.append(previewButton(font, previews, index));
      }
      wrap.append(thumbs);
    }
    card.append(wrap);
  }

  const body = el("div", "card-body");
  const heading = el("div", "card-heading");
  const title = el("h2", "font-name");
  const titleLink = el("a", "", font.name);
  titleLink.href = `font/${font.id}.html`;
  title.append(titleLink);
  heading.append(title);
  body.append(heading);
  body.append(el("p", "byline", `by ${font.author}`));

  const meta = el("dl", "meta");

  const licenceTerm = el("dt", "", "Licence");
  const licenceValue = el("dd");
  licenceValue.append(renderLicences(font));
  meta.append(licenceTerm, licenceValue);

  const sourceTerm = el("dt", "", "Source");
  const sourceValue = el("dd");
  sourceValue.append(renderSource(font));
  meta.append(sourceTerm, sourceValue);

  const formats = (font.files ?? []).map(fileFormatLabel).join(" · ");
  meta.append(el("dt", "", "Format"), el("dd", "", formats));

  body.append(meta);

  const downloads = el("div", "downloads");
  for (const file of font.files ?? []) {
    const link = el("a", "download");
    link.href = file.path;
    link.setAttribute("download", "");
    link.append(document.createTextNode(downloadLabel(file)));
    const size = el("span", "size", formatBytes(file.bytes));
    link.append(size);
    downloads.append(link);
  }
  body.append(downloads);

  card.append(body);
  return card;
}

function searchText(font) {
  const parts = [
    font.name,
    font.author,
    font.collection,
    ...(font.firmware ?? []),
    ...(font.licenses ?? []).flatMap((l) => [l.part, l.spdx, l.name]),
    font.source?.label ?? "",
  ];
  return parts.join(" ").toLowerCase();
}

function init(fonts) {
  const galleryFonts = fonts.filter((font) => (font.galleries ?? []).includes(gallery));
  const entries = [];
  // Drop the static list that build_site.py writes into the page.
  grid.textContent = "";

  for (const font of galleryFonts) {
    const card = renderCard(font);
    entries.push({ card, haystack: searchText(font) });
    grid.append(card);
  }

  const update = () => {
    const tokens = searchInput.value.toLowerCase().split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const { card, haystack } of entries) {
      const match = tokens.every((token) => haystack.includes(token));
      card.hidden = !match;
      if (match) shown += 1;
    }
    const total = entries.length;
    countEl.textContent = tokens.length ? `${shown} of ${total} fonts` : `${total} fonts`;
    emptyEl.hidden = shown !== 0 || total === 0;
  };

  if (entries.length === 0) {
    countEl.textContent = "0 fonts";
    emptyEl.textContent = "No fonts in this gallery yet.";
    emptyEl.hidden = false;
  } else {
    update();
    searchInput.addEventListener("input", update);
  }
}

async function main() {
  try {
    const response = await fetch(new URL("data/fonts.json", document.baseURI), {
      cache: "no-cache",
    });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const data = await response.json();
    if (data.schema !== 1 || !Array.isArray(data.fonts)) {
      throw new Error("Unexpected font index format");
    }
    init(data.fonts);
  } catch (error) {
    countEl.textContent = "Font index unavailable";
    errorEl.textContent = "Could not load the font index. Check your connection and reload the page.";
    errorEl.hidden = false;
    searchInput.disabled = true;
    console.error("Failed to load font index:", error);
  }
}

main();
