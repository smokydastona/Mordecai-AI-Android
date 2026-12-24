# Mordecai AI — Lantern & Iron Pixel UI Baseline Audit

**Branch:** main  
**Baseline commit:** `39ae4df56bebe07a3d23dd6d87f962b8e8853fa7`  
**Remote:** `origin/main == 39ae4df56bebe07a3d23dd6d87f962b8e8853fa7`  
**Working tree:** clean  
**Audit scope:** android-shell UI, overlay, assets/avatar pipeline, Android XML fallback layouts, MordePi dashboard/CI/CLI interfaces, tests, CI workflows.
**Phase 0 status:** Complete — remote baseline fetched and SHA recorded; no local feature branch created; all work targets `main`.

---

## 1. Current UI architecture

| Item | Finding | Source |
|------|---------|--------|
| UI stack | Jetpack Compose over Material 3, one monolithic Compose shell | `android-shell/src/main/java/ai/mordecai/shell/ui/MordecaiApp.kt` |
| Theme | `MordecaiTheme` wraps `MaterialTheme` with warm colors but conventional rounded shapes; `PixelTheme` exists as a separate adapter | `MordecaiTheme.kt`, `PixelTheme.kt` |
| Navigation routes | 17 destinations: Home, Chat, Code, Terminal, Projects, Files, Git, Models, Providers, Agents, Devices, Tools, Plugins, Tasks, History, Diagnostics, Settings | `AppDestinations.kt` lines 12–33 |
| Destination icons | `PixelIconCatalog` already maps all 18 destinations; verify no remaining repeated Material icons | `AppDestinations.kt`, `PixelIcons.kt` |
| Onboarding | Compose screen inside `MordecaiApp.kt` | `OnboardingScreen`, line 478 |
| Home | Compose screen | `HomeScreen`, line 597 |
| Chat | Compose screen | `ChatScreen`, line 643 |
| Coding Workspace | Compose screen | `CodingWorkspaceScreen`, line 741 |
| Terminal | Compose screen wrapping `MordecaiTerminal` | `TerminalScreen`, line 802 |
| Files | Compose screen | `FilesScreen`, line 827 |
| Projects | Compose screen | `ProjectsScreen`, line 946 |
| Git | Compose screen | `GitScreen`, line 963 |
| Models | Compose screen | `ModelsScreen`, line 1241 |
| Providers | Compose screen | `ProvidersScreen`, line 984 |
| Agents | Compose screen | `AgentsScreen`, line ... |
| Devices | Compose screen | `DevicesScreen`, line ... |
| Tools | Compose screen | `ToolsScreen`, line ... |
| Plugins | Compose screen | `PluginsScreen`, line ... |
| Tasks | Compose screen | `TasksScreen`, line ... |
| History | Compose screen | `HistoryScreen`, line ... |
| Diagnostics | Compose screen | `DiagnosticsScreen`, line ... |
| Settings | Compose screen | `SettingsScreen`, line ... |
| Legacy XML settings | Active fallback screen `SettingsActivity` inflating `activity_settings.xml` | `SettingsActivity.kt:95-105`, `activity_settings.xml` |
| Legacy XML main | `activity_main.xml` present but not inflated by `MainActivity` | `MainActivity.kt`, `activity_main.xml` |

### Design system status

`MordecaiTheme.kt` defines a warm custom palette but retains conventional Material semantics:
- `MordecaiShapeSmall` = 4dp rounded, `Medium` = 8dp, `Large` = 12dp, `Full` = 20dp
- Typography scales use default Compose type, no font-family configuration
- No nine-slice metadata, no pixel-grid alignment specification, no nearest-neighbor sampling rule

XML fallback surfaces:
- `themes.xml` uses `Theme.Material3.DayNight.NoActionBar`
- `colors.xml` has only five colors: surface, panel, on_surface, on_surface_variant, accent
- `panel_background.xml` uses an 18dp rounded rectangle

## 2. Confirmed defects

| # | Component | Defect | Evidence | Preferred correction |
|---|-----------|--------|----------|----------------------|
| 1 | `AppDestinations.kt` | Repeated generic Material icons for unrelated destinations | Lines 22–38 repeat Home, Build, Memory, Extension | Replace with unified pixel icon catalog |
| 2 | `MordecaiTheme.kt` | Conventional rounded Compose shapes, no pixel-stepped border tokens | Lines 68–71 define rounded corners | Replace with pixel-stepped corner/border tokens |
| 3 | `MordecaiMicroAnimations.kt` | `MordecaiSuccessPulse` ignored `active`; `visible = true` hard-coded | Historical baseline line 39 | Fixed: `AnimatedVisibility.visible = active` |
| 4 | `panel_background.xml` | Conventional rounded Material fallback panel | Line 3: `android:radius="18dp"` | Replace with pixel-stepped corner border |
| 5 | `MordecaiApp.kt` | All screens in one large file; duplicate `PixelButton` declarations | Historical baseline lines 233–273 | Duplicate declaration fixed; screen decomposition remains open |
| 6 | `MordecaiApp.kt` | Missing pixel-component imports | Historical baseline import block | Fixed in the core shell migration commit |
| 7 | `MordecaiApp.kt` | Duplicate `ModalDrawerSheet`/`ModalNavigationDrawer` imports | Historical baseline lines 43–45 and 56–57 | Fixed in the core shell migration commit |

## 3. Visual inconsistencies

| Area | Issue | File |
|------|-------|------|
| Navigation icons | Generic Material icons, repeated across unrelated routes | `AppDestinations.kt` |
| Panel shapes | Rounded Material cards and 18dp rounded XML drawable | `MordecaiTheme.kt`, `panel_background.xml` |
| Chat bubbles | Material Card-based chat bubbles | `WarmChatBubble`, `MordecaiApp.kt` line 700 |
| Typography | No dedicated pixel-inspired display font, no monospace development font tokens | `MordecaiTheme.kt` lines 42–65 |
| Settings | Classic Android Views not yet themed to match Compose shell | `SettingsActivity.kt`, `activity_settings.xml` |
| Overlay | Classic Views overlay, no shared token system | `MordecaiOverlay.kt` |
| Loader | `CircularProgressIndicator` conventional Material spinner | `WarmLoadingIndicator`, line 459 |

## 4. Technical limitations

| Limitation | Impact | File |
|------------|--------|------|
| No nine-slice panel rendering | Panels distort at non-standard sizes | `MordecaiTheme.kt`, `MordecaiApp.kt` |
| No compressed-pixel scaling rule | Pixel assets may blur at high density | `AvatarComponents.kt`, manifest |
| No token synchronization check | Manual edits can drift tokens from UI | `MordecaiTheme.kt` |
| No pixel icon catalog | Generic icons remain everywhere | `AppDestinations.kt` |
| Shared assets mirrored between Android and backend | Manifest drift risk | `assets/avatar/sprite-manifest.json`, `android-shell/src/main/assets/sprite-manifest.json` |

## 5. Historical findings already fixed

| Historical concern | Status at baseline | Evidence |
|--------------------|-------------------|----------|
| Avatar frame counts inconsistent (8/12/16) | Current manifests and generator report exactly 16 frames per expression | `assets/avatar/sprite-manifest.json`, `android-shell/src/main/assets/sprite-manifest.json` |
| Avatar generator not component-rigged | `scripts/generate_avatar_sprites.py` authors component-rigged keyframe curves | `scripts/generate_avatar_sprites.py` architecture section |
| Renderer hardcodes frame counts | Manifest-driven renderer, falls back to manifest defaults | `AvatarAnimationManifest.parseJson`, lines 91–119 |
| Animation assets not validated | `scripts/check_avatar_assets.py` performs 15 asset checks | `scripts/check_avatar_assets.py` |

## 6. Unverified concerns

| Concern | Why unverified | Required validation |
|---------|----------------|---------------------|
| Artistic quality of generated avatar sequences | Automated checks cannot prove facial/body motion quality | Visual inspection of sprite previews |
| Contrast ratios for proposed tokens | No automated contrast audit run yet | Contrast validation for all semantic states |
| Dynamic font scaling behavior | Not exercised at 320x640, tablet, landscape, enlarged scale | Compose UI tests + device testing |
| Local build execution in this environment | `./gradlew assembleDebug` was not run in this session | Build test in CI or local environment |
| AndroidHarness installed-device testing | No device session confirmed in this planning pass | Install APK and inspect every route |
| CI run status for proposed changes | No CI triggered yet | Inspect GitHub Actions after push |

## 7. Migration surface inventory

All 17 Compose destinations in `MordecaiApp.kt` are in scope for migration to the Lantern & Iron design system. The active `SettingsActivity` XML screen and `activity_settings.xml` fallback are in scope for token styling or Compose migration. `activity_main.xml` fallback is retained only; its purpose must be documented and any user-facing fallback UI must be visually consistent.

## 8. Upstream research references

The ten required upstream repositories are scheduled for Phase 1. Their inspected SHAs will be recorded in `docs/design/UPSTREAM_PIXEL_UI_RESEARCH.md`, including license, asset provenance, attribution requirements, and rejected integrations.

---

**Audit author:** AndroidHarness  
**Audit basis:** Source inspection only; no APK runtime validation was possible in this session.
