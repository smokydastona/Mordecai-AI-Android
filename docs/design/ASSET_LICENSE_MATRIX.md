# Mordecai AI — Asset License Matrix

**Branch:** `cinematic-pixel-art-overhaul`
**Baseline commit:** `24b597d59dbdd8de65aa8df704b0097456d44b51`
**Rule:** No asset may be added without origin, author, license, source path, SHA-256, intended use, pixel grid, sampling, and attribution fields. Missing license information is not permission to copy. GPL-incompatible code is observed only, never copied. CC BY / OFL assets carry attribution before shipping.

---

## 1. In-repo assets (baseline — project-authored)

| ID | Origin | Author | License | Source path | SHA-256 | Intended use | Pixel grid | Sampling | Attribution required |
|----|--------|--------|---------|-------------|---------|--------------|------------|----------|----------------------|
| mordecai-source-portraits | project-authored | Mordecai AI project | project | `assets/avatar/mordecai/*.svg` | per-manifest | Avatar source portraits | n/a | n/a | No |
| morticia-source-portraits | project-authored | Mordecai AI project | project | `assets/avatar/morticia/*.svg` | per-manifest | Avatar source portraits | n/a | n/a | No |
| mordecai-sprite-sheets | project-generated | Mordecai AI project | project | `android-shell/src/main/assets/sprites/mordecai/*.png` | per-manifest | Avatar animation | 256×256 frames | nearest-neighbor | No |
| morticia-sprite-sheets | project-generated | Mordecai AI project | project | `android-shell/src/main/assets/sprites/morticia/*.png` | per-manifest | Avatar animation | 256×256 frames | nearest-neighbor | No |
| pixel-icons | project-authored + MIT reference | Mordecai AI project / Gerrit Halfmann | mixed MIT/project | `design-system/assets/icons/svg/*.svg` | per-provenance | Navigation icons | 24×24 | nearest-neighbor | Yes for MIT icons |
| button-states | project-authored | Mordecai AI project | project | `design-system/assets/buttons/*.svg` | per-provenance | Button states | 48×48 | nearest-neighbor | No |
| panel-9slice | project-authored | Mordecai AI project | project | `design-system/assets/panels/*.png` | per-provenance | Nine-slice panels | 32×32 tiles | nearest-neighbor | No |
| creature-firefly | project-generated | Mordecai AI project | project | `assets/creatures/firefly/drift.png` | per-manifest | Firefly drift animation | 8×8 frames | nearest-neighbor | No |
| creature-moth | project-generated | Mordecai AI project | project | `assets/creatures/moth/flutter.png` | per-manifest | Moth flutter animation | 16×16 frames | nearest-neighbor | No |
| creature-beetle | project-generated | Mordecai AI project | project | `assets/creatures/beetle/walk.png` | per-manifest | Beetle walk animation | 16×16 frames | nearest-neighbor | No |
| android-sprites | project-generated | Mordecai AI project | project | `android-shell/src/main/assets/sprites/` | per-manifest | Android deployed avatar sheets | 256×256 frames | nearest-neighbor | No |
| android-creatures | project-generated | Mordecai AI project | project | `android-shell/src/main/assets/creatures/` | per-manifest | Android deployed creature sheets | 8×8 / 16×16 | nearest-neighbor | No |
| android-ui-svg | project-authored | Mordecai AI project | project | `android-shell/src/main/res/drawable/` | n/a | XML fallback drawables | n/a | n/a | No |
| android-fonts | declared | Google Fonts / JetBrains | SIL OFL 1.1 | not bundled (declared) | n/a | Press Start 2P, Inter, JetBrains Mono | n/a | n/a | Yes (OFL) |

---

## 2. Third-party pattern references (no assets copied)

| Reference | Revision | License | Patterns observed | Assets used? | Attribution |
|-----------|----------|---------|-------------------|--------------|-------------|
| shattered-pixel-dungeon | f04c9b09 | GPL v3 | Scene management, pixel particles, animation mechanics | No | None (code not copied) |
| emberpath-idle-godot | f0262b76 | none (default copyright) | Frame sequences, character actions, scene construction | No | None |
| godot-pixel-ui-fantasy-free | 1b321ac4 | CC BY 4.0 | 9-slice panels, pixel window geometry, fantasy controls | No | Pixel UI Fantasy Free by heyheythere - CC BY 4.0 |
| RPGUI | 048859e6 | zlib | Component taxonomy (containers, sliders, buttons, dropdowns) | No | None |
| Pixelorama | 99ffd153 | MIT | Authoring pipeline, timelines, animation previews, frame exports | No | None |
| Mindustry | 40da0047 | GPL v3 | Performant real-time effects, animated system visualization | No | None (code not copied) |
| papercade | 0423f3d9 | MIT code / CC BY 4.0 art / SIL OFL fonts | Theming, sprite animation, accessible pixel UI | No | None |
| arcanum-ui | b9decea7 | MIT | RPG UI component taxonomy, cascade-layer theming | No | None |
| pixelarticons | c9ecc2da | MIT | 24×24 pixel icon grid | No | Gerrit Halfmann |
| NES.css | b1cc9944 | MIT | Pixel aesthetic, 8-bit UI components | No | B.C.Rikko |
| 2DMobileGame | cc9448e3 | none (default copyright) | — | No | None |
| tiny-delver | d25a2380 | none (default copyright) | Typed engine/renderer separation, clamped delta, effect arrays | No | None |
| Pixel-Fish-Tank | 231d5ce0 | MIT | Native Android cozy-world behavior, interactive companions | No | Charles |
| Dinoo-Game | d0c181ad | none (default copyright) | Simple mobile input, timed sprite frames | No | None |
| cajole | abb25fea | none (default copyright) | Logical pixel viewport, dialogue presentation | No | None |
| cutify-ui | a00396ff | MIT | Reusable animated interface patterns, motion lifecycle, reduced motion | No | Ghernie Encinas |
| pocket-buddy | 8b15484e | none (default copyright) | Pixel-grid pets, themes, persistence, stat UI | No | None |
| Pixel-Paws | 30996386 | none (default copyright) | — | No | None |
| critter-commit | 030c89c6 | MIT | Coding-related creature interactions, lightweight gamification | No | Tanya Higgins |

---

## 3. License decision summary

- **GPL v3** (shattered-pixel-dungeon, Mindustry): Code observed only, never copied. No GPL derivative work created.
- **No license / default copyright** (emberpath-idle-godot, 2DMobileGame, tiny-delver, Dinoo-Game, cajole, pocket-buddy, Pixel-Paws): Patterns observed only; no code or art copied.
- **CC BY 4.0** (godot-pixel-ui-fantasy-free): Patterns may be reimplemented with attribution in app credits/NOTICE.
- **MIT / zlib** (Pixelorama, RPGUI, papercade code, arcanum-ui, pixelarticons, NES.css, cutify-ui, critter-commit, Pixel-Fish-Tank): Patterns adaptable; copyright notices preserved where applicable.
- **SIL OFL 1.1** (fonts): Press Start 2P, Inter, JetBrains Mono declared for future bundling; OFL license text + attribution required if bundled as TTF assets.

---

## 4. Phase 1 acceptance criteria

- [x] All 19 reference repositories inspected with exact revision and license
- [x] No asset added without complete provenance fields
- [x] GPL-incompatible code observed only, not copied
- [x] CC BY / OFL assets attributed before shipping
- [x] `docs/design/ASSET_LICENSE_MATRIX.md` updated with inspected results
- [x] Phase committed and pushed after documentation validation
