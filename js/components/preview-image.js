// Responsive preview image helpers. The fallback <img src> stays the original
// preview path, while modern browsers select the generated WebP srcset.

import { el } from "./dom.js";

export function previewDisplayLabel(preview) {
  const profiles = Array.isArray(preview.displayProfiles) ? preview.displayProfiles : [];
  return profiles.map((profile) => profile.name).filter(Boolean).join(", ");
}

export function previewAlt(font, preview) {
  const display = previewDisplayLabel(preview);
  return `${font.name} — ${preview.title}${display ? ` (${display})` : ""} OSD preview`;
}

export function buildPreviewPicture(
  preview,
  { alt, sizes, imageClass = "", loading = "lazy", assetPrefix = "" },
) {
  const picture = el("picture", "preview-picture");
  const variants = Array.isArray(preview.media?.variants) ? preview.media.variants : [];
  if (variants.length) {
    const source = el("source");
    source.type = "image/webp";
    source.srcset = variants
      .map((variant) => `${assetPrefix}${variant.path} ${variant.width}w`)
      .join(", ");
    source.sizes = sizes;
    picture.append(source);
  }
  const image = el("img", imageClass);
  image.src = `${assetPrefix}${preview.path}`;
  image.width = preview.width;
  image.height = preview.height;
  image.alt = alt;
  image.loading = loading;
  image.decoding = "async";
  picture.append(image);
  return picture;
}

export function applyLightboxImage(image, preview, source = null, assetPrefix = "") {
  const variants = Array.isArray(preview.media?.variants) ? preview.media.variants : [];
  if (source) {
    if (variants.length) {
      source.srcset = variants
        .map((variant) => `${assetPrefix}${variant.path} ${variant.width}w`)
        .join(", ");
      source.sizes = "(max-width: 520px) calc(100vw - 24px), min(1120px, 100vw - 48px)";
    } else {
      source.removeAttribute("srcset");
      source.removeAttribute("sizes");
    }
  }
  // Original PNG is the fallback; browsers with WebP support use the <source>.
  image.src = `${assetPrefix}${preview.path}`;
  image.removeAttribute("srcset");
  image.width = preview.width;
  image.height = preview.height;
}
