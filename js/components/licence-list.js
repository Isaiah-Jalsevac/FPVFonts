// Renders resolved licence references, both as compact card summaries and as
// a fuller detail-page list including evidence and redistribution notes.

import { el, externalLink } from "./dom.js";

function labelFor(licence) {
  return licence.spdxId || licence.name;
}

export function renderLicences(font, { assetPrefix = "" } = {}) {
  const list = el("ul", "licence-list");
  const licences = font.licenses ?? [];
  if (!licences.length) return list;

  const allSame = licences.length > 1 && licences.every((item) => item.spdxId === licences[0].spdxId);
  if (allSame) {
    const licence = licences[0];
    const item = el("li");
    const link = el("a", "", labelFor(licence));
    link.href = `${assetPrefix}${licence.textPath}`;
    link.title = licence.name;
    item.append(link);
    const parts = licences.map((entry) => entry.part).join(", ");
    item.append(el("span", "licence-part", ` (${parts})`));
    list.append(item);
    return list;
  }

  for (const licence of licences) {
    const item = el("li");
    if (licence.part !== "whole") {
      item.append(el("span", "licence-part", `${licence.part}: `));
    }
    const link = el("a", "", labelFor(licence));
    link.href = `${assetPrefix}${licence.textPath}`;
    link.title = licence.name;
    item.append(link);
    list.append(item);
  }
  return list;
}

function humanPermission(permission) {
  if (typeof permission !== "string" || !permission.trim()) return "";
  return permission.replace(/-/g, " ");
}

export function renderLicenceDetails(font, { assetPrefix = "" } = {}) {
  const list = el("ul", "licence-detail-list");
  const licences = font.licenses ?? [];
  if (font.publicationReview?.status && font.publicationReview.status !== "cleared") {
    const review = el("li", "licence-review-note");
    review.append(el("strong", "", "Publication review required."));
    for (const note of font.publicationReview.notes ?? []) {
      review.append(el("p", "", note));
    }
    list.append(review);
  }
  if (!licences.length) {
    list.append(el("li", "licence-detail-empty", "No licence information recorded."));
    return list;
  }

  for (const licence of licences) {
    const item = el("li", "licence-detail");
    const head = el("div", "licence-detail-head");
    const link = el("a", "", labelFor(licence));
    link.href = `${assetPrefix}${licence.textPath}`;
    link.title = licence.name;
    head.append(link);
    head.append(el("span", "licence-part", ` (${licence.part})`));
    item.append(head);

    if (licence.name && licence.name !== labelFor(licence)) {
      item.append(el("div", "licence-detail-name", licence.name));
    }

    const links = el("div", "licence-detail-links");
    const textLink = el("a", "", "Licence text");
    textLink.href = `${assetPrefix}${licence.textPath}`;
    links.append(textLink);
    const evidence = externalLink(licence.evidenceUrl, "", "licence-evidence");
    evidence.setAttribute("aria-label", "Licence evidence (opens in a new tab)");
    evidence.append(document.createTextNode("Licence evidence"));
    const indicator = el("span", "external-indicator", "↗");
    indicator.setAttribute("aria-hidden", "true");
    evidence.append(indicator);
    links.append(evidence);
    item.append(links);

    if (licence.redistribution) {
      const permission = humanPermission(licence.redistribution.permission);
      if (permission) {
        const reviewed = licence.redistribution.reviewed ? "" : " (not reviewed)";
        item.append(el("div", "licence-redistribution", `Redistribution: ${permission}${reviewed}`));
      }
      if (licence.redistribution.conditions.length) {
        const conditions = el("ul", "redistribution-conditions");
        for (const condition of licence.redistribution.conditions) {
          conditions.append(el("li", "", condition));
        }
        item.append(conditions);
      }
    }
    list.append(item);
  }
  return list;
}
