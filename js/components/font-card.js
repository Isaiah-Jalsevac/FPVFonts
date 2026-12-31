// Gallery card renderer using resolved view models and shared components.

import { el, externalLink } from "./dom.js";
import { buildPreviewPicture, previewAlt } from "./preview-image.js";
import { renderCompatibility } from "./compatibility.js";
import { renderArtifacts } from "./artifacts.js";
import { renderLicences } from "./licence-list.js";

function renderSource(font) {
  const wrap = el("span", "source-link");
  const link = externalLink(font.source.url, font.source.label);
  wrap.append(link);
  if (font.source.commit) {
    wrap.append(el("span", "muted", ` @ ${font.source.commit.slice(0, 7)}`));
  }
  return wrap;
}

function renderCardMeta(font) {
  const meta = el("dl", "meta");

  if (font.firmwareTargets.length) {
    const term = el("dt", "", "Firmware target");
    term.title = "Firmware target recorded in metadata; not a compatibility claim by itself.";
    const value = el("dd", "", font.firmwareTargets.map((target) => target.name).join(", "));
    meta.append(term, value);
  }

  const licenceTerm = el("dt", "", "Licence");
  const licenceValue = el("dd");
  licenceValue.append(renderLicences(font));
  meta.append(licenceTerm, licenceValue);

  const sourceTerm = el("dt", "", "Source");
  const sourceValue = el("dd");
  sourceValue.append(renderSource(font));
  meta.append(sourceTerm, sourceValue);

  return meta;
}

function previewButton(font, preview, index, extraClass, sizes, onOpenPreview) {
  const button = el("button", extraClass ? `preview-open ${extraClass}` : "preview-open");
  button.type = "button";
  button.dataset.previewIndex = String(index);
  button.setAttribute("aria-label", `Open ${preview.title} preview for ${font.name}`);
  const isCover = extraClass === "card-cover-button";
  const picture = buildPreviewPicture(preview, {
    alt: previewAlt(font, preview),
    sizes,
    imageClass: isCover ? "card-preview" : "",
    loading: "lazy",
  });
  button.append(picture);
  button.addEventListener("click", () => onOpenPreview(font, index, button));
  return button;
}

export function renderFontCard(font, { onOpenPreview }) {
  const card = el("article", "card");
  card.dataset.fontId = font.id;
  if (font.externalOnly) card.dataset.artifactAvailability = "external-only";

  const previews = font.previews;
  if (previews.length) {
    let coverIndex = previews.findIndex((preview) => preview.kind === "cover");
    if (coverIndex < 0) coverIndex = 0;
    const wrap = el("div", "card-previews");
    wrap.append(
      previewButton(
        font,
        previews[coverIndex],
        coverIndex,
        "card-cover-button",
        "(max-width: 520px) calc(100vw - 28px), (max-width: 1180px) 33vw, 380px",
        onOpenPreview,
      ),
    );
    const others = previews
      .map((preview, index) => ({ preview, index }))
      .filter(({ index }) => index !== coverIndex)
      .slice(0, 3);
    if (others.length) {
      const thumbs = el("div", "card-thumbs");
      for (const { preview, index } of others) {
        thumbs.append(
          previewButton(
            font,
            preview,
            index,
            "",
            "(max-width: 520px) 31vw, 120px",
            onOpenPreview,
          ),
        );
      }
      wrap.append(thumbs);
    }
    card.append(wrap);
  } else {
    const message =
      font.suppressedPreviewCount > 0
        ? "Previews withheld pending publication review"
        : "No preview image";
    card.append(el("div", "card-previews card-previews-empty", message));
  }

  const body = el("div", "card-body");
  const heading = el("div", "card-heading");
  const title = el("h2", "font-name");
  const titleLink = el("a", "", font.name);
  titleLink.href = `font/${font.id}.html`;
  title.append(titleLink);
  const detailsLink = el("a", "card-details-link", "Details");
  detailsLink.href = `font/${font.id}.html`;
  detailsLink.setAttribute("aria-label", `Details for ${font.name}`);
  heading.append(title, detailsLink);
  body.append(heading);

  const byline = el("p", "byline");
  byline.append(document.createTextNode(`by ${font.attribution.primaryName}`));
  if (font.attribution.additionalNames.length) {
    byline.append(
      el("span", "additional-creators", ` with ${font.attribution.additionalNames.join(", ")}`),
    );
  }
  body.append(byline);

  if (font.externalOnly) {
    body.append(el("p", "artifact-availability", "Hosted externally — no local download"));
  }

  body.append(renderCompatibility(font));
  body.append(renderArtifacts(font));
  body.append(renderCardMeta(font));

  card.append(body);
  return card;
}
