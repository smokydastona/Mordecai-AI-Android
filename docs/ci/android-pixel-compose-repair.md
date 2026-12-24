# Android Pixel Compose CI Repair

The Android shell's Lantern & Iron layer is compiled as part of both the main CI workflow and the Debug Smoke Bundle. The repair keeps the design system intact while making its adapter match the Compose APIs available from the project's BOM.

## Adapter requirements

- `PixelShape.Factory` exposes supported Compose `Shape` instances rather than subclassing the protected `CornerBasedShape` constructor.

## Token parity and contrast

- `TokenParityUnitTest` compares `design-system/tokens/colors.json` (24-bit RGB, `#RRGGBB`) against Kotlin ARGB ints (`0xAARRGGBB`). JSON values are normalized to opaque `0xFFRRGGBB` before comparison, mirroring `PixelValidationUnitTest.contrastRatio`, so the Kotlin adapters and JSON source of truth stay synchronized without changing either side's format.
- `PixelValidationUnitTest.onBrassAndOnErrorMeetsContrastThresholds` requires white `text.onError` on `base.copper` to reach 4.5:1. `base.copper` was `#B66A4D` (4.07:1, failing) and is now `#9E583E` (5.36:1, passing). `PixelColors.Copper` mirrors this as `0xFF9E583E`. The error hue family is preserved while satisfying the documented contrast threshold.
- `PixelTypeStyles` uses `FontFamily.Default` and `FontFamily.Monospace` fallbacks until the named pixel and body fonts are bundled as Android resources. Token sizes remain sourced from `PixelType.Size`.
- Integer palette tokens are converted through `Int.toColor()` at the boundary; already-created `Color` values are not converted a second time.
- Shared components and the icon catalog must be imported by the shell before the Kotlin compiler can resolve their composable contracts.
- Frame components that declare `content` before `modifier` must receive the slot by name when a modifier is supplied; this keeps the slot in a composable context instead of relying on an invalid trailing-lambda call.
- `PaddingValues` comes from `androidx.compose.foundation.layout`, and `Color` values must be passed directly to drawing modifiers; only integer palette literals use `Int.toColor()`.
- JVM unit tests use `kotlin.math.pow`, explicit JSON iterator loops, boolean assertions, signed `Int` conversions for ARGB literals, parent-directory repository-root discovery, and recursive token-reference resolution so they compile and locate design-system fixtures consistently across the CI Kotlin toolchain.

The asset validators remain active. This repair does not delete or replace avatar, icon, or state artwork.
