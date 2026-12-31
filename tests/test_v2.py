import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import migrate_v2_dry_run  # noqa: E402
import validate_v2  # noqa: E402
import build_v2_index  # noqa: E402


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class V2ValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = load_json(ROOT / "schemas" / "fpvfonts-v2.schema.json")
        cls.registry = load_json(ROOT / "data" / "profiles.json")
        cls.fonts = load_json(ROOT / "data" / "font-records-v2.json")

    def validate(self, registry=None, fonts=None):
        return validate_v2.validate_v2_documents(
            ROOT,
            self.schema,
            copy.deepcopy(self.registry if registry is None else registry),
            copy.deepcopy(self.fonts if fonts is None else fonts),
        )

    def test_schema_definition_and_current_documents_are_valid(self):
        self.assertEqual(validate_v2.validate_schema_definition(self.schema), [])
        self.assertEqual(self.validate(), [])

    def test_stdlib_schema_validator_honors_ref_siblings_and_json_equality(self):
        schema = {"$ref": "#/$defs/value", "minimum": 2, "$defs": {"value": {"type": "integer"}}}
        self.assertEqual(validate_v2._validate_against_schema(1, schema, schema, "value"), ["value: value must be at least 2."])
        unique = {"type": "array", "uniqueItems": True}
        self.assertEqual(validate_v2._validate_against_schema([True, 1], unique, unique, "items"), [])
        self.assertTrue(validate_v2._validate_against_schema([1, 1.0], unique, unique, "items"))

    def test_invalid_font_record_reports_exact_field(self):
        fonts = copy.deepcopy(self.fonts)
        del fonts["fonts"][0]["name"]
        errors = self.validate(fonts=fonts)
        self.assertTrue(any("fonts[0].name" in error and "required field" in error for error in errors))

    def test_invalid_profile_reference_is_rejected(self):
        fonts = copy.deepcopy(self.fonts)
        fonts["fonts"][0]["firmwareProfileIds"] = ["firmware-does-not-exist"]
        errors = self.validate(fonts=fonts)
        self.assertTrue(any("firmwareProfileIds" in error and "unknown reference" in error for error in errors))

    def test_invalid_registry_reference_and_duplicate_profile_id_are_rejected(self):
        registry = copy.deepcopy(self.registry)
        registry["compatibilityProfiles"][0]["displayProfileId"] = "display-missing"
        errors = self.validate(registry=registry)
        self.assertTrue(any("compatibilityProfiles[compat-betaflight-max7456].displayProfileId" in error for error in errors))

        registry = copy.deepcopy(self.registry)
        registry["formatProfiles"].append(copy.deepcopy(registry["formatProfiles"][0]))
        with self.assertRaisesRegex(validate_v2.V2ValidationError, "duplicate id"):
            self.validate(registry=registry)

    def test_invalid_preview_association_is_rejected(self):
        fonts = copy.deepcopy(self.fonts)
        fonts["fonts"][0]["previews"][0]["artifactIds"] = ["artifact-not-found"]
        errors = self.validate(fonts=fonts)
        self.assertTrue(any("artifactIds" in error and "unknown reference" in error for error in errors))

    def test_duplicate_font_ids_are_rejected(self):
        fonts = copy.deepcopy(self.fonts)
        fonts["fonts"].append(copy.deepcopy(fonts["fonts"][0]))
        with self.assertRaisesRegex(validate_v2.V2ValidationError, "duplicate id"):
            self.validate(fonts=fonts)

    def test_invalid_artifact_path_is_rejected_by_schema(self):
        fonts = copy.deepcopy(self.fonts)
        fonts["fonts"][0]["artifacts"][0]["path"] = "fonts/../fonts/betaflight/betaflight.mcm"
        errors = self.validate(fonts=fonts)
        self.assertTrue(any("artifacts[0].path" in error for error in errors))

    def test_generated_artifact_cannot_overwrite_source(self):
        fonts = copy.deepcopy(self.fonts)
        font = fonts["fonts"][0]
        source = font["artifacts"][0]
        generated = {
            "id": "overwrite-attempt",
            "availability": "local",
            "path": source["path"],
            "externalUrl": None,
            "externalLabel": None,
            "role": "generated",
            "formatProfileId": "format-pngsheet-24x36",
            "glyphMapId": None,
            "bytes": None,
            "sha256": None,
            "derivedFromArtifactId": source["id"],
            "conversionRuleId": "convert-mcm-to-png-24x36",
            "licenseIds": source["licenseIds"],
            "published": False,
        }
        font["artifacts"].append(generated)
        errors = self.validate(fonts=fonts)
        self.assertTrue(any("generated output would overwrite source artifact" in error for error in errors))

    def test_publishing_requires_reviewed_redistribution_permission(self):
        registry = copy.deepcopy(self.registry)
        license_record = next(item for item in registry["licenses"] if item["id"] == "license-gpl-3-0-or-later")
        license_record["redistribution"]["permission"] = "unknown"
        rule = next(item for item in registry["conversionRules"] if item["id"] == "convert-mcm-to-png-24x36")
        rule["targetFormatProfileId"] = "format-max7456-mcm"
        fonts = copy.deepcopy(self.fonts)
        font = fonts["fonts"][0]
        source = font["artifacts"][0]
        font["artifacts"].append(
            {
                "id": "published-generated", "availability": "local", "path": "generated/published.mcm",
                "externalUrl": None, "externalLabel": None, "role": "generated",
                "formatProfileId": "format-max7456-mcm", "glyphMapId": "glyphmap-betaflight-byte-index",
                "bytes": None, "sha256": None, "derivedFromArtifactId": source["id"],
                "conversionRuleId": "convert-mcm-to-png-24x36", "licenseIds": source["licenseIds"], "published": True,
            }
        )
        errors = self.validate(registry=registry, fonts=fonts)
        self.assertTrue(any("cannot publish artifact" in error and "reviewed redistribution permission" in error for error in errors))

    def test_enabled_variant_must_meet_required_verification_level(self):
        registry = copy.deepcopy(self.registry)
        rule = next(item for item in registry["conversionRules"] if item["id"] == "convert-mcm-to-png-24x36")
        rule["enabled"] = True
        rule["targetFormatProfileId"] = "format-max7456-mcm"
        rule["verificationLevel"] = "format-verified"
        rule["implementationState"] = "reviewed"
        fonts = copy.deepcopy(self.fonts)
        font = fonts["fonts"][0]
        source = font["artifacts"][0]
        font["artifacts"].append(
            {
                "id": "under-verified-output", "availability": "local", "path": "generated/under-verified.mcm",
                "externalUrl": None, "externalLabel": None, "role": "generated",
                "formatProfileId": "format-max7456-mcm", "glyphMapId": "glyphmap-betaflight-byte-index",
                "bytes": None, "sha256": None, "derivedFromArtifactId": source["id"],
                "conversionRuleId": rule["id"], "licenseIds": source["licenseIds"], "published": False,
            }
        )
        font["variants"].append(
            {
                "id": "under-verified-variant", "outputArtifactId": "under-verified-output",
                "conversionRuleId": rule["id"], "compatibilityProfileId": "compat-betaflight-max7456",
                "receiverProfileId": "receiver-betaflight-font-manager", "enabled": True,
                "published": False, "verificationLevel": "unverified",
            }
        )
        errors = self.validate(registry=registry, fonts=fonts)
        self.assertTrue(any("variant is below required level" in error for error in errors))

    def test_enabled_variant_referencing_disabled_conversion_is_rejected(self):
        registry = copy.deepcopy(self.registry)
        rule = next(item for item in registry["conversionRules"] if item["id"] == "convert-mcm-to-png-24x36")
        rule["targetFormatProfileId"] = "format-max7456-mcm"
        fonts = copy.deepcopy(self.fonts)
        font = fonts["fonts"][0]
        source = font["artifacts"][0]
        font["artifacts"].append(
            {
                "id": "disabled-rule-output", "availability": "local", "path": "generated/disabled-rule.mcm",
                "externalUrl": None, "externalLabel": None, "role": "generated",
                "formatProfileId": "format-max7456-mcm", "glyphMapId": "glyphmap-betaflight-byte-index",
                "bytes": None, "sha256": None, "derivedFromArtifactId": source["id"],
                "conversionRuleId": rule["id"], "licenseIds": source["licenseIds"], "published": False,
            }
        )
        font["variants"].append(
            {
                "id": "disabled-rule-variant", "outputArtifactId": "disabled-rule-output",
                "conversionRuleId": rule["id"], "compatibilityProfileId": "compat-betaflight-max7456",
                "receiverProfileId": "receiver-betaflight-font-manager", "enabled": True,
                "published": False, "verificationLevel": "format-verified",
            }
        )
        errors = self.validate(registry=registry, fonts=fonts)
        self.assertTrue(any("enabled variant references disabled conversion rule" in error for error in errors))

    def test_receiver_specific_filename_rule_is_enforced(self):
        registry = copy.deepcopy(self.registry)
        rule = next(item for item in registry["conversionRules"] if item["id"] == "convert-mcm-to-png-24x36")
        rule["targetFormatProfileId"] = "format-max7456-mcm"
        fonts = copy.deepcopy(self.fonts)
        font = fonts["fonts"][0]
        source = font["artifacts"][0]
        font["artifacts"].append(
            {
                "id": "bad-filename-output", "availability": "local", "path": "generated/not-a-font.bin",
                "externalUrl": None, "externalLabel": None, "role": "generated",
                "formatProfileId": "format-max7456-mcm", "glyphMapId": "glyphmap-betaflight-byte-index",
                "bytes": None, "sha256": None, "derivedFromArtifactId": source["id"],
                "conversionRuleId": rule["id"], "licenseIds": source["licenseIds"], "published": False,
            }
        )
        font["variants"].append(
            {
                "id": "bad-filename-variant", "outputArtifactId": "bad-filename-output",
                "conversionRuleId": rule["id"], "compatibilityProfileId": "compat-betaflight-max7456",
                "receiverProfileId": "receiver-betaflight-font-manager", "enabled": False,
                "published": False, "verificationLevel": "unverified",
            }
        )
        errors = self.validate(registry=registry, fonts=fonts)
        self.assertTrue(any("violates receiver profile" in error for error in errors))

    def test_hdzero_layouts_remain_separate_and_provisional(self):
        profiles = {item["id"]: item for item in self.registry["displayProfiles"]}
        maps = {item["id"]: item for item in self.registry["glyphMaps"]}
        compact = profiles["display-hdzero-compact"]
        spaced = profiles["display-hdzero-spaced"]
        self.assertNotEqual(compact["id"], spaced["id"])
        self.assertEqual((compact["status"], spaced["status"]), ("provisional", "provisional"))
        self.assertEqual(compact["geometry"]["cellSizes"], [])
        self.assertEqual(spaced["geometry"]["cellSizes"], [])
        self.assertNotEqual(compact["glyphMapIds"], spaced["glyphMapIds"])
        self.assertIsNone(maps[compact["glyphMapIds"][0]]["codeToGlyphIndex"])
        self.assertIsNone(maps[spaced["glyphMapIds"][0]]["codeToGlyphIndex"])
        self.assertFalse(any(item["enabled"] for item in self.registry["conversionRules"]))
        self.assertEqual(self.validate(), [])

    def test_external_artifact_has_no_local_path_and_keeps_link(self):
        fonts = copy.deepcopy(self.fonts)
        artifact = fonts["fonts"][0]["artifacts"][0]
        artifact.update({
            "availability": "external",
            "path": None,
            "externalUrl": "https://example.org/font.mcm",
            "externalLabel": "Upstream font download",
            "bytes": None,
            "sha256": None,
        })
        self.assertEqual(self.validate(fonts=fonts), [])
        index = build_v2_index.compose_index(copy.deepcopy(self.registry), fonts)
        published_artifact = index["fonts"][0]["artifacts"][0]
        self.assertIsNone(published_artifact["path"])
        self.assertEqual(published_artifact["externalUrl"], "https://example.org/font.mcm")
        self.assertEqual(published_artifact["externalLabel"], "Upstream font download")

    def test_v2_build_refuses_noncanonical_output_paths(self):
        index = build_v2_index.build_index(ROOT)
        for path in (ROOT / "data" / "fonts.json", ROOT / "fonts" / "betaflight" / "betaflight.mcm"):
            with self.subTest(path=path), self.assertRaisesRegex(build_v2_index.V2BuildError, "noncanonical output path"):
                build_v2_index._ensure_safe_output(ROOT, path, index)

    def test_material_publication_review_blocks_source_and_generated_output(self):
        fonts = copy.deepcopy(self.fonts)
        material = next(font for font in fonts["fonts"] if font["id"] == "material-osd")
        self.assertEqual(material["publicationReview"]["status"], "review-required")
        material["artifacts"][0]["published"] = True
        errors = self.validate(fonts=fonts)
        self.assertTrue(any("publicationReview.status is 'review-required'" in error for error in errors))


class V2MigrationTests(unittest.TestCase):
    def test_dry_run_writer_refuses_legacy_metadata_overwrite(self):
        proposal, _ = migrate_v2_dry_run.build_proposal(ROOT)
        destination = ROOT / "fonts" / "betaflight" / "betaflight-betaflight.json"
        with self.assertRaisesRegex(migrate_v2_dry_run.MigrationError, "existing source, metadata or preview path"):
            migrate_v2_dry_run._refuse_source_overwrite(ROOT, destination, proposal)

    def test_migration_preserves_all_font_records_and_previews(self):
        proposal, report = migrate_v2_dry_run.build_proposal(ROOT)
        legacy = load_json(ROOT / "data" / "fonts.json")
        self.assertEqual(len(proposal["fonts"]), 19)
        self.assertEqual(report["summary"]["successfullyMigratedRecords"], 19)
        self.assertEqual(report["summary"]["preservedPreviews"], 76)
        self.assertEqual(sum(len(font["previews"]) for font in proposal["fonts"]), 76)
        old_by_id = {font["id"]: font for font in legacy["fonts"]}
        for font in proposal["fonts"]:
            with self.subTest(font=font["id"]):
                old_previews = old_by_id[font["id"]]["previews"]
                self.assertEqual(len(font["previews"]), len(old_previews))
                for preview, old_preview in zip(font["previews"], old_previews):
                    for field in ("id", "title", "kind", "gallery", "path", "width", "height"):
                        self.assertEqual(preview[field], old_preview[field])
                    self.assertEqual(preview["fontId"], font["id"])
                    self.assertEqual(len(preview["artifactIds"]), 1)
                    self.assertIn(preview["artifactIds"][0], {artifact["id"] for artifact in font["artifacts"]})
                old_metadata = load_json(ROOT / font["legacyMetadata"]["metadataPath"])
                self.assertEqual(font["source"]["url"], old_metadata["source"]["url"])
                self.assertEqual(font["attribution"]["primaryName"], old_metadata["author"])
                self.assertEqual([a["path"] for a in font["artifacts"]], [f["path"] for f in old_metadata["files"]])
                self.assertEqual([ref["part"] for ref in font["licenseRefs"]], [l["part"] for l in old_metadata["licenses"]])

    def test_generated_frontend_index_is_deterministic_and_resolves_associations(self):
        index = build_v2_index.build_index(ROOT)
        generated = load_json(ROOT / "data" / "fonts-v2.json")
        self.assertEqual(index, generated)
        self.assertEqual(build_v2_index._serialized(index), (ROOT / "data" / "fonts-v2.json").read_bytes())
        self.assertEqual(index["profiles"], load_json(ROOT / "data" / "profiles.json"))
        self.assertEqual(index["fonts"], load_json(ROOT / "data" / "font-records-v2.json")["fonts"])
        fonts = {font["id"]: font for font in index["fonts"]}
        profiles = {profile["id"]: profile for profile in index["profiles"]["compatibilityProfiles"]}
        for font in index["fonts"]:
            artifacts = {artifact["id"]: artifact for artifact in font["artifacts"]}
            for preview in font["previews"]:
                self.assertEqual(preview["fontId"], font["id"])
                for artifact_id in preview["artifactIds"]:
                    self.assertIn(artifact_id, artifacts)
                for compatibility_id in preview["compatibilityProfileIds"]:
                    self.assertIn(compatibility_id, profiles)
                    self.assertIn(compatibility_id, font["compatibilityProfileIds"])
        self.assertEqual(len(fonts), 19)

    def test_three_png_records_remain_unassigned_and_reported(self):
        proposal, report = migrate_v2_dry_run.build_proposal(ROOT)
        self.assertEqual(
            {record["fontId"] for record in report["ambiguousRecords"]},
            {"material-osd", "vanta", "vanta-cyan"},
        )
        fonts = {font["id"]: font for font in proposal["fonts"]}
        for font_id in ("material-osd", "vanta", "vanta-cyan"):
            self.assertEqual(fonts[font_id]["compatibilityProfileIds"], [])
            self.assertTrue(all(artifact["glyphMapId"] is None for artifact in fonts[font_id]["artifacts"]))
        self.assertEqual(report["summary"]["proposedGeneratedVariants"], 0)


if __name__ == "__main__":
    unittest.main()
