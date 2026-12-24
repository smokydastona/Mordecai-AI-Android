# Android Pixel Compose CI Repair

The Android shell's Lantern & Iron layer is compiled as part of both the main CI workflow and the Debug Smoke Bundle. The repair keeps the design system intact while making its adapter match the Compose APIs available from the project's BOM.

## Adapter requirements

- `PixelShape.Factory` exposes supported Compose `Shape` instances rather than subclassing the protected `CornerBasedShape` constructor.
- `PixelTypeStyles` uses `FontFamily.Default` and `FontFamily.Monospace` fallbacks until the named pixel and body fonts are bundled as Android resources. Token sizes remain sourced from `PixelType.Size`.
- Integer palette tokens are converted through `Int.toColor()` at the boundary; already-created `Color` values are not converted a second time.
- Shared components and the icon catalog must be imported by the shell before the Kotlin compiler can resolve their composable contracts.

The asset validators remain active. This repair does not delete or replace avatar, icon, or state artwork.
