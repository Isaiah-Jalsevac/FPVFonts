// Theme controller. Dark is the default; the toggle switches to the light
// theme and the choice is stored under "fpvfonts-theme-v2". An inline script in
// each page's <head> applies the stored choice before first paint.

const STORAGE_KEY = "fpvfonts-theme-v2";
const DARK = "dark";
const LIGHT = "light";

const root = document.documentElement;
const button = document.getElementById("theme-toggle");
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
  // The icon shows the current theme (sun in dark mode, moon in light mode);
  // the label names the theme the button switches to.
  const next = theme === DARK ? "light" : "dark";
  button.setAttribute("aria-label", `Switch to ${next} theme`);
  button.setAttribute("title", `Switch to ${next} theme`);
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
