# Mordecai AI — Pixel Icon Catalog and Asset Validation

## Purpose

This document records the unified pixel icon catalog that serves all Mordecai shell navigation destinations, and the validation contract that keeps those assets strict, tintable, and provenance-tracked. It exists so engineers extending the navigation surface know exactly which rules a new icon must satisfy before CI accepts it.

## Catalog contents

The icon catalog lives in two places:

- `design-system/assets/icons/svg/` — the 17 strict pixel SVG icons.
- `design-system/tokens/icon-map.json` — the mapping from each navigation destination to its icon file, license, and accessibility label.

Every icon in the catalog is a hand-authored pixel-art SVG with:

- `viewBox="0 0 24 24"` — the strict 24×24 pixel grid.
- `fill="currentColor"` — tintability, so the same asset inherits Mordecai's active, inactive, focused, and disabled states from the theme.
- No `<image>`, `<filter>`, or `<feGaussianBlur>` elements — no raster fallback and no anti-aliasing or blur that would break the pixel-grid look at any density.

The catalog covers all 17 navigation destinations (`home`, `chat`, `code`, `terminal`, `projects`, `files`, `git`, `models`, `providers`, `agents`, `devices`, `tools`, `plugins`, `tasks`, `history`, `diagnostics`, `settings`), and is consumed on the Android side by `PixelIconCatalog` (`android-shell/src/main/java/ai/mordecai/shell/ui/pixel/PixelIcons.kt`).

## Validation contract

`scripts/pixel/validate_pixel_assets.py` is the single gate for this catalog. It runs in CI and exits non-zero on any failure so a broken icon cannot land quietly. It checks:

1. Every icon SVG declares `viewBox="0 0 24 24"`.
2. Every icon SVG uses `fill="currentColor"`.
3. No SVG contains `<image>`, `<filter>`, or `<feGaussianBlur>`.
4. Every destination listed in `icon-map.json` has an SVG asset on disk.
5. Every SVG asset on disk is referenced by `icon-map.json` (no orphan files).
6. Each mapping entry carries a recognized license (`MIT` or `project`).
7. Each mapping entry carries a non-empty `accessibilityLabel`.
8. No destination ID is duplicated in the map.
9. `design-system/assets/provenance.json` is valid JSON and contains the `borders`, `buttons`, `panels`, `textures`, `icons`, `decorations`, and `states` sections.

A successful run prints `PIXEL_ASSET_VALIDATION_OK`.

## Visual consistency requirements

These icons are part of the Lantern & Iron pixel design system, the same system that styles Mordecai and Morticia's interface surfaces. To stay visually consistent:

- Icons inherit tint from the theme; do not hardcode colors inside the SVG.
- Icons must sit on the same 24×24 pixel grid as the rest of the design system so scaled rendering stays crisp.
- Icons must not introduce strokes, gradients, or smooth curves that read as anti-aliased at 48dp touch targets.
- Navigation items combine the icon with the shared `PixelNavigationItem` component, 48dp minimum touch target, and screen-reader label from `icon-map.json`.

## Developer requirements

When adding a new navigation destination or replacing an icon:

1. Author the SVG under `design-system/assets/icons/svg/<destination>.svg` following the rules above.
2. Add or update the mapping entry in `design-system/tokens/icon-map.json` with `destination`, `license`, and `accessibilityLabel`.
3. Keep `design-system/assets/provenance.json` sections complete if the asset set changes.
4. Reference the icon from `PixelIconCatalog` in `PixelIcons.kt` so Compose navigation uses it.
5. Run `python3 scripts/pixel/validate_pixel_assets.py` locally before pushing; CI runs the same gate.

## Relationship to Mordecai and Morticia styling

Mordecai and Morticia's interface styling (Lantern & Iron) is defined by the shared tokens under `design-system/tokens/`. The icon catalog is the navigation-facing slice of that system: it uses the same tinting model and pixel-grid discipline so drawer, top bar, and settings surfaces all read as one product. Avatar assets for Mordecai and Morticia are validated separately by `scripts/check_avatar_assets.py`; the icon validator does not inspect avatar sprite sheets.

