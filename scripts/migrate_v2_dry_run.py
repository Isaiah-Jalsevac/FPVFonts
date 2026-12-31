"""Create a proposed FPVFonts v2 database without changing legacy metadata.

Run from the repository root:
    python3 scripts/migrate_v2_dry_run.py

The script writes only data/v2-migration-proposal.json and
data/v2-migration-report.json.  Existing font metadata, font files and preview
images are read-only inputs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from osdlib import FontFormatError, parse_mcm, parse_png_sheet

ROOT = Path(__file__).resolve().parent.parent
PROFILES_PATH = ROOT / "data" / "profiles.json"
LEGACY_INDEX_PATH = ROOT / "data" / "fonts.json"
PROPOSAL_PATH = ROOT / "data" / "v2-migration-proposal.json"
REPORT_PATH = ROOT / "data" / "v2-migration-report.json"
EXPECTED_FONT_COUNT = 19
EXPECTED_PREVIEW_COUNT = 76

SPDX_TO_LICENSE_ID = {
    "GPL-3.0-or-later": "license-gpl-3-0-or-later",
    "GPL-3.0-only": "license-gpl-3-0-only",
    "CC0-1.0": "license-cc0-1-0",
    "CC-BY-SA-4.0": "license-cc-by-sa-4-0",
}
FORMAT_BY_CELL = {
    (12, 18): "format-max7456-mcm",
    (24, 36): "format-pngsheet-24x36",
    (36, 54): "format-pngsheet-36x54",
}


class MigrationError(Exception):
    """Raised when legacy inputs cannot be migrated without data loss."""


def _read_json(path: Path, root: Path = ROOT) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        try:
            label = path.relative_to(root).as_posix()
        except ValueError:
            label = str(path)
        raise MigrationError(f"{label}: invalid JSON: {exc}.") from None


def _license_id(spdx_id: str, where: str) -> str:
    try:
        return SPDX_TO_LICENSE_ID[spdx_id]
    except KeyError:
        raise MigrationError(f"{where}.spdx: no v2 licence registry record for {spdx_id!r}.") from None


def _format_and_mapping(path: Path, old_format: str, font_id: str, index: int) -> tuple[str, str | None, dict]:
    raw = path.read_bytes()
    if old_format == "mcm":
        try:
            parsed = parse_mcm(raw)
        except (FontFormatError, ValueError) as exc:
            raise MigrationError(f"fonts[{font_id}].files[{index}].path: invalid MCM source: {exc}.") from None
        if len(parsed.pages) != 1:
            raise MigrationError(f"fonts[{font_id}].files[{index}].path: expected one MAX7456 page, found {len(parsed.pages)}.")
        return "format-max7456-mcm", "glyphmap-betaflight-byte-index", parsed
    if old_format == "png":
        try:
            parsed = parse_png_sheet(raw)
        except (FontFormatError, ValueError) as exc:
            raise MigrationError(f"fonts[{font_id}].files[{index}].path: invalid PNG sheet: {exc}.") from None
        if not parsed.pages:
            raise MigrationError(f"fonts[{font_id}].files[{index}].path: PNG sheet contains no pages.")
        first = parsed.pages[0][0]
        cell = (first.width, first.height)
        try:
            profile_id = FORMAT_BY_CELL[cell]
        except KeyError:
            raise MigrationError(f"fonts[{font_id}].files[{index}].path: unsupported PNG cell geometry {cell!r}.") from None
        # A PNG's dimensions identify its sheet format only. They do not
        # establish which display glyph map the sheet uses.
        return profile_id, None, parsed
    raise MigrationError(f"fonts[{font_id}].files[{index}].format: unsupported legacy format {old_format!r}.")


def build_proposal(root: Path = ROOT, profiles_path: Path = PROFILES_PATH) -> tuple[dict, dict]:
    """Return proposed v2 font records and a detailed migration report."""
    profiles = _read_json(profiles_path, root)
    license_ids = {entry["id"] for entry in profiles["licenses"]}
    compatibility_profiles = {
        entry["id"]: entry for entry in profiles["compatibilityProfiles"]
    }
    metadata_paths = sorted((root / "fonts").glob("*/*.json"))
    if len(metadata_paths) != EXPECTED_FONT_COUNT:
        raise MigrationError(
            f"fonts/: expected {EXPECTED_FONT_COUNT} legacy metadata records, found {len(metadata_paths)}."
        )
    old_index = _read_json(root / "data" / "fonts.json", root)
    old_index_by_id = {font["id"]: font for font in old_index["fonts"]}
    if len(old_index_by_id) != EXPECTED_FONT_COUNT:
        raise MigrationError(f"data/fonts.json: expected {EXPECTED_FONT_COUNT} unique records.")

    proposed_fonts = []
    successful = []
    ambiguous = []
    missing = []
    license_concerns = []
    compatibility_assignments = []
    migrated_preview_total = 0

    for metadata_path in metadata_paths:
        metadata_rel = metadata_path.relative_to(root).as_posix()
        metadata = _read_json(metadata_path, root)
        font_id = metadata["id"]
        if font_id not in old_index_by_id:
            raise MigrationError(f"{metadata_rel}: no matching font record in data/fonts.json.")
        old_index_font = old_index_by_id[font_id]

        license_refs = []
        font_license_ids = []
        for index, entry in enumerate(metadata["licenses"]):
            license_id = _license_id(entry["spdx"], f"{metadata_rel}.licenses[{index}]")
            if license_id not in license_ids:
                raise MigrationError(f"{metadata_rel}.licenses[{index}]: registry entry {license_id!r} is missing.")
            font_license_ids.append(license_id)
            license_refs.append(
                {
                    "licenseId": license_id,
                    "part": entry["part"],
                    "name": entry["name"],
                    "licenseTextPath": entry["file"],
                    "evidenceSourceUrl": entry["source"],
                }
            )

        artifact_records = []
        compatibility_ids = []
        publication_status = "review-required" if font_id == "material-osd" else "cleared"
        publication_notes = []
        if font_id == "material-osd":
            publication_notes.append(
                "Review the exact Material Design Icons source/license scope and required attribution before publishing this artifact or any derivative."
            )
        for index, entry in enumerate(metadata["files"]):
            source_path = root / entry["path"]
            if not source_path.is_file():
                raise MigrationError(f"{metadata_rel}.files[{index}].path: source file is missing: {entry['path']!r}.")
            format_id, glyph_map_id, parsed = _format_and_mapping(source_path, entry["format"], font_id, index)
            raw = source_path.read_bytes()
            if entry["format"] == "mcm":
                if raw.splitlines()[0] != b"MAX7456":
                    raise MigrationError(f"{metadata_rel}.files[{index}].path: source does not contain the MAX7456 header.")
                if metadata["layout"] == "betaflight" and "betaflight" in metadata["firmware"]:
                    compatibility_ids.append("compat-betaflight-max7456")
            artifact_records.append(
                {
                    "id": f"{font_id}-source-{index + 1}",
                    "availability": "local",
                    "path": entry["path"],
                    "externalUrl": None,
                    "externalLabel": None,
                    "role": "source",
                    "formatProfileId": format_id,
                    "glyphMapId": glyph_map_id,
                    "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "derivedFromArtifactId": None,
                    "conversionRuleId": None,
                    "licenseIds": sorted(set(font_license_ids)),
                    "published": publication_status == "cleared",
                }
            )

        old_previews = old_index_font.get("previews", [])
        if len(old_previews) != 4 * len(old_index_font.get("galleries", [])):
            raise MigrationError(f"data/fonts.json.fonts[{font_id}].previews: unexpected legacy preview count {len(old_previews)}.")
        previews = []
        for preview in old_previews:
            expected_suffix = f"-{preview['gallery']}-{preview['id']}.png"
            matches = [
                artifact
                for artifact in artifact_records
                if Path(artifact["path"]).stem + expected_suffix == Path(preview["path"]).name
            ]
            if len(matches) != 1:
                raise MigrationError(
                    f"data/fonts.json.fonts[{font_id}].previews[{preview['id']}].path: could not identify exactly one source artifact from the legacy renderer path."
                )
            artifact = matches[0]
            preview_compatibility_ids = [
                compatibility_id
                for compatibility_id in compatibility_ids
                if artifact["formatProfileId"] in compatibility_profiles[compatibility_id]["formatProfileIds"]
                and artifact["glyphMapId"] == compatibility_profiles[compatibility_id]["glyphMapId"]
            ]
            preview_display_ids = sorted(
                {
                    compatibility_profiles[compatibility_id]["displayProfileId"]
                    for compatibility_id in preview_compatibility_ids
                }
            )
            previews.append(
                {
                    "id": preview["id"],
                    "fontId": font_id,
                    "artifactIds": [artifact["id"]],
                    "displayProfileIds": preview_display_ids,
                    "compatibilityProfileIds": sorted(preview_compatibility_ids),
                    "title": preview["title"],
                    "kind": preview["kind"],
                    "gallery": preview["gallery"],
                    "path": preview["path"],
                    "width": preview["width"],
                    "height": preview["height"],
                }
            )
        migrated_preview_total += len(previews)

        additional_names = []
        additional_credit_sources = []
        if font_id == "material-osd":
            additional_names.append("Material Design Icons by Pictogrammers")
            additional_credit_sources.append(
                {
                    "name": "Material Design Icons by Pictogrammers",
                    "url": "https://pictogrammers.com/license/",
                    "details": "The source provenance credits Pictogrammers; verify the exact upstream icon license scope and required attribution before publishing derivatives.",
                }
            )
        proposed = {
            "id": font_id,
            "name": metadata["name"],
            "collection": metadata["collection"],
            "attribution": {
                "primaryName": metadata["author"],
                "additionalNames": additional_names,
                "additionalCreditSources": additional_credit_sources,
            },
            "source": {
                "label": metadata["source"]["label"],
                "url": metadata["source"]["url"],
                "commit": metadata["source"].get("commit"),
            },
            "legacyMetadata": {
                "metadataPath": metadata_rel,
                "firmwareIds": [f"firmware-{value}" for value in metadata["firmware"]],
                "layout": metadata["layout"],
            },
            "firmwareProfileIds": [f"firmware-{value}" for value in metadata["firmware"]],
            "compatibilityProfileIds": sorted(set(compatibility_ids)),
            "publicationReview": {"status": publication_status, "notes": publication_notes},
            "licenseRefs": license_refs,
            "artifacts": artifact_records,
            "previews": previews,
            "variants": [],
        }
        proposed_fonts.append(proposed)
        successful.append(
            {
                "fontId": font_id,
                "metadataPath": metadata_rel,
                "sourceArtifactCount": len(artifact_records),
                "previewCount": len(previews),
                "sourcePathsPreserved": [artifact["path"] for artifact in artifact_records],
            }
        )

        if any(entry["format"] == "png" for entry in metadata["files"]):
            ambiguous.append(
                {
                    "fontId": font_id,
                    "metadataPath": metadata_rel,
                    "reason": "PNG dimensions establish the sheet format, not its display glyph mapping.",
                    "sourcePaths": [entry["path"] for entry in metadata["files"] if entry["format"] == "png"],
                    "assignedDisplayProfiles": [],
                    "manualReviewRequired": True,
                }
            )
            missing.append(
                {
                    "fontId": font_id,
                    "field": "displayCompatibilityAndGlyphMap",
                    "detail": "Verify the source glyph order and target display system before assigning compatibility.",
                }
            )
        if compatibility_ids:
            compatibility_assignments.append(
                {
                    "fontId": font_id,
                    "assignedProfileIds": sorted(set(compatibility_ids)),
                    "basis": [
                        "The source bytes contain the MAX7456 header.",
                        "Legacy metadata explicitly records Betaflight firmware and Betaflight layout.",
                        "The schema records the 256 glyph slots in ascending byte-code order.",
                    ],
                    "verificationLevel": "format-verified",
                }
            )
        else:
            compatibility_assignments.append(
                {
                    "fontId": font_id,
                    "assignedProfileIds": [],
                    "basis": ["No display assignment is made from PNG extension, dimensions, or legacy gallery tags."],
                    "verificationLevel": "unverified",
                }
            )

    if len(proposed_fonts) != EXPECTED_FONT_COUNT:
        raise MigrationError(f"migration: expected {EXPECTED_FONT_COUNT} proposals, produced {len(proposed_fonts)}.")
    if migrated_preview_total != EXPECTED_PREVIEW_COUNT:
        raise MigrationError(f"migration: expected to preserve {EXPECTED_PREVIEW_COUNT} previews, found {migrated_preview_total}.")
    if len(ambiguous) != 3:
        raise MigrationError(f"migration: expected exactly three PNG records for manual review, found {len(ambiguous)}.")

    license_concerns.append(
        {
            "fontId": "material-osd",
            "concern": "The provenance README names Material Design Icons by Pictogrammers, while the legacy font metadata assigns CC-BY-SA to the whole font. The additional credit is carried into the proposal, but the exact icon license scope and attribution requirements remain unresolved. Source artifacts are marked unpublished and generated variants are prohibited until reviewed.",
            "source": "sources/material-osd/README.md",
            "additionalCreditSource": "https://pictogrammers.com/license/",
            "publicationStatus": "review-required",
        }
    )
    report = {
        "schemaVersion": 1,
        "mode": "dry-run",
        "summary": {
            "sourceFontRecords": EXPECTED_FONT_COUNT,
            "proposedFontRecords": len(proposed_fonts),
            "successfullyMigratedRecords": len(successful),
            "ambiguousRecords": len(ambiguous),
            "preservedSourceArtifacts": sum(entry["sourceArtifactCount"] for entry in successful),
            "preservedPreviews": migrated_preview_total,
            "proposedGeneratedVariants": 0,
            "publicationBlockedFonts": sum(font["publicationReview"]["status"] != "cleared" for font in proposed_fonts),
        },
        "successfullyMigrated": successful,
        "ambiguousRecords": ambiguous,
        "missingInformation": missing,
        "licenceConcerns": license_concerns,
        "proposedCompatibilityAssignments": compatibility_assignments,
        "safety": {
            "sourceFilesModified": [],
            "sourceMetadataModified": [],
            "originalPreviewFilesModified": [],
            "generatedVariantsPublished": [],
        },
    }
    return {"schemaVersion": 2, "fonts": proposed_fonts}, report


def _refuse_source_overwrite(root: Path, destination: Path, proposal: dict) -> None:
    resolved_destination = destination.resolve(strict=False)
    try:
        resolved_destination.relative_to(root.resolve())
    except ValueError:
        raise MigrationError(f"refusing to write {destination}: dry-run outputs must stay inside the Core worktree.") from None
    protected = {root / font["legacyMetadata"]["metadataPath"] for font in proposal["fonts"]}
    protected.update(root / artifact["path"] for font in proposal["fonts"] for artifact in font["artifacts"])
    protected.update(root / preview["path"] for font in proposal["fonts"] for preview in font["previews"])
    protected.add(root / "data" / "fonts.json")
    protected.add(root / "data" / "profiles.json")
    protected.add(root / "schemas" / "fpvfonts-v2.schema.json")
    protected.update(root / ref["licenseTextPath"] for font in proposal["fonts"] for ref in font["licenseRefs"])
    for path in protected:
        if path.resolve(strict=False) == resolved_destination:
            raise MigrationError(f"refusing to write {destination}: it is an existing source, metadata or preview path.")


def _write_json(root: Path, destination: Path, data: dict, proposal: dict) -> None:
    _refuse_source_overwrite(root, destination, proposal)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Propose v2 records and report migration ambiguities without changing legacy data.")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--profiles", type=Path, default=PROFILES_PATH)
    parser.add_argument("--proposal", type=Path, default=PROPOSAL_PATH)
    parser.add_argument("--report", type=Path, default=REPORT_PATH)
    args = parser.parse_args(argv)
    try:
        proposal, report = build_proposal(args.root, args.profiles)
        _write_json(args.root, args.proposal, proposal, proposal)
        _write_json(args.root, args.report, report, proposal)
    except (MigrationError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(
        "Dry-run migration: "
        f"{report['summary']['successfullyMigratedRecords']} fonts, "
        f"{report['summary']['preservedPreviews']} previews preserved, "
        f"{report['summary']['ambiguousRecords']} PNG records held for manual review."
    )
    print(f"Proposal: {args.proposal.relative_to(args.root)}")
    print(f"Report: {args.report.relative_to(args.root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
