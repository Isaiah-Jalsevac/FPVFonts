"""Build the deterministic, static-hostable FPVFonts v2 browser index.

The v2 source records remain separate from the legacy v1 index. This script
validates all inputs, embeds the complete profile registry beside font records,
and writes only ``data/fonts-v2.json``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import validate_v2

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schemas" / "fpvfonts-v2.schema.json"
PROFILES_PATH = ROOT / "data" / "profiles.json"
FONTS_PATH = ROOT / "data" / "font-records-v2.json"
OUTPUT_PATH = ROOT / "data" / "fonts-v2.json"


class V2BuildError(Exception):
    """Raised when v2 index inputs are invalid or output is unsafe."""


def _read_json(path: Path, root: Path, label: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise V2BuildError(f"{label}: file not found at {path}.") from None
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise V2BuildError(f"{label}: invalid JSON: {exc}.") from None


def build_index(root: Path = ROOT) -> dict:
    """Read and validate all v2 inputs, then return the browser data contract."""
    schema = _read_json(root / "schemas" / "fpvfonts-v2.schema.json", root, "schema")
    profiles = _read_json(root / "data" / "profiles.json", root, "profiles")
    font_document = _read_json(root / "data" / "font-records-v2.json", root, "font records")
    errors = validate_v2.validate_v2_documents(root, schema, profiles, font_document)
    if errors:
        raise V2BuildError("v2 inputs are invalid:\n" + "\n".join(f"- {error}" for error in errors))

    index = compose_index(profiles, font_document)
    index_errors = validate_v2._validate_against_schema(index, schema, schema, "data/fonts-v2.json")
    if index_errors:
        raise V2BuildError("generated v2 index is invalid:\n" + "\n".join(f"- {error}" for error in index_errors))
    return index


def compose_index(profiles: dict, font_document: dict) -> dict:
    """Assemble the public payload without deriving or rewriting record data."""
    index = {
        "schemaVersion": 2,
        "profiles": profiles,
        "fonts": font_document["fonts"],
    }
    return index


def _serialized(index: dict) -> bytes:
    return (json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _ensure_safe_output(root: Path, output: Path, index: dict) -> Path:
    resolved_root = root.resolve()
    resolved_output = output.resolve(strict=False)
    try:
        resolved_output.relative_to(resolved_root)
    except ValueError:
        raise V2BuildError(f"refusing to write output outside the Core worktree: {output}.") from None

    expected_output = (resolved_root / "data" / "fonts-v2.json").resolve(strict=False)
    if resolved_output != expected_output:
        raise V2BuildError(f"refusing to write noncanonical output path {output}; v2 output is data/fonts-v2.json.")

    protected: set[Path] = {
        resolved_root / "data" / "fonts.json",
        resolved_root / "data" / "profiles.json",
        resolved_root / "data" / "font-records-v2.json",
        resolved_root / "data" / "v2-migration-proposal.json",
        resolved_root / "data" / "v2-migration-report.json",
        resolved_root / "schemas" / "fpvfonts-v2.schema.json",
    }
    for license_record in index["profiles"]["licenses"]:
        protected.add(resolved_root / license_record["licenseTextPath"])
    for font in index["fonts"]:
        protected.add(resolved_root / font["legacyMetadata"]["metadataPath"])
        for artifact in font["artifacts"]:
            if artifact["availability"] == "local":
                protected.add(resolved_root / artifact["path"])
        for preview in font["previews"]:
            protected.add(resolved_root / preview["path"])
        for license_ref in font["licenseRefs"]:
            protected.add(resolved_root / license_ref["licenseTextPath"])
    if resolved_output in {path.resolve(strict=False) for path in protected}:
        raise V2BuildError(f"refusing to overwrite source, legacy output, preview or licence file: {output}.")
    return resolved_output


def build(root: Path = ROOT, output: Path | None = None, check: bool = False) -> bool:
    """Write the index, or return whether the checked-in index is current."""
    index = build_index(root)
    destination = _ensure_safe_output(root, output or (root / "data" / "fonts-v2.json"), index)
    expected = _serialized(index)
    if check:
        try:
            current = destination.read_bytes()
        except FileNotFoundError:
            raise V2BuildError(f"{destination.relative_to(root.resolve())}: generated v2 index is missing; run scripts/build_v2_index.py.") from None
        if current != expected:
            raise V2BuildError(f"{destination.relative_to(root.resolve())}: generated v2 index is stale; run scripts/build_v2_index.py.")
        return True
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(expected)
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate and build the deterministic frontend v2 index.")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, help="output path (defaults to data/fonts-v2.json inside --root)")
    parser.add_argument("--check", action="store_true", help="fail if data/fonts-v2.json is missing or stale")
    args = parser.parse_args(argv)
    try:
        output = args.output
        if output is not None and not output.is_absolute():
            output = args.root / output
        build(args.root, output, args.check)
    except (V2BuildError, validate_v2.V2ValidationError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    action = "checked" if args.check else "generated"
    print(f"v2 frontend index {action}: {args.output or args.root / 'data' / 'fonts-v2.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
