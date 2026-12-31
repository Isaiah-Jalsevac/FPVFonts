# Core–UI Integration Review

> **Historical Stage 2B snapshot.** This review predates the production Core
> index integration. The current UI branch consumes `data/fonts-v2.json`, and
> the Core v2 validator and index freshness check pass. Treat the findings and
> proposed sequence below as a record of the earlier contract review.

Status: read-only review of the Stage 2B Core worktree and proposed frontend contract. No application code or Core files were changed.

Reviewed worktrees: Core branch feature/core-v2 and UI branch feature/ui-v2. This review follows the numbered sections and explicit existing/proposed distinction used in FRONTEND-PLAN.md and PREVIEW-OPTIMIZATION.md.

## 1. Review findings

### High — production v2 data is not wired into the build

Core has a Draft 2020-12 schema, a profile registry, and a dry-run proposal. The proposal is not yet a generated frontend index: scripts/build_site.py still reads the per-font v1 metadata and writes data/fonts.json with schema 1. Its page generation, static lists, preview selection, and install links still infer categories from file format. The existing build check does not check that v2 proposal/report outputs are current.

The Python test suite discovers test_v2.py, so current v2 documents receive unit-test validation in CI. The build pipeline and generated site still do not consume them. Do not switch the UI to the dry-run proposal as if it were a production data contract.

### High — artifact model cannot represent external-only fonts

Every artifact requires a repository-relative path and local-file metadata. There is no remote artifact URL, host, external/local availability state, or external artifact provenance. source.url is source provenance and cannot be treated as an artifact download URL. The proposed gallery and detail-page states for external-only fonts cannot be implemented from these records.

### High — preview records have no display or artifact association

Preview records contain id, title, kind, gallery, path, width, and height. The gallery field is the legacy analog/hd value. It does not identify a display system or the artifact used to render the preview. The UI plan requires display-aware grouping and explicitly forbids interpreting old gallery tags as compatibility. A frontend can show previews neutrally by title, but cannot safely label them as Walksnail, DJI/WTFOS, MAX7456, or HDZero.

### High — license publication gate is not connected to the reported Material concern

The migration report flags Material OSD attribution/share-alike review, while the shared CC-BY-SA license record has redistribution.permission set to allowed-with-conditions and reviewed set to true. The validator gates generated publication using only that global license record. The report concern is not linked to the font record as a blocking review state, and the additional Pictogrammers credit has no URL. As written, generated artifacts for this font can pass the publication gate despite the unresolved concern. Resolve the source-specific attribution/review state before treating this gate as sufficient.

### High — conversion rules cannot drive the planned converter

All six rules are disabled, which is appropriate for this foundation stage. In addition, each rule only names source and target format profiles; it has no firmware/display scope, output filename/MIME contract, operation identifier, browser-engine capability, machine-readable unavailable reason, or structured warning/note identifiers. The UI must not offer an output from these records by format or dimension alone. No v2 conversion can be enabled from the current registry.

### Medium — compatibility verification meaning needs a user-facing definition

The registry uses unverified, documented, format-verified, and hardware-tested. The one enabled compatibility profile is format-verified and explicitly says it does not verify hardware installation. This is useful information, but the vocabulary has no descriptions or label guidance, and enabled/status are not defined as user-facing claims. UI text must distinguish file-format/index verification from hardware-tested compatibility. Do not translate enabled or active to “works” or “tested.”

The 16 MCM font records reference the Betaflight/MAX7456 profile using the MAX7456 source header and legacy Betaflight firmware/layout metadata. That is a defensible format-level assignment, not hardware evidence. The three PNG records have empty compatibilityProfileIds and null glyphMapId; they must remain without display claims.

### Medium — evidence is prose rather than evidence records

Profile evidence is an array of strings. There are no typed evidence URLs, tested hardware, firmware versions, tester, test date, method, or separate procedure evidence. The UI can show the supplied text and a level, but cannot implement the plan’s linked evidence or detailed tested-on matrix. Do not parse links or status from prose.

### Medium — firmware/display filter semantics are not fully specified

Font records expose firmwareProfileIds independently from compatibilityProfileIds. All 19 legacy records list Betaflight, while only the 16 MCM records claim the MAX7456 compatibility profile. The frontend must treat compatibilityProfileIds joined to compatibilityProfiles as the compatibility claim. A firmware target reference alone is not a firmware × display claim.

There is no explicit distinction between no compatibility claim and known unsupported. No claim should be rendered as “no claim recorded,” not “unsupported.” The registry includes provisional display options with no matching compatibility claims; showing them as filter choices is possible, but the resulting empty state must not imply a tested incompatibility.

### Medium — glyph-map invariants exceed what the validator checks

The schema fixes glyphCount at 256 and constrains codeRange and codeToGlyphIndex item values and lengths. The semantic validator does not check that codeRange is ordered, that a non-null codeToGlyphIndex is a full permutation, or that a map marked orderingState verified has a concrete mapping. The current Betaflight array is the identity mapping and current provisional maps are null, but malformed future records can still pass these semantic checks.

### Low — a few source and profile invariants are unchecked

- Source commit is constrained to 40 lowercase hex characters, but the v2 validator no longer checks that a non-null commit is present in source.url, as the v1 build validator did.
- ID uniqueness is enforced within each record list, not across all registry record types. Typed references make per-type namespaces workable, but this should be stated as the contract.
- Receiver filenameRule kind/pattern/exactNames combinations are not cross-validated. A regex rule may have a null pattern or an exact rule may have no exact names; variants then fail later during filename matching.
- enabled conversion rules require sufficient verification and reviewed implementation state, but verificationLevel semantics and the evidence required for reviewed remain policy rather than data definitions.

## 2. Schema and validator review

The schema is strict at record boundaries: objects set additionalProperties to false, lists and scalar values have bounds/enums, and the root oneOf accepts either the profile registry or a v2 font document. The profile and font records represented by the current proposal pass the checked-in validator.

The standard-library instance validator implements all assertion keywords used by the current schema: local $ref, oneOf, type, const, enum, object required/properties/additionalProperties:false, array items/minItems/maxItems/uniqueItems, string minLength/maxLength/pattern, and numeric minimum/maximum. It also treats schema annotations and definitions as non-instance keywords. I found no current $ref with sibling assertions that would be skipped by its early $ref return.

That does not make it a general Draft 2020-12 implementation. Its schema-definition fallback is a partial metaschema check: it checks references, declared types, regex compilation, and recursive schema locations, but does not fully validate keyword value shapes and combinations as the official Draft 2020-12 metaschema does. It is only equivalent for the controlled keyword subset used here, subject to the caveats below. uniqueItems uses sorted JSON serialization for equality, and patterns use Python re rather than the required ECMAScript regex dialect. Current unique arrays mostly contain strings or schema-constrained integer pairs, so I did not find a current-record false pass from those differences; they remain future-schema risks.

The environment has no jsonschema package, so validate_schema_definition did not run the official Draft202012Validator.check_schema path during review or the Stage 2B test run. The fallback’s “valid” result is not an independent official metaschema validation. The schema should be checked with a standards-compliant Draft 2020-12 validator in CI or the fallback should be explicitly scoped and expanded with tests for every supported keyword and schema form.

The semantic validator has useful safeguards: it checks record references, compatibility cross-links, source file presence/size/hash, repository path containment, generated-to-source collisions, license references, disabled rules, variant verification level, and receiver filename constraints. Its tests cover representative valid/invalid records, duplicate font IDs, paths, publication licensing, disabled conversion rules, HDZero separation, and the 19/76 migration preservation counts. They do not cover the glyph-map invariants above, source commit/URL mismatch, malformed filename-rule structures, unknown display references in every record category, or the discrepancy between a report-level license concern and a publishable registry license.

## 3. Data-contract compatibility assessment

### Gallery

Available fields are font id/name/collection, attribution.primaryName and additionalNames, firmwareProfileIds, compatibilityProfileIds, licenseRefs, artifacts, and previews. Resolve profile IDs through data/profiles.json for labels. There are no aliases, descriptions, tags, explicit searchable text, or external-artifact availability fields.

Use only compatibilityProfileIds joined to enabled compatibility profiles to render firmware/display claims. Match an artifact to a claim only where the claim’s formatProfileIds contains the artifact formatProfileId and the artifact’s glyphMapId agrees with the claim’s glyphMapId. A null map does not match a claimed map. Do not derive a display badge from formatProfileId, extension, cellSize, path, legacyMetadata.layout, or preview.gallery.

### Font detail pages

The proposal can provide identity, attribution, source label/URL/commit, preserved legacy layout, firmware references, compatibility profile references, local artifact path/format/hash/size, licensing parts/evidence links, and preview dimensions. Registry profiles provide verification level/evidence strings and receiver installMethod.

It cannot provide artifact-specific compatibility beyond the format and glyph-map relationship above; artifact-specific evidence; descriptions/aliases; linked verification events; external files; or stable guide anchor keys. An empty compatibility list is not evidence of incompatibility.

### Preview gallery and lightbox

The existing preview records support title, kind, path, dimensions, and ordering as stored. They do not include alt text, a display profile, artifact association, preview generation profile, thumbnail/card/full-size variants, or missing-preview reason. The detail-page plan’s display grouping and the optimization document’s generated responsive assets therefore need a Core/UI generator agreement. Until then, show factual preview titles and neutral labels only.

### Converter

The current registry describes six format-pair rules, all disabled. It can support an unavailable state, but cannot resolve a rule for a selected firmware/display pair or verify that the JS engine implements the operation. The frontend can explain that no enabled v2 conversion is available; the registry does not supply a distinct machine-readable reason per rule. Keep the existing v1 converter behavior separate from any v2 compatibility claim until its status and transition are agreed.

### Installation documentation

receiverProfiles provide names, installMethod text, format references, filename rules, status, verification level, and evidence strings. They do not provide stable guide/anchor IDs, structured procedure evidence, or firmware-version applicability. Compatibility profiles can identify receiver profiles for a claim, but cannot link to a specific guide section. Detail pages must not fall back to a format-derived install anchor.

### Licensing and external-only records

Font licenseRefs preserve part, name, license text path, and proof URL. Registry license records provide SPDX/name and generic redistribution permission/conditions. Attribution records provide names only, not attribution URLs. The Material Pictogrammers string is not a link and the report’s open concern is not a machine-readable publication block.

No external artifact can be represented. Do not display source.url as an external artifact, and do not add a frontend external-only state until Core defines the record.

## 4. Proposed frontend integration contract

This is a proposal for coordination; it does not change the current data shape.

1. Keep data/fonts.json and the current UI build on v1 until the v2 contract is approved. Treat data/v2-migration-proposal.json as a dry-run fixture only, not a production index.
2. For the first production v2 cutover, have the Core-owned build emit a generated font document with the same schemaVersion: 2 and fonts structure as the proposal, alongside data/profiles.json. The eventual filename and ownership of generated pages must be agreed; data/fonts-v2.json is a possible name, not an existing contract. Do not hand-edit proposal records into a frontend-specific compatibility table.
3. Fetch the versioned font document and profile registry from same-origin relative paths with the existing no-cache policy. Load them as one logical snapshot. Check HTTP success, schemaVersion, top-level arrays, unique IDs, and every referenced profile before rendering. A missing file, wrong version, malformed record, or unresolved reference should produce an accessible data-error state and suppress compatibility/conversion claims. schemaVersion identifies format version only; the current records have no shared data revision, so atomicity or a coordinated revision mechanism still needs a decision.
4. Build lookup maps for the registry record arrays. For each font, resolve compatibilityProfileIds; use those profiles as the sole firmware/display claims. Resolve display, firmware, receiver, format, and glyph-map labels through their IDs. If a reference is unknown or disabled, surface a neutral unavailable/unknown state instead of inferring a replacement.
5. Render the three current PNG font records as having no display compatibility claim. Render MCM claims with the profile’s format-verified wording and a clear note that this is not hardware-tested. Do not expose display compatibility from firmwareProfileIds, file extension, dimensions, or legacy preview gallery.
6. Show source artifact download links only for role=source or an explicitly published generated artifact with a validated local path. Label formats, cell size/page facts only after resolving the artifact’s format profile and validating data. Keep source/provenance links distinct from artifact links.
7. Render previews by their actual record fields and preserve their stable order. Until display/artifact associations exist, do not label preview groups as display systems. Never turn gallery=hd into a digital-display claim.
8. Render license parts and proof links from licenseRefs and license records. Show redistribution permission and conditions as supplied, but do not treat the global reviewed flag as proof that a specific font’s attribution concern is cleared. Hold publication of affected generated variants until the Material attribution issue is resolved.
9. For converter v2, show no supported outputs while every conversion rule is disabled. If disabled rules are shown, say “not enabled in the v2 registry” and present supplied evidence text; do not convert evidence prose into inferred support or use the current format-only rules as v2 rules. A future contract needs rule-to-firmware/display applicability, an explicit unavailable reason, output metadata, and an engine capability/operation contract.
10. For installation links, only link to a guide when a stable mapping from receiver/compatibility IDs to guide anchors is approved. Use receiver installMethod and documented filename rules as data, but preserve documented/unverified wording. Do not infer a guide from MCM/PNG or add new procedures from the data alone.

## 5. Missing information and coordination decisions

- **Frontend data output:** exact generated v2 index filename, generator ownership, whether registry and fonts are published atomically, cache/revision behavior, and when v1 data/fonts.json stops being authoritative.
- **Compatibility semantics:** whether enabled means selectable/presented, exact meanings of status and verification levels, what evidence permits format-verified versus hardware-tested, and how no-claim differs from known unsupported.
- **External artifacts:** local/external shape, link behavior, host, availability, checksum expectations, attribution, preview behavior, and whether external sources are separate from external downloads.
- **Preview association:** display profile/artifact association, alt text ownership, preview scene semantics, thumbnail/card/full variants, and who generates/checks those derivatives. Retained gallery=analog/hd must be explicitly legacy-only or removed from the frontend-facing document.
- **Converter:** firmware/display scope per rule, output naming/MIME/format fields, disabled reason, operation ID, engine capability handshake, warning/note/lossiness structure, and unsupported-glyph representation. No conversions can currently be offered.
- **Installation:** stable guide keys/anchors, procedure-level status/evidence, version scope, and verification of the current TinkerGlass, WTFOS, Walksnail, and HDZero instructions.
- **Licensing:** font-specific publication review separate from generic SPDX permission; Material/Pictogrammers attribution link and share-alike review; whether artifact-level license part associations are needed.
- **Schema/validator:** standards-compliant schema metaschema check, schema keyword regression tests, global versus per-type ID namespace, and additional semantic invariants for glyph maps and receiver filename rules.

## 6. Shared documentation structure

There is no .agents directory or shared-agent architecture document in this UI checkout. The established documentation is the Markdown planning/audit material in docs/, especially FRONTEND-PLAN.md and PREVIEW-OPTIMIZATION.md. This review follows their status/scope and existing-versus-proposed conventions; it does not create a competing documentation system.

After Stage 0 coordination, update the relevant sections of FRONTEND-PLAN.md: 4.3, 6.5, Stage 0, section 8, and section 9. Keep the plan’s requirements distinct from the actual frozen contract. Update PREVIEW-OPTIMIZATION.md only after preview association and thumbnail ownership are decided; it should state how the existing gallery field is treated and which output generates responsive assets.

Core-owned README.md, CONTRIBUTING.md, and PLAN.md should be updated by the Core owner to document the v2 schema/registry, validator command, migration status, and eventual build output. Do not edit those files from the UI worktree. The existing CI workflow should be coordinated with Core ownership if validation/generation commands change.

## 7. Recommended next implementation sequence

1. Hold UI adapter work until Core and UI agree on the production frontend document, registry pairing/revision, external-artifact representation, compatibility semantics, preview association, and install-guide keys. This is the Stage 0 gate already called out by FRONTEND-PLAN.md.
2. Ask Core to address the reviewable schema/validator/licensing issues: official Draft 2020-12 metaschema validation, glyph-map invariants, source pin relation, receiver filename-rule consistency, and a font-specific block for outstanding license review. Keep the current MCM assignment explicitly format-verified.
3. Have Core publish an approved generated v2 fixture and build output. Test it against the frozen contract and ensure the build check detects stale/missing v2 output. Do not point the UI at the dry-run proposal.
4. Implement a DOM-free UI adapter against Core-owned fixtures. Test version failures, missing references, empty claims, provisional profiles, local artifacts, and license conditions without inferred compatibility. Preserve v1 behavior until adapter/build cutover is agreed.
5. Migrate the gallery and filters to explicit compatibility claims, then detail pages and preview presentation. Keep preview labels neutral until associations exist; add artifact-aware install links only after stable guide keys.
6. Rework installation documentation using verified receiver/profile data and explicit procedure status. Do not write unverified procedures as tested instructions.
7. Integrate the converter only after enabled rules and engine capabilities exist. Until then, v2 must expose no supported conversions. Review any decision to retain the current format-only converter as a separate v1 utility before presenting it alongside v2.
8. Finish with responsive/accessibility/performance work, update the shared plan and Core documentation through their owners, and run both worktrees’ tests/build checks at the coordinated cutover.

## 8. Verification performed

UI worktree checks run during this review:

- Python: python3 -m unittest discover -s tests — 90 tests passed.
- Node: node --test tests/*.test.mjs — 3 test files passed, 0 failures.
- Build: python3 scripts/build_site.py --check — OK, 19 fonts and 76 previews current.

Core files were read-only during this review. No UI application code or shared architecture file was changed.
