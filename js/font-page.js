// v2 font detail page controller. Uses the same adapter and lightbox component
// as the unified gallery; no legacy v1 compatibility metadata is read here.

import { loadGalleryData } from "./core/data-adapter.js";
import { el } from "./components/dom.js";
import { createPreviewLightbox } from "./components/preview-lightbox.js";
import { renderFontDetail } from "./components/font-detail.js";

function resolveFontId() {
  const fromBody = document.body?.dataset?.fontId;
  if (fromBody) return fromBody;
  const match = window.location.pathname.match(/\/font\/([^/]+)\.html$/);
  if (!match) return "";
  try {
    return decodeURIComponent(match[1]);
  } catch {
    return match[1];
  }
}

function showPageError(root, title, message) {
  root.textContent = "";
  const section = el("section", "detail-error");
  section.append(el("h1", "", title));
  const paragraph = el("p", "alert");
  paragraph.setAttribute("role", "alert");
  paragraph.textContent = message;
  section.append(paragraph);
  const back = el("p");
  const link = el("a", "", "Return to the gallery");
  link.href = "../index.html";
  back.append(link);
  section.append(back);
  root.append(section);
}

async function main() {
  const root = document.getElementById("font-detail");
  if (!root) return;

  const fontId = resolveFontId();
  const lightbox = createPreviewLightbox({
    dialog: document.getElementById("preview-dialog"),
    title: document.getElementById("preview-title"),
    closeButton: document.getElementById("preview-close"),
    image: document.getElementById("preview-image"),
    imageSource: document.getElementById("preview-image-source"),
    count: document.getElementById("preview-count"),
    previous: document.getElementById("preview-prev"),
    next: document.getElementById("preview-next"),
    assetPrefix: "../",
  });

  if (!fontId) {
    document.title = "Font not found — FPVFonts";
    showPageError(root, "Font not found", "No font identifier was supplied for this page.");
    return;
  }

  try {
    const snapshot = await loadGalleryData({
      baseUrl: new URL("../", document.baseURI).href,
    });
    const font = snapshot.fonts.find((entry) => entry.id === fontId);
    if (!font) {
      document.title = "Font not found — FPVFonts";
      showPageError(
        root,
        "Font not found",
        `No font with the identifier "${fontId}" exists in the current font index.`,
      );
      return;
    }
    document.title = `${font.name} — FPVFonts`;
    const availableSections = ["details", "recorded compatibility information", "licensing"];
    if (font.previews.length > 0) availableSections.push("previews");
    const pageDescription = `${font.name}: ${availableSections.join(", ")} by ${font.attribution.primaryName}.`;
    const description = document.querySelector('meta[name="description"]');
    if (description) description.content = pageDescription;
    const openGraphDescription = document.querySelector('meta[property="og:description"]');
    if (openGraphDescription) openGraphDescription.content = pageDescription;
    renderFontDetail(root, font, { lightbox });
  } catch (error) {
    console.error("Failed to load font details:", error);
    showPageError(
      root,
      "Font details unavailable",
      "Could not load the font index. It may be missing or incompatible with this page. Check your connection and reload.",
    );
  }
}

main();
