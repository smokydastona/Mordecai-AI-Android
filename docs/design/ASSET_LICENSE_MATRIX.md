# Mordecai AI — Asset License Matrix

**Branch:** `cinematic-pixel-art-overhaul`
**Baseline commit:** `06e68ee88d3a49ab8dc847959720e04cf8ed76f8`
**Status:** Proposed for Phase 1
**Rule:** No asset may be added without origin, author, license, source path, SHA-256, intended use, pixel grid, sampling, and attribution fields. Missing license information is not permission to copy.

---

## 1. In-repo assets (baseline)

| ID | Origin | Author | License | Source path | SHA-256 | Intended use | Pixel grid | Sampling | Attribution required |
|---|---|---|---|---|---|---|---|---|---|
| mordecai-source-portraits | project-authored | Mordecai AI project | project | `assets/avatar/mordecai/*.svg` | recorded in `assets/avatar/manifest.json` | Avatar source portraits | n/a | n/a | No |
| morticia-source-portraits | project-authored | Mordecai AI project | project | `assets/avatar/morticia/*.svg` | recorded in `assets/avatar/manifest.json` | Avatar source portraits | n/a | n/a | No |
| mordecai-sprite-sheets | project-generated | Mordecai AI project | project | `android-shell/src/main/assets/sprites/mordecai/*.png` | recorded in `android-shell/src/main/assets/sprite-manifest.json` | Avatar animation | 256x256 frames | nearest-neighbor | No |
| morticia-sprite-sheets | project-generated | Mordecai AI project | project | `android-shell/src/main/assets/sprites/morticia/*.png` | recorded in `android-shell/src/main/assets/sprite-manifest.json` | Avatar animation | 256x256 frames | nearest-neighbor | No |
| pixel-icons | mixed | Mordecai AI project / Gerrit Halfmann | mixed MIT/project | `design-system/assets/icons/svg/*.svg` | recorded in provenance | Navigation icons | 24x24 | nearest-neighbor | Yes for MIT icons |
| button-states | project-authored | Mordecai AI project | project | `design-system/assets/buttons/*.svg` | recorded in provenance | Button state art | 24x24 | nearest-neighbor | No |
| panel-states | project-authored | Mordecai AI project | project | `design-system/assets/panels/*.svg` | recorded in provenance | Panel interiors | 32x32 | nearest-neighbor | No |
| state-icons | project-authored | Mordecai AI project | project | `design-system/assets/states/*.svg` | recorded in provenance | Control states | 24x24 | nearest-neighbor | No |
| border-assets | project-authored | Mordecai AI project | project | `design-system/assets/borders/*.svg` | recorded in provenance | Panel corners and edges | 32x32 | nearest-neighbor | No |
| texture-assets | project-authored | Mordecai AI project | project | `design-system/assets/textures/*.svg` | recorded in provenance | Sparse surface texture | 32x32 | nearest-neighbor | No |
| decoration-assets | project-authored | Mordecai AI project | project | `design-system/assets/decorations/*.svg` | recorded in provenance | Scene decoration | 32x32/64x64 | nearest-neighbor | No |

---

## 2. Reference repository assets (planned, not yet imported)

| Repository | Planned asset use | License status | Compatible? | Action |
|---|---|---|---|---|
| shattered-pixel-dungeon | scene/particle patterns | pending | pending | inspect LICENSE |
| emberpath-idle-godot | frame sequence patterns | pending | pending | inspect LICENSE |
| godot-pixel-ui-fantasy-free | nine-slice panel patterns | pending | pending | inspect LICENSE |
| Pixelorama | authoring workflow reference | pending | pending | inspect LICENSE |
| Mindustry | effect patterns | GPLv3 | No | Observe only; do not copy code |
| pixelarticons | icon assets | pending | pending | inspect LICENSE; MIT may allow with attribution |
| NES.css | CSS pixel UI patterns | pending | pending | inspect LICENSE |
| Pixel-Fish-Tank | cozy-world creature patterns | pending | pending | inspect LICENSE |
| cutify-ui | animated UI patterns | pending | pending | inspect LICENSE |
| critter-commit | creature gamification patterns | pending | pending | inspect LICENSE |

All remaining repositories from the 19-repo audit have license status `pending` until inspected.

---

## 3. Font assets (planned)

| ID | Origin | License | Source | Intended use | Attribution |
|---|---|---|---|---|---|
| Press Start 2P | Google Fonts | SIL OFL 1.1 | `https://fonts.google.com/` | Display/branding | OFL requires license file with redistribution |
| Inter | Google Fonts | SIL OFL 1.1 | `https://fonts.google.com/` | Body text | OFL requires license file with redistribution |
| JetBrains Mono | GitHub | SIL OFL 1.1 | `https://github.com/jetbrains/jetbrainsmono` | Code/terminal | OFL requires license file with redistribution |

If bundled as TTF assets, include OFL license text and attribution in the app credits/NOTICE.

---

## 4. Phase 1 acceptance criteria

- [ ] All 19 reference repositories have exact revision and license inspection
- [ ] No asset added without complete provenance fields
- [ ] GPL-incompatible code observed only, not copied
- [ ] CC BY or OFL assets include attribution before shipping
- [ ] `docs/design/ASSET_LICENSE_MATRIX.md` updated with inspected results
- [ ] Phase committed and pushed after documentation validation
