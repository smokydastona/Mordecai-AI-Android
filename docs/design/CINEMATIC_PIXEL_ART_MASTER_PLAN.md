# Mordecai AI — Cinematic Pixel-Art Overhaul Master Plan

**Branch:** `cinematic-pixel-art-overhaul`
**Baseline commit:** `24b597d59dbdd8de65aa8df704b0097456d44b51`
**Design direction:** Stardew Valley meets Hollow Knight, interpreted as an original Mordecai visual identity
**Execution mode:** Full implementation, not advisory

## Preserved user change

The uncommitted user change to `docs/audit/CI_REMEDIATION_TRACKER.md` was preserved before branching:

- `docs/audit/CI_REMEDIATION_TRACKER.user-preserved.md`

It must not be overwritten or absorbed by this implementation unless the user explicitly requests it.

## Working directory and branch facts

| Item | Value |
| --- | --- |
| Workspace | `/data/user/0/com.androidharness.app/files/github-projects/Mordecai-AI-Android-8ed176cc` |
| Default branch | `main` |
| Baseline local HEAD | `24b597d` |
| Fetched remote HEAD | `origin/main == 24b597d` |
| Implementation branch | `cinematic-pixel-art-overhaul` |
| Branch created at | `06e68ee` |
| Design system | Lantern & Iron |
| License review required | Yes, before any third-party asset reuse |

## Phase sequence

1. Phase 0 — Audit and baseline
2. Phase 1 — Reference repository audit and license matrix
3. Phase 2 — Unified pixel design system implementation
4. Phase 3 — Animation registry and release-blocking validator
5. Phase 4 — Mordecai and Morticia animation reconstruction
6. Phase 5 — Living world environment renderer
7. Phase 6 — Interactive creature system
8. Phase 7 — Android screen migration
9. Phase 8 — Cross-platform parity
10. Phase 9 — Performance and accessibility validation
11. Phase 10 — Final integration, CI verification, release report

## Phase gate rule

Each phase is committed and pushed only after its local acceptance tests and evidence collection pass. No phase exists solely as uncommitted work.

## Deliverable documents

- `docs/design/CINEMATIC_PIXEL_ART_MASTER_PLAN.md`
- `docs/design/PIXEL_ART_SCREEN_INVENTORY.md`
- `docs/design/ANIMATION_REGISTRY.md`
- `docs/design/ANIMATION_QUALITY_REPORT.md`
- `docs/design/CREATURE_BEHAVIOR_SPEC.md`
- `docs/design/REFERENCE_REPOSITORY_AUDIT.md`
- `docs/design/ASSET_LICENSE_MATRIX.md`
- `docs/design/CROSS_PLATFORM_VISUAL_ACCEPTANCE.md`
- `docs/design/DEVICE_VISUAL_TEST_RESULTS.md`
- `docs/design/FINAL_PIXEL_ART_RELEASE_REPORT.md`
- Machine-readable task registry with task ID, status, dependencies, files, tests, evidence, commit SHA, blockers, acceptance criteria

## CI integration notes

- The Compose pixel token adapter exposes `Int.toColor()` in `PixelTokens.kt`, keeping ARGB design tokens usable by the theme, borders, world renderer, and migrated screens.
- The CI workflow runs documentation synchronization before target parity and Android compilation, so implementation changes require a corresponding `docs/` update.

## Final status values

- `PASS` — every required acceptance gate verified on final remote commit
- `BLOCKED` — independently completed as far as possible, with external blockers documented
- `FAIL` — required implementation or validation failed
