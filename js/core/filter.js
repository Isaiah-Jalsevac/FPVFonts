// Pure gallery search and filter logic over resolved view models.
//
// Semantics:
// - Search tokens are case-insensitive substrings, all tokens must match the
//   adapter-provided search text (font name, creator, and supplied metadata).
// - Firmware selections are ORed with each other; display selections are ORed
//   with each other; the two groups are ANDed.
// - Firmware/display filters match enabled compatibility claims only. A font
//   with no claim is never matched by a compatibility filter and is never
//   inferred compatible from its file format.

export function emptyFilterState() {
  return { query: "", firmwareIds: [], displayIds: [] };
}

export function normalizeFilterState(state = {}, facets = null) {
  const allowedFirmware = facets ? new Set(facets.firmware.map((item) => item.id)) : null;
  const allowedDisplay = facets ? new Set(facets.display.map((item) => item.id)) : null;
  const unique = (values, allowed) => {
    const result = [];
    for (const value of values ?? []) {
      if (typeof value !== "string" || result.includes(value)) continue;
      if (allowed && !allowed.has(value)) continue;
      result.push(value);
    }
    return result;
  };
  return {
    query: typeof state.query === "string" ? state.query : "",
    firmwareIds: unique(state.firmwareIds, allowedFirmware),
    displayIds: unique(state.displayIds, allowedDisplay),
  };
}

function paramValues(params, name) {
  return params
    .getAll(name)
    .flatMap((value) => value.split(","))
    .map((value) => value.trim())
    .filter(Boolean);
}

export function parseFilterState(search, facets = null) {
  const params = new URLSearchParams(typeof search === "string" ? search.replace(/^\?/, "") : search ?? "");
  return normalizeFilterState(
    {
      query: params.get("q") ?? "",
      firmwareIds: paramValues(params, "fw"),
      displayIds: paramValues(params, "display"),
    },
    facets,
  );
}

export function serializeFilterState(state) {
  const params = new URLSearchParams();
  const normalized = normalizeFilterState(state);
  if (normalized.query.trim()) params.set("q", normalized.query);
  if (normalized.firmwareIds.length) params.set("fw", normalized.firmwareIds.join(","));
  if (normalized.displayIds.length) params.set("display", normalized.displayIds.join(","));
  const query = params.toString();
  return query ? `?${query}` : "";
}

export function activeFilterCount(state) {
  const normalized = normalizeFilterState(state);
  return (
    normalized.firmwareIds.length +
    normalized.displayIds.length +
    (normalized.query.trim() ? 1 : 0)
  );
}

export function matchesSearch(font, query) {
  const tokens = String(query ?? "").toLowerCase().split(/\s+/).filter(Boolean);
  if (!tokens.length) return true;
  const haystack = typeof font.searchText === "string" ? font.searchText : "";
  return tokens.every((token) => haystack.includes(token));
}

export function matchesCompatibilityFilters(font, state) {
  const { firmwareIds, displayIds } = normalizeFilterState(state);
  if (!firmwareIds.length && !displayIds.length) return true;
  const claims = Array.isArray(font.activeClaims) ? font.activeClaims : [];
  return claims.some(
    (claim) =>
      (firmwareIds.length === 0 || firmwareIds.includes(claim.firmware.id)) &&
      (displayIds.length === 0 || displayIds.includes(claim.display.id)),
  );
}

export function filterFonts(fonts, state) {
  const normalized = normalizeFilterState(state);
  return fonts.filter(
    (font) => matchesSearch(font, normalized.query) && matchesCompatibilityFilters(font, normalized),
  );
}
