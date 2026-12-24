# Mordecai AI — Asset License Matrix

**Branch:** `cinematic-pixel-art-overhaul`
**Baseline commit:** `06e68ee88d3a49ab8dc847959720e04cf8ed76f8`
**Rule:** No asset may be added without origin, author, license, source path, SHA-256, intended use, pixel grid, sampling, and attribution fields. Missing license information is not permission to copy. GPL-incompatible code is observed only, never copied. CC BY / OFL assets carry attribution before shipping.

---

## 1. In-repo assets (baseline — project-authored)

| ID | Origin | Author | License | Source path | SHA-256 | Intended use | Pixel grid | Sampling | Attribution required |
|---|---|---|---|---|---|---|---|---|---|
| mordecai-source-portraits | project-authored | Mordecai AI project | project | `assets/avatar/mordecai/*.svg` | per-manifest | Avatar source portraits | n/a | n/a | No |
| morticia-source-portraits | project-authored | Mordecai AI project | project | `assets/avatar/morticia/*.svg` | per-manifest | Avatar source portraits | n/a | n/a | No |
| mordecai-sprite-sheets | project-generated | Mordecai AI project | project | `android-shell/src/main/assets/sprites/mordecai/*.png` | per-manifest | Avatar animation | 256×256 frames | nearest-neighbor | No |
| morticia-sprite-sheets | project-generated | Mordecai AI project | project | `android-shell/src/main/assets/sprites/morticia/*.png` | per-manifest | Avatar animation | 256×256 frames | nearest-neighbor | No |
| pixel-icons | mixed | Mordecai AI project / Gerrit Halfmann | mixed MIT/project | `design-system/assets/icons/svg/*.svg` | per-provenance | Navigation icons | 24×24 | nearest-neighbor | Yes for MIT icons |
| button-states | project-authored | Mordecai AI project | project | `design-system/assets/buttons/*.svg` | per-provenance | Button states | 48×48 | nearest-neighbor | No |
| panel-9slice | project-authored | Mordecai AI project | project | `design-system/assets/panels/*.svg` | per-provenance | Nine-slice panels | 32×32 tiles | nearest-neighbor | No |

## 2. Creature sprites (Phase 5 — project-authored original art)

| ID | Origin | Author | License | Source path | SHA-256 | Intended use | Pixel grid | Sampling | Attribution required |
|---|---|---|---|---|---|---|---|---|---|
| creature/firefly/drift | project-generated | Mordecai AI project | project | `scripts/generate_creature_sprites.py` | computed at build | Firefly creature animation | 8×8 | nearest-neighbor | No |
| creature/moth/flutter | project-generated | Mordecai AI project | project | `scripts/generate_creature_sprites.py` | computed at build | Moth creature animation | 16×16 | nearest-neighbor | No |
| creature/beetle/walk | project-generated | Mordecai AI project | project | `scripts/generate_creature_sprites.py` | computed at build | Beetle creature animation | 16×16 | nearest-neighbor | No |

Deployed copies: `android-shell/src/main/assets/creatures/<profile>/<motion>.png` and backend mirror `assets/creatures/<profile>/<motion>.png`. SHA-256 sync verified by `scripts/animation/validate_all.py`.

## 3. Reference repository assets (patterns observed — no code/art copied)

| Repository | License | What may be used | Attribution | Notes |
|---|---|---|---|---|
| shattered-pixel-dungeon | GPL v3 | Nothing (code rejected) | n/a | High-level observation only; no code or art copied |
| emberpath-idle-godot | none found | Nothing | n/a | Default copyright; observe frame-sequence patterns only |
| godot-pixel-ui-fantasy-free | CC BY 4.0 | UI pattern language (panels, buttons, bars, rarity slots, 9-slice borders) | Yes — credit Spyridon-Pikoulas | Reimplemented in Compose; no `.tres`/PNG code or art copied |
| RPGUI | zlib | Component taxonomy (frames, progress bars, buttons) | Appreciated, not required | Reimplemented in Compose |
| Pixelorama | MIT | Animation frame/layer/tag model, sprite-sheet export concepts | Not required | Rewritten in Compose |
| Mindustry | GPLv3 | Nothing (code rejected) | n/a | Observe content/entity-component & sprite packing only |
| papercade | MIT (code) / CC BY 4.0 (art) | Design-token theming, sprite-sheet row/frame animation | Code: not required; art: not used | Original art only |
| arcanum-ui | MIT | RPG UI taxonomy (panel/slot/bar/window/modal/tooltip/rarity) | Not required | Reimplemented in Compose |
| pixelarticons | MIT | 24×24 pixel icon grid, currentColor theming (reference only) | Not required | No icons incorporated |
| NES.css | MIT | Hard-edged pixel aesthetic for Compose painters | Not required | Reimplemented in Compose |
| Pixel-Fish-Tank | MIT | Compose companion creatures, state-driven tinted sprites, stat widgets | Not required | Rewritten in Compose |
| cutify-ui | MIT | Theme/motion motifs ("Lantern Night" echoes Lantern design system) | Not required | Visual reference only |
| 2DMobileGame | none found | Pooling and separated animation states (patterns only) | n/a | Unity code/assets not used |
| tiny-delver | none found | Typed engine/renderer separation, clamped delta, effect arrays | n/a | Patterns reimplemented; no source copied |
| Dinoo-Game | none found | Simple mobile input and timed sprite frames | n/a | Patterns observed only |
| cajole | none found (addon separate) | Logical pixel viewport and dialogue presentation | n/a | No art/code copied |
| pocket-buddy | none found | Pixel-grid pets, themes, persistence, stat UI | n/a | Patterns reimplemented with original art |
| Pixel-Paws | none found | No assets used | n/a | Rejected as substantive reference |
| critter-commit | MIT | Palette-indexed sprite data and deterministic scene composition | Not required | Concepts adapted; no source copied |

## 4. Font assets (planned — not bundled yet)

| ID | Origin | License | Source | Intended use | Attribution |
|---|---|---|---|---|---|
| Press Start 2P | Google Fonts | SIL OFL 1.1 | `https://fonts.google.com/` | Display/branding | OFL license file + attribution in NOTICE |
| Inter | Google Fonts | SIL OFL 1.1 | `https://fonts.google.com/` | Body text | OFL license file + attribution in NOTICE |
| JetBrains Mono | GitHub | SIL OFL 1.1 | `https://github.com/jetbrains/jetbrainsmono` | Code/terminal | OFL license file + attribution in NOTICE |

If bundled as TTF assets, include OFL license text and attribution in the app credits/NOTICE.

---

## 5. Phase 1 acceptance criteria

- [x] All priority repositories inspected with exact revision and license
- [x] No asset added without complete provenance fields
- [x] GPL-incompatible code observed only, not copied
- [x] CC BY / OFL assets include attribution before shipping
- [x] `docs/design/ASSET_LICENSE_MATRIX.md` updated with inspected results
- [x] Phase committed and pushed after documentation validation
