// Theme controller. Dark is the default; the toggle switches to the light
// theme and the choice is stored under "fpvfonts-theme". An inline script in
// each page's <head> applies the stored choice before first paint.

const STORAGE_KEY = "fpvfonts-theme";
const DARK = "dark";
const LIGHT = "light";

const root = document.documentElement;
const button = document.getElementById("theme-toggle");
const label = document.getElementById("theme-toggle-label");
const meta = document.querySelector('meta[name="theme-color"]');

const COLOURS = { dark: "#191713", light: "#f4f2ec" };

function readStored() {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

function store(theme) {
  try {
    localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    // Private browsing or storage disabled: the theme still applies for this page.
  }
}

function currentTheme() {
  return root.dataset.theme === LIGHT ? LIGHT : DARK;
}

function apply(theme) {
  root.dataset.theme = theme;
  if (meta) meta.setAttribute("content", COLOURS[theme]);
  if (!button) return;
  // The toggle names the theme it switches to.
  const next = theme === DARK ? "Light" : "Dark";
  if (label) label.textContent = next;
  button.setAttribute("aria-label", `Switch to ${next.toLowerCase()} theme`);
  button.setAttribute("title", `Switch to ${next.toLowerCase()} theme`);
}

if (button) {
  const stored = readStored();
  apply(stored === LIGHT || stored === DARK ? stored : currentTheme());
  button.addEventListener("click", () => {
    const next = currentTheme() === DARK ? LIGHT : DARK;
    apply(next);
    store(next);
  });
}
