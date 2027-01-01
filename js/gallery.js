// Unified gallery page controller. Loads the v2 snapshot through the isolated
// data adapter, renders all fonts once, then filters cards in place with search
// and independent firmware/display checkbox groups.

import { loadGalleryData } from "./core/data-adapter.js";
import {
  activeFilterCount,
  emptyFilterState,
  filterFonts,
  normalizeFilterState,
  parseFilterState,
  serializeFilterState,
} from "./core/filter.js";
import { renderFontCard } from "./components/font-card.js";
import { readFilterSelection, renderFilterOptions } from "./components/filter-panel.js";
import { createPreviewLightbox } from "./components/preview-lightbox.js";

const grid = document.getElementById("font-grid");
const searchInput = document.getElementById("search");
const countEl = document.getElementById("result-count");
const emptyEl = document.getElementById("empty-state");
const errorEl = document.getElementById("gallery-error");
const filterPanel = document.getElementById("filter-panel");
const firmwareFilters = document.getElementById("firmware-filters");
const displayFilters = document.getElementById("display-filters");
const clearButton = document.getElementById("clear-filters");

let snapshot = null;
let currentState = emptyFilterState();
let entries = [];

const lightbox = createPreviewLightbox({
  dialog: document.getElementById("preview-dialog"),
  title: document.getElementById("preview-title"),
  closeButton: document.getElementById("preview-close"),
  image: document.getElementById("preview-image"),
  imageSource: document.getElementById("preview-image-source"),
  count: document.getElementById("preview-count"),
  previous: document.getElementById("preview-prev"),
  next: document.getElementById("preview-next"),
  detailLink: document.getElementById("preview-detail-link"),
});

function selectedNames(ids, options) {
  const byId = new Map(options.map((option) => [option.id, option.name]));
  return ids.map((id) => byId.get(id) ?? id).join(", ");
}

function updateEmptyState(shown) {
  if (!emptyEl) return;
  const total = snapshot.fonts.length;
  if (total === 0) {
    emptyEl.textContent = "No fonts in the index yet.";
    emptyEl.hidden = false;
    return;
  }
  if (shown > 0) {
    emptyEl.hidden = true;
    return;
  }
  const active = [];
  if (currentState.query.trim()) active.push(`search “${currentState.query.trim()}”`);
  if (currentState.firmwareIds.length) {
    active.push(`firmware: ${selectedNames(currentState.firmwareIds, snapshot.facets.firmware)}`);
  }
  if (currentState.displayIds.length) {
    active.push(`display: ${selectedNames(currentState.displayIds, snapshot.facets.display)}`);
  }
  let message = `No fonts match ${active.join(" and ")}.`;
  if (currentState.firmwareIds.length || currentState.displayIds.length) {
    message += " A missing compatibility claim is not evidence of incompatibility.";
  }
  message += " Use Clear filters to reset.";
  emptyEl.textContent = message;
  emptyEl.hidden = false;
}

function syncUrl() {
  if (!window.history?.replaceState) return;
  try {
    const query = serializeFilterState(currentState);
    const next = `${window.location.pathname}${query}${window.location.hash}`;
    window.history.replaceState(null, "", next);
  } catch {
    // History updates can be blocked in some local-file or embedded contexts.
  }
}

function applyState({ sync = true } = {}) {
  if (!snapshot) return;
  currentState = normalizeFilterState(currentState, snapshot.facets);
  const matched = new Set(filterFonts(snapshot.fonts, currentState).map((font) => font.id));
  let shown = 0;
  for (const { font, card } of entries) {
    const visible = matched.has(font.id);
    card.hidden = !visible;
    if (visible) shown += 1;
  }
  const total = snapshot.fonts.length;
  countEl.textContent =
    activeFilterCount(currentState) > 0 ? `${shown} of ${total} fonts` : `${total} fonts`;
  if (clearButton) clearButton.disabled = activeFilterCount(currentState) === 0;
  updateEmptyState(shown);
  if (sync) syncUrl();
}

function syncControls() {
  if (searchInput && searchInput.value !== currentState.query) {
    searchInput.value = currentState.query;
  }
  for (const container of [firmwareFilters, displayFilters]) {
    if (!container) continue;
    for (const input of container.querySelectorAll('input[type="checkbox"]')) {
      input.checked =
        input.dataset.filterGroup === "firmware"
          ? currentState.firmwareIds.includes(input.value)
          : currentState.displayIds.includes(input.value);
    }
  }
}

function bindControls() {
  searchInput?.addEventListener("input", () => {
    currentState.query = searchInput.value;
    applyState();
  });
  const onFilterChange = () => {
    currentState.firmwareIds = readFilterSelection(firmwareFilters);
    currentState.displayIds = readFilterSelection(displayFilters);
    applyState();
  };
  firmwareFilters?.addEventListener("change", onFilterChange);
  displayFilters?.addEventListener("change", onFilterChange);
  clearButton?.addEventListener("click", () => {
    currentState = emptyFilterState();
    syncControls();
    applyState();
  });
  window.addEventListener?.("popstate", () => {
    if (!snapshot) return;
    currentState = parseFilterState(window.location.search, snapshot.facets);
    syncControls();
    applyState({ sync: false });
  });
}

function showError(error) {
  console.error("Failed to load font index:", error);
  if (countEl) countEl.textContent = "Font index unavailable";
  if (errorEl) {
    errorEl.textContent =
      "Could not load the font index. It may be missing or incompatible with this page. Check your connection and reload.";
    errorEl.hidden = false;
  }
  if (searchInput) searchInput.disabled = true;
  if (clearButton) clearButton.disabled = true;
  if (filterPanel) filterPanel.hidden = true;
  if (grid) grid.textContent = "";
  if (emptyEl) emptyEl.hidden = true;
}

async function main() {
  try {
    snapshot = await loadGalleryData({ baseUrl: document.baseURI });
    if (filterPanel) filterPanel.hidden = false;
    const initial = parseFilterState(window.location.search, snapshot.facets);
    currentState = initial;
    syncControls();
    renderFilterOptions(firmwareFilters, snapshot.facets.firmware, {
      group: "firmware",
      selectedIds: currentState.firmwareIds,
    });
    renderFilterOptions(displayFilters, snapshot.facets.display, {
      group: "display",
      selectedIds: currentState.displayIds,
    });
    bindControls();
    if (grid) grid.textContent = "";
    const ordered = [...snapshot.fonts].sort(
      (a, b) => a.collection.localeCompare(b.collection) || a.name.localeCompare(b.name),
    );
    entries = ordered.map((font) => {
      const card = renderFontCard(font, {
        onOpenPreview: (targetFont, index, trigger) =>
          lightbox.open(targetFont, index, trigger),
      });
      grid?.append(card);
      return { font, card };
    });
    applyState({ sync: false });
  } catch (error) {
    showError(error);
  }
}

main();
