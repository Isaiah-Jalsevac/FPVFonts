// Minimal dependency-free DOM helpers. Metadata strings are only inserted via
// textContent or explicit attributes; no innerHTML is used.

export function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

export function clear(node) {
  while (node.firstChild) node.removeChild(node.firstChild);
}

export function append(parent, ...children) {
  for (const child of children) {
    if (child === null || child === undefined) continue;
    parent.append(child);
  }
  return parent;
}

export function textLink(href, text, className = "") {
  const link = el("a", className, text);
  link.href = href;
  return link;
}

export function externalLink(href, text, className = "") {
  const link = el("a", className, text);
  link.href = href;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  return link;
}
