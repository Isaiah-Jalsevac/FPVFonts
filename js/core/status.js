// Central presentation vocabulary for v2 verification and profile statuses.
// Unknown values pass through verbatim instead of being upgraded.

export const VERIFICATION_LEVELS = {
  unverified: {
    label: "Unverified",
    description: "No verification evidence has been recorded for this claim.",
  },
  documented: {
    label: "Documented",
    description: "Supported by documentation; not yet verified against files or hardware.",
  },
  "format-verified": {
    label: "Format verified",
    description:
      "File format or glyph indexing has been checked. This does not verify hardware installation.",
  },
  "hardware-tested": {
    label: "Hardware tested",
    description: "Tested on hardware as recorded in the supplied evidence.",
  },
};

export const PROFILE_STATUSES = {
  active: {
    label: "Active",
    description: "The profile is active in the registry.",
  },
  provisional: {
    label: "Provisional",
    description: "Registered provisionally; not yet verified for publication claims.",
  },
  retired: {
    label: "Retired",
    description: "The profile is no longer active.",
  },
};

export function verificationInfo(level) {
  if (typeof level === "string" && Object.hasOwn(VERIFICATION_LEVELS, level)) {
    return { level, ...VERIFICATION_LEVELS[level] };
  }
  const raw = typeof level === "string" && level.trim() ? level : "unknown";
  return {
    level: raw,
    label: raw,
    description: "Unrecognised verification status supplied by the registry.",
  };
}

export function profileStatusInfo(status) {
  if (typeof status === "string" && Object.hasOwn(PROFILE_STATUSES, status)) {
    return { status, ...PROFILE_STATUSES[status] };
  }
  const raw = typeof status === "string" && status.trim() ? status : "unknown";
  return {
    status: raw,
    label: raw,
    description: "Unrecognised profile status supplied by the registry.",
  };
}
