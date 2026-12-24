# Mordecai AI — Character Animation & Art Direction Baseline Audit

**Phase 0 — Complete Baseline Audit**
**Branch:** `main` (only)
**Repository:** `smokydastona/Mordecai-AI-Android`
**Status:** Baseline established prior to any modification

---

## 1. Executive Summary

The Mordecai AI Android application already ships a dual-avatar system (Mordecai and Morticia) with PNG sprite sheets and a JSON manifest consumed by the Compose UI. However, the current animation content and pipeline fall well short of the production specification:

- Frame counts are **inconsistent** across expressions (8 / 12 / 16 frames) instead of the required **exactly 16 frames per expression**.
- The generator produces motion primarily by **translating the entire portrait** and shifting brightness, plus a few overlaid lines — not genuine component or facial-feature animation.
- The Android renderer reads sprite sheets but hardcodes frame counts in Kotlin rather than treating the manifest as authoritative.
- The visual design system is a restrained "technical instrumentation" dark theme; it has not yet adopted the warm, handcrafted indie-game direction required by this assignment.

The audit below inventories every asset, documents each defect, and sets out the phased remediation plan that the rest of this implementation follows.

---

## 2. Asset Inventory

### 2.1 Source character portraits (backend)

| Location | Count | Format | Notes |
|---|---|---|---|
| `assets/avatar/mordecai/` | 12 files | SVG wrapper + embedded 1024x1024 RGBA PNG | neutral, happy, thinking, focus, concerned, intrigued, surprised, laughing, proud, sleep, unimpressed, wise-smirk |
| `assets/avatar/morticia/` | 12 files | SVG wrapper + embedded 1024x1024 RGBA PNG | same 12 expressions |
| `assets/avatar/manifest.json` | 1 | JSON | per-profile SVG inventory with byte size and SHA-256 |
| `assets/avatar/sprite-manifest.json` | 1 | JSON | aggregated sprite manifest |

**Source portrait nature:** Each SVG is a container with no vector `<path>` data; it embeds a single base64-encoded 1024x1024 RGBA PNG raster portrait. The artwork is pixel-art style.

**Character identity (verified by visual inspection):**

- **Mordecai:** elderly, stocky man; flat cap; heavy brows; large nose; beard stubble; brown jacket over cream shirt. Grumpy, skeptical, weighty presence.
- **Morticia:** elderly woman; curly gray hair; sunglasses resting on head; round spectacles; gold hoop earrings; pearl necklace; leopard-print shirt under maroon cardigan. Grounded neighborhood counterpart — deliberately not a glamorous redesign.

Both characters are rendered consistently at 1024x1024 on transparent/dark backgrounds.

### 2.2 Production animation frames (Android assets)

| Location | Count | Format | Notes |
|---|---|---|---|
| `android-shell/src/main/assets/sprites/mordecai/` | 12 PNG sprite sheets | horizontal strip, RGBA | one sheet per expression |
| `android-shell/src/main/assets/sprites/morticia/` | 12 PNG sprite sheets | horizontal strip, RGBA | one sheet per expression |
| `android-shell/src/main/assets/sprite-manifest.json` | 1 | JSON | per-profile/per-expression frame counts, dimensions, SHA-256 |

### 2.3 Frame-count inventory (current, non-compliant)

| Expression | Mordecai frames | Morticia frames | Required |
|---|---|---|---|
| neutral | 8 | 8 | 16 |
| proud | 8 | 8 | 16 |
| concerned | 8 | 8 | 16 |
| unimpressed | 8 | 8 | 16 |
| sleep | 8 | 8 | 16 |
| happy | 12 | 12 | 16 |
| thinking | 12 | 12 | 16 |
| focus | 12 | 12 | 16 |
| intrigued | 12 | 12 | 16 |
| wise-smirk | 12 | 12 | 16 |
| laughing | 16 | 16 | 16 |
| surprised | 16 | 16 | 16 |

**Total current frames:** 288 (144 per character)
**Required total frames:** 384 (192 per character)
**Deficit:** 96 frames missing; no expression currently meets the 16-frame requirement except `laughing` and `surprised`.

Sheet dimensions confirm the counts: 8-frame sheets are 2048x256; 12-frame sheets are 3072x256; 16-frame sheets are 4096x256.

### 2.4 Android runtime assets

| File | Purpose |
|---|---|
| `android-shell/src/main/assets/avatar/` | Source portrait SVGs (mirror of `assets/avatar/`) |
| `android-shell/src/main/assets/sprites/` | Production sprite sheets |
| `android-shell/src/main/assets/sprite-manifest.json` | Authoritative manifest consumed by `AvatarAssetResolver` |

Android and backend manifests currently agree on paths, counts, and hashes.

---

## 3. Animation Implementation Findings

### 3.1 Generator (`scripts/generate_avatar_sprites.py`)

- **FRAME_COUNTS** hardcodes inconsistent counts (8 / 12 / 16) rather than 16 for every expression.
- **`_shifted()`** applies an affine whole-image translation (dx/dy sine/cosine) plus a brightness envelope. This is the exact "whole-image translation" technique the rules prohibit as a production animation.
- **`_draw_profile_effect()`** draws a couple of static blink lines and brow lines over the whole image; no independent eye/lid/brow/mouth/jaw component animation.
- No skeletal/rig movement, no layered component rigging, no frame-by-frame feature redraw.
- Outputs `avatar/sprites/<profile>/<expression>.png` into `android-shell/src/main/assets/` and copies to `assets/avatar/sprites/`; writes `sprite-manifest.json` to both locations.
- Validates that every frame in a sheet has a unique hash (prevents exact duplicates) but does **not** measure meaningful movement, motion magnitude, or temporal coherence.

**Verdict:** The generator does not produce genuine facial/body movement. Shifting an entire portrait cannot qualify as production animation. It must be replaced.

### 3.2 Validator (`scripts/check_avatar_assets.py`)

- Validates 12 SVGs per profile, embedded PNG decodability, 1024x1024 size, PNG/JPEG format.
- Validates sprite sheets exist and that every frame hash is unique.
- Does **not** validate: exactly 16 frames per expression, correct dimensions (256x256 per frame), frame ordering, manifest completeness vs. expressions, SHA-256 integrity against manifest, duplicate-frame detection across expressions, adjacent-frame discontinuity, transparency/background changes, silhouette consistency, timing metadata, or image-difference/motion analysis.
- Writes `assets/avatar/manifest.json`.

**Verdict:** Substantially weaker than required. Cannot catch static or near-static sequences, abrupt jumps, or manifest/asset drift.

### 3.3 Android renderer (`AvatarComponents.kt`)

- `AvatarAssetResolver.spriteFrameCounts` hardcodes the 8/12/16 frame map in Kotlin — not manifest-driven.
- `expressionPath()` loads single-frame PNGs from `avatar/<profile>/<expression>.png` (non-sheet fallback) — path does not match the sprite-sheet layout.
- `loadSpriteFrame()` decodes a sheet, crops `frameSize x frameSize` where `frameSize = sheet.height`, and caches up to 96 frame bitmaps.
- Caches whole sheets (24 entries) and individual frames (96 entries) in LruCache.
- `AssistantAvatar()` drives frame index via `withFrameMillis`/animation scale, respects `Settings.Global.ANIMATOR_DURATION_SCALE`.
- `ChatAssistantHeader()` reads `ui.avatar.current_emotion` and `assistant_state` from backend state — emotion selection is connected to assistant activity.
- No explicit reduced-motion handling beyond the global duration scale; no expression-transition crossfade; no lifecycle pause when backgrounded documented.

**Verdict:** Functional playback exists but is not manifest-authoritative, does not enforce 16 frames, lacks transition smoothing, and lacks explicit reduced-motion/lifecycle/memory discipline.

### 3.4 Emotion / assistant-state connection

- `ChatScreen` passes `ui.avatar.optString("current_emotion")` and `ui.avatar.optString("assistant_state")` into `ChatAssistantHeader`.
- Backend state drives expression. Listening/thinking/working/responding/success/warning/error/idle states exist in the backend model (per `AppViewModel` / `ShellState`).
- No evidence of a mapping table from assistant state to expression in the inspected UI code; the mapping appears to be backend-supplied via `current_emotion`.

---

## 4. Visual Design Findings

### 4.1 Current design system (`docs/design/MORDECAI_DESIGN_SYSTEM.md`, `MordecaiTheme.kt`)

- **Palette:** near-black ink `#0D0F13`, elevated panel `#1C1F26`, paper `#F3EEE3`, muted `#B7AD96`, gold `#C59A49`, teal `#66B2A5`, error `#D85D63`.
- **Typography:** relies on Material 3 defaults (`headlineMedium`, `bodyMedium`, etc.); no dedicated display or code type scale; no configured font.
- **Components:** Material 3 cards, buttons, inputs, status/empty/error cards; navigation drawer with generic Material icons.
- **Character:** described as "premium technical instrumentation," "dark neutral surfaces," "gold/teal accents," "control rather than decoration."

### 4.2 Gap vs. required direction

The required direction is a warm, handcrafted indie-game world (warm wood, aged brass, parchment, deep forest/muted botanical greens, warm amber lighting, muted cream text, vintage-inspired typography, illustrated textures). The current system is a cool dark technical theme. The required screens (onboarding, home, chat, coding workspace, settings, diagnostics, terminal, device management, error/recovery) are not yet redesigned in the new language.

---

## 5. Android Integration Findings

| Area | Finding |
|---|---|
| Manifest as authoritative source | **No.** Frame counts hardcoded in `AvatarAssetResolver.spriteFrameCounts`. |
| Frame size | Derived as `sheet.height` (256) at runtime; no manifest-driven dimension check. |
| Looping / timing | Frame index incremented per frame; speed tied to animation scale; no explicit timing metadata consumed. |
| Expression transitions | Direct frame-index reset on expression change; no crossfade/anticipation handling. |
| Reduced motion | Reads `ANIMATOR_DURATION_SCALE`; pauses when `<= 0`. No explicit reduced-motion preference beyond system scale. |
| Lifecycle | `LaunchedEffect` tied to composable lifecycle; no explicit background/pause handling documented. |
| Memory | LruCache for sheets (24) and frames (96); whole sheets retained. No per-expression eviction documented. |
| Missing-asset fallback | Falls back to Mordecai neutral, then null; graceful but not expressive. |
| Build integration | `:android-shell:preBuild` depends on `validateAvatarAssets` (`scripts/check_avatar_assets.py`). Invalid assets break the debug build. |

---

## 6. CI / Build Findings

- `.github/workflows/ci.yml`: `docs-sync` (Python `check_docs_sync.py`) then `android-shell` (JDK 17, Android SDK platform-tools / android-35 / build-tools 35.0.0, `:android-shell:testDebugUnitTest`).
- `android-shell/build.gradle.kts`: `compileSdk = 35`, `minSdk = 26`, `targetSdk = 35`, Compose BOM 2024.10.01, Material3, Robolectric for unit tests, Espresso/Compose UI test for instrumentation.
- `validateAvatarAssets` Exec task bound to `preBuild` — so the Android debug/release build will fail if `check_avatar_assets.py` reports failures.
- Release signing requires env vars (`MORDECAI_RELEASE_KEYSTORE_PATH`, etc.); not configured locally, so release build is gated on signing config.

---

## 7. Identified Risks

1. **Inconsistent frame counts** (8/12/16) violate the 16-frame-per-expression requirement; Android hardcoded map must be rewritten in lockstep.
2. **Generator technique** (whole-image shift + brightness) is not production animation; replacing it risks changing all existing sheet hashes — manifests must be regenerated atomically.
3. **Android + backend manifest drift** possible if sprites are regenerated in one location but not the other.
4. **Build tooling missing locally** — no `android.jar`, no `ANDROID_HOME`; Android SDK must be installed before any APK build/install/visual test.
5. **No reduced-motion or lifecycle discipline** could cause battery/perf regressions on lower-powered devices.
6. **Visual redesign scope** is large (12+ destination screens); risk of inconsistent application of the design system.
7. **Pixel-art source portraits** are 1024x1024 rasters inside SVGs — animation must be produced by rigging/redrawing these rasters, not by vector manipulation.

---

## 8. Phased Remediation Plan

| Phase | Goal | Key deliverables |
|---|---|---|
| **0 — Baseline audit** | Document current state, defects, inventory, risks | `docs/design/ANIMATION_AND_ART_DIRECTION_AUDIT.md` (this file) |
| **1 — Rebuild animation pipeline** | Component-rigged genuine animation generator, exactly 16 frames/expression | New `scripts/generate_avatar_sprites.py`, animation spec, 256x256 4096x256 sheets |
| **2 — Produce all 384 frames** | 24 sequences x 16 frames, Mordecai + Morticia, contact sheets + animation previews | All sprite sheets regenerated; per-expression previews |
| **3 — Animation QA** | Strong validator, image-difference analysis, quality report, failure-case tests, CI gate | Updated `scripts/check_avatar_assets.py`, `artifacts/animation-quality-report.md`, tests |
| **4 — Android animation engine** | Manifest-driven renderer, transitions, reduced motion, lifecycle, memory caching | `AvatarComponents.kt` rewrite, unit + instrumentation tests |
| **5 — Design system** | Warm indie-game design system, tokens, typography | `MordecaiTheme.kt`, `docs/design/MORDECAI_DESIGN_SYSTEM.md` |
| **6 — Redesign screens** | Onboarding, home, chat, coding workspace, settings, diagnostics, remaining | Rewritten Compose screens in `MordecaiApp.kt` |
| **7 — Micro-animations** | Transitions, button feedback, loading, progress, environmental | Compose animation additions |
| **8 — Integration & visual testing** | Build, install, run, inspect all 24 animations + screens, performance | APK built & installed, visual inspection artifacts |
| **9 — Final audit + report** | Verify all done criteria, completion report, final commit/push | `docs/design/ANIMATION_OVERHAUL_COMPLETION_REPORT.md` |

Each phase is committed and pushed to `origin/main` before the next begins, per the assignment rules.

---

## 9. Definition of Done (reference)

See the assignment's Definition of Done checklist. Completion requires all 24 animations (16 frames each) verified running in the installed Android application, the design system applied across screens, all tests passing, a successful Android debug build, and the final Git state verified on `origin/main`.

## 10. Subsequent timing integration update

The manifest-driven renderer now consumes `frame_duration_ms` from both the Compose avatar and the accessibility overlay. The checked-in manifests and generator emit `120` milliseconds, with a `50` millisecond lower bound for malformed or overly aggressive values. A missing or unreadable manifest falls back to the same `120` millisecond default. The 12-expression and 16-frame contract is unchanged. Unit coverage verifies the default and a parsed custom duration; `scripts/check_avatar_assets.py` remains the asset integrity gate.
