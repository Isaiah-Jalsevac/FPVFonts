"""Validate FPVFonts v2 documents and their cross-document semantics.

The standard-library validator below implements every assertion keyword used
by the checked-in Draft 2020-12 schema. If ``jsonschema`` is installed, its
metaschema checker also verifies the schema definition itself.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schemas" / "fpvfonts-v2.schema.json"
PROFILES_PATH = ROOT / "data" / "profiles.json"
FONTS_PATH = ROOT / "data" / "font-records-v2.json"

VERIFICATION_RANK = {
    "unverified": 0,
    "documented": 1,
    "format-verified": 2,
    "hardware-tested": 3,
}
SUPPORTED_SCHEMA_KEYS = {
    "$schema", "$id", "$defs", "$ref", "title", "description", "oneOf",
    "type", "additionalProperties", "required", "properties", "items",
    "minLength", "maxLength", "pattern", "enum", "const", "minItems",
    "maxItems", "uniqueItems", "minimum", "maximum",
}


class V2ValidationError(Exception):
    """Raised when a v2 database document is invalid."""


def _json_pointer(document: dict, ref: str) -> Any:
    if not ref.startswith("#/"):
        raise V2ValidationError(f"schema.$ref: only local JSON references are supported ({ref!r}).")
    value: Any = document
    for component in ref[2:].split("/"):
        component = component.replace("~1", "/").replace("~0", "~")
        if not isinstance(value, dict) or component not in value:
            raise V2ValidationError(f"schema.$ref: unresolved reference {ref!r}.")
        value = value[component]
    return value


def _is_type(value: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return (isinstance(value, (int, float)) and not isinstance(value, bool))
    if expected == "null":
        return value is None
    raise V2ValidationError(f"schema.type: unsupported JSON type {expected!r}.")


def _json_equal(left: Any, right: Any) -> bool:
    """JSON Schema equality: booleans stay distinct from numbers."""
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left is right
    if left is None or right is None:
        return left is None and right is None
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return left == right
    if isinstance(left, str) or isinstance(right, str):
        return isinstance(left, str) and isinstance(right, str) and left == right
    if isinstance(left, list) or isinstance(right, list):
        return (
            isinstance(left, list) and isinstance(right, list)
            and len(left) == len(right)
            and all(_json_equal(a, b) for a, b in zip(left, right))
        )
    if isinstance(left, dict) or isinstance(right, dict):
        return (
            isinstance(left, dict) and isinstance(right, dict)
            and left.keys() == right.keys()
            and all(_json_equal(left[key], right[key]) for key in left)
        )
    return False


def _schema_definition_errors(schema: Any, document: dict, where: str = "schema") -> list[str]:
    errors: list[str] = []
    if not isinstance(schema, dict):
        return [f"{where}: schema definition must be an object."]
    unsupported = sorted(set(schema) - SUPPORTED_SCHEMA_KEYS)
    if unsupported:
        errors.append(f"{where}: unsupported schema keyword(s): {', '.join(unsupported)}.")
    for key in ("$schema", "$id", "title", "description"):
        if key in schema and not isinstance(schema[key], str):
            errors.append(f"{where}.{key}: expected a string.")
    if "$ref" in schema:
        if not isinstance(schema["$ref"], str):
            errors.append(f"{where}.$ref: expected a string.")
        else:
            try:
                _json_pointer(document, schema["$ref"])
            except V2ValidationError as exc:
                errors.append(str(exc))
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        legal = {"object", "array", "string", "boolean", "integer", "number", "null"}
        if not types or any(item not in legal for item in types) or len(set(types)) != len(types):
            errors.append(f"{where}.type: invalid JSON type declaration.")
    if "pattern" in schema:
        if not isinstance(schema["pattern"], str):
            errors.append(f"{where}.pattern: expected a string.")
        else:
            try:
                re.compile(schema["pattern"])
            except re.error as exc:
                errors.append(f"{where}.pattern: invalid regular expression: {exc}.")
    if "required" in schema:
        if not isinstance(schema["required"], list) or any(not isinstance(item, str) for item in schema["required"]):
            errors.append(f"{where}.required: expected an array of strings.")
        elif len(set(schema["required"])) != len(schema["required"]):
            errors.append(f"{where}.required: duplicate property name.")
    if "properties" in schema:
        if not isinstance(schema["properties"], dict):
            errors.append(f"{where}.properties: expected an object.")
        else:
            for name, child in schema["properties"].items():
                errors.extend(_schema_definition_errors(child, document, f"{where}.properties.{name}"))
    if "additionalProperties" in schema:
        additional = schema["additionalProperties"]
        if not isinstance(additional, bool):
            errors.extend(_schema_definition_errors(additional, document, f"{where}.additionalProperties"))
    if "items" in schema:
        errors.extend(_schema_definition_errors(schema["items"], document, f"{where}.items"))
    if "oneOf" in schema:
        if not isinstance(schema["oneOf"], list) or not schema["oneOf"]:
            errors.append(f"{where}.oneOf: expected a non-empty schema array.")
        else:
            for index, child in enumerate(schema["oneOf"]):
                errors.extend(_schema_definition_errors(child, document, f"{where}.oneOf[{index}]"))
    if "$defs" in schema:
        if not isinstance(schema["$defs"], dict):
            errors.append(f"{where}.$defs: expected an object.")
        else:
            for name, child in schema["$defs"].items():
                errors.extend(_schema_definition_errors(child, document, f"{where}.$defs.{name}"))
    for key in ("minLength", "maxLength", "minItems", "maxItems", "minimum", "maximum"):
        if key in schema:
            value = schema[key]
            if (not isinstance(value, (int, float)) or isinstance(value, bool)
                    or (key in ("minLength", "maxLength", "minItems", "maxItems") and (not isinstance(value, int) or value < 0))
                    or (isinstance(value, float) and not math.isfinite(value))):
                errors.append(f"{where}.{key}: expected a valid non-negative integer or finite number.")
    if "enum" in schema:
        if not isinstance(schema["enum"], list) or not schema["enum"]:
            errors.append(f"{where}.enum: expected a non-empty array.")
        elif any(_json_equal(schema["enum"][left], schema["enum"][right])
                 for left in range(len(schema["enum"]))
                 for right in range(left + 1, len(schema["enum"]))):
            errors.append(f"{where}.enum: values must be unique.")
    if "uniqueItems" in schema and not isinstance(schema["uniqueItems"], bool):
        errors.append(f"{where}.uniqueItems: expected a boolean.")
    if isinstance(schema.get("minimum"), (int, float)) and isinstance(schema.get("maximum"), (int, float)) and schema["minimum"] > schema["maximum"]:
        errors.append(f"{where}: minimum cannot exceed maximum.")
    if isinstance(schema.get("minLength"), int) and isinstance(schema.get("maxLength"), int) and schema["minLength"] > schema["maxLength"]:
        errors.append(f"{where}: minLength cannot exceed maxLength.")
    if isinstance(schema.get("minItems"), int) and isinstance(schema.get("maxItems"), int) and schema["minItems"] > schema["maxItems"]:
        errors.append(f"{where}: minItems cannot exceed maxItems.")
    return errors


def validate_schema_definition(schema: dict) -> list[str]:
    if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
        return ["schema.$schema: expected the JSON Schema Draft 2020-12 URI."]
    errors = _schema_definition_errors(schema, schema)
    try:
        import jsonschema  # type: ignore[import-not-found]
    except ImportError:
        return errors
    try:
        jsonschema.Draft202012Validator.check_schema(schema)
    except jsonschema.exceptions.SchemaError as exc:
        errors.append(f"schema: Draft 2020-12 metaschema validation failed: {exc.message}.")
    return errors


def _validate_against_schema(instance: Any, schema: dict, root_schema: dict, where: str) -> list[str]:
    errors: list[str] = []
    if "$ref" in schema:
        target = _json_pointer(root_schema, schema["$ref"])
        errors.extend(_validate_against_schema(instance, target, root_schema, where))
        siblings = {key: value for key, value in schema.items() if key != "$ref"}
        if siblings:
            errors.extend(_validate_against_schema(instance, siblings, root_schema, where))
        return errors

    if "oneOf" in schema:
        matching = 0
        branch_errors = []
        for branch in schema["oneOf"]:
            found = _validate_against_schema(instance, branch, root_schema, where)
            if not found:
                matching += 1
            else:
                branch_errors.append(found)
        if matching != 1:
            errors.append(f"{where}: expected to match exactly one schema variant; matched {matching}.")
            if matching == 0 and branch_errors:
                # Surface a useful leaf issue from the closest branch.
                shortest = min(branch_errors, key=len)
                errors.extend(shortest[:2])
        return errors

    if "type" in schema:
        allowed_types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_is_type(instance, kind) for kind in allowed_types):
            return [f"{where}: expected type {' or '.join(allowed_types)}."]

    if "const" in schema and not _json_equal(instance, schema["const"]):
        errors.append(f"{where}: expected constant {schema['const']!r}.")
    if "enum" in schema and not any(_json_equal(instance, item) for item in schema["enum"]):
        errors.append(f"{where}: expected one of {schema['enum']!r}.")

    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{where}.{key}: required field is missing.")
        properties = schema.get("properties", {})
        for key, value in instance.items():
            if key in properties:
                errors.extend(_validate_against_schema(value, properties[key], root_schema, f"{where}.{key}"))
            elif schema.get("additionalProperties") is False:
                errors.append(f"{where}.{key}: unknown field.")
            elif isinstance(schema.get("additionalProperties"), dict):
                errors.extend(_validate_against_schema(value, schema["additionalProperties"], root_schema, f"{where}.{key}"))

    if isinstance(instance, list):
        if len(instance) < schema.get("minItems", 0):
            errors.append(f"{where}: expected at least {schema['minItems']} item(s), found {len(instance)}.")
        if len(instance) > schema.get("maxItems", float("inf")):
            errors.append(f"{where}: expected at most {schema['maxItems']} item(s), found {len(instance)}.")
        if schema.get("uniqueItems") and any(
            _json_equal(instance[left], instance[right])
            for left in range(len(instance))
            for right in range(left + 1, len(instance))
        ):
            errors.append(f"{where}: duplicate array items are not allowed.")
        if "items" in schema:
            for index, item in enumerate(instance):
                errors.extend(_validate_against_schema(item, schema["items"], root_schema, f"{where}[{index}]"))

    if isinstance(instance, str):
        if len(instance) < schema.get("minLength", 0):
            errors.append(f"{where}: string is shorter than {schema['minLength']} characters.")
        if len(instance) > schema.get("maxLength", float("inf")):
            errors.append(f"{where}: string is longer than {schema['maxLength']} characters.")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{where}: value {instance!r} does not match {schema['pattern']!r}.")

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if instance < schema.get("minimum", float("-inf")):
            errors.append(f"{where}: value must be at least {schema['minimum']}.")
        if instance > schema.get("maximum", float("inf")):
            errors.append(f"{where}: value must be at most {schema['maximum']}.")
    return errors


def _load_json(path: Path, root: Path, label: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise V2ValidationError(f"{path.relative_to(root)}: file not found.") from None
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise V2ValidationError(f"{path.relative_to(root)}: invalid JSON: {exc}.") from None


def _unique_records(records: list[dict], label: str) -> dict[str, dict]:
    result: dict[str, dict] = {}
    for index, record in enumerate(records):
        record_id = record["id"]
        if record_id in result:
            raise V2ValidationError(f"{label}[{index}].id: duplicate id {record_id!r}.")
        result[record_id] = record
    return result


def _safe_repo_path(root: Path, raw_path: str, where: str) -> Path:
    path = Path(raw_path)
    if path.is_absolute() or any(part in ("", ".", "..") for part in raw_path.split("/")):
        raise V2ValidationError(f"{where}: path must be normalized and repository-relative: {raw_path!r}.")
    resolved_root = root.resolve()
    resolved = (resolved_root / path).resolve(strict=False)
    try:
        resolved.relative_to(resolved_root)
    except ValueError:
        raise V2ValidationError(f"{where}: path resolves outside the repository: {raw_path!r}.") from None
    return resolved


def _filename_matches(filename: str, rule: dict) -> bool:
    kind = rule["kind"]
    if kind == "unknown":
        return False
    if kind == "exact":
        compare = filename if rule["caseSensitive"] else filename.casefold()
        allowed = rule["exactNames"] if rule["caseSensitive"] else [name.casefold() for name in rule["exactNames"]]
        return compare in allowed
    flags = 0 if rule["caseSensitive"] else re.IGNORECASE
    return bool(rule["pattern"] and re.fullmatch(rule["pattern"], filename, flags=flags))


def validate_v2_documents(root: Path, schema: dict, registry: dict, font_document: dict) -> list[str]:
    errors = validate_schema_definition(schema)
    if errors:
        return errors
    for label, document in (("data/profiles.json", registry), ("data/font-records-v2.json", font_document)):
        errors.extend(_validate_against_schema(document, schema, schema, label))
    if errors:
        return errors

    collections = {
        "firmware": _unique_records(registry["firmwareProfiles"], "firmwareProfiles"),
        "display": _unique_records(registry["displayProfiles"], "displayProfiles"),
        "receiver": _unique_records(registry["receiverProfiles"], "receiverProfiles"),
        "format": _unique_records(registry["formatProfiles"], "formatProfiles"),
        "glyph map": _unique_records(registry["glyphMaps"], "glyphMaps"),
        "compatibility": _unique_records(registry["compatibilityProfiles"], "compatibilityProfiles"),
        "conversion": _unique_records(registry["conversionRules"], "conversionRules"),
        "license": _unique_records(registry["licenses"], "licenses"),
        "font": _unique_records(font_document["fonts"], "fonts"),
    }
    firmware = collections["firmware"]
    displays = collections["display"]
    receivers = collections["receiver"]
    formats = collections["format"]
    glyph_maps = collections["glyph map"]
    compatibilities = collections["compatibility"]
    conversions = collections["conversion"]
    licenses = collections["license"]
    fonts = collections["font"]

    def ref(record_where: str, field: str, value: str, target: dict[str, dict]) -> dict:
        if value not in target:
            raise V2ValidationError(f"{record_where}.{field}: unknown reference {value!r}.")
        return target[value]

    # The registry declares both sides of each supported relationship. Keep
    # these symmetric so a profile cannot claim a route that another omits.
    try:
        for gid, item in glyph_maps.items():
            if item["codeRange"] != [0, 255]:
                raise V2ValidationError(f"glyphMaps[{gid}].codeRange: v2 glyph maps must cover byte codes 0 through 255.")
            mapping = item["codeToGlyphIndex"]
            if mapping is not None and sorted(mapping) != list(range(256)):
                raise V2ValidationError(f"glyphMaps[{gid}].codeToGlyphIndex: expected a permutation of glyph indices 0 through 255.")
            if item["orderingState"] == "verified" and mapping is None:
                raise V2ValidationError(f"glyphMaps[{gid}].orderingState: verified ordering requires a concrete code-to-glyph mapping.")
            if item["semanticMappingState"] == "verified" and (mapping is None or item["orderingState"] != "verified"):
                raise V2ValidationError(f"glyphMaps[{gid}].semanticMappingState: verified semantics require a concrete, verified ordering.")

        for rid, item in receivers.items():
            rule = item["filenameRule"]
            kind = rule["kind"]
            pattern = rule["pattern"]
            names = rule["exactNames"]
            if kind == "regex":
                if not pattern or names:
                    raise V2ValidationError(f"receiverProfiles[{rid}].filenameRule: regex rules require a pattern and no exactNames.")
                try:
                    re.compile(pattern)
                except re.error as exc:
                    raise V2ValidationError(f"receiverProfiles[{rid}].filenameRule.pattern: invalid regular expression: {exc}.") from None
            elif kind == "exact":
                if pattern is not None or not names:
                    raise V2ValidationError(f"receiverProfiles[{rid}].filenameRule: exact rules require exactNames and a null pattern.")
                if any(Path(name).name != name for name in names):
                    raise V2ValidationError(f"receiverProfiles[{rid}].filenameRule.exactNames: values must be filenames without directories.")
            elif pattern is not None or names:
                raise V2ValidationError(f"receiverProfiles[{rid}].filenameRule: unknown rules cannot constrain pattern or exactNames.")

        for fid, item in firmware.items():
            for did in item["displayProfileIds"]:
                display = ref(f"firmwareProfiles[{fid}]", "displayProfileIds", did, displays)
                if fid not in display["firmwareProfileIds"]:
                    raise V2ValidationError(f"displayProfiles[{did}].firmwareProfileIds: missing reciprocal {fid!r} reference.")
            for rid in item["receiverProfileIds"]:
                receiver = ref(f"firmwareProfiles[{fid}]", "receiverProfileIds", rid, receivers)
                if fid not in receiver["firmwareProfileIds"]:
                    raise V2ValidationError(f"receiverProfiles[{rid}].firmwareProfileIds: missing reciprocal {fid!r} reference.")
        for did, item in displays.items():
            for fid in item["firmwareProfileIds"]:
                ref(f"displayProfiles[{did}]", "firmwareProfileIds", fid, firmware)
                if did not in firmware[fid]["displayProfileIds"]:
                    raise V2ValidationError(f"firmwareProfiles[{fid}].displayProfileIds: missing reciprocal {did!r} reference.")
            for fmt in item["formatProfileIds"]:
                ref(f"displayProfiles[{did}]", "formatProfileIds", fmt, formats)
            for gid in item["glyphMapIds"]:
                ref(f"displayProfiles[{did}]", "glyphMapIds", gid, glyph_maps)
        for rid, item in receivers.items():
            for fid in item["firmwareProfileIds"]:
                ref(f"receiverProfiles[{rid}]", "firmwareProfileIds", fid, firmware)
                if rid not in firmware[fid]["receiverProfileIds"]:
                    raise V2ValidationError(f"firmwareProfiles[{fid}].receiverProfileIds: missing reciprocal {rid!r} reference.")
            for did in item["displayProfileIds"]:
                ref(f"receiverProfiles[{rid}]", "displayProfileIds", did, displays)
            for fmt in item["formatProfileIds"]:
                ref(f"receiverProfiles[{rid}]", "formatProfileIds", fmt, formats)

        for cid, item in compatibilities.items():
            fid = item["firmwareProfileId"]
            did = item["displayProfileId"]
            ref(f"compatibilityProfiles[{cid}]", "firmwareProfileId", fid, firmware)
            display = ref(f"compatibilityProfiles[{cid}]", "displayProfileId", did, displays)
            if did not in firmware[fid]["displayProfileIds"]:
                raise V2ValidationError(f"compatibilityProfiles[{cid}].displayProfileId: {did!r} is not supported by firmware {fid!r}.")
            glyph_id = item["glyphMapId"]
            ref(f"compatibilityProfiles[{cid}]", "glyphMapId", glyph_id, glyph_maps)
            if glyph_id not in display["glyphMapIds"]:
                raise V2ValidationError(f"compatibilityProfiles[{cid}].glyphMapId: map {glyph_id!r} is not declared by display {did!r}.")
            for fmt in item["formatProfileIds"]:
                ref(f"compatibilityProfiles[{cid}]", "formatProfileIds", fmt, formats)
                if fmt not in display["formatProfileIds"]:
                    raise V2ValidationError(f"compatibilityProfiles[{cid}].formatProfileIds: format {fmt!r} is not declared by display {did!r}.")
            for rid in item["receiverProfileIds"]:
                receiver = ref(f"compatibilityProfiles[{cid}]", "receiverProfileIds", rid, receivers)
                if rid not in firmware[fid]["receiverProfileIds"] or did not in receiver["displayProfileIds"]:
                    raise V2ValidationError(f"compatibilityProfiles[{cid}].receiverProfileIds: receiver {rid!r} is inconsistent with firmware/display pair.")
                if not set(item["formatProfileIds"]).issubset(set(receiver["formatProfileIds"])):
                    raise V2ValidationError(f"compatibilityProfiles[{cid}].receiverProfileIds: receiver {rid!r} does not accept every compatibility format.")
            if item["enabled"]:
                if item["status"] != "active" or item["verificationLevel"] == "unverified":
                    raise V2ValidationError(f"compatibilityProfiles[{cid}].enabled: enabled compatibility requires active status and verification evidence.")
                if display["status"] != "active" or glyph_maps[glyph_id]["orderingState"] != "verified":
                    raise V2ValidationError(f"compatibilityProfiles[{cid}].enabled: display and glyph ordering must be active and verified.")
                if any(not formats[fmt]["status"] == "active" for fmt in item["formatProfileIds"]):
                    raise V2ValidationError(f"compatibilityProfiles[{cid}].enabled: every format profile must be active.")
                if any(not receivers[rid]["enabled"] for rid in item["receiverProfileIds"]):
                    raise V2ValidationError(f"compatibilityProfiles[{cid}].enabled: every receiver profile must be enabled.")

        for rule_id, item in conversions.items():
            for source_id in item["sourceFormatProfileIds"]:
                ref(f"conversionRules[{rule_id}]", "sourceFormatProfileIds", source_id, formats)
            ref(f"conversionRules[{rule_id}]", "targetFormatProfileId", item["targetFormatProfileId"], formats)
            if item["enabled"]:
                if VERIFICATION_RANK[item["verificationLevel"]] < VERIFICATION_RANK[item["requiredVerificationLevel"]]:
                    raise V2ValidationError(f"conversionRules[{rule_id}].verificationLevel: enabled rule is below its required verification level.")
                if item["implementationState"] != "reviewed":
                    raise V2ValidationError(f"conversionRules[{rule_id}].implementationState: enabled rule requires reviewed implementation evidence.")
                target = formats[item["targetFormatProfileId"]]
                if target["status"] != "active":
                    raise V2ValidationError(f"conversionRules[{rule_id}].targetFormatProfileId: enabled rule requires an active target format.")
                for source_id in item["sourceFormatProfileIds"]:
                    if formats[source_id]["status"] != "active":
                        raise V2ValidationError(f"conversionRules[{rule_id}].sourceFormatProfileIds: enabled rule requires active source formats.")

        source_paths: dict[Path, str] = {}
        artifact_paths: dict[Path, str] = {}
        font_artifacts: dict[str, dict[str, dict]] = {}
        for font_id, font in fonts.items():
            for artifact in font["artifacts"]:
                if artifact["role"] != "source" or artifact["availability"] != "local":
                    continue
                source_path = _safe_repo_path(
                    root,
                    artifact["path"],
                    f"fonts[{font_id}].artifacts[{artifact['id']}].path",
                )
                if source_path in source_paths:
                    raise V2ValidationError(
                        f"fonts[{font_id}].artifacts[{artifact['id']}].path: duplicate source artifact path {artifact['path']!r}."
                    )
                source_paths[source_path] = f"{font_id}/{artifact['id']}"

        for font_id, font in fonts.items():
            for firmware_id in font["firmwareProfileIds"]:
                ref(f"fonts[{font_id}]", "firmwareProfileIds", firmware_id, firmware)
            source = font["source"]
            if source["commit"] is not None and source["commit"] not in source["url"]:
                raise V2ValidationError(f"fonts[{font_id}].source.commit: pinned commit is not present in source.url.")
            for compatibility_id in font["compatibilityProfileIds"]:
                compatibility = ref(f"fonts[{font_id}]", "compatibilityProfileIds", compatibility_id, compatibilities)
                if compatibility["firmwareProfileId"] not in font["firmwareProfileIds"]:
                    raise V2ValidationError(f"fonts[{font_id}].compatibilityProfileIds: profile {compatibility_id!r} targets another firmware.")
                if not compatibility["enabled"] or compatibility["status"] != "active" or compatibility["verificationLevel"] == "unverified":
                    raise V2ValidationError(f"fonts[{font_id}].compatibilityProfileIds: profile {compatibility_id!r} is not an enabled, verified compatibility claim.")
            parts = set()
            font_license_ids = set()
            for index, license_ref in enumerate(font["licenseRefs"]):
                license_id = license_ref["licenseId"]
                lic = ref(f"fonts[{font_id}].licenseRefs[{index}]", "licenseId", license_id, licenses)
                if license_ref["part"] in parts:
                    raise V2ValidationError(f"fonts[{font_id}].licenseRefs[{index}].part: duplicate licence part {license_ref['part']!r}.")
                parts.add(license_ref["part"])
                font_license_ids.add(license_id)
                evidence_path = _safe_repo_path(
                    root,
                    license_ref["licenseTextPath"],
                    f"fonts[{font_id}].licenseRefs[{index}].licenseTextPath",
                )
                if not evidence_path.is_file():
                    raise V2ValidationError(f"fonts[{font_id}].licenseRefs[{index}].licenseTextPath: licence text not found at {license_ref['licenseTextPath']!r}.")
                text_path = _safe_repo_path(root, lic["licenseTextPath"], f"licenses[{license_id}].licenseTextPath")
                if not text_path.is_file():
                    raise V2ValidationError(f"licenses[{license_id}].licenseTextPath: licence text not found at {lic['licenseTextPath']!r}.")
                if license_ref["licenseTextPath"] != lic["licenseTextPath"]:
                    raise V2ValidationError(f"fonts[{font_id}].licenseRefs[{index}].licenseTextPath: does not match registry record {license_id!r}.")
            if "whole" in parts and len(parts) > 1:
                raise V2ValidationError(f"fonts[{font_id}].licenseRefs: 'whole' cannot be combined with other licence parts.")

            artifacts = _unique_records(font["artifacts"], f"fonts[{font_id}].artifacts")
            font_artifacts[font_id] = artifacts
            for artifact_id, artifact in artifacts.items():
                fmt = ref(f"fonts[{font_id}].artifacts[{artifact_id}]", "formatProfileId", artifact["formatProfileId"], formats)
                if artifact["glyphMapId"] is not None:
                    ref(f"fonts[{font_id}].artifacts[{artifact_id}]", "glyphMapId", artifact["glyphMapId"], glyph_maps)
                for license_id in artifact["licenseIds"]:
                    ref(f"fonts[{font_id}].artifacts[{artifact_id}]", "licenseIds", license_id, licenses)
                    if license_id not in font_license_ids:
                        raise V2ValidationError(f"fonts[{font_id}].artifacts[{artifact_id}].licenseIds: {license_id!r} is not listed on its font.")
                where = f"fonts[{font_id}].artifacts[{artifact_id}]"
                resolved_path = None
                if artifact["availability"] == "local":
                    if artifact["path"] is None or artifact["externalUrl"] is not None or artifact["externalLabel"] is not None:
                        raise V2ValidationError(f"{where}.availability: local artifacts require path and null externalUrl/externalLabel.")
                    resolved_path = _safe_repo_path(root, artifact["path"], f"{where}.path")
                    if artifact["role"] == "generated" and resolved_path in source_paths:
                        raise V2ValidationError(f"{where}.path: generated output would overwrite source artifact {source_paths[resolved_path]!r}.")
                    if resolved_path in artifact_paths:
                        raise V2ValidationError(f"{where}.path: duplicate artifact path {artifact['path']!r}.")
                    artifact_paths[resolved_path] = f"{font_id}/{artifact_id}"
                else:
                    if artifact["path"] is not None or not artifact["externalUrl"] or not artifact["externalLabel"]:
                        raise V2ValidationError(f"{where}.availability: external artifacts require null path, externalUrl and externalLabel.")
                    if artifact["role"] != "source":
                        raise V2ValidationError(f"{where}.role: external generated artifacts are not supported.")
                if artifact["role"] == "source":
                    if artifact["derivedFromArtifactId"] is not None or artifact["conversionRuleId"] is not None:
                        raise V2ValidationError(f"{where}: source artifact cannot have generated provenance references.")
                    if artifact["availability"] == "local":
                        if not resolved_path.is_file():
                            raise V2ValidationError(f"{where}.path: source file not found: {artifact['path']!r}.")
                        if artifact["bytes"] is not None and resolved_path.stat().st_size != artifact["bytes"]:
                            raise V2ValidationError(f"{where}.bytes: source size does not match {artifact['path']!r}.")
                        if artifact["sha256"] is not None:
                            digest = hashlib.sha256(resolved_path.read_bytes()).hexdigest()
                            if digest != artifact["sha256"]:
                                raise V2ValidationError(f"{where}.sha256: source checksum does not match {artifact['path']!r}.")
                else:
                    if artifact["availability"] != "local":
                        raise V2ValidationError(f"{where}.availability: generated artifacts must be local.")
                    if resolved_path in source_paths:
                        raise V2ValidationError(f"{where}.path: generated output would overwrite source artifact {source_paths[resolved_path]!r}.")
                    if artifact["derivedFromArtifactId"] not in artifacts:
                        raise V2ValidationError(f"{where}.derivedFromArtifactId: source artifact reference is missing.")
                    source_artifact = artifacts[artifact["derivedFromArtifactId"]]
                    if source_artifact["role"] != "source":
                        raise V2ValidationError(f"{where}.derivedFromArtifactId: generated artifacts must derive from a source artifact.")
                    if artifact["conversionRuleId"] not in conversions:
                        raise V2ValidationError(f"{where}.conversionRuleId: unknown conversion rule.")
                    rule = conversions[artifact["conversionRuleId"]]
                    if artifact["formatProfileId"] != rule["targetFormatProfileId"]:
                        raise V2ValidationError(f"{where}.formatProfileId: generated format does not match conversion rule {rule['id']!r} target.")
                    if source_artifact["formatProfileId"] not in rule["sourceFormatProfileIds"]:
                        raise V2ValidationError(f"{where}.derivedFromArtifactId: source format is not accepted by conversion rule {rule['id']!r}.")
                    _check_publication(font_id, artifact_id, font["publicationReview"], artifact["licenseIds"], licenses)
                if artifact["published"]:
                    _check_publication(font_id, artifact_id, font["publicationReview"], artifact["licenseIds"], licenses)
                    if artifact["availability"] == "local" and not resolved_path.is_file():
                        raise V2ValidationError(f"{where}.published: local published artifact file does not exist.")

            previews_seen = set()
            for index, preview in enumerate(font["previews"]):
                if preview["id"] in previews_seen:
                    raise V2ValidationError(f"fonts[{font_id}].previews[{index}].id: duplicate preview id {preview['id']!r}.")
                previews_seen.add(preview["id"])
                where = f"fonts[{font_id}].previews[{index}]"
                if preview["fontId"] != font_id:
                    raise V2ValidationError(f"{where}.fontId: preview belongs to {preview['fontId']!r}, not this font.")
                preview_artifacts = []
                for artifact_id in preview["artifactIds"]:
                    preview_artifacts.append(ref(where, "artifactIds", artifact_id, artifacts))
                claimed_displays = set()
                for compatibility_id in preview["compatibilityProfileIds"]:
                    compatibility = ref(where, "compatibilityProfileIds", compatibility_id, compatibilities)
                    if compatibility_id not in font["compatibilityProfileIds"]:
                        raise V2ValidationError(f"{where}.compatibilityProfileIds: profile {compatibility_id!r} is not claimed by the font.")
                    if not any(
                        artifact["formatProfileId"] in compatibility["formatProfileIds"]
                        and artifact["glyphMapId"] == compatibility["glyphMapId"]
                        for artifact in preview_artifacts
                    ):
                        raise V2ValidationError(f"{where}.compatibilityProfileIds: profile {compatibility_id!r} does not match any associated artifact.")
                    claimed_displays.add(compatibility["displayProfileId"])
                for display_id in preview["displayProfileIds"]:
                    ref(where, "displayProfileIds", display_id, displays)
                if set(preview["displayProfileIds"]) != claimed_displays:
                    raise V2ValidationError(f"{where}.displayProfileIds: must exactly match the displays of the explicitly associated compatibility profiles.")
                preview_path = _safe_repo_path(root, preview["path"], f"{where}.path")
                if not preview_path.is_file():
                    raise V2ValidationError(f"fonts[{font_id}].previews[{index}].path: preview file not found: {preview['path']!r}.")

        # Check all generated path collisions after the complete source set is known.
        for font_id, artifacts in font_artifacts.items():
            for artifact_id, artifact in artifacts.items():
                if artifact["role"] == "generated":
                    path = _safe_repo_path(root, artifact["path"], f"fonts[{font_id}].artifacts[{artifact_id}].path")
                    if path in source_paths:
                        raise V2ValidationError(f"fonts[{font_id}].artifacts[{artifact_id}].path: generated output would overwrite source artifact {source_paths[path]!r}.")

        for font_id, font in fonts.items():
            artifacts = font_artifacts[font_id]
            for compatibility_id in font["compatibilityProfileIds"]:
                compatibility = compatibilities[compatibility_id]
                if not any(
                    artifact["glyphMapId"] == compatibility["glyphMapId"]
                    and artifact["formatProfileId"] in compatibility["formatProfileIds"]
                    for artifact in artifacts.values()
                ):
                    raise V2ValidationError(f"fonts[{font_id}].compatibilityProfileIds: profile {compatibility_id!r} has no font artifact with its declared format and glyph map.")
            variants = _unique_records(font["variants"], f"fonts[{font_id}].variants")
            for variant_id, variant in variants.items():
                where = f"fonts[{font_id}].variants[{variant_id}]"
                output = ref(where, "outputArtifactId", variant["outputArtifactId"], artifacts)
                rule = ref(where, "conversionRuleId", variant["conversionRuleId"], conversions)
                compatibility = ref(where, "compatibilityProfileId", variant["compatibilityProfileId"], compatibilities)
                receiver = ref(where, "receiverProfileId", variant["receiverProfileId"], receivers)
                if compatibility["id"] not in font["compatibilityProfileIds"]:
                    raise V2ValidationError(f"{where}.compatibilityProfileId: profile is not claimed by this font.")
                if output["role"] != "generated":
                    raise V2ValidationError(f"{where}.outputArtifactId: variant output must reference a generated artifact.")
                if output["conversionRuleId"] != rule["id"]:
                    raise V2ValidationError(f"{where}.conversionRuleId: does not match the generated output artifact rule.")
                if output["formatProfileId"] != rule["targetFormatProfileId"]:
                    raise V2ValidationError(f"{where}.outputArtifactId: output format does not match its conversion target.")
                if output["formatProfileId"] not in compatibility["formatProfileIds"]:
                    raise V2ValidationError(f"{where}.compatibilityProfileId: compatibility profile does not support output format.")
                if output["glyphMapId"] != compatibility["glyphMapId"]:
                    raise V2ValidationError(f"{where}.outputArtifactId: output glyph map does not match compatibility profile.")
                if receiver["id"] not in compatibility["receiverProfileIds"]:
                    raise V2ValidationError(f"{where}.receiverProfileId: receiver is not part of the compatibility profile.")
                filename = Path(output["path"]).name
                if not _filename_matches(filename, receiver["filenameRule"]):
                    raise V2ValidationError(f"{where}.outputArtifactId: filename {filename!r} violates receiver profile {receiver['id']!r} naming rule.")
                if variant["enabled"] and not rule["enabled"]:
                    raise V2ValidationError(f"{where}.enabled: enabled variant references disabled conversion rule {rule['id']!r}.")
                if variant["enabled"] or variant["published"]:
                    _check_publication(font_id, variant_id, font["publicationReview"], output["licenseIds"], licenses)
                if variant["enabled"] and VERIFICATION_RANK[variant["verificationLevel"]] < VERIFICATION_RANK[rule["requiredVerificationLevel"]]:
                    raise V2ValidationError(f"{where}.verificationLevel: enabled variant is below required level {rule['requiredVerificationLevel']!r}.")
                if variant["enabled"] and (not compatibility["enabled"] or not receiver["enabled"]):
                    raise V2ValidationError(f"{where}.enabled: enabled variant requires enabled compatibility and receiver profiles.")
                if variant["published"]:
                    if not variant["enabled"] or not output["published"]:
                        raise V2ValidationError(f"{where}.published: published variant and output artifact must both be enabled/published.")
                    _check_redistribution(font_id, variant_id, output["licenseIds"], licenses)
    except V2ValidationError as exc:
        errors.append(str(exc))
    return errors


def _check_redistribution(font_id: str, record_id: str, license_ids: list[str], licenses: dict[str, dict]) -> None:
    for license_id in license_ids:
        license_record = licenses[license_id]
        redistribution = license_record["redistribution"]
        if redistribution["permission"] not in ("allowed", "allowed-with-conditions") or not redistribution["reviewed"]:
            raise V2ValidationError(
                f"fonts[{font_id}].{record_id}: cannot publish artifact; licence {license_id!r} lacks reviewed redistribution permission."
            )


def _check_publication(font_id: str, record_id: str, review: dict, license_ids: list[str], licenses: dict[str, dict]) -> None:
    if review["status"] != "cleared":
        raise V2ValidationError(
            f"fonts[{font_id}].{record_id}: publication is blocked while publicationReview.status is {review['status']!r}."
        )
    _check_redistribution(font_id, record_id, license_ids, licenses)


def validate_files(root: Path = ROOT, schema_path: Path = SCHEMA_PATH, profiles_path: Path = PROFILES_PATH, fonts_path: Path = FONTS_PATH) -> list[str]:
    schema = _load_json(schema_path, root, "schema")
    registry = _load_json(profiles_path, root, "profiles")
    font_document = _load_json(fonts_path, root, "fonts")
    return validate_v2_documents(root, schema, registry, font_document)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate FPVFonts v2 schemas, registry and proposed font records.")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--schema", type=Path, default=SCHEMA_PATH)
    parser.add_argument("--profiles", type=Path, default=PROFILES_PATH)
    parser.add_argument("--fonts", type=Path, default=FONTS_PATH)
    args = parser.parse_args(argv)
    try:
        errors = validate_files(args.root, args.schema, args.profiles, args.fonts)
    except V2ValidationError as exc:
        errors = [str(exc)]
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("FPVFonts v2 schema, profile registry and font records are valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
