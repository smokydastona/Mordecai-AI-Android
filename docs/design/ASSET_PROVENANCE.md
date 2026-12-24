# Mordecai AI — Asset Provenance Register

**Branch:** main  
**Baseline commit:** `39ae4df56bebe07a3d23dd6d87f962b8e8853fa7`
**Remote:** `origin/main == 39ae4df56bebe07a3d23dd6d87f962b8e8853fa7`
**Purpose:** Authoritative asset manifest for all visual assets used in the Lantern & Iron pixel-art overhaul.

## Register rules

Every asset in this register must record:
- `id` — stable asset identifier
- `origin` — where the asset came from (project-authored, upstream, vendor)
- `author` — creator or producing team
- `license` — SPDX or license name
- `source_path` — path in this repository or upstream URL
- `sha256` — SHA-256 of the file as committed
- `modification_history` — what changed and when
- `intended_use` — where the asset is used in Mordecai
- `pixel_grid` — canonical grid size (16×16, 24×24, 32×32, 48×48) or "n/a"
- `sampling` — nearest-neighbor, bilinear, or n/a
- `attribution_required` — yes/no and credit text if yes

No asset may be added without all fields. Assets with unknown or incompatible provenance are rejected and not listed here.

## Asset categories

| Category | Origin | Author | License | Source path | Intended use |
|----------|--------|--------|---------|-------------|--------------|
| borders | project-authored | Mordecai AI project | project | `design-system/assets/borders/` | Pixel panel corners, edges, ornamental borders |
| buttons | project-authored | Mordecai AI project | project | `design-system/assets/buttons/` | Pixel button state art |
| panels | project-authored | Mordecai AI project | project | `design-system/assets/panels/` | Weathered timber, dark iron, parchment panel interiors |
| textures | project-authored | Mordecai AI project | project | `design-system/assets/textures/` | Sparing texture for non-text surfaces only |
| icons | mixed | Mordecai AI project / Gerrit Halfmann | mixed | `design-system/assets/icons/svg/` | Unified navigation and control icon catalog |
| decorations | project-authored | Mordecai AI project | project | `design-system/assets/decorations/` | Title ornaments, dialog pointers, dividers, loading indicators |
| states | project-authored | Mordecai AI project | project | `design-system/assets/states/` | Default, focused, pressed, selected, disabled, loading, error, success art |

## In-repo avatar assets (existing, retained)

| id | origin | author | license | source_path | pixel_grid | intended_use |
|----|--------|--------|---------|-------------|------------|--------------|
| avatar-mordecai-source-neutral | project-authored | Mordecai AI project | project license | `assets/avatar/mordecai/neutral.svg` | 1024×1024 source | Mordecai neutral portrait |
| avatar-mordecai-source-focus | project-authored | Mordecai AI project | project license | `assets/avatar/mordecai/focus.svg` | 1024×1024 source | Mordecai focus portrait |
| avatar-mordecai-source-happy | project-authored | Mordecai AI project | project license | `assets/avatar/mordecai/happy.svg` | 1024×1024 source | Mordecai happy portrait |
| avatar-mordecai-source-intrigued | project-authored | Mordecai AI project | project license | `assets/avatar/mordecai/intrigued.svg` | 1024×1024 source | Mordecai intrigued portrait |
| avatar-mordecai-source-laughing | project-authored | Mordecai AI project | project license | `assets/avatar/mordecai/laughing.svg` | 1024×1024 source | Mordecai laughing portrait |
| avatar-mordecai-source-sleep | project-authored | Mordecai AI project | project license | `assets/avatar/mordecai/sleep.svg` | 1024×1024 source | Mordecai sleep portrait |
| avatar-mordecai-source-surprised | project-authored | Mordecai AI project | project license | `assets/avatar/mordecai/surprised.svg` | 1024×1024 source | Mordecai surprised portrait |
| avatar-mordecai-source-proud | project-authored | Mordecai AI project | project license | `assets/avatar/mordecai/proud.svg` | 1024×1024 source | Mordecai proud portrait |
| avatar-mordecai-source-concerned | project-authored | Mordecai AI project | project license | `assets/avatar/mordecai/concerned.svg` | 1024×1024 source | Mordecai concerned portrait |
| avatar-mordecai-source-unimpressed | project-authored | Mordecai AI project | project license | `assets/avatar/mordecai/unimpressed.svg` | 1024×1024 source | Mordecai unimpressed portrait |
| avatar-mordecai-source-wise-smirk | project-authored | Mordecai AI project | project license | `assets/avatar/mordecai/wise-smirk.svg` | 1024×1024 source | Mordecai wise-smirk portrait |
| avatar-morticia-source-neutral | project-authored | Mordecai AI project | project license | `assets/avatar/morticia/neutral.svg` | 1024×1024 source | Morticia neutral portrait |
| avatar-morticia-source-focus | project-authored | Mordecai AI project | project license | `assets/avatar/morticia/focus.svg` | 1024×1024 source | Morticia focus portrait |
| avatar-morticia-source-happy | project-authored | Mordecai AI project | project license | `assets/avatar/morticia/happy.svg` | 1024×1024 source | Morticia happy portrait |
| avatar-morticia-source-intrigued | project-authored | Mordecai AI project | project license | `assets/avatar/morticia/intrigued.svg` | 1024×1024 source | Morticia intrigued portrait |
| avatar-morticia-source-laughing | project-authored | Mordecai AI project | project license | `assets/avatar/morticia/laughing.svg` | 1024×1024 source | Morticia laughing portrait |
| avatar-morticia-source-sleep | project-authored | Mordecai AI project | project license | `assets/avatar/morticia/sleep.svg` | 1024×1024 source | Morticia sleep portrait |
| avatar-morticia-source-surprised | project-authored | Mordecai AI project | project license | `assets/avatar/morticia/surprised.svg` | 1024×1024 source | Morticia surprised portrait |
| avatar-morticia-source-proud | project-authored | Mordecai AI project | project license | `assets/avatar/morticia/proud.svg` | 1024×1024 source | Morticia proud portrait |
| avatar-morticia-source-concerned | project-authored | Mordecai AI project | project license | `assets/avatar/morticia/concerned.svg` | 1024×1024 source | Morticia concerned portrait |
| avatar-morticia-source-unimpressed | project-authored | Mordecai AI project | project license | `assets/avatar/morticia/unimpressed.svg` | 1024×1024 source | Morticia unimpressed portrait |
| avatar-morticia-source-wise-smirk | project-authored | Mordecai AI project | project license | `assets/avatar/morticia/wise-smirk.svg` | 1024×1024 source | Morticia wise-smirk portrait |

All 24 source SVGs are recorded in `assets/avatar/manifest.json` with SHA-256 hashes. Sprite sheets are generated by `scripts/generate_avatar_sprites.py` at 256×256 frames, 16 frames per expression, 4096×256 sheets, recorded in `assets/avatar/sprite-manifest.json` and `android-shell/src/main/assets/sprite-manifest.json`.

## Approved external references (concept/technical only, no artwork imported)

| id | origin | author | license | source | intended_use |
|----|--------|--------|---------|--------|--------------|
| pixelarticons-free-set | upstream | Gerrit Halfmann | MIT | https://github.com/halfmage/pixelarticons | Curated Mordecai pixel icon catalog; only the free 1036-icon set |
| pixel-ui-fantasy-free | upstream | heyheythere | CC BY 4.0 (artwork) | https://github.com/Spyridon-Pikoulas/godot-pixel-ui-fantasy-free | Nine-slice technical reference only; no artwork imported without separate attribution |
| arcanum-ui | upstream | Arcanum 2D RPG | MIT (code), SIL OFL 1.1 (fonts) | https://github.com/Arcanum2D/arcanum-ui | Token architecture and accessibility font-scale concept |
| papercade | upstream | Parth Anand | MIT (code), CC BY 4.0 (art), OFL (fonts) | https://github.com/anandparth/papercade | Token and layout concept |
| rpgui | upstream | Ronen Ness | zlib | https://github.com/RonenNess/RPGUI | Web theming architecture |
| nes.css | upstream | B.C.Rikko | MIT (code), CC (docs) | https://github.com/nostalgic-css/NES.css | Border/focus concepts only |
| emberpath-idle | upstream | Cui-kolento | project license; CC0 third-party art | https://github.com/Cui-kolento/emberpath-idle-godot | Animation and atlas workflow reference |
| pixelorama | upstream | Orama Interactive | MIT | https://github.com/Orama-Interactive/Pixelorama | Art production tool reference |

## Rejected assets

| id | origin | reason | license issue |
|----|--------|--------|---------------|
| shattered-pixel-dungeon-source | upstream | GPLv3 source; reimplement concepts only | Incompatible copyleft |
| shattered-pixel-dungeon-artwork | upstream | Artwork uses a different license from source; provenance not confirmed | Unknown/incompatible |
| mindustry-source | upstream | GPLv3 source and rendering infrastructure | Incompatible copyleft; do not transplant |
| pixelarticons-premium | upstream | Premium icons not covered by MIT free-set license | Incompatible |

## SHA-256 verification

SHA-256 values for in-repo assets are recorded in:
- `assets/avatar/manifest.json` (source SVGs)
- `assets/avatar/sprite-manifest.json` (Android sprite sheets)
- `android-shell/src/main/assets/sprite-manifest.json` (Android build mirror)

The build validates these hashes via `scripts/check_avatar_assets.py` as a `preBuild` dependency. UI asset validation runs via `scripts/check_ui_assets.py`.

## Modification history

| date | change | author | scope |
|------|--------|--------|-------|
| 2026-12-23 | Baseline avatar manifests created; 12 expressions × 16 frames × 2 profiles | Mordecai AI project | `assets/avatar/`, `android-shell/src/main/assets/` |
| 2026-12-24 | Provenance register established | AndroidHarness | `docs/design/ASSET_PROVENANCE.md` |
| 2026-12-24 | Lantern & Iron asset categories, icon provenance, and UI asset validator added | AndroidHarness | `design-system/assets/`, `docs/design/ASSET_PROVENANCE.md`, `scripts/check_ui_assets.py` |

## Attribution statements

If any CC BY 4.0 or OFL asset is ever imported, the required attribution will be added here and to the relevant NOTICE/credits screen before the asset ships.

## Review process

- New assets require a pull-request provenance entry.
- Removed assets require a provenance removal entry with reason.
- License changes require re-review of all affected surfaces.
- CI runs `scripts/check_avatar_assets.py`, `scripts/check_ui_assets.py`, and docs-sync checks on every push.
