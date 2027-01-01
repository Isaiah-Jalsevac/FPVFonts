// Accessible filter option rendering and reading.

import { el, clear } from "./dom.js";

export function renderFilterOptions(container, options, { group, selectedIds }) {
  if (!container) return;
  clear(container);
  const selected = new Set(selectedIds ?? []);
  if (!options.length) {
    container.append(el("p", "filter-empty", "No options in the registry."));
    return;
  }
  for (const option of options) {
    const label = el("label", "filter-option");
    const input = el("input");
    input.type = "checkbox";
    input.name = group;
    input.value = option.id;
    input.checked = selected.has(option.id);
    input.dataset.filterGroup = group;
    // A filter with no claims can only empty the gallery. A filter that is
    // already selected (from a shared URL) stays enabled so it can be cleared.
    if (option.claimCount === 0 && !input.checked) {
      input.disabled = true;
      label.classList?.add("filter-option-empty");
    }
    const name = el("span", "filter-name", option.name);
    label.append(input, name);

    const metaParts = [];
    if (option.status !== "active") metaParts.push(option.statusInfo?.label ?? option.status);
    metaParts.push(`${option.claimCount} font${option.claimCount === 1 ? "" : "s"}`);
    label.append(el("span", "filter-meta", metaParts.join(" · ")));

    const titleParts = [option.details, option.verification?.description].filter(Boolean);
    if (titleParts.length) label.title = titleParts.join(" ");
    container.append(label);
  }
}

export function readFilterSelection(container) {
  if (!container) return [];
  return Array.from(container.querySelectorAll('input[type="checkbox"]:checked')).map(
    (input) => input.value,
  );
}
