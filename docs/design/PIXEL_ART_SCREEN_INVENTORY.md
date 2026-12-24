# Mordecai AI — Pixel Art Screen Inventory

**Branch:** `cinematic-pixel-art-overhaul`
**Baseline commit:** `06e68ee88d3a49ab8dc847959720e04cf8ed76f8`
**Design system:** Lantern & Iron
**Art direction:** Stardew Valley meets Hollow Knight — original Mordecai visual identity
**Inventory date:** Phase 0 of cinematic pixel-art overhaul

This document inventories every reachable graphical surface in the baseline repository. It is a working inventory: it will be updated as screens are migrated in Phase 2 and Phase 7.

---

## 1. Android Compose destinations

All destinations are declared in `android-shell/src/main/java/ai/mordecai/shell/ui/AppDestinations.kt` and composed in `MordecaiApp.kt`.

| # | Destination | Route | Screen class | Current state | Migrated to pixel system? | Notes |
|---|-------------|-------|--------------|---------------|--------------------------|-------|
| 1 | Home | `home` | `HomeScreen()` | Lantern & Iron components, warm workshop surface | Partial | Needs living world background and avatar animation integration |
| 2 | Chat | `chat` | `ChatScreen(ui, viewModel)` | Character dialogue, pixel bubbles, assistant avatar | Partial | Needs living chat background and reaction creatures |
| 3 | Coding Workspace | `code` | `CodeScreen(ui)` | Technical workspace framing | No | Needs workshop/study scene, terminal framing, tools |
| 4 | Terminal | `terminal` | `TerminalScreen()` | Pixel console framing | No | Needs instrument panel, status lights |
| 5 | Projects | `projects` | `ProjectsScreen(ui)` | Project list | No | Needs task timeline |
| 6 | Files | `files` | `FilesScreen()` | File browser | No | Needs parchment ledger styling |
| 7 | Git | `git` | `GitScreen(ui, viewModel)` | Git surface | No | Needs branching UI |
| 8 | Models | `models` | `ModelsScreen(ui, viewModel)` | Model management | No | Needs library/study framing |
| 9 | Providers | `providers` | `ProvidersScreen(ui)` | Provider surfaces | No | Needs gateway UI |
| 10 | Agents | `agents` | `AgentsScreen()` | Agent surfaces | No | Needs creature/task pairing |
| 11 | Devices | `devices` | `DevicesScreen(ui, viewModel)` | Device/hive dashboard | No | Needs village/constellation scene |
| 12 | Tools | `tools` | `ToolsScreen(ui)` | Tool surfaces | No | Needs workshop tools |
| 13 | Plugins | `plugins` | `PluginsScreen(ui)` | Plugin surfaces | No | Needs modular panel framing |
| 14 | Tasks | `tasks` | `TasksScreen(ui)` | Task list | No | Needs quest-scroll styling |
| 15 | History | `history` | `HistoryScreen(ui)` | History journal | No | Needs parchment journal |
| 16 | Diagnostics | `diagnostics` | `DiagnosticsScreen(ui)` | Diagnostics | No | Needs instrument panel |
| 17 | Settings | `settings` | `SettingsScreen(shell, viewModel)` | Settings | No | Needs workshop ledger/book |

**Total:** 17 Compose destinations.

---

## 2. Android fallback XML surfaces

| Surface | File | Current state | Migrated? | Notes |
|---|------|---------------|-----------|-------|
| Main activity | `android-shell/src/main/res/layout/activity_main.xml` | ScrollView + WebView dashboard, `panel_background.xml` | No | Needs pixel framing |
| Settings activity | `android-shell/src/main/res/layout/activity_settings.xml` | ScrollView, radio groups, Material icon buttons | No | Needs pixel settings panel |
| Back button | `activity_settings.xml` line 30 | `@android:drawable/ic_media_previous` | No | Replace with pixel icon |
| Colors | `android-shell/src/main/res/values/colors.xml` | Lantern & Iron base palette | Partial | Add atmosphere and state tokens |
| Theme | `android-shell/src/main/res/values/themes.xml` | Material3 DayNight, pixel button widget | Partial | Pixel-stepped geometry |
| Button drawable | `android-shell/src/main/res/drawable/pixel_button.xml` | State selector, brass fill | Partial | Add focus/pressed/disabled styling |
| Panel drawable | `android-shell/src/main/res/drawable/panel_background.xml` | Forest fill, 0dp corners, 2dp outline | Partial | Nine-slice panel |
| Strings | `android-shell/src/main/res/values/strings.xml` | App strings | Yes | No graphical change |

---

## 3. Accessibility overlay

| Surface | File | Current state | Migrated? | Notes |
|---|------|---------------|-----------|-------|
| Overlay | `android-shell/src/main/java/ai/mordecai/shell/overlay/MordecaiOverlay.kt` | Pixel color tokens, rectangular borders, 48dp buttons | Partial | Needs creature accessibility exclusions and reduced-motion settings |
| Accessibility config | `android-shell/src/main/res/xml/mordecai_accessibility_config.xml` | Accessibility service config | Yes | No graphical change |
| Network security | `network_security_config.xml` | Network config | Yes | No graphical change |

---

## 4. Avatar animation system

| Asset | Path | Count | Format | Status |
|---|---|---|---|---|
| Source portrait SVGs | `assets/avatar/mordecai/*.svg` | 12 | SVG wrapper + embedded 1024x1024 RGBA PNG | Exists, project-authored |
| Source portrait SVGs | `assets/avatar/morticia/*.svg` | 12 | SVG wrapper + embedded 1024x1024 RGBA PNG | Exists, project-authored |
| Source manifest | `assets/avatar/manifest.json` | 1 | JSON | Exists |
| Source sprite manifest | `assets/avatar/sprite-manifest.json` | 1 | JSON | Exists |
| Android sprite sheets | `android-shell/src/main/assets/sprites/mordecai/*.png` | 12 | horizontal 4096x256 RGBA | Exists |
| Android sprite sheets | `android-shell/src/main/assets/sprites/morticia/*.png` | 12 | horizontal 4096x256 RGBA | Exists |
| Android sprite manifest | `android-shell/src/main/assets/sprite-manifest.json` | 1 | JSON | Exists |
| Avatar renderer | `android-shell/src/main/java/ai/mordecai/shell/ui/AvatarComponents.kt` | 1 | Kotlin | Exists, needs manifest-driven rewrite |
| Sprite generator | `scripts/generate_avatar_sprites.py` | 1 | Python | Exists, needs component rigging |
| Asset validator | `scripts/check_avatar_assets.py` | 1 | Python | Exists, needs strengthening |

**Expressions per character:** 12  
**Required frames per expression:** 16  
**Required total frames:** 384  
**Required frame size:** 256x256  
**Required sheet size:** 4096x256 per expression

Existing audit documentation claims all 384 frames exist at the required resolution, but the audit also documents inconsistent frame counts in older versions. Baseline verification must reconcile the actual sheets against the manifest and frame counts.

---

## 5. Pixel component library

| File | Contents | Status |
|---|---|---|
| `PixelTokens.kt` | Colors, spacing, radii, typography, animation durations | Exists; needs atmosphere/state extensions |
| `PixelTheme.kt` | `PixelTheme()` Compose theme, `PixelDarkColors` | Exists; still uses `RoundedCornerShape` |
| `PixelTypography.kt` | `PixelFonts`, `PixelTypeStyles` | Exists; fonts not bundled yet |
| `PixelBorders.kt` | `PixelCorners`, `PixelStrokes`, `PixelNineSlice` metadata | Exists; no nine-slice renderer |
| `PixelAnimations.kt` | `ReducedMotionEnabled`, `PixelTransitionMs`, `PixelSuccessPulse` | Exists; fade/visibility only |
| `PixelComponents.kt` | PixelPanel, PixelCard, PixelButton, PixelTextField, PixelToggle | Exists; needs full state catalog |
| `PixelComponents2.kt` | PixelStatusIndicator, PixelDropdown, PixelSnackbar, etc. | Exists; incomplete catalog |
| `PixelIcons.kt` | `PixelIconCatalog` vector icons | Exists; 17 destinations covered |

---

## 6. Animation sources in repository

| Source type | Files | Status |
|---|---|---|
| Compose animation code | `PixelAnimations.kt`, `MordecaiMicroAnimations.kt`, `MordecaiApp.kt` | Fade/visibility transitions only |
| Sprite sheets | `assets/avatar/sprites/`, `android-shell/src/main/assets/sprites/` | 24 sequences x 16 frames baseline |
| Generator | `scripts/generate_avatar_sprites.py` | Component-rigged pipeline exists |
| Validator | `scripts/check_avatar_assets.py` | Basic structural validation |
| Quality report | `artifacts/animation-quality-report.md` | 24 sequences, all passing per old report |
| Tests | `tests/test_animation_validation.py` | Includes allowed loop-closure duplicate (incompatible with new policy) |
| Android tests | `AvatarAnimationIntegrationTest.kt`, `AvatarProfileUnitTest.kt` | Frame-count and path tests |
| Animation tokens | `design-system/tokens/animation.json` | Durations and easing defined |
| Python/web animation | `src/mordecai/dashboard.py` | Need CSS audit |
| MordePi animation | `mordepi/` | Headless/service; no graphical shell found |

---

## 7. Web dashboard

| Surface | File | Current state | Migrated? | Notes |
|---|------|---------------|-----------|-------|
| Embedded dashboard | `src/mordecai/dashboard.py` | Python web dashboard | No | CSS needs Lantern & Iron palette audit |

---

## 8. Design tokens

| File | Contents | Status |
|---|---|---|
| `design-system/tokens/colors.json` | Base, semantic, surface, text, outline colors | Exists |
| `design-system/tokens/typography.json` | Font families and scale | Exists |
| `design-system/tokens/radii.json` | Pixel-stepped radii | Exists |
| `design-system/tokens/borders.json` | Corners, strokes, nine-slice geometry | Exists |
| `design-system/tokens/spacing.json` | 4dp grid, touch targets | Exists |
| `design-system/tokens/icon-map.json` | 17 destination icons with licenses | Exists |
| `design-system/tokens/animation.json` | Durations, easing, examples | Exists |

---

## 9. Asset provenance

| Register | File | Status |
|---|---|---|
| Asset provenance | `docs/design/ASSET_PROVENANCE.md` | Exists; covers borders, buttons, panels, textures, icons, decorations, states |
| UI asset validator | `scripts/check_ui_assets.py` | Exists; validates SVG, PNG, manifest, states |

---

## 10. CI workflows relevant to visual validation

| Workflow | File | Relevant jobs |
|---|---|---|
| CI | `.github/workflows/ci.yml` | docs-sync, mordepi, parity-check, android-shell, test, release-gate, final |
| Debug smoke | `.github/workflows/debug-smoke.yml` | smoke, Python, Gradle build |
| Release | `.github/workflows/release.yml` | verify CI gate, build-and-sign, verify-publish |
| CodeQL | `.github/workflows/codeql.yml` | Python analysis |
| Mordeflori | `.github/workflows/build-mordeflori-image.yml` | garden image build |
| MordePi | `.github/workflows/build-mordepi-image.yml` | OS image build |

---

## 11. Known baseline gaps

1. No nine-slice renderer implementation despite `PixelNineSlice` metadata.
2. `PixelTheme.kt` uses `RoundedCornerShape`, contradicting pixel-stepped geometry rule.
3. Fonts (`Press Start 2P`, `Inter`, `JetBrains Mono`) are declared but not bundled as TTF assets.
4. Avatar generator uses whole-image translation/brightness rather than genuine component rigging (per older audit).
5. `tests/test_animation_validation.py::test_loop_closure_duplicate_is_allowed` explicitly allows a duplicate first/last frame, which violates the new no-duplicate policy.
6. No living world renderer package exists (`ui/world/`).
7. No creature system exists (`ui/world/creatures/`).
8. No animation quality gate validator for all animations exists (`scripts/animation/validate_all.py`).
9. No `docs/design/REFERENCE_REPOSITORY_AUDIT.md` or `docs/design/ASSET_LICENSE_MATRIX.md` exist.
10. Android debug build cannot be verified locally until Android SDK is installed.

---

## 12. Phase 0 completion criteria

- [x] All reachable Android Compose destinations inventoried
- [x] Android XML fallback screens inventoried
- [x] Accessibility overlay inventoried
- [x] Avatar sprite sheets and manifests inventoried
- [x] Pixel component library inventoried
- [x] Animation sources inventoried
- [x] Web dashboard inventoried
- [x] Design tokens inventoried
- [x] Asset provenance register inventoried
- [x] CI workflows inventoried
- [x] Known baseline gaps documented

**Next:** Phase 1 — Reference repository audit and license matrix.
