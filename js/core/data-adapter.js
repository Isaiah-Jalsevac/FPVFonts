// Isolated v2 data adapter.
//
// Core owns the font/profile schema and generates the production frontend
// index. This module maps that snapshot into view models. Compatibility claims
// come from recorded profile references; the UI does not infer support from
// file format, dimensions, firmware targets, or legacy preview labels.

import {
  formatCellSize,
  hostLabel,
  isHttpsUrl,
  isSafeRelativePath,
} from "./format.js";
import { profileStatusInfo, verificationInfo } from "./status.js";

export const SUPPORTED_SCHEMA_VERSION = 2;
export const DEFAULT_FONT_INDEX_PATH = "data/fonts-v2.json";
export const DEFAULT_GALLERY_IMAGES_PATH = "data/gallery-images.json";

const REGISTRY_LISTS = [
  "firmwareProfiles",
  "displayProfiles",
  "receiverProfiles",
  "formatProfiles",
  "glyphMaps",
  "compatibilityProfiles",
  "conversionRules",
  "licenses",
];

export class DataError extends Error {
  constructor(message) {
    super(message);
    this.name = "DataError";
  }
}

function fail(message) {
  throw new DataError(message);
}

function isObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function requireObject(value, label) {
  if (!isObject(value)) fail(`${label}: expected an object.`);
  return value;
}

function requireArray(value, label) {
  if (!Array.isArray(value)) fail(`${label}: expected an array.`);
  return value;
}

function requireString(value, label) {
  if (typeof value !== "string" || !value.trim()) fail(`${label}: expected a non-empty string.`);
  return value;
}

function indexById(records, label) {
  requireArray(records, label);
  const map = new Map();
  for (const record of records) {
    if (!isObject(record) || typeof record.id !== "string") continue;
    map.set(record.id, record);
  }
  return map;
}

function resolveRef(map, id) {
  return typeof id === "string" ? map.get(id) ?? null : null;
}

function resolveRefList(map, ids) {
  if (!Array.isArray(ids)) return [];
  return ids.map((id) => resolveRef(map, id)).filter(Boolean);
}

function describeUnresolvedFormat(id) {
  return {
    id,
    name: id || "Format unavailable",
    status: "unknown",
    verification: null,
    extensions: [],
    mediaType: "",
    cellSize: null,
    cellLabel: "",
    pageCountRule: "",
    pageAxis: "",
    storageOrder: "",
    details: "No format profile is recorded.",
  };
}

function describeFormat(format) {
  return {
    id: format.id,
    name: format.name,
    status: format.status,
    verification: verificationInfo(format.verificationLevel),
    extensions: Array.isArray(format.extensions) ? [...format.extensions] : [],
    mediaType: format.mediaType,
    cellSize:
      Array.isArray(format.cellSize) && format.cellSize.length === 2
        ? [format.cellSize[0], format.cellSize[1]]
        : null,
    cellLabel: formatCellSize(format.cellSize),
    pageCountRule: format.pageCountRule,
    pageAxis: format.pageAxis,
    storageOrder: format.storageOrder,
    details: format.details,
  };
}

function describeProfile(profile) {
  return {
    id: profile.id,
    name: profile.name,
    status: profile.status,
    statusInfo: profileStatusInfo(profile.status),
  };
}

function describeDisplayProfile(profile) {
  return {
    ...describeProfile(profile),
    system: profile.system,
    details: profile.geometry?.details ?? "",
  };
}

function externalDescriptor(artifact) {
  // Core marks external availability explicitly. Never recycle source.url as
  // an artifact URL.
  if (!isHttpsUrl(artifact.externalUrl)) return null;
  return {
    url: artifact.externalUrl,
    host: hostLabel(artifact.externalUrl),
    label: typeof artifact.externalLabel === "string" ? artifact.externalLabel : "",
    advertisedFormat: typeof artifact.advertisedFormat === "string" ? artifact.advertisedFormat : "",
  };
}

function normalizeArtifact(artifact, maps, where) {
  requireObject(artifact, where);
  const id = requireString(artifact.id, `${where}.id`);
  const role = requireString(artifact.role, `${where}.role`);
  const formatProfileId = requireString(artifact.formatProfileId, `${where}.formatProfileId`);
  const format = resolveRef(maps.formatProfiles, formatProfileId);
  const formatView = format ? describeFormat(format) : describeUnresolvedFormat(formatProfileId);

  if (artifact.path !== null && artifact.path !== undefined) {
    requireString(artifact.path, `${where}.path`);
    if (!isSafeRelativePath(artifact.path)) {
      fail(`${where}.path: invalid repository-relative path ${JSON.stringify(artifact.path)}.`);
    }
  }
  const declaredAvailability =
    artifact.availability === "local" || artifact.availability === "external"
      ? artifact.availability
      : null;
  const published = artifact.published === true;

  const common = {
    id,
    role,
    formatProfileId,
    format: formatView,
    glyphMapId: artifact.glyphMapId ?? null,
    bytes: Number.isFinite(artifact.bytes) ? artifact.bytes : null,
    sha256: typeof artifact.sha256 === "string" ? artifact.sha256 : null,
    derivedFromArtifactId: artifact.derivedFromArtifactId ?? null,
    conversionRuleId: artifact.conversionRuleId ?? null,
    licenseIds: [...artifact.licenseIds],
    published,
  };

  const localPath = typeof artifact.path === "string" ? artifact.path : null;
  const isLocal = Boolean(
    localPath &&
      isSafeRelativePath(localPath) &&
      published,
  );
  const external = externalDescriptor(artifact);

  // The Core index is authoritative for publication. A source role does not
  // override a false published flag, and source.url is never a download URL.
  if (!published) {
    return {
      ...common,
      kind: "unavailable",
      availability: "unavailable",
      reason: "Artifact is not published yet.",
    };
  }

  if (declaredAvailability === "external") {
    if (external) return { ...common, kind: "external", availability: "external", ...external };
    return {
      ...common,
      kind: "unavailable",
      availability: "unavailable",
      reason: "Artifact is marked external but no valid https:// URL is recorded.",
    };
  }
  if (declaredAvailability === "local") {
    if (isLocal) return { ...common, kind: "local", availability: "local", path: localPath };
    return {
      ...common,
      kind: "unavailable",
      availability: "unavailable",
      reason: "Artifact is marked local but no usable local path is recorded.",
    };
  }
  return {
    ...common,
    kind: "unavailable",
    availability: "unavailable",
    reason: "Artifact availability is not recorded.",
  };
}

function optionalIdList(value, label) {
  if (value === undefined) return [];
  requireArray(value, label);
  return value.map((entry, index) => requireString(entry, `${label}[${index}]`));
}

function normalizePreview(preview, images, where, context) {
  requireObject(preview, where);
  const id = requireString(preview.id, `${where}.id`);
  const title = requireString(preview.title, `${where}.title`);
  const kind = requireString(preview.kind, `${where}.kind`);
  const path = requireString(preview.path, `${where}.path`);
  if (!isSafeRelativePath(path)) fail(`${where}.path: invalid preview path ${JSON.stringify(path)}.`);
  const width = preview.width;
  const height = preview.height;
  if (!Number.isFinite(width) || width <= 0 || !Number.isFinite(height) || height <= 0) {
    fail(`${where}: preview dimensions must be positive numbers.`);
  }

  const artifactIds = optionalIdList(preview.artifactIds, `${where}.artifactIds`);
  const displayProfileIds = optionalIdList(preview.displayProfileIds, `${where}.displayProfileIds`);
  const compatibilityProfileIds = optionalIdList(
    preview.compatibilityProfileIds,
    `${where}.compatibilityProfileIds`,
  );

  const manifestEntry = images && isObject(images[path]) ? images[path] : null;
  const variants = [];
  if (manifestEntry && Array.isArray(manifestEntry.variants)) {
    for (const variant of manifestEntry.variants) {
      if (!isObject(variant) || !isSafeRelativePath(variant.path)) continue;
      if (!Number.isFinite(variant.width) || !Number.isFinite(variant.height)) continue;
      variants.push({
        path: variant.path,
        width: variant.width,
        height: variant.height,
        type: typeof variant.type === "string" ? variant.type : "image/webp",
      });
    }
  }
  variants.sort((a, b) => a.width - b.width);

  const displayProfiles = displayProfileIds.map((profileId) =>
    resolveRef(context.maps.displayProfiles, profileId),
  ).filter(Boolean).map(describeDisplayProfile);

  return {
    id,
    title,
    kind,
    path,
    width,
    height,
    artifactIds,
    displayProfileIds,
    displayProfiles,
    compatibilityProfileIds,
    media: {
      full: { path, width, height, type: "image/png" },
      variants,
    },
  };
}

function licenseView(ref, records, where) {
  requireObject(ref, where);
  const licenseId = requireString(ref.licenseId, `${where}.licenseId`);
  const record = records.get(licenseId);
  if (!record) return null;
  const part = requireString(ref.part, `${where}.part`);
  const name = requireString(ref.name, `${where}.name`);
  const textPath = requireString(ref.licenseTextPath, `${where}.licenseTextPath`);
  if (!isSafeRelativePath(textPath)) fail(`${where}.licenseTextPath: invalid path.`);
  const evidenceUrl = requireString(ref.evidenceSourceUrl, `${where}.evidenceSourceUrl`);
  if (!isHttpsUrl(evidenceUrl)) fail(`${where}.evidenceSourceUrl: expected an https URL.`);
  const redistribution = isObject(record.redistribution) ? record.redistribution : null;
  return {
    licenseId,
    spdxId: typeof record.spdxId === "string" ? record.spdxId : "",
    part,
    name,
    textPath,
    evidenceUrl,
    redistribution: redistribution
      ? {
          permission: redistribution.permission,
          conditions: Array.isArray(redistribution.conditions) ? [...redistribution.conditions] : [],
          reviewed: redistribution.reviewed === true,
        }
      : null,
  };
}

function buildSearchText(font, firmwareTargets, claims, licenses, artifacts) {
  const parts = [
    font.name,
    font.attribution?.primaryName,
    ...(Array.isArray(font.attribution?.additionalNames) ? font.attribution.additionalNames : []),
    font.collection,
    font.source?.label,
    ...(Array.isArray(font.attribution?.additionalCreditSources)
      ? font.attribution.additionalCreditSources.flatMap((credit) => [credit.name, credit.details])
      : []),
    ...firmwareTargets.map((profile) => profile.name),
    ...claims.flatMap((claim) => [claim.name, claim.firmware.name, claim.display.name]),
    ...licenses.flatMap((licence) => [licence.spdxId, licence.name, licence.part]),
    ...artifacts.flatMap((artifact) => [
      artifact.format?.name,
      ...(artifact.format?.extensions ?? []),
    ]),
  ];
  return parts.filter((part) => typeof part === "string" && part.trim()).join(" ").toLowerCase();
}

export function normalizeGalleryData(fontDocument, profileRegistry, options = {}) {
  requireObject(fontDocument, "fontDocument");
  requireObject(profileRegistry, "profileRegistry");
  if (fontDocument.schemaVersion !== SUPPORTED_SCHEMA_VERSION) {
    fail(`fontDocument.schemaVersion: expected ${SUPPORTED_SCHEMA_VERSION}.`);
  }
  if (profileRegistry.schemaVersion !== SUPPORTED_SCHEMA_VERSION) {
    fail(`profileRegistry.schemaVersion: expected ${SUPPORTED_SCHEMA_VERSION}.`);
  }

  const maps = {};
  for (const listName of REGISTRY_LISTS) {
    maps[listName] = indexById(profileRegistry[listName], listName);
  }

  const fontsInput = requireArray(fontDocument.fonts, "fontDocument.fonts");
  const galleryImages = isObject(options.galleryImages)
    ? options.galleryImages.images ?? options.galleryImages
    : {};
  const claimedFirmwareFonts = new Map();
  const claimedDisplayFonts = new Map();

  const fonts = fontsInput.map((font, index) => {
    const where = `fonts[${index}]`;
    requireObject(font, where);
    const id = requireString(font.id, `${where}.id`);
    const name = requireString(font.name, `${where}.name`);
    requireString(font.collection, `${where}.collection`);
    requireObject(font.attribution, `${where}.attribution`);
    const primaryName = requireString(font.attribution.primaryName, `${where}.attribution.primaryName`);
    const additionalNames = requireArray(font.attribution.additionalNames, `${where}.attribution.additionalNames`);
    additionalNames.forEach((entry, i) => requireString(entry, `${where}.attribution.additionalNames[${i}]`));
    const creditSourcesInput =
      font.attribution.additionalCreditSources === undefined
        ? []
        : requireArray(
            font.attribution.additionalCreditSources,
            `${where}.attribution.additionalCreditSources`,
          );
    const additionalCreditSources = creditSourcesInput.map((credit, creditIndex) => {
      const creditWhere = `${where}.attribution.additionalCreditSources[${creditIndex}]`;
      requireObject(credit, creditWhere);
      const creditName = requireString(credit.name, `${creditWhere}.name`);
      const creditUrl = requireString(credit.url, `${creditWhere}.url`);
      if (!isHttpsUrl(creditUrl)) fail(`${creditWhere}.url: expected an https URL.`);
      const details = requireString(credit.details, `${creditWhere}.details`);
      return { name: creditName, url: creditUrl, details };
    });
    requireObject(font.source, `${where}.source`);
    requireString(font.source.label, `${where}.source.label`);
    requireString(font.source.url, `${where}.source.url`);
    if (!isHttpsUrl(font.source.url)) {
      fail(`${where}.source.url: expected an https URL.`);
    }

    const firmwareTargets = resolveRefList(maps.firmwareProfiles, font.firmwareProfileIds).map((profile) => ({
      ...describeProfile(profile),
      verification: verificationInfo(profile.verificationLevel),
      versionSupport: profile.versionSupport ?? null,
    }));

    const rawClaims = resolveRefList(maps.compatibilityProfiles, font.compatibilityProfileIds);

    const artifactsInput = requireArray(font.artifacts, `${where}.artifacts`);
    const artifacts = artifactsInput.map((artifact, artifactIndex) =>
      normalizeArtifact(artifact, maps, `${where}.artifacts[${artifactIndex}]`),
    );

    const licensesInput = requireArray(font.licenseRefs, `${where}.licenseRefs`);
    const licenses = licensesInput
      .map((ref, licenseIndex) => licenseView(ref, maps.licenses, `${where}.licenseRefs[${licenseIndex}]`))
      .filter(Boolean);

    const claims = rawClaims.map((profile) => {
      const firmwareProfile = resolveRef(maps.firmwareProfiles, profile.firmwareProfileId);
      const displayProfile = resolveRef(maps.displayProfiles, profile.displayProfileId);
      if (!firmwareProfile || !displayProfile) return null;
      const enabled = profile.enabled === true;
      return {
        id: profile.id,
        name: profile.name,
        status: profile.status,
        statusInfo: profileStatusInfo(profile.status),
        enabled,
        verification: verificationInfo(profile.verificationLevel),
        firmware: {
          ...describeProfile(firmwareProfile),
          verification: verificationInfo(firmwareProfile.verificationLevel),
        },
        display: {
          ...describeProfile(displayProfile),
          system: displayProfile.system,
          verification: verificationInfo(displayProfile.verificationLevel),
          details: displayProfile.geometry?.details ?? "",
        },
        receiverProfileIds: Array.isArray(profile.receiverProfileIds) ? [...profile.receiverProfileIds] : [],
        formatProfileIds: Array.isArray(profile.formatProfileIds) ? [...profile.formatProfileIds] : [],
        glyphMapId: profile.glyphMapId,
        evidence: Array.isArray(profile.evidence) ? [...profile.evidence] : [],
      };
    }).filter(Boolean);

    const activeClaims = claims.filter((claim) => claim.enabled);
    for (const claim of activeClaims) {
      if (!claimedFirmwareFonts.has(claim.firmware.id)) claimedFirmwareFonts.set(claim.firmware.id, new Set());
      claimedFirmwareFonts.get(claim.firmware.id).add(id);
      if (!claimedDisplayFonts.has(claim.display.id)) claimedDisplayFonts.set(claim.display.id, new Set());
      claimedDisplayFonts.get(claim.display.id).add(id);
    }

    const previewsInput = requireArray(font.previews, `${where}.previews`);
    const previewContext = { maps };
    const allPreviews = previewsInput.map((preview, previewIndex) =>
      normalizePreview(
        preview,
        galleryImages,
        `${where}.previews[${previewIndex}]`,
        previewContext,
      ),
    );
    // Previews tied to an unpublished artifact are derivatives of that
    // artifact. Keep them out of the v2 gallery until Core publishes it.
    const publishedArtifactIds = new Set(
      artifacts.filter((artifact) => artifact.published).map((artifact) => artifact.id),
    );
    const previews = allPreviews.filter(
      (preview) =>
        preview.artifactIds.length === 0 ||
        preview.artifactIds.every((artifactId) => publishedArtifactIds.has(artifactId)),
    );

    const localArtifacts = artifacts.filter((artifact) => artifact.kind === "local");
    const externalArtifacts = artifacts.filter((artifact) => artifact.kind === "external");
    const unavailableArtifacts = artifacts.filter((artifact) => artifact.kind === "unavailable");

    const searchText = buildSearchText(
      font,
      firmwareTargets,
      claims,
      licenses,
      artifacts,
    );

    return {
      id,
      name,
      collection: font.collection,
      attribution: {
        primaryName,
        additionalNames: [...additionalNames],
        additionalCreditSources,
      },
      creatorText:
        additionalNames.length > 0
          ? `${primaryName} (${additionalNames.join(", ")})`
          : primaryName,
      source: {
        label: font.source.label,
        url: font.source.url,
        commit: typeof font.source.commit === "string" ? font.source.commit : null,
      },
      firmwareTargets,
      claims,
      activeClaims,
      artifacts,
      localArtifacts,
      externalArtifacts,
      unavailableArtifacts,
      hasLocalDownloads: localArtifacts.length > 0,
      externalOnly: localArtifacts.length === 0 && externalArtifacts.length > 0,
      licenses,
      previews,
      suppressedPreviewCount: allPreviews.length - previews.length,
      searchText,
      publicationReview: isObject(font.publicationReview)
        ? {
            status: typeof font.publicationReview.status === "string" ? font.publicationReview.status : "",
            notes: Array.isArray(font.publicationReview.notes)
              ? font.publicationReview.notes.filter((note) => typeof note === "string")
              : [],
          }
        : null,
    };
  });

  const firmwareFacets = profileRegistry.firmwareProfiles.map((profile) => ({
    ...describeProfile(profile),
    verification: verificationInfo(profile.verificationLevel),
    details: profile.versionSupport?.details ?? "",
    claimCount: claimedFirmwareFonts.get(profile.id)?.size ?? 0,
  }));
  const displayFacets = profileRegistry.displayProfiles.map((profile) => ({
    ...describeProfile(profile),
    system: profile.system,
    verification: verificationInfo(profile.verificationLevel),
    details: profile.geometry?.details ?? "",
    claimCount: claimedDisplayFonts.get(profile.id)?.size ?? 0,
  }));

  return {
    schemaVersion: SUPPORTED_SCHEMA_VERSION,
    fonts,
    facets: {
      firmware: firmwareFacets,
      display: displayFacets,
    },
    meta: {
      fontCount: fonts.length,
      claimedFontCount: fonts.filter((font) => font.activeClaims.length > 0).length,
      sourcePath: options.sourcePath ?? null,
    },
  };
}

async function fetchJson(url, fetchImpl, { optional = false } = {}) {
  let response;
  try {
    response = await fetchImpl(url, { cache: "no-cache" });
  } catch (error) {
    if (optional) return null;
    throw new DataError(`Could not load ${url}: ${error instanceof Error ? error.message : "network error"}.`);
  }
  if (!response.ok) {
    if (optional && response.status === 404) return null;
    throw new DataError(`Could not load ${url} (HTTP ${response.status}).`);
  }
  try {
    return await response.json();
  } catch {
    if (optional) return null;
    throw new DataError(`${url}: invalid JSON.`);
  }
}

export async function loadGalleryData({
  baseUrl,
  fetchImpl = globalThis.fetch,
  fontIndexPath = DEFAULT_FONT_INDEX_PATH,
  galleryImagesPath = DEFAULT_GALLERY_IMAGES_PATH,
} = {}) {
  if (typeof fetchImpl !== "function") throw new DataError("fetch is not available in this environment.");
  const resolvedBase =
    baseUrl ?? (typeof document !== "undefined" && document.baseURI ? document.baseURI : undefined);
  if (!resolvedBase) throw new DataError("A base URL is required to load gallery data.");

  const indexUrl = new URL(fontIndexPath, resolvedBase).href;
  const fontDocument = await fetchJson(indexUrl, fetchImpl);
  const profileRegistry = isObject(fontDocument.profiles) ? fontDocument.profiles : null;
  if (!profileRegistry) throw new DataError(`${fontIndexPath}: embedded profiles are missing.`);

  let galleryImages = null;
  if (galleryImagesPath) {
    const imagesUrl = new URL(galleryImagesPath, resolvedBase).href;
    galleryImages = await fetchJson(imagesUrl, fetchImpl, { optional: true });
  }

  return normalizeGalleryData(fontDocument, profileRegistry, {
    galleryImages,
    sourcePath: fontIndexPath,
  });
}
