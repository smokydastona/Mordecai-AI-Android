# Mordecai AI — Pixel Component Catalog

**Branch:** main  
**Baseline commit:** `39ae4df56bebe07a3d23dd6d87f962b8e8853fa7`  
**Design system:** Lantern & Iron  

## Component inventory

All components are implemented in:
- `android-shell/src/main/java/ai/mordecai/shell/ui/pixel/PixelComponents.kt`
- `android-shell/src/main/java/ai/mordecai/shell/ui/pixel/PixelComponents2.kt`

Each component supports applicable states: default, focused, pressed,
selected, disabled, loading, error, success.

| Component | File | Line | States | Touch target | Notes |
|-----------|------|------|--------|-------------|-------|
| PixelPanel | PixelComponents.kt | 41 | default, selected, disabled, loading, error, success | n/a | Nine-slice panel surface with border |
| PixelCard | PixelComponents.kt | 63 | default, selected, disabled | n/a | Elevated card surface, hairline border |
| PixelButton | PixelComponents.kt | 85 | default, focused, pressed, selected, disabled, loading, error, success | 48dp min | Primary action button |
| PixelIconButton | PixelComponents.kt | 147 | default, focused, pressed, selected, disabled | 48dp min | Icon-only button with accessibility label |
| PixelTextField | PixelComponents.kt | 188 | default, focused, pressed, disabled, error | 48dp min height | Labeled text input |
| PixelCodeField | PixelComponents2.kt | 631 | default, focused, pressed, disabled, error | 48dp min height | Monospace code input |
| PixelToggle | PixelComponents.kt | 253 | default, focused, pressed, selected, disabled | n/a | Checkbox-style toggle with label |
| PixelCheckbox | PixelComponents.kt | 302 | default, focused, pressed, selected, disabled | n/a | Checkbox control |
| PixelRadioButton | PixelComponents.kt | 349 | default, focused, pressed, selected, disabled | n/a | Radio button control |
| PixelSlider | PixelComponents.kt | 394 | default, focused, pressed, disabled | n/a | Range slider |
| PixelProgressBar | PixelComponents.kt | 429 | default, loading, error, success | n/a | Discrete segment progress bar |
| PixelStatusIndicator | PixelComponents2.kt | 37 | active, pending, offline, blocked, error, success | n/a | Colored dot with optional label |
| PixelStatusCard | PixelComponents2.kt | 83 | active, pending, offline, blocked, error, success | n/a | Title/value/detail status card |
| PixelNavigationItem | PixelComponents2.kt | 125 | default, selected | 48dp min | Navigation row with icon and label |
| PixelTab | PixelComponents2.kt | 167 | default, selected | 48dp min | Tab selection control |
| PixelTooltip | PixelComponents2.kt | 199 | visible/hidden | n/a | Tooltip popup |
| PixelDialog | PixelComponents2.kt | 219 | default | n/a | Modal dialog with title |
| PixelConfirmationDialog | PixelComponents2.kt | 245 | default | n/a | Confirm/dismiss dialog |
| PixelDropdown | PixelComponents2.kt | 276 | default, focused, pressed, disabled | n/a | Dropdown selection |
| PixelSnackbar | PixelComponents2.kt | 308 | default, error, success | n/a | Temporary message bar |
| PixelToast | PixelComponents2.kt | 328 | default, error, success | n/a | Auto-dismissing toast |
| PixelListItem | PixelComponents2.kt | 340 | default, selected, disabled | n/a | List row with leading/trailing content |
| PixelDivider | PixelComponents2.kt | 384 | default | n/a | Pixel-stepped divider |
| PixelCard | PixelComponents.kt | 63 | default, selected, disabled | n/a | Card surface (duplicate ref) |
| PixelAvatarFrame | PixelComponents2.kt | 397 | default, selected | n/a | Character avatar portrait frame |
| PixelTerminalFrame | PixelComponents2.kt | 438 | default | n/a | Terminal emulator frame |
| PixelEditorFrame | PixelComponents2.kt | 468 | default | n/a | Code editor frame |
| PixelLoadingIndicator | PixelComponents2.kt | 498 | loading | n/a | Stepped loading indicator |
| PixelEmptyState | PixelComponents2.kt | 513 | default | n/a | Empty state illustration |
| PixelErrorState | PixelComponents2.kt | 535 | error | n/a | Error state with retry |
| PixelPermissionCard | PixelComponents2.kt | 563 | default, granted, denied | n/a | Permission request card |
| PixelModelCard | PixelComponents2.kt | 591 | default, downloaded, error | n/a | Model capability card |
| PixelDeviceCard | PixelComponents2.kt | 610 | default, online, offline, blocked | n/a | Device status card |

## State support matrix

| Component | Default | Focused | Pressed | Selected | Disabled | Loading | Error | Success |
|-----------|---------|---------|---------|----------|----------|---------|-------|---------|
| PixelPanel | Yes | - | - | Yes | Yes | Yes | Yes | Yes |
| PixelCard | Yes | - | - | Yes | Yes | - | - | - |
| PixelButton | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| PixelIconButton | Yes | Yes | Yes | Yes | Yes | - | - | - |
| PixelTextField | Yes | Yes | - | - | Yes | - | Yes | - |
| PixelCodeField | Yes | Yes | - | - | Yes | - | Yes | - |
| PixelToggle | Yes | Yes | Yes | Yes | Yes | - | - | - |
| PixelCheckbox | Yes | Yes | Yes | Yes | Yes | - | - | - |
| PixelRadioButton | Yes | Yes | Yes | Yes | Yes | - | - | - |
| PixelSlider | Yes | Yes | Yes | - | Yes | - | - | - |
| PixelProgressBar | Yes | - | - | - | - | Yes | Yes | Yes |
| PixelStatusIndicator | Yes | - | - | - | - | Yes | Yes | Yes |
| PixelStatusCard | Yes | - | - | - | - | Yes | Yes | Yes |
| PixelNavigationItem | Yes | - | - | Yes | - | - | - | - |
| PixelTab | Yes | - | - | Yes | - | - | - | - |
| PixelDropdown | Yes | Yes | Yes | - | Yes | - | - | - |
| PixelSnackbar | Yes | - | - | - | - | - | Yes | Yes |
| PixelToast | Yes | - | - | - | - | - | Yes | Yes |

## Accessibility

| Requirement | Implementation |
|-------------|---------------|
| 48dp minimum touch targets | PixelSpacing.MinTouchTarget = 48dp; applied to PixelButton, PixelIconButton, PixelNavigationItem, PixelTab, PixelTextField, PixelCodeField |
| Screen-reader labels | PixelIconButton requires accessibilityLabel; PixelAvatarFrame accepts contentDescription |
| Focus indicators | Focused state uses PixelColors.Focus (brass) border |
| Pressed feedback | Pressed state uses PixelColors.Pressed (copper) background |
| Disabled state | Disabled state uses PixelColors.Disabled; clickable disabled |
| Error identification | Error states use Copper color + text labels; never color alone |

## Nine-slice panel rendering

PixelNineSlice metadata (PixelBorders.kt:35):
- cornerSize: corner tiles preserved without distortion
- edgeHorizontal/edgeVertical: Repeat or Scale per explicit metadata
- centerMode: Scale or Stretch, independent of edges
- supportsClipping: true
- supportsScrollContainer: true
- responsive: true

## Design token source

All colors, spacing, radii, typography, and animation values are defined
in `design-system/tokens/*.json` and consumed by Kotlin adapters under
`android-shell/src/main/java/ai/mordecai/shell/ui/pixel/`. Token parity
is enforced by `TokenParityUnitTest`.
