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
  const allSame = licences.length > 1 && licences.every((l) => l.spdx === licences[0].spdx);
  for (const licence of licences) {
    const item = el("li");
    if (!allSame && licence.part !== "whole") {
      const part = el("span", "licence-part", `${licence.part}: `);
      item.append(part);
    }
    const link = el("a", "", licenceLabel(licence));
    link.href = licence.file;
    link.title = licence.name;
    item.append(link);
    list.append(item);
  }
  if (allSame) {
    const parts = licences.map((l) => l.part).join(", ");
    const item = list.firstElementChild;
    const note = el("span", "licence-part", ` (${parts})`);
    item.append(note);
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

function renderCard(font) {
  const card = el("article", "card");
  card.dataset.id = font.id;

  const preview = (font.previews ?? []).find((p) => p.gallery === gallery);
  if (preview) {
    const img = el("img", "card-preview");
    img.src = preview.path;
    img.width = preview.width;
    img.height = preview.height;
    img.alt = `${font.name} OSD preview`;
    img.loading = "lazy";
    img.decoding = "async";
    card.append(img);
  }

  const body = el("div", "card-body");
  const heading = el("div", "card-heading");
  heading.append(el("h2", "font-name", font.name));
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
