// Font page controller: cycles the preview carousel and opens a dismissible
// lightbox for the selected preview.

const carousel = document.querySelector(".font-preview-carousel");

if (carousel) {
  const track = carousel.querySelector(".carousel-track");
  const slides = Array.from(carousel.querySelectorAll(".carousel-slide"));
  const prevButton = carousel.querySelector(".carousel-prev");
  const nextButton = carousel.querySelector(".carousel-next");
  const caption = carousel.querySelector(".carousel-caption");
  const count = carousel.querySelector(".carousel-count");
  const fontName = carousel.dataset.fontName || "";
  const titles = slides.map((slide) => slide.dataset.title || "");

  const dialog = document.getElementById("font-preview-dialog");
  const dialogTitle = document.getElementById("font-preview-dialog-title");
  const dialogImage = document.getElementById("font-preview-image");
  const dialogClose = document.getElementById("font-preview-close");

  const reduceMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)");
  let index = 0;
  let scrollFrame = 0;
  let lightboxTrigger = null;

  function showStatus(target) {
    index = target;
    if (caption) caption.textContent = titles[index] ?? "";
    if (count) count.textContent = `${index + 1} / ${slides.length}`;
  }

  function goTo(target, instant = false) {
    if (!slides.length || !track) return;
    const wrapped = ((target % slides.length) + slides.length) % slides.length;
    const behavior = instant || reduceMotion?.matches ? "auto" : "smooth";
    track.scrollTo({ left: wrapped * track.clientWidth, behavior });
    showStatus(wrapped);
  }

  prevButton?.addEventListener("click", () => {
    const wrapping = index === 0;
    goTo(index - 1, wrapping);
  });

  nextButton?.addEventListener("click", () => {
    const wrapping = index === slides.length - 1;
    goTo(index + 1, wrapping);
  });

  track?.addEventListener(
    "scroll",
    () => {
      cancelAnimationFrame(scrollFrame);
      scrollFrame = requestAnimationFrame(() => {
        const width = track.clientWidth || 1;
        const visible = Math.max(
          0,
          Math.min(slides.length - 1, Math.round(track.scrollLeft / width)),
        );
        if (visible !== index) showStatus(visible);
      });
    },
    { passive: true },
  );

  track?.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      const wrapping = index === 0;
      goTo(index - 1, wrapping);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      const wrapping = index === slides.length - 1;
      goTo(index + 1, wrapping);
    }
  });

  function closeLightbox() {
    if (!dialog || dialog.hidden) return;
    dialog.hidden = true;
    document.body.classList.remove("preview-open");
    dialogImage?.removeAttribute("src");
    const trigger = lightboxTrigger;
    lightboxTrigger = null;
    if (trigger && typeof trigger.focus === "function") trigger.focus();
  }

  function openLightbox(target, trigger) {
    if (!dialog || !dialogTitle || !dialogImage || !titles.length) return;
    const slide = slides[target];
    const image = slide?.querySelector("img");
    if (!image) return;
    lightboxTrigger = trigger ?? null;
    dialogTitle.textContent = fontName ? `${fontName} — ${titles[target]}` : titles[target];
    dialogImage.src = image.currentSrc || image.src;
    dialogImage.width = image.width;
    dialogImage.height = image.height;
    dialogImage.alt = image.alt;
    dialog.hidden = false;
    document.body.classList.add("preview-open");
    dialogClose?.focus();
  }

  slides.forEach((slide, slideIndex) => {
    const openButton = slide.querySelector(".carousel-open");
    openButton?.addEventListener("click", () => openLightbox(slideIndex, openButton));
  });

  dialogClose?.addEventListener("click", closeLightbox);
  dialog?.addEventListener("click", (event) => {
    if (event.target === dialog) closeLightbox();
  });

  document.addEventListener("keydown", (event) => {
    if (!dialog || dialog.hidden) return;
    if (event.key === "Escape") {
      event.preventDefault();
      closeLightbox();
    } else if (event.key === "Tab") {
      // The close button is the only focusable control inside the lightbox.
      event.preventDefault();
      dialogClose?.focus();
    }
  });

  showStatus(0);
}
