// Shared accessible preview dialog controller for the gallery and detail pages.

import { applyLightboxImage, previewAlt, previewDisplayLabel } from "./preview-image.js";

export function createPreviewLightbox({
  dialog,
  title,
  closeButton,
  image,
  imageSource,
  count,
  previous,
  next,
  detailLink = null,
  detailHref = (font) => `font/${font.id}.html`,
  assetPrefix = "",
} = {}) {
  if (!dialog) {
    return {
      open() {},
      close() {},
      isOpen: () => false,
    };
  }

  const state = { font: null, previews: [], index: 0, trigger: null };
  let touchStart = null;

  function showPreview(targetIndex) {
    const { font, previews } = state;
    if (!font || !previews.length) return;
    const total = previews.length;
    state.index = ((targetIndex % total) + total) % total;
    const preview = previews[state.index];
    const display = previewDisplayLabel(preview);
    if (title) title.textContent = `${font.name} — ${preview.title}`;
    if (image) {
      applyLightboxImage(image, preview, imageSource, assetPrefix);
      image.alt = previewAlt(font, preview);
    }
    if (count) {
      count.textContent = `${preview.title}${display ? ` (${display})` : ""} · ${state.index + 1} / ${total}`;
    }
    if (detailLink) {
      detailLink.href = detailHref(font);
    }
    const multiple = total > 1;
    if (previous) previous.disabled = !multiple;
    if (next) next.disabled = !multiple;
  }

  function open(font, index = 0, trigger = null) {
    if (!font) return;
    const previews = Array.isArray(font.previews) ? font.previews : [];
    if (!previews.length) return;
    state.font = font;
    state.previews = previews;
    state.index = 0;
    state.trigger = trigger ?? null;
    dialog.hidden = false;
    document.body.classList?.add("preview-open");
    showPreview(index);
    closeButton?.focus?.();
  }

  function close() {
    if (dialog.hidden) return;
    dialog.hidden = true;
    document.body.classList?.remove("preview-open");
    image?.removeAttribute?.("src");
    image?.removeAttribute?.("srcset");
    imageSource?.removeAttribute?.("srcset");
    imageSource?.removeAttribute?.("sizes");
    const trigger = state.trigger;
    state.trigger = null;
    state.font = null;
    state.previews = [];
    if (trigger && typeof trigger.focus === "function") trigger.focus();
  }

  function focusableElements() {
    if (typeof dialog.querySelectorAll !== "function") {
      return [closeButton, previous, next].filter((item) => item && !item.disabled);
    }
    return Array.from(
      dialog.querySelectorAll(
        'button:not([disabled]), [href], [tabindex]:not([tabindex="-1"])',
      ),
    ).filter((element) => !element.hasAttribute?.("hidden"));
  }

  closeButton?.addEventListener("click", close);
  previous?.addEventListener("click", () => showPreview(state.index - 1));
  next?.addEventListener("click", () => showPreview(state.index + 1));
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) close();
  });

  if (typeof document.addEventListener === "function") {
    document.addEventListener("keydown", (event) => {
      if (dialog.hidden) return;
      if (event.key === "Escape") {
        event.preventDefault?.();
        close();
      } else if (event.key === "ArrowLeft") {
        event.preventDefault?.();
        showPreview(state.index - 1);
      } else if (event.key === "ArrowRight") {
        event.preventDefault?.();
        showPreview(state.index + 1);
      } else if (event.key === "Home") {
        event.preventDefault?.();
        showPreview(0);
      } else if (event.key === "End") {
        event.preventDefault?.();
        showPreview(state.previews.length - 1);
      } else if (event.key === "Tab") {
        const focusables = focusableElements();
        if (!focusables.length) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        const active = document.activeElement;
        const inside = typeof dialog.contains === "function" ? dialog.contains(active) : true;
        if (event.shiftKey && (active === first || !inside)) {
          event.preventDefault?.();
          last.focus();
        } else if (!event.shiftKey && (active === last || !inside)) {
          event.preventDefault?.();
          first.focus();
        }
      }
    });
  }

  const swipeSurface =
    typeof dialog.querySelector === "function" ? dialog.querySelector(".preview-figure") : null;
  const target = swipeSurface ?? dialog;
  target.addEventListener(
    "touchstart",
    (event) => {
      if (!event.touches || event.touches.length !== 1) {
        touchStart = null;
        return;
      }
      const touch = event.touches[0];
      touchStart = { x: touch.clientX, y: touch.clientY };
    },
    { passive: true },
  );
  target.addEventListener(
    "touchend",
    (event) => {
      if (!touchStart || state.previews.length <= 1) {
        touchStart = null;
        return;
      }
      const touch = event.changedTouches?.[0];
      const start = touchStart;
      touchStart = null;
      if (!touch) return;
      const dx = touch.clientX - start.x;
      const dy = touch.clientY - start.y;
      if (Math.abs(dx) < 40 || Math.abs(dx) < Math.abs(dy) * 1.5) return;
      showPreview(state.index + (dx < 0 ? 1 : -1));
    },
    { passive: true },
  );
  target.addEventListener("touchcancel", () => {
    touchStart = null;
  });

  return {
    open,
    close,
    isOpen: () => !dialog.hidden,
  };
}
