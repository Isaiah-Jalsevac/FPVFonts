// Renders compatibility claims and their verification wording. Only explicit
// v2 compatibility claims are shown; format or filename evidence is never
// converted into a display-compatibility claim here.

import { el } from "./dom.js";

export function verificationBadge(verification) {
  const badge = el("span", "badge badge-verification", verification.label);
  badge.dataset.verification = verification.level;
  badge.title = verification.description;
  return badge;
}

function statusBadge(claim) {
  if (claim.status === "active") return null;
  const status = el("span", "badge badge-status", claim.statusInfo.label);
  status.title = claim.statusInfo.description;
  return status;
}

function claimPair(claim) {
  const pair = el("span", "claim-pair");
  pair.append(el("span", "claim-firmware", claim.firmware.name));
  const separator = el("span", "claim-separator", "·");
  separator.setAttribute("aria-hidden", "true");
  pair.append(separator, el("span", "claim-display", claim.display.name));
  return pair;
}

export function renderCompatibility(font) {
  const section = el("section", "card-section compatibility");
  section.setAttribute("aria-label", `${font.name} compatibility`);
  section.append(el("h3", "section-label", "Compatibility"));

  const activeClaims = font.activeClaims;
  if (activeClaims.length > 0) {
    const list = el("ul", "claim-list");
    const shown = activeClaims.slice(0, 2);
    for (const claim of shown) {
      const item = el("li", "claim-row");
      item.append(claimPair(claim), verificationBadge(claim.verification));
      const status = statusBadge(claim);
      if (status) item.append(status);
      if (claim.evidence.length) {
        item.title = claim.evidence.join(" ");
      }
      list.append(item);
    }
    section.append(list);
    if (activeClaims.length > shown.length) {
      section.append(
        el("p", "compat-more", `+${activeClaims.length - shown.length} more recorded compatibility claim(s)`),
      );
    }
    if (activeClaims.some((claim) => claim.verification.level === "format-verified")) {
      section.append(
        el(
          "p",
          "compat-note",
          "Format-verified means file format and glyph indexing were checked; it is not hardware-tested.",
        ),
      );
    }
    if (activeClaims.some((claim) => claim.verification.level === "unverified")) {
      section.append(el("p", "compat-note", "Unverified means no verification evidence is recorded."));
    }
  } else {
    const disabledClaims = font.claims.filter((claim) => !claim.enabled);
    if (disabledClaims.length > 0) {
      section.append(
        el(
          "p",
          "compat-empty",
          `Compatibility profile not enabled: ${disabledClaims.map((claim) => claim.name).join(", ")}`,
        ),
      );
    } else {
      section.append(el("p", "compat-empty", "No compatibility claim recorded."));
    }
    section.append(el("p", "compat-note", "A missing claim is not evidence of incompatibility."));
  }

  return section;
}

function uniqueById(items) {
  const seen = new Set();
  const result = [];
  for (const item of items) {
    if (seen.has(item.id)) continue;
    seen.add(item.id);
    result.push(item);
  }
  return result;
}

function addSubsection(section, title) {
  const block = el("div", "detail-subsection");
  block.append(el("h3", "", title));
  section.append(block);
  return block;
}

export function renderCompatibilityDetails(font) {
  const section = el("section", "detail-section detail-compatibility");
  section.setAttribute("aria-label", `${font.name} compatibility`);
  section.append(el("h2", "detail-heading", "Compatibility"));
  section.append(
    el(
      "p",
      "detail-lede",
      "Compatibility is shown only from compatibility claims recorded in the registry. File format, cell size and filename do not establish compatibility.",
    ),
  );

  const activeClaims = font.activeClaims;
  if (activeClaims.length > 0) {
    const firmwareClaims = uniqueById(activeClaims.map((claim) => claim.firmware));
    const displayClaims = uniqueById(activeClaims.map((claim) => claim.display));

    const firmwareBlock = addSubsection(section, "Firmware compatibility");
    const firmwareList = el("ul", "detail-list");
    for (const firmware of firmwareClaims) {
      const item = el("li", "claim-detail-head");
      item.append(el("span", "claim-firmware", firmware.name));
      const claim = activeClaims.find((entry) => entry.firmware.id === firmware.id);
      if (claim) item.append(verificationBadge(claim.verification));
      if (firmware.status !== "active") {
        item.append(el("span", "badge badge-status", firmware.statusInfo?.label ?? firmware.status));
      }
      firmwareList.append(item);
    }
    firmwareBlock.append(firmwareList);

    const displayBlock = addSubsection(section, "Display-system compatibility");
    const displayList = el("ul", "detail-list");
    for (const display of displayClaims) {
      const item = el("li", "claim-detail");
      const head = el("div", "claim-detail-head");
      head.append(el("span", "claim-display", display.name));
      const claim = activeClaims.find((entry) => entry.display.id === display.id);
      if (claim) head.append(verificationBadge(claim.verification));
      item.append(head);
      if (display.details) item.append(el("p", "claim-meta", display.details));
      displayList.append(item);
    }
    displayBlock.append(displayList);

    const evidenceBlock = addSubsection(section, "Recorded claims and evidence");
    const claimList = el("ul", "detail-list");
    for (const claim of activeClaims) {
      const item = el("li", "claim-detail");
      const head = el("div", "claim-detail-head");
      head.append(claimPair(claim), verificationBadge(claim.verification));
      const status = statusBadge(claim);
      if (status) head.append(status);
      item.append(head);
      if (claim.evidence.length) {
        const evidence = el("ul", "evidence-list");
        for (const entry of claim.evidence) evidence.append(el("li", "", entry));
        item.append(evidence);
      } else {
        item.append(el("p", "claim-meta", "No evidence text was recorded for this claim."));
      }
      claimList.append(item);
    }
    evidenceBlock.append(claimList);

    if (activeClaims.some((claim) => claim.verification.level === "format-verified")) {
      section.append(
        el(
          "p",
          "compat-note",
          "Format-verified means the file format or glyph indexing was checked. It does not verify installation or operation on hardware.",
        ),
      );
    }
    if (activeClaims.some((claim) => claim.verification.level === "unverified")) {
      section.append(el("p", "compat-note", "Unverified means no verification evidence is recorded."));
    }
  } else {
    const disabledClaims = font.claims.filter((claim) => !claim.enabled);
    section.append(el("p", "compat-empty-detail", "No compatibility claims recorded for this font."));
    section.append(
      el(
        "p",
        "compat-note",
        "A missing compatibility claim is not evidence of incompatibility or lack of support. Compatibility has not been documented or verified here.",
      ),
    );
    if (disabledClaims.length) {
      const disabled = el("p", "compat-note");
      disabled.textContent = `Compatibility profile recorded but not enabled: ${disabledClaims
        .map((claim) => claim.name)
        .join(", ")}.`;
      section.append(disabled);
    }
  }

  const targetBlock = addSubsection(section, "Firmware target");
  if (font.firmwareTargets.length > 0) {
    const targetList = el("ul", "detail-list");
    for (const target of font.firmwareTargets) {
      const item = el("li", "claim-detail");
      const head = el("div", "claim-detail-head");
      head.append(el("span", "claim-firmware", target.name));
      head.append(verificationBadge(target.verification));
      if (target.status !== "active") {
        const badge = el("span", "badge badge-status", target.statusInfo?.label ?? target.status);
        if (target.statusInfo?.description) badge.title = target.statusInfo.description;
        head.append(badge);
      }
      item.append(head);
      if (target.versionSupport?.details) {
        item.append(el("p", "claim-meta", target.versionSupport.details));
      }
      targetList.append(item);
    }
    targetBlock.append(targetList);
    targetBlock.append(
      el(
        "p",
        "compat-note",
        "The firmware target is metadata recorded for the font. It is not a compatibility claim by itself.",
      ),
    );
  } else {
    targetBlock.append(el("p", "detail-empty", "No firmware target recorded."));
  }

  return section;
}
