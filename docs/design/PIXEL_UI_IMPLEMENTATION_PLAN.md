# Mordecai AI — Lantern & Iron Pixel UI Implementation Plan

**Branch:** main  
**Baseline commit:** `39ae4df56bebe07a3d23dd6d87f962b8e8853fa7`  
**Remote confirmed:** `origin/main == 39ae4df56bebe07a3d23dd6d87f962b8e8853fa7`  
**Working tree:** clean  
**Approved by:** user plan approval  
**Branch policy:** No new branches; all work targets `main`.

## Execution policy

- One branch only: `main`. No feature branch will be created.
- Commit after every successfully validated phase.
- Push each committed phase immediately.
- Do not delete completed work to make CI pass.
- Do not bypass failing tests or suppress accessibility failures.
- Use conventional commit messages matching the assignment examples.
- Prefer atomic coherent batches; do not accumulate the whole overhaul in one uncommitted change.

## Phase sequence

### PHASE 0 — Repository baseline (in progress)

1. Record baseline SHA `39ae4df56bebe07a3d23dd6d87f962b8e8853fa7`.
2. Confirm `origin/main == 39ae4df56bebe07a3d23dd6d87f962b8e8853fa7`.
3. Inventory surfaces, components, assets, build paths, tests, CI.
4. Create `docs/design/PIXEL_UI_BASELINE_AUDIT.md` with confirmed defects, visual inconsistencies, technical limitations, historical fixes, and unverified concerns.
5. Update stale baseline SHA references in all design documents.
6. Validate docs sync checks, commit, push.

### PHASE 1 — Research and licensing

1. Inspect each upstream repository at its recorded SHA:
   - Shattered Pixel Dungeon: `f04c9b092c9ebd8f7b2bb1e23fc67c30a39c3200`
   - Emberpath Idle: `f0262b76e593ef7e597ec45bed029e48e7de996a`
   - Pixel UI Fantasy Free: `1b321ac44c8e55f89ba9aeae92f7b4feff5c2df1`
   - RPGUI: `048859e6e1a73bd8f5615555609db098beba4e9c`
   - Pixelorama: `9d7d2427a1c8e96d2982795df99a01bd693c3f70`
   - Mindustry: `40da0047a1b78bd11d384ca5ea82e5722b84e0b5`
   - Papercade: `0423f3d9b0dae3d7e59e2c2fc4387fe9bed76fa6`
   - Arcanum UI: `b9decea7c0e3c154a4cd4c06c4fb07806805803d`
   - Pixelarticons: `c9ecc2da61afde85dbe539025e3d931c6152ad75`
   - NES.css: `b1cc9944aae3274461c747d7ad1cab31df45e78c` on default branch `develop` (corrects stale `master`/`e7ef4f4...` entry)
2. Read README, license, implementation directories, examples, design docs.
3. Separate source-code licenses from artwork, fonts, icons, textures.
4. Reject assets with unknown/incompatible provenance.
5. Create `docs/design/UPSTREAM_PIXEL_UI_RESEARCH.md` with comparison matrix: source, feature, applicable Mordecai surface, technical adaptation, license, asset provenance, implementation status.
6. Create/update `docs/design/ASSET_PROVENANCE.md`.
7. Validate docs sync, commit, push.

### PHASE 2 — Design system

1. Establish single token source under `design-system/tokens/`:
   - `colors.json`
   - `typography.json`
   - `spacing.json`
   - `borders.json`
   - `radii.json`
   - `animation.json`
   - `icon-map.json`
   - `assets/provenance.json`
2. Define Lantern & Iron tokens:
   - `midnight #10191D`
   - `forest #263533`
   - `deepWood #594338`
   - `brass #D0A65B`
   - `parchment #E9DCC4`
   - `sage #789D91`
   - `charcoal #192326`
   - `copper #B66A4D`
   - `moss #86A56F`
   - `lantern #E6B96C`
3. Add semantic state tokens: disabled, warning, error, selected, hover, pressed, success, offline, pending, active, blocked.
4. Replace rounded Material geometry with pixel-stepped border and corner tokens.
5. Add Compose adapters under `ai.mordecai.shell.ui.pixel`:
   - `PixelTheme.kt`
   - `PixelTokens.kt`
   - `PixelBorders.kt`
   - `PixelTypography.kt`
   - `PixelAnimations.kt`
   - `PixelIcons.kt`
   - `PixelAssets.kt`
   - `PixelComponents.kt`
6. Add View/XML resource equivalents for active settings and overlay surfaces.
7. Add token synchronization, duplicate definition, undefined asset reference, and unused asset checks.
8. Add unit tests for token parsing, parity, semantic colors, dynamic font scaling.
9. Build and test before committing, then commit and push.

### PHASE 3 — Pixel component library

Implement production components with full state support:
- Panels, cards, buttons, icon buttons
- Text/code fields
- Toggles, checkboxes, radios, sliders
- Progress bars, status indicators, status cards
- Navigation items, tabs
- Tooltips, dialogs, confirmation dialogs, dropdowns
- Snackbars, toasts
- List items, dividers, empty/error/loading states
- Permission, model, device, terminal, editor, avatar frames

Requirements:
- Minimum 48dp touch targets
- Accessible semantics and content descriptions
- Keyboard and focus handling
- Dynamic font scaling
- Reduced motion
- Cached decoded assets, no repeated bitmap allocation during recomposition
- Responsive narrow/landscape layouts
- Nine-slice panel rendering where appropriate

Add Compose UI tests for component states and interactions. Commit and push after tests pass.

### PHASE 4 — Pixel assets and icon catalog

1. Create original Mordecai pixel icon catalog.
2. Use only verified MIT-licensed Pixelarticons where suitable.
3. Custom-design missing icons.
4. Replace repeated Material icons in `AppDestinations.kt` and all dialogs/overlays/settings/notifications.
5. Add icon metadata: destination, source, license, resource ID, tint behavior, accessibility label.
6. Create original borders, button states, panel interiors, title ornaments, dialog pointers, dividers, loading indicators, status effects, decorative motifs, background accents.
7. Add asset validation scripts: dimensions, alpha, nearest-neighbor integrity, manifests, hashes, duplicates, missing states, nine-slice metadata, file size.
8. Commit and push after validation.

### PHASE 5 — Core Android interface

Migrate and validate:
- Onboarding
- Home/workshop
- Chat
- Navigation
- Settings
- Appearance section

Preserve Standard Mode, Full Installation disclosure, permissions, backend recovery, model/provider state, all existing actions.

Migrate or token-style `SettingsActivity`/`activity_settings.xml`; document retained fallback `activity_main.xml`.

Commit and push after validation.

### PHASE 6 — Engineering workspace

Migrate and regression-test:
- Coding workspace
- Terminal
- Projects
- Files
- Git
- Tasks

Keep code and terminal content sharp, no textures behind code. Preserve selection, copying, scrolling, ANSI colors, streaming, command input, keyboard behavior.

Commit and push after validation.

### PHASE 7 — AI/infrastructure screens

Migrate:
- Models
- Providers
- Agents
- Devices/Hive
- Tools
- Plugins
- History
- Diagnostics

Preserve factual status, capability, permission, credential, health, storage, connectivity semantics.

Commit and push after validation.

### PHASE 8 — Character and motion integration

1. Treat sprite manifest as authoritative.
2. Verify all 24 expression sequences, 16 frames per expression, dimensions, hashes, Android/backend parity.
3. Reconcile historical animation audit with current generated assets.
4. Fix `MordecaiSuccessPulse` `active` parameter.
5. Add portrait frames, nameplates, expression transitions, listening/thinking/speaking/tool execution/error/completion states.
6. Add reduced-motion and lifecycle cancellation.
7. Add animation state/transition tests.
8. Commit and push after validation.

### PHASE 9 — Cross-platform parity

1. Apply pixel frames and token-backed colors to Android overlay, preserving dismissal/accessibility/non-obstruction.
2. Inventory actual MordePi desktop/headless/garden/first-boot/CLI/API surfaces.
3. Implement only against existing interfaces.
4. Add shared token exports for FastAPI dashboard CSS variables.
5. Provide CLI palette and Unicode/ASCII decoration, disabled for machine-readable output.
6. Document unsupported MordePi graphical surfaces without fabricating them.
7. Create `docs/design/CROSS_PLATFORM_THEME_PARITY.md`.
8. Commit and push.

### PHASE 10 — Regression audit

1. Add screenshot coverage for compact portrait, standard phone, large phone, landscape, tablet, enlarged font, reduced motion, keyboard open, offline, long code/log.
2. Create `docs/design/VISUAL_REGRESSION_MATRIX.md`.
3. Run unit tests, Compose tests, avatar validation, asset checks, docs checks, Android builds.
4. Measure cold startup, screen switching, memory, frame timing, animation responsiveness.
5. Use AndroidHarness when APK matches source SHA.
6. Fix verified regressions in separate batches; re-test, commit, push.

### PHASE 11 — CI verification and delivery

1. Inspect CI runs for final commit SHA only.
2. Verify docs sync, Android unit tests, Android build, MordePi validation, parity, debug smoke, plugin, CodeQL.
3. Diagnose failures at root cause.
4. Create `docs/design/PIXEL_COMPONENT_CATALOG.md`, `PIXEL_ANIMATION_SPEC.md`, `PIXEL_UI_FINAL_AUDIT.md`.
5. Record final SHA, branch, migrated surfaces, test commands/results, CI links, screenshots, licensing, performance, accessibility, unresolved defects, untested scenarios.
6. Commit and push.

## Acceptance checkpoints

No phase completes without:
- Documentation written
- Automated checks passing
- Relevant tests passing
- Commit pushed to `origin/main`
