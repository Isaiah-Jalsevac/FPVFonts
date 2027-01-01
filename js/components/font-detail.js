// Renders a complete v2 font detail page from the normalized adapter model.

import { el, externalLink } from "./dom.js";
import { renderCompatibilityDetails } from "./compatibility.js";
import { renderArtifacts } from "./artifacts.js";
import { renderLicenceDetails } from "./licence-list.js";
import { buildPreviewPicture, previewAlt, previewDisplayLabel } from "./preview-image.js";

function renderHeader(font) {
  const header = el("header", "detail-header");
  const heading = el("div", "detail-heading-group");
  heading.append(el("h1", "", font.name));
  const byline = el("p", "detail-byline");
  byline.append(document.createTextNode(`by ${font.attribution.primaryName}`));
  if (font.attribution.additionalNames.length) {
    byline.append(
      document.createTextNode(
        ` with ${font.attribution.additionalNames.join(", ")}`,
      ),
    );
  }
  heading.append(byline);
  header.append(heading);
  return header;
}

function renderMeta(font) {
  const section = el("section", "detail-panel");
  section.setAttribute("aria-labelledby", "detail-attribution-heading");
  const heading = el("h2", "detail-heading", "Attribution and source");
  heading.id = "detail-attribution-heading";
  section.append(heading);
  const dl = el("dl", "detail-meta");

  dl.append(el("dt", "", "Creator"));
  const creator = el("dd");
  creator.append(document.createTextNode(font.attribution.primaryName));
  const creditedBelow = new Set(
    (font.attribution.additionalCreditSources ?? []).map((credit) => credit.name),
  );
  const extraNames = font.attribution.additionalNames.filter((name) => !creditedBelow.has(name));
  if (extraNames.length) {
    const extras = el("ul", "attribution-list");
    for (const name of extraNames) {
      extras.append(el("li", "", name));
    }
    creator.append(extras);
  }
  dl.append(creator);

  const creditSources = font.attribution.additionalCreditSources ?? [];
  if (creditSources.length) {
    dl.append(el("dt", "", "Additional credits"));
    const credits = el("dd");
    const creditList = el("ul", "credit-list");
    for (const credit of creditSources) {
      const item = el("li", "credit-item");
      const creditHead = el("div", "credit-head");
      creditHead.append(externalLink(credit.url, credit.name, "credit-link"));
      const indicator = el("span", "external-indicator", "↗");
      indicator.setAttribute("aria-hidden", "true");
      creditHead.append(indicator);
      item.append(creditHead);
      if (credit.details) item.append(el("p", "credit-details", credit.details));
      creditList.append(item);
    }
    credits.append(creditList);
    dl.append(credits);
  }

  dl.append(el("dt", "", "Collection"));
  dl.append(el("dd", "", font.collection));

  dl.append(el("dt", "", "Source"));
  const source = el("dd");
  const sourceWrap = el("span", "source-link");
  sourceWrap.append(externalLink(font.source.url, font.source.label));
  if (font.source.commit) {
    const commit = el("span", "muted", ` @ ${font.source.commit.slice(0, 7)}`);
    commit.title = font.source.commit;
    sourceWrap.append(commit);
  }
  source.append(sourceWrap);
  dl.append(source);

  section.append(dl);
  return section;
}

function renderLicensing(font) {
  const section = el("section", "detail-panel");
  const heading = el("h2", "detail-heading", "Licensing");
  heading.id = "detail-licensing-heading";
  section.setAttribute("aria-labelledby", heading.id);
  section.append(heading, renderLicenceDetails(font, { assetPrefix: "../" }));
  return section;
}

function previewFigure(font, preview, index, { hero, lightbox }) {
  const figure = el("figure", hero ? "detail-preview-hero" : "detail-preview-figure");
  const button = el("button", "preview-open detail-preview-button");
  button.type = "button";
  button.dataset.previewIndex = String(index);
  button.setAttribute(
    "aria-label",
    `Open ${preview.title} preview for ${font.name} larger`,
  );
  const loading = hero ? "eager" : "lazy";
  const sizes = hero
    ? "(max-width: 720px) calc(100vw - 28px), 840px"
    : "(max-width: 520px) calc(100vw - 28px), (max-width: 900px) 45vw, 360px";
  button.append(
    buildPreviewPicture(preview, {
      alt: previewAlt(font, preview),
      sizes,
      imageClass: "detail-preview-image",
      loading,
      assetPrefix: "../",
    }),
  );
  button.addEventListener("click", () => lightbox.open(font, index, button));
  const caption = el("figcaption", "preview-caption");
  caption.append(document.createTextNode(preview.title));
  const display = previewDisplayLabel(preview);
  if (display) caption.append(el("span", "preview-caption-display", ` · ${display}`));
  figure.append(button, caption);
  return figure;
}

function renderPreviewGallery(font, lightbox) {
  const section = el("section", "detail-preview-gallery");
  const heading = el("h2", "detail-heading", "Previews");
  heading.id = "detail-previews-heading";
  section.setAttribute("aria-labelledby", heading.id);
  section.append(heading);

  const previews = font.previews ?? [];
  if (previews.length) {
    const count = previews.length;
    section.append(
      el(
        "p",
        "detail-lede",
        `${count} preview${count === 1 ? "" : "s"} recorded for this font. Select one to open the larger viewer; display labels appear only where the registry records an association.`,
      ),
    );
  }
  if (!previews.length) {
    const message =
      font.suppressedPreviewCount > 0
        ? "Preview images are withheld pending publication review."
        : "No preview images recorded for this font.";
    section.append(el("p", "detail-empty", message));
    return section;
  }

  let coverIndex = previews.findIndex((preview) => preview.kind === "cover");
  if (coverIndex < 0) coverIndex = 0;

  const hero = previewFigure(font, previews[coverIndex], coverIndex, {
    hero: true,
    lightbox,
  });
  section.append(hero);

  const rest = previews
    .map((preview, index) => ({ preview, index }))
    .filter(({ index }) => index !== coverIndex);
  if (rest.length) {
    const grid = el("div", "detail-preview-grid");
    for (const { preview, index } of rest) {
      grid.append(previewFigure(font, preview, index, { hero: false, lightbox }));
    }
    section.append(grid);
  }
  return section;
}

export function renderFontDetail(root, font, { lightbox }) {
  root.textContent = "";
  const fragment = document.createDocumentFragment();

  const breadcrumb = el("nav", "breadcrumb");
  breadcrumb.setAttribute("aria-label", "Breadcrumb");
  const back = el("a", "", "← Back to gallery");
  back.href = "../index.html";
  breadcrumb.append(back);
  fragment.append(breadcrumb);

  fragment.append(renderHeader(font));
  fragment.append(renderPreviewGallery(font, lightbox));

  const layout = el("div", "detail-layout");
  const main = el("div", "detail-main");

  const compatibility = renderCompatibilityDetails(font);
  main.append(compatibility);

  const artifactsSection = el("section", "detail-section detail-artifacts");
  const artifactsHeading = el("h2", "detail-heading", "Downloads and external links");
  artifactsHeading.id = "detail-artifacts-heading";
  artifactsSection.setAttribute("aria-labelledby", artifactsHeading.id);
  artifactsSection.append(
    artifactsHeading,
    renderArtifacts(font, { assetPrefix: "../", detailed: true }),
  );
  main.append(artifactsSection);

  const aside = el("aside", "detail-aside");
  aside.append(renderMeta(font), renderLicensing(font));

  layout.append(main, aside);
  fragment.append(layout);

  root.append(fragment);
}
