// Converter page controller: reads a local font file, shows source details
// and conversion warnings, then converts and offers a fixed-name download.
// All dynamic text reaches the DOM through textContent; files are never uploaded.

import {
  conversionNotices,
  convertFont,
  readFont,
  sourceLabel,
  targetFor,
} from "./osd/convert.js";
import { FontFormatError } from "./osd/model.js";

const form = document.getElementById("convert-form");
const fileInput = document.getElementById("font-file");
const errorEl = document.getElementById("convert-error");
const sourceSection = document.getElementById("source-section");
const sourceFormatEl = document.getElementById("source-format");
const sourceCellEl = document.getElementById("source-cell");
const sourcePagesEl = document.getElementById("source-pages");
const warningsBlock = document.getElementById("warnings-block");
const warningList = document.getElementById("warning-list");
const preNotesBlock = document.getElementById("pre-notes-block");
const preNoteList = document.getElementById("pre-note-list");
const convertButton = document.getElementById("convert-button");
const resultSection = document.getElementById("result-section");
const resultSummary = document.getElementById("result-summary");
const downloadLink = document.getElementById("download-link");
const resultNotesBlock = document.getElementById("result-notes-block");
const resultNoteList = document.getElementById("result-note-list");

let source = null;
let readToken = 0;
let conversionId = 0;
let converting = false;
let downloadUrl = null;

function formatBytes(bytes) {
  if (!Number.isFinite(bytes)) return "";
  if (bytes < 1024) return `${bytes} B`;
  return `${Math.round(bytes / 1024)} KB`;
}

function selectedTarget() {
  const checked = form.querySelector('input[name="output"]:checked');
  return checked ? checked.value : "mcm";
}

function fillList(list, items) {
  list.replaceChildren();
  for (const item of items) {
    const li = document.createElement("li");
    li.textContent = item;
    list.append(li);
  }
  return items.length > 0;
}

function clearError() {
  errorEl.textContent = "";
  errorEl.hidden = true;
}

function showError(message) {
  errorEl.textContent = message;
  errorEl.hidden = false;
}

function clearResult() {
  if (downloadUrl) {
    URL.revokeObjectURL(downloadUrl);
    downloadUrl = null;
  }
  downloadLink.removeAttribute("href");
  downloadLink.removeAttribute("download");
  downloadLink.textContent = "";
  resultSummary.textContent = "";
  resultNoteList.replaceChildren();
  resultNotesBlock.hidden = true;
  resultSection.hidden = true;
}

function clearNotices() {
  warningList.replaceChildren();
  preNoteList.replaceChildren();
  warningsBlock.hidden = true;
  preNotesBlock.hidden = true;
}

function invalidateConversion() {
  conversionId += 1;
  converting = false;
}

function renderSourceSummary() {
  if (!source) {
    sourceSection.hidden = true;
    return;
  }
  sourceFormatEl.textContent = source.format === "mcm" ? "MAX7456 .mcm" : "PNG sheet";
  sourceCellEl.textContent = `${source.cellWidth}×${source.cellHeight}`;
  sourcePagesEl.textContent = source.pages === 1 ? "1 page" : `${source.pages} pages`;
  sourceSection.hidden = false;
}

function updateNotices() {
  clearNotices();
  if (!source) return;
  const { warnings, notes } = conversionNotices(source, selectedTarget());
  warningsBlock.hidden = !fillList(warningList, warnings);
  preNotesBlock.hidden = !fillList(preNoteList, notes);
}

function showResult(currentSource, targetId, result) {
  const target = targetFor(targetId);
  if (downloadUrl) URL.revokeObjectURL(downloadUrl);
  const blob = new Blob([result.bytes], { type: result.mime });
  downloadUrl = URL.createObjectURL(blob);
  downloadLink.href = downloadUrl;
  downloadLink.download = result.filename;
  downloadLink.textContent = `Download ${result.filename}`;
  resultSummary.textContent =
    `Converted ${sourceLabel(currentSource)} to ${target.label}: ` +
    `${result.filename} (${formatBytes(result.bytes.length)}).`;
  resultNotesBlock.hidden = !fillList(resultNoteList, result.notes);
  resultSection.hidden = false;
}

async function handleFile(file) {
  const token = ++readToken;
  invalidateConversion();
  source = null;
  convertButton.disabled = true;
  clearResult();
  clearNotices();
  clearError();
  renderSourceSummary();

  let bytes;
  try {
    bytes = new Uint8Array(await file.arrayBuffer());
  } catch {
    if (token !== readToken) return;
    showError("Could not read the selected file.");
    return;
  }
  if (token !== readToken) return;

  try {
    const parsed = await readFont(bytes);
    if (token !== readToken) return;
    source = parsed;
    renderSourceSummary();
    updateNotices();
    convertButton.disabled = false;
  } catch (error) {
    if (token !== readToken) return;
    const message =
      error instanceof FontFormatError
        ? error.message
        : "Could not read the font file.";
    showError(message);
  }
}

fileInput.addEventListener("change", () => {
  const file = fileInput.files && fileInput.files[0];
  if (!file) {
    readToken += 1;
    invalidateConversion();
    source = null;
    convertButton.disabled = true;
    clearResult();
    clearNotices();
    clearError();
    renderSourceSummary();
    return;
  }
  handleFile(file);
});

form.addEventListener("change", (event) => {
  if (event.target && event.target.name === "output") {
    invalidateConversion();
    clearResult();
    updateNotices();
  }
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!source || converting) return;
  const currentSource = source;
  const targetId = selectedTarget();
  const token = readToken;
  const currentConversion = ++conversionId;
  converting = true;
  convertButton.disabled = true;
  clearResult();
  clearError();

  try {
    const result = await convertFont(currentSource, targetId);
    if (token !== readToken || currentConversion !== conversionId) return;
    showResult(currentSource, targetId, result);
  } catch (error) {
    if (token !== readToken || currentConversion !== conversionId) return;
    const message =
      error instanceof FontFormatError
        ? error.message
        : "Conversion failed. Please try again.";
    showError(message);
  } finally {
    if (currentConversion === conversionId) {
      converting = false;
      convertButton.disabled = !source;
    }
  }
});
