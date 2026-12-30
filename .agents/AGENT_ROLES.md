# FPVFonts — Agent Roles and Working Agreement

This document defines the established multi-agent workflow for FPVFonts and the
rules that keep shared documentation reliable across sessions. It complements
existing repo docs ([README.md](../README.md), [CONTRIBUTING.md](../CONTRIBUTING.md),
[PLAN.md](../PLAN.md), and the untracked `DEVELOPMENT.md` worktree guide).

## Roles and responsibilities

### ChatGPT (GPT-6) — Coordinator

- Overall project coordination.
- Task decomposition and prioritization.
- Architectural planning.
- Delegating work to agents.
- Maintaining consistency across implementations.
- Reviewing progress and coordinating integration.

### Codex — Primary engineering agent

- Major engineering implementation.
- Core architecture.
- Complex backend and database work.
- Significant refactoring.
- Technical implementation requiring substantial repository context.

### DeepSeek — Supporting development agent

- Smaller independent implementation tasks.
- Research and investigation.
- Documentation.
- Utility work and miscellaneous development tasks.
- Avoid unnecessarily large tasks requiring extensive project context.

### Claude — Final reviewer and refinement agent

- Independent code review.
- UI/UX improvements.
- Bug identification and fixes.
- Frontend refinement.
- Final polish.
- Verify changes and report unresolved issues.

### Human project owner

- Final architectural decisions.
- Reviewing significant changes.
- Testing and integration approval.
- Project direction and priorities.

## Existing worktrees and recorded workspace ownership

Verified on 2026-12-30 (read-only inspection; do not modify other worktrees):

| Worktree | Branch | Head | Existing recorded owner/role |
|---|---|---|---|
| `~/Projects/FPVFonts` | `main` | `c018704` | Integration workspace |
| `~/Projects/FPVFonts-Core` | `feature/core-v2` | `c018704` + untracked v2 files | Codex (per `WORKSPACE.md` and `DEVELOPMENT.md`): schema, metadata/migration, compatibility profiles, Python build/codecs/tests |
| `~/Projects/FPVFonts-UI` | `feature/ui-v2` | `c018704` + untracked `WORKSPACE.md` and `docs/FRONTEND-PLAN.md` | Recorded as OpenCode in workspace docs: gallery, filters, detail pages, previews/lightbox, converter UI, install docs, styling |

**Unverified/ambiguity to resolve with the owner:** existing worktree
documentation names "OpenCode" as the UI workspace agent, while this role model
defines DeepSeek as supporting agent and Claude as final reviewer. The mapping
between the UI worktree and DeepSeek/Claude is not documented; do not
reassign worktrees, branches, or task ownership based on assumption. Mark the
mapping as unverified until the owner or Coordinator confirms it.

## Collaboration rules

- Respect existing architectural decisions and follow existing patterns; do not
  unilaterally redesign architecture, metadata schemas, generated data formats,
  or shared interfaces.
- Avoid modifying unrelated components or files owned by another workspace.
- Coordinate shared interfaces and generated data structures before changing
  them. Examples: metadata schema, `data/fonts.json`, generated previews and
  font pages, `js/osd/` APIs, and the Python/JS conversion boundary.
- Work on the assigned branch/worktree; never interfere with another agent's
  worktree or branch. Keep `main` for integration and documentation unless a
  task explicitly targets a feature branch.
- Small, focused commits; do not commit secrets, personal information, or
  files that cannot be licensed.
- Do not claim completion without verifying the work (tests, `--check`, or
  manual verification appropriate to the change).

## Documentation maintenance rules

1. Significant architectural changes must be reflected in
   [ARCHITECTURE.md](ARCHITECTURE.md).
2. Meaningful implementation milestones must be reflected in
   [PROJECT_STATE.md](PROJECT_STATE.md).
3. Active assignments and their status must be reflected in
   [CURRENT_TASKS.md](CURRENT_TASKS.md).
4. Significant changes must be recorded in [CHANGELOG.md](CHANGELOG.md).
5. Agents must not claim completion without verifying their work.
6. Agents must not overwrite another agent's task assignments or make
   undocumented architectural changes.
7. When information is uncertain, explicitly mark it as unverified.

## Session handoff checklist

At the start of a session, read in order:

1. [PROJECT_STATE.md](PROJECT_STATE.md) — current verified state and limitations.
2. [CURRENT_TASKS.md](CURRENT_TASKS.md) — active/pending/blocked assignments.
3. [ARCHITECTURE.md](ARCHITECTURE.md) — implemented architecture and interfaces.
4. [CHANGELOG.md](CHANGELOG.md) — recent significant changes.

Before finishing a session, update the relevant `.agents/` files if the change
meets the triggers above, verify claims against actual commands/code, and mark
anything unconfirmed as unverified.
