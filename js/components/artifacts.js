// Renders local downloadable artifacts separately from external links. Local
// links use download; external links open in a new tab and are never given the
// download attribute.

import { downloadLabel, formatBytes } from "../core/format.js";
import { el, externalLink } from "./dom.js";

export function renderArtifacts(font, { assetPrefix = "", detailed = false } = {}) {
  const wrap = el("div", "artifacts");
  if (font.externalOnly) {
    wrap.classList.add("artifacts-external-only");
  }

  if (font.localArtifacts.length > 0) {
    const group = el("div", "artifact-group artifact-local");
    group.append(el("h3", "section-label", "Local downloads"));
    const downloads = el("div", detailed ? "downloads downloads-detailed" : "downloads");
    for (const artifact of font.localArtifacts) {
      const link = el("a", "download");
      link.href = `${assetPrefix}${artifact.path}`;
      link.setAttribute("download", "");
      link.title = artifact.format?.name ?? artifact.formatProfileId;
      if (artifact.sha256) link.dataset.sha256 = artifact.sha256;
      link.append(document.createTextNode(downloadLabel(artifact.format)));
      if (artifact.bytes !== null) {
        link.append(el("span", "size", formatBytes(artifact.bytes)));
      }

      if (!detailed) {
        downloads.append(link);
        continue;
      }

      const item = el("div", "artifact-item");
      item.append(link);
      const facts = el("dl", "artifact-facts");
      const addFact = (label, value, className = "") => {
        if (!value) return;
        facts.append(el("dt", "", label), el("dd", className, value));
      };
      addFact("Format", artifact.format?.name ?? artifact.formatProfileId);
      addFact("Cell size", artifact.format?.cellLabel ?? "");
      if (artifact.format?.details) addFact("Format notes", artifact.format.details);
      addFact("Role", artifact.role === "generated" ? "Generated artifact" : "Source artifact");
      if (artifact.bytes !== null) {
        addFact("Bytes", `${artifact.bytes} (${formatBytes(artifact.bytes)})`);
      }
      if (artifact.sha256) addFact("SHA-256", artifact.sha256, "artifact-hash");
      item.append(facts);
      downloads.append(item);
    }
    group.append(downloads);
    if (detailed) {
      group.append(
        el(
          "p",
          "artifact-note",
          "These files are hosted on this site. Their format and byte size are factual file properties, not compatibility claims.",
        ),
      );
    }
    wrap.append(group);
  }

  if (font.externalArtifacts.length > 0) {
    const group = el("div", "artifact-group artifact-external");
    group.append(el("h3", "section-label", "External links"));
    group.append(
      el(
        "p",
        "artifact-note",
        font.externalOnly
          ? "Hosted externally — not downloadable from this site. The links open another site."
          : "Also available externally — opens another site.",
      ),
    );
    const links = el("div", "external-links");
    for (const artifact of font.externalArtifacts) {
      const host = artifact.host || "external site";
      const label = artifact.label || `Open on ${host}`;
      const link = externalLink(artifact.url, "", "external-link");
      link.setAttribute("aria-label", `${label} (opens in a new tab)`);
      link.append(document.createTextNode(label));
      const indicator = el("span", "external-indicator", "↗");
      indicator.setAttribute("aria-hidden", "true");
      link.append(indicator);
      if (artifact.format?.name) {
        link.title = artifact.format.name;
      }
      if (detailed) {
        const item = el("div", "external-item");
        item.append(link);
        const meta = el(
          "span",
          "artifact-meta",
          [host, artifact.format?.name, artifact.advertisedFormat]
            .filter((value) => typeof value === "string" && value.trim())
            .join(" · "),
        );
        if (meta.textContent) item.append(meta);
        links.append(item);
      } else {
        links.append(link);
      }
    }
    group.append(links);
    wrap.append(group);
  }

  if (detailed && font.unavailableArtifacts.length > 0) {
    const group = el("div", "artifact-group artifact-unavailable");
    group.append(el("h3", "section-label", "Unavailable"));
    const list = el("ul", "unavailable-list");
    for (const artifact of font.unavailableArtifacts) {
      const item = el("li");
      const label = artifact.format?.name ?? artifact.formatProfileId;
      item.append(el("span", "unavailable-label", label));
      item.append(el("span", "unavailable-reason", ` — ${artifact.reason}`));
      list.append(item);
    }
    group.append(list);
    wrap.append(group);
  }

  if (
    font.localArtifacts.length === 0 &&
    font.externalArtifacts.length === 0 &&
    (!detailed || font.unavailableArtifacts.length === 0)
  ) {
    const message =
      font.publicationReview?.status && font.publicationReview.status !== "cleared"
        ? "Downloads are withheld pending publication review."
        : "No downloadable artifact recorded for this font.";
    wrap.append(el("p", "artifact-empty", message));
  }

  return wrap;
}
