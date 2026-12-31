// Pure formatting helpers shared by the gallery UI.

const SAFE_PATH_RE = /^[A-Za-z0-9._/-]+$/;
const SAFE_SEGMENT_RE = /^[A-Za-z0-9._-]+$/;

export function isSafeRelativePath(value) {
  if (typeof value !== "string" || !value || value.startsWith("/") || value.includes("\\")) {
    return false;
  }
  if (!SAFE_PATH_RE.test(value)) return false;
  const parts = value.split("/");
  return parts.every((part) => part && part !== "." && part !== ".." && SAFE_SEGMENT_RE.test(part));
}

export function isHttpsUrl(value) {
  return typeof value === "string" && /^https:\/\/\S+$/.test(value);
}

export function formatBytes(bytes) {
  if (!Number.isFinite(bytes) || bytes < 0) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatCellSize(cellSize) {
  if (!Array.isArray(cellSize) || cellSize.length !== 2) return "";
  const [width, height] = cellSize;
  if (!Number.isFinite(width) || !Number.isFinite(height)) return "";
  return `${width}×${height}`;
}

export function extensionLabel(format) {
  if (!format || !Array.isArray(format.extensions) || !format.extensions.length) return "";
  return String(format.extensions[0]).replace(/^\./, "").toUpperCase();
}

export function shortFormatLabel(format) {
  if (!format) return "File";
  const extension = extensionLabel(format);
  const cell = formatCellSize(format.cellSize);
  if (extension && cell) return `${cell} ${extension}`;
  if (extension) return extension;
  return format.name || "File";
}

export function downloadLabel(format) {
  if (!format) return "Download file";
  const extension = extensionLabel(format);
  const cell = formatCellSize(format.cellSize);
  if (extension && cell) return `Download ${extension} (${cell})`;
  if (extension) return `Download ${extension}`;
  return `Download ${format.name || "file"}`;
}

export function hostLabel(url) {
  try {
    const parsed = new URL(url);
    return parsed.hostname.replace(/^www\./, "");
  } catch {
    return "";
  }
}
