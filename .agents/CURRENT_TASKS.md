# FPVFonts — Current Tasks

> Updated 2026-12-31 after integration of Core and UI v2 on `main` at merge
> commit `36f4f7c`.

## Completed

| Task | Status |
|---|---|
| Core v2 schema, registry, semantic validator, migration records and generated frontend index | Integrated; `validate_v2.py` and `build_v2_index.py --check` pass |
| Unified v2 gallery, explicit compatibility filtering, detail UI and responsive preview assets | Integrated; Node tests and gallery manifest check pass |
| Preserve the browser converter and install guide in the integrated site | Integrated; Node tests and local release audit pass |
| Prevent unpublished Material OSD artifacts and previews from entering GitHub Pages output | Integrated; publication flags, responsive manifest and Jekyll exclusions checked |
| Merge `feature/ui-v2` into `main` with history preserved | Completed by merge `36f4f7c`; feature branches/worktrees retained |
| Run the requested local integration suite and release audit | Completed; results recorded in [PROJECT_STATE.md](PROJECT_STATE.md) |

## Follow-up

| Task | Status |
|---|---|
| Confirm the pushed `main` commit is published by GitHub Pages and review live routes/assets | Complete for integration push `42d3853`; Pages workflow succeeded, key routes returned 200, and excluded Material paths returned 404 |
| Review the live gallery, filter interaction, representative detail pages, install guide, converter and mobile layout in an interactive browser | HTTP routes and source parity checked; interactive behavior and visual mobile layout remain unverified because no browser binary/automation is available |
| Verify installation procedures against current upstream documentation or hardware | Remains open; retain the guide's existing tested/unverified labels |

## Integration constraints

- Do not infer compatibility from filenames, extensions, dimensions or file
  format. Render only explicit enabled compatibility claims from the v2
  registry.
- Material OSD artifacts and previews remain unpublished and excluded from
  GitHub Pages output until their publication review is cleared.
- Preserve `DEVELOPMENT.md` and worktree-local `WORKSPACE.md`; do not remove
  branches or worktrees as part of integration.
