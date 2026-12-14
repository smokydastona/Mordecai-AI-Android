# Mordecai Design System

## Art Direction

Mordecai uses premium technical instrumentation, refined editorial hierarchy and restrained warm-metal accents. The visual language is designed for long engineering sessions: dark neutral surfaces, compact status information and gold/teal accents that communicate control rather than decoration.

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
