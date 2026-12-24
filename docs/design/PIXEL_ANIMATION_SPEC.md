# Mordecai AI — Pixel Animation Specification

**Branch:** main  
**Baseline commit:** `39ae4df56bebe07a3d23dd6d87f962b8e8853fa7`  
**Design system:** Lantern & Iron  

## Animation principles

Motion communicates state, improves usability, or reinforces personality.
Animation is restrained, never decorative for its own sake.

- Buttons compress by one visual pixel when pressed.
- Panels appear with short stepped transitions.
- A lantern flickers subtly during startup.
- Status indicators pulse only when meaningful.
- Progress bars fill in discrete segments.
- The avatar reacts when an operation completes.
- Tool execution shows a small working animation.
- Errors trigger restrained feedback.
- Navigation transitions preserve spatial orientation.

## Supported animation values

Defined in `design-system/tokens/animation.json` and mirrored in
`android-shell/src/main/java/ai/mordecai/shell/ui/pixel/PixelAnimation.kt`:

| Token | Value | Purpose |
|-------|-------|---------|
| `instant` | 0 ms | Reduced-motion fallback |
| `fast` | 120 ms | Button press and micro-feedback |
| `standard` | 200 ms | Panel appear and state transitions |
| `slow` | 300 ms | Lantern flicker and environmental motion |

Easing:

| Token | Value | Purpose |
|-------|-------|---------|
| `stepped` | `steps(4)` | Pixel-stepped transitions |
| `smooth` | `cubic-bezier(0.4, 0.0, 0.2, 1)` | Standard easing |
| `press` | `steps(2)` | Button compression |

## Reduced motion

All animation respects:
- Android `ANIMATOR_DURATION_SCALE` (read via `PixelAnimationScale`/`MordecaiAnimationScale`)
- Accessibility reduced-motion preference (`ReducedMotionEnabled`)
- App pause/background state (animation work cancelled)
- Cancellation and state restoration

When animation scale is 0, transitions are instant and sprite animation falls
back to a single static frame.

## Avatar animation

### Profiles and expressions

| Profile | Expressions | Frames per expression | Frame size | Sheet size |
|---------|-------------|----------------------|------------|------------|
| Mordecai | 12 | 16 | 256×256 | 4096×256 |
| Morticia | 12 | 16 | 256×256 | 4096×256 |

Expressions: neutral, happy, thinking, focus, concerned, intrigued,
surprised, laughing, proud, sleep, unimpressed, wise-smirk.

### Animation behavior

- Each animated expression communicates its intended mood through meaningful
  facial or body movement (eyebrows, eyes, eyelids, mouth, head tilt).
- No superficial whole-portrait shifting or brightness-only animation.
- Frame timing is manifest-driven via `AvatarAnimationManifest`.
- Reduced motion falls back to frame 0 (static portrait).
- The overlay sprite loop cancels when the overlay detaches.

### State-to-expression mapping

`expressionForAssistantState` in `AvatarComponents.kt`:

| Assistant state | Expression |
|-----------------|------------|
| listening, thinking | thinking |
| working | focus |
| responding | neutral |
| success | proud |
| warning, error | concerned |
| other | neutral |

`resolveExpression` prioritizes backend-supplied `current_emotion` while
guaranteeing error/warning states are never masked as positive expressions.

### Manifest files

- `assets/avatar/manifest.json` — source SVG portraits with SHA-256
- `assets/avatar/sprite-manifest.json` — backend sprite sheet manifest
- `android-shell/src/main/assets/sprite-manifest.json` — Android build mirror

Validated by `scripts/check_avatar_assets.py` (15 checks including frame
count, dimensions, SHA-256 integrity, motion analysis, silhouette
consistency, and manifest drift).

## Component animation

### PixelButton

Press state uses `steps(2)` easing over 120 ms. Visual compression of one
pixel. Disabled state shows no press animation.

### PixelProgressBar

Fills in 8 discrete segments. Error/success states use copper/moss fill
colors instead of lantern.

### PixelStatusIndicator

Pulses only when status is `pending` or `active`. Static for `default`,
`offline`, `blocked`.

### PixelLoadingIndicator

Stepped rotation or pulse. Disabled when reduced motion is active.

### MordecaiSuccessPulse

`AnimatedVisibility.visible = active` (fixed from historical hard-coded
`visible = true`). Fade in/out over 200 ms.

## Validation

- `scripts/check_avatar_assets.py` — avatar sprite sheet and manifest validation
- `scripts/check_ui_assets.py` — UI asset state, dimension, and provenance validation
- `TokenParityUnitTest` — token synchronization between JSON and Kotlin
- `PixelValidationUnitTest` — contrast thresholds, duplicate definitions, manifest drift
- `PixelComponentStateUnitTest` — button state logic, nine-slice metadata, touch targets

## Known limitations

- No screenshot/golden visual regression coverage for animation states.
- Local Gradle builds not available in this environment; CI builds
  (`debug-smoke.yml`) produce APK artifacts for AndroidHarness testing.
