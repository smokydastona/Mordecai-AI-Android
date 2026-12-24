# Mordecai Design System — Lantern & Iron

## Art Direction

Mordecai uses Lantern & Iron: handcrafted, warm but atmospheric, dark without being visually muddy, Gothic without excessive ornamentation, detailed without clutter, nostalgic without childishness, and distinctive without interfering with productivity. The visual language is designed for long engineering sessions: dark neutral surfaces, compact status information and warm brass/amber accents that communicate control rather than decoration.

## Principles

- One product, consistent across onboarding, workspace, settings and diagnostics.
- Information density without visual clutter.
- Explicit success, warning, error, loading and blocked states.
- Offline/hostile-environment failure paths remain readable and actionable.
- Reduced-motion and older-device compatibility take priority over effects.

## Color

| Role | Color |
|---|---|
| Primary background / Ink | `#0D0F13` |
| Elevated panel | `#1C1F26` |
| Primary text / Paper | `#F3EEE3` |
| Muted text | `#B7AD96` |
| Primary accent / Gold | `#C59A49` |
| Secondary accent / Teal | `#66B2A5` |
| Error | `#D85D63` |
| Outline variant | `#4A4D50` |

## Typography

- Screen titles: `headlineMedium` or `titleLarge`
- Section labels: `labelLarge`
- Card titles: `titleMedium` / `titleSmall`
- Body: `bodyMedium`
- Supporting text: `bodySmall`
- Technical status: `labelSmall`

## Components

- `MordecaiTheme`: centralized Compose Material 3 color scheme.
- Cards: neutral elevated surfaces with restrained spacing.
- Navigation: text-labelled Material 3 drawer entries in a `LazyColumn`.
- Buttons: Material 3 primary controls; no decorative controls without actions.
- Inputs: explicit labels and visible enabled/loading/error state.
- Status cards: title, primary value and supporting detail.
- Dialogs/sheets: retain explicit confirmation and reversible actions.
- Empty/loading/error states: plain-language text and recovery action.

## Accessibility

- Do not remove labels for icon-only controls.
- Preserve minimum 48dp touch targets for primary actions.
- Support dynamic font scale and long text wrapping.
- Preserve contrast; do not rely on color alone for status.
- Avoid animation where motion-reduction behavior is unavailable.

## Responsive Layout

- Use vertical scrolling for onboarding and the destination drawer.
- Stack controls on narrow screens.
- Test at least 320x640, modern 1080p and tablet configurations.
- Keep bottom input controls above the soft keyboard.

## Current Implementation Review — 2026-12-14

The Compose shell uses one centralized dark Material 3 color scheme and reusable status, empty, and error cards. This provides a consistent base, but does not yet satisfy the full art direction:

- Typography currently relies on Material defaults; there is no dedicated display/code type scale or font configuration.
- Navigation repeats generic Build, Memory, Home, and Extension icons; there is no distinctive visual motif across screens.
- No custom screen transition, progress, or success motion system is present in the inspected Compose code. Reduced-motion behavior and animation performance were not tested.
- Layouts are mostly vertical, but current-run testing at 320x640, dynamic font scaling, landscape, tablet, and keyboard-open states was not possible.
- The Files controls now use separate, full-width rows rather than placing four controls beside the editor path field. This source change is build-tested but not emulator-verified.

The 2026-12-14 worktree pass was **PARTIAL**: code/build evidence only, not a visual design-quality pass. Its historical screenshots belong to a prior APK/worktree.

### Standalone retry — 2026-12-15

The fresh onboarding viewport on the rebuilt APK now inherits `onBackground` through a `Surface` and starts below the status bar; see `artifacts/api35-onboarding-20261215.png`. This is a visual check, not a measured contrast audit or a post-fix scroll test. The Files editor was observed with a white panel against the dark shell on the earlier retry APK; design consistency remains incomplete.
