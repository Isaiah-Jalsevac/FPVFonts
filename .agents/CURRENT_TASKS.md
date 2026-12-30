# FPVFonts — Current Tasks

> Snapshot date: 2026-12-30, `main` at `c018704`.
> Tasks below are populated from verified repository state and the uncommitted
> worktree files inspected read-only on 2026-12-30. Where no owner/branch was
> explicitly documented, the task says "Unassigned" rather than inventing an
> assignment.
>
> Status legend: **Active** (in progress), **Pending** (not started),
> **Completed**, **Blocked** (waiting on a dependency/decision).

## Active tasks

| Field | Task A | Task B |
|---|---|---|
| **Description** | Core v2 draft: JSON schema for v2 font documents and profile registry; `data/profiles.json` registry; dry-run migration from v1 metadata; `scripts/validate_v2.py`, `scripts/migrate_v2_dry_run.py`, generated proposal/report, `tests/test_v2.py`. | UI v2 audit and implementation plan: audit current frontend, propose unified gallery/filtering, font detail/lightbox, registry-driven converter, restructured install docs, staged plan. |
| **Responsible agent** | Codex (Core workspace per `WORKSPACE.md` / `DEVELOPMENT.md`). | UI workspace agent (recorded as OpenCode in workspace docs; mapping to DeepSeek/Claude roles is unverified). |
| **Branch / worktree** | `feature/core-v2` in `~/Projects/FPVFonts-Core` (all v2 files currently untracked/uncommitted; worktree head `c018704`). | `feature/ui-v2` in `~/Projects/FPVFonts-UI` (untracked `WORKSPACE.md` and `docs/FRONTEND-PLAN.md`; worktree head `c018704`). |
| **Dependencies** | Existing v1 metadata/fonts/`data/fonts.json` in repo; user requirements for v2 firmware/display profiles; coordination with UI workspace on shared contract. | None for the audit/plan; implementation stages depend on a frozen Core v2 contract (Stage 0). |
| **Acceptance criteria** | Schema validates registry and 19-font migration proposal; validator enforces references/paths/licensing constraints; dry run preserves source files and writes only proposal/report; `python3 -m unittest discover -s tests` passes in worktree (observed 104 tests passing); no legacy inputs modified. | `docs/FRONTEND-PLAN.md` exists and covers audit, proposed architecture, staged plan, open questions; document explicitly states no implementation started. |
| **Status** | Active — draft/uncommitted/not reviewed or merged into `main`; readiness for merge unverified. | Active (planning complete, implementation not started) — blockers noted in Pending/Blocked below. |

## Pending tasks

| Field | Task 1 | Task 2 |
|---|---|---|
| **Description** | Core/UI v2 contract coordination (UI plan Stage 0): agree data flow from Core source → generated frontend artifacts → adapter, versioning, ownership of generated index/registry, status vocabulary/evidence fields, external artifact representation, firmware/display IDs/labels, preview thumbnail policy, engine capability negotiation. | Approve and finalize v2 schema/profile registry/migration: review Core draft, resolve ambiguous PNG display mappings (Material OSD, Vanta, Vanta Cyan recorded as `manualReviewRequired` in dry-run report), decide migration path and commit on feature branch. |
| **Responsible agent** | Unassigned — Coordinator to facilitate with Codex (Core) and UI workspace agent. | Unassigned — Codex draft; human owner approval required; final review per role model is Claude (not yet assigned). |
| **Branch / worktree** | `feature/core-v2` and `feature/ui-v2`. | `feature/core-v2`. |
| **Dependencies** | Core draft schema/registry and UI audit plan (present as untracked files). | Contract coordination (Task 1), human owner architectural decision. |
| **Acceptance criteria** | One documented contract with version field and ownership; no frontend hard-coded support; Core test fixture provided; conversion capability-negotiation approach agreed. | Reviewed schema/registry committed on agreed branch; all validation/tests pass; ambiguous display mappings explicitly resolved or marked unverified; migration plan approved by owner. |
| **Status** | Pending — not started (no committed contract on `main`). | Pending — draft exists only in untracked worktree files. |

| Field | Task 3 | Task 4 |
|---|---|---|
| **Description** | Verify installation guide claims on hardware/upstream docs: Betaflight analog (MAX7456), DJI WTFOS/msp-osd, Walksnail Avatar, TinkerGlass details beyond author-tested Vanta; correct format-derived install/detail-page routing issues identified in UI audit. | Introduce/update documentation for significant v2 implementation milestones as they complete (beyond current `.agents/` introduction). |
| **Responsible agent** | Unassigned (needs hardware access/upstream verification; UI workspace owns install documentation per its workspace doc). | Unassigned — whichever agent implements/merges the change, per documentation rules in [AGENT_ROLES.md](AGENT_ROLES.md). |
| **Branch / worktree** | `feature/ui-v2` (per workspace responsibility) for install docs; hardware verification unassigned. | Target branch of the change. |
| **Dependencies** | Hardware/upstream documentation access; v2 compatibility/evidence model if structured install metadata is used. | Completed implementation and verification of each milestone. |
| **Acceptance criteria** | Each instruction verified or explicitly marked unverified/not tested; links/anchors consistent; no claims inferred from file format alone. | `.agents/PROJECT_STATE.md`, `ARCHITECTURE.md`, `CURRENT_TASKS.md`, `CHANGELOG.md` updated and consistent with code. |
| **Status** | Pending — current `install.html` marks analog, WTFOS, Walksnail "Not yet tested"; TinkerGlass only Vanta author-tested. | Pending — ongoing maintenance. |

## Completed tasks

| Field | Task 1 | Task 2 | Task 3 |
|---|---|---|---|
| **Description** | v1 MCM core: shared glyph model, `.mcm` parser/writer, simulated OSD preview renderer, Betaflight stock fonts, Python/Node tests. | v1 font catalogue: CC0 importer and six CC0 fonts; Material OSD and Vanta/Vanta Cyan PNG-sheet fonts; licences and provenance. | v1 static site and build pipeline: Analog and HD galleries, search, previews, `data/fonts.json`, generated font detail pages, sitemap, 404 page, preview carousel/lightbox, theme toggle, no-script lists. |
| **Responsible agent** | Completed prior to multi-agent role split; see git history (`main`). | Completed prior to multi-agent role split; see git history (`main`). | Completed prior to multi-agent role split; see git history (`main`). |
| **Branch / worktree** | `main` (commits `cb4b1fe`, `df43fc1`, `1399932`). | `main` (commits `6cdfbc8`, `f1acc0c`, `458cfa9`, `1676ad0`, `91b1954`, later `373adf6` replacing Unify Europa with Material OSD). | `main` (commits `5e65e87`, `9cb655e`, `5b86cdd`, `0a455d1`, `4972d64`, `c018704`, etc.). |
| **Dependencies** | — | — | — |
| **Acceptance criteria** | Shared tests cover MCM parse/write, resampling/quantisation, previews; all pass. | Metadata validates; fonts and licence proof present; previews/index regenerate cleanly. | Tests and `build_site.py --check` pass; relative paths work under `/FPVFonts/`. |
| **Status** | Completed and merged to `main` (verified baseline). | Completed and merged to `main` (verified baseline). | Completed and merged to `main` (verified baseline at `c018704`). |

| Field | Task 4 | Task 5 | Task 6 |
|---|---|---|---|
| **Description** | In-browser converter page and conversion core with strict validation, warnings and fixed-name downloads. | Contribution docs, CI validation workflow, PR template. | Shared multi-agent documentation infrastructure (`.agents/` directory with state, architecture, roles, tasks, changelog). |
| **Responsible agent** | Completed prior to multi-agent role split; see git history (`main`). | Completed prior to multi-agent role split; see git history (`main`). | Supporting agent (DeepSeek role) / current session; assignment from user task. |
| **Branch / worktree** | `main` (commits `9f020e9`, `d44f303`, `45a69e7`). | `main` (commits `1e769ad`, `2b9a25d`, `fad6798`, `efc6810`). | `main`, `~/Projects/FPVFonts`. |
| **Dependencies** | Shared `js/osd/` codecs. | Test suite and build check. | Repository investigation; no source changes. |
| **Acceptance criteria** | Format detection by content, conversions/warnings correct, tests pass. | CI runs Python tests, Node tests, `build_site.py --check`. | Five documented files exist, references valid, no app source modified, committed on `main`. |
| **Status** | Completed and merged to `main` (verified baseline). | Completed and merged to `main` (verified baseline). | Completed once this documentation commit is on `main` (verified before commit). |

## Blocked tasks

| Field | Task 1 | Task 2 | Task 3 |
|---|---|---|---|
| **Description** | UI v2 implementation stages (frontend data adapter, shared shell, unified gallery/filters, detail/lightbox, converter UI, install docs restructuring) from `docs/FRONTEND-PLAN.md`. | Integrating Core v2 schema/registry/migration into `main`. | Publishing/merging v2 work requires review; no v2 branch is committed yet. |
| **Responsible agent** | UI workspace agent (recorded as OpenCode; mapping to DeepSeek/Claude unverified). | Codex (Core) plus human owner approval; final review role Claude (not yet assigned). | Unassigned — Coordinator/owner to decide after contract. |
| **Branch / worktree** | `feature/ui-v2` in `~/Projects/FPVFonts-UI`. | `feature/core-v2` in `~/Projects/FPVFonts-Core`. | `feature/core-v2` / `feature/ui-v2`. |
| **Dependencies** | Frozen Core v2 contract (Stage 0); owner decision on generator/template ownership; UI plan open questions resolved. | Contract coordination; human owner decisions on ambiguous attachments/display profiles and migration; review process. | Stage 0 contract and passing tests/checks on integrated `main`. |
| **Acceptance criteria** | Per-stage acceptance criteria in `docs/FRONTEND-PLAN.md` once contract is frozen; no hard-coded support/format inference; tests added. | Approved v2 files committed and integrated; existing v1 tests/check still pass; no uncommitted/untracked work lost. | All checks pass on `main`; `ARCHITECTURE.md`/`PROJECT_STATE.md` updated for implemented v2. |
| **Status** | Blocked — Core contract not frozen/committed. | Blocked — awaiting contract + owner approval/review. | Blocked — depends on Tasks 1–2. |
