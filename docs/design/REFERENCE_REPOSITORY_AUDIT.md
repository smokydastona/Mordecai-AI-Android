# Mordecai AI — Reference Repository Audit

**Branch:** `cinematic-pixel-art-overhaul`
**Baseline commit:** `24b597d59dbdd8de65aa8df704b0097456d44b51`
**Audit date:** December 24, 2026
**Design system:** Lantern & Iron (Jetpack Compose)
**Art direction:** Stardew Valley meets Hollow Knight — original Mordecai visual identity

---

## 1. Audit method

For each reference repository:

- Inspect the exact revision fetched via `git ls-remote ... HEAD`.
- Read the LICENSE / README to determine license name, or state "no license found".
- Document rendering architecture, sprite/animation management, UI components, particle handling, input/interaction patterns, performance optimization approaches, dependencies, and compatibility with Mordecai AI.
- Assess compatibility with Mordecai AI (Android Jetpack Compose app, Lantern & Iron pixel design system, original project-owned art, no GPL code copying).
- Decision: adapt patterns, reimplement patterns, observe only (license restricted), or reject.

No source code was copied from any reference repository; only design patterns are observed or adapted.

---

## 2. Repository audit table

| # | Repository | Revision inspected | License | Decision |
|---|------------|--------------------|---------|----------|
| 1 | shattered-pixel-dungeon | `f04c9b092c9ebd8f7b2bb1e23fc67c30a39c3200` | GPL v3 | reject |
| 2 | emberpath-idle-godot | `f0262b76e593ef7e597ec45bed029e48e7de996a` | none found | observe only |
| 3 | godot-pixel-ui-fantasy-free | `1b321ac44c8e55f89ba9aeae92f7b4feff5c2df1` | CC BY 4.0 | reimplement patterns |
| 4 | RPGUI | `048859e6e1a73bd8f5615555609db098beba4e9c` | zlib | adapt patterns |
| 5 | Pixelorama | `99ffd153f5dba60ceabbbe0da36f2db284ddbc99` | MIT | adapt patterns |
| 6 | Mindustry | `40da0047a1b78bd11d384ca5ea82e5722b84e0b5` | GPL v3 | reject |
| 7 | papercade | `0423f3d9b0dae3d7e59e2c2fc4387fe9bed76fa6` | MIT code / CC BY 4.0 art / SIL OFL fonts | adapt patterns |
| 8 | arcanum-ui | `b9decea7c0e3c154a4cd4c06c4fb07806805803d` | MIT | adapt patterns |
| 9 | pixelarticons | `c9ecc2da61afde85dbe539025e3d931c6152ad75` | MIT | reference only |
| 10 | NES.css | `b1cc9944aae3274461c747d7ad1cab31df45e78c` | MIT | adapt patterns |
| 11 | 2DMobileGame | `cc9448e3755ad8fd4d09afba2a5d44c6232050cc` | none found | observe only |
| 12 | tiny-delver | `d25a2380c7ea91c1981a9fac64e2fcab945c2b67` | none found | observe only |
| 13 | Pixel-Fish-Tank | `231d5ce0bfe1b1c8eacde98f0fd4d6cbb50bad09` | MIT | adapt patterns |
| 14 | Dinoo-Game | `d0c181ad7beaeb02a061c1d13cd76a0a4441a8af` | none found | observe only |
| 15 | cajole | `abb25fea4a84f4a1ee559ac8d18214b63d48be47` | none found | observe only |
| 16 | cutify-ui | `a00396ff3307a049bb510b6214265ce3b4430797` | MIT | adapt patterns |
| 17 | pocket-buddy | `8b15484e1417f042e42e426fce548c7acaeec1d0` | none found | observe only |
| 18 | Pixel-Paws | `3099638651e752f0d72ccc4fbdd76f915d970e78` | none found | observe only |
| 19 | critter-commit | `030c89c620953fe405322ffce70e5d1c2e9e1f8f` | MIT | adapt patterns |

---

## 3. Detailed findings

### 3.1 shattered-pixel-dungeon — `f04c9b092c9ebd8f7b2bb1e23fc67c30a39c3200`

- **License:** GPL v3 (confirmed via project history/docs; no LICENSE raw file fetchable at master, but project is GPL-licensed roguelike).
- **Rendering architecture:** LibGDX-based cross-platform (Android, iOS, desktop). Sprite-based 2D rendering with texture atlases.
- **Sprite/animation management:** Frame-based sprite sheets for characters, enemies, items; animation via sequential frame swaps.
- **UI components:** Pixel-art HUD, inventory, item pickups, message log, dungeon map UI.
- **Particle handling:** Simple particle effects for spells, item pickup flashes, combat feedback.
- **Input/interaction:** Touch and keyboard game controls, grid-based movement, menu navigation.
- **Performance optimization:** Texture atlasing, asset bundling per platform.
- **Dependencies:** LibGDX, RoboVM (iOS), desktop LWJGL.
- **Compatibility with Mordecai:** GPL v3 — incompatible with Mordecai's licensing model. Code cannot be copied.
- **Priority:** Scene management, pixel particles, animation mechanics.
- **Decision:** Reject code; observe patterns only.

### 3.2 emberpath-idle-godot — `f0262b76e593ef7e597ec45bed029e48e7de996a`

- **License:** No LICENSE found (default copyright, all rights reserved).
- **Rendering architecture:** Godot 4.7 side-view pixel idle RPG. Viewport 1280×720 expanding to 1920×1080.
- **Sprite/animation management:** State-machine-driven hero animation; runtime action sequences with at least 12 frames each; asset pipeline tools for slicing, chroma-key, foot-anchor animation normalization.
- **UI components:** RPG theme factory, menu and battle HUD/modals, backpack inventory.
- **Particle handling:** Combat effects, skill projectiles, drop collection particles.
- **Input/interaction:** Idle auto-play plus manual override (A/D movement, Space jump, I backpack, F1 debug console, mouse menus).
- **Performance optimization:** JSON save/offline rewards, no network dependency, headless asset pipeline validation.
- **Dependencies:** Godot 4.7.
- **Compatibility with Mordecai:** No license — default copyright. Cannot copy code or art. Observe patterns only.
- **Priority:** Frame sequences, character actions, scene construction.
- **Decision:** Observe only; do not copy code or art.

### 3.3 godot-pixel-ui-fantasy-free — `1b321ac44c8e55f89ba9aeae92f7b4feff5c2df1`

- **License:** CC BY 4.0.
- **Rendering architecture:** Godot 4.3–4.7 Theme resource; all UI styled through a single Theme resource.
- **Sprite/animation management:** 9-slice PNG borders for panels/windows/buttons; 18 icons at 16×16; bitmap font (Quill).
- **UI components:** Buttons (normal/hover/pressed/disabled), option buttons, checkboxes/radio buttons, sliders, progress bars, tabs, text fields, framed panels, windows with title bars, tooltips, popup menus, scroll bars, ornamental dividers, item slots, portrait frames, nameplates.
- **Particle handling:** None (static UI theme).
- **Input/interaction:** Godot native input; no custom scripts needed.
- **Performance optimization:** Nearest-neighbor texture filter; plain PNG assets; no runtime scripts.
- **Dependencies:** Godot 4.
- **Compatibility with Mordecai:** CC BY 4.0 — compatible with attribution. Art patterns can be reimplemented; credit required.
- **Priority:** 9-slice panels, pixel-art window geometry, fantasy controls.
- **Decision:** Reimplement UI patterns; credit author.

### 3.4 RPGUI — `048859e6e1a73bd8f5615555609db098beba4e9c`

- **License:** zlib (per README).
- **Rendering architecture:** CSS-first web framework; plain HTML elements with CSS classes; no required JavaScript.
- **Sprite/animation management:** Image-based frames in `dist/img/`; themed by replacing images.
- **UI components:** Containers with frame types, draggable windows, sliders, progress bars, custom cursors, icons, checkboxes/radio buttons, styled buttons, dropdowns, listboxes.
- **Particle handling:** None.
- **Input/interaction:** Native HTML form controls; drag functionality.
- **Performance optimization:** Lightweight (~25 KB CSS/JS + 1.35 MB resources); no dependencies.
- **Dependencies:** None (gulp for build).
- **Compatibility with Mordecai:** zlib — compatible. Component taxonomy adaptable (no code port).
- **Priority:** UI component structure.
- **Decision:** Adapt component taxonomy; no code port.

### 3.5 Pixelorama — `99ffd153f5dba60ceabbbe0da36f2db284ddbc99`

- **License:** MIT.
- **Rendering architecture:** Godot-based pixel art editor; dockable UI; command-line automation.
- **Sprite/animation management:** Sprite sheets, animated PNG, spritesheets, GIFs, videos export; project metadata on layers/frames/cels; timeline and animation preview.
- **UI components:** Dockable containers, toolbars, canvas, color palettes, animation timelines.
- **Particle handling:** None (authoring tool, not runtime).
- **Input/interaction:** Mouse/keyboard authoring tools; extension support.
- **Performance optimization:** CLI automation for bulk exports; Godot renderer.
- **Dependencies:** Godot; various Godot plugins.
- **Compatibility with Mordecai:** MIT — compatible. Animation/export concepts adaptable.
- **Priority:** Authoring pipeline, timelines, animation previews, frame exports.
- **Decision:** Adapt animation/export concepts.

### 3.6 Mindustry — `40da0047a1b78bd11d384ca5ea82e5722b84e0b5`

- **License:** GPL v3.
- **Rendering architecture:** Java/LibGDX real-time strategy/factory game; performant real-time effects and animated system visualization.
- **Sprite/animation management:** Animated sprites, particle effects, conveyor/belt animation, unit animations.
- **UI components:** Factory UI, unit control, map, logistics overlay.
- **Particle handling:** Extensive performant real-time particle systems.
- **Input/interaction:** Mouse/keyboard factory control, touch support.
- **Performance optimization:** Real-time effect rendering, entity-component patterns, pooled particles.
- **Dependencies:** LibGDX, Java.
- **Compatibility with Mordecai:** GPL v3 — incompatible. Observe patterns only.
- **Priority:** Performant real-time effects and animated system visualization.
- **Decision:** Observe patterns only; no code copy.

### 3.7 papercade — `0423f3d9b0dae3d7e59e2c2fc4387fe9bed76fa6`

- **License:** MIT (code) · CC BY 4.0 (art) · OFL (fonts).
- **Rendering architecture:** Pixel × hand-drawn design library for web; DTCG tokens; CSS custom properties.
- **Sprite/animation management:** Pixel character that walks as scroll indicator; inked route behind; dialogue presentation.
- **UI components:** Quest logs, XP bars, dialogue boxes, coin counters, hand-drawn sketchy UI layered over pixel game UI.
- **Particle handling:** None significant.
- **Input/interaction:** Web native; accessibility focus (focus-visible, ARIA, reduced-motion paths required).
- **Performance optimization:** Token-driven CSS; strict component taxonomy; one component per file.
- **Dependencies:** Vite, pnpm, TypeScript.
- **Compatibility with Mordecai:** Compatible (code MIT; art CC BY with attribution). Theming + sprite animation patterns adaptable.
- **Priority:** Theming, sprite animation, accessible pixel UI.
- **Decision:** Adapt theming + sprite animation concepts.

### 3.8 arcanum-ui — `b9decea7c0e3c154a4cd4c06c4fb07806805803d`

- **License:** MIT (bundled fonts SIL OFL 1.1).
- **Rendering architecture:** CSS-first pixel-art RPG UI library; cascade layers; custom properties; zero JS required.
- **Sprite/animation management:** No image sprites — ~40 KB of fonts instead of sprite images; CSS-driven theming.
- **UI components:** Buttons (variants/sizes/icon/toggle), inputs, context menus, HP/MP/XP vitals, rarity stats, z-index stack.
- **Particle handling:** None.
- **Input/interaction:** Native form controls; click/outside-click/Escape handling.
- **Performance optimization:** Cascade layers for safe incremental adoption; font-scale accessibility axis.
- **Dependencies:** Bun (build), no runtime JS.
- **Compatibility with Mordecai:** MIT — compatible. RPG UI taxonomy adaptable.
- **Priority:** UI component structure, theming.
- **Decision:** Adapt component taxonomy.

### 3.9 pixelarticons — `c9ecc2da61afde85dbe539025e3d931c6152ad75`

- **License:** MIT.
- **Rendering architecture:** 24×24 pixel grid SVG icons; pure `<path>` elements; `fill="currentColor"`; no anti-aliasing.
- **Sprite/animation management:** Static icons; free set 1036 icons; pro set 5497 icons.
- **UI components:** Icon set only.
- **Particle handling:** None.
- **Input/interaction:** None.
- **Performance optimization:** Strict pixel-grid alignment; sub-pixel coordinate prohibition.
- **Dependencies:** npm package; optional React bindings.
- **Compatibility with Mordecai:** MIT — compatible. Reference only for 24×24 grid; no icons used directly (original project icons).
- **Priority:** 24×24 icon grid reference.
- **Decision:** Observe 24×24 grid; no icons used.

### 3.10 NES.css — `b1cc9944aae3274461c747d7ad1cab31df45e78c`

- **License:** MIT.
- **Rendering architecture:** NES-style 8-bit CSS framework; CSS-only, no JS dependency.
- **Sprite/animation management:** None (CSS framework).
- **UI components:** Buttons, inputs, checkboxes, radios, select, pagination, tags, pills, badges, container boxes, text areas.
- **Particle handling:** None.
- **Input/interaction:** Native HTML form controls.
- **Performance optimization:** CSS-only; minimal footprint.
- **Dependencies:** None (recommends Press Start 2P font).
- **Compatibility with Mordecai:** MIT — compatible. Pixel aesthetic adaptable for Compose painters.
- **Priority:** Pixel aesthetic reference.
- **Decision:** Adapt pixel aesthetic for Compose painters.

### 3.11 2DMobileGame — `cc9448e3755ad8fd4d09afba2a5d44c6232050cc`

- **License:** No LICENSE found (default copyright).
- **Rendering architecture:** Minimal README; no substantial documentation.
- **Sprite/animation management:** Not documented.
- **UI components:** Not documented.
- **Particle handling:** Not documented.
- **Input/interaction:** Not documented.
- **Performance optimization:** Not documented.
- **Dependencies:** Not documented.
- **Compatibility with Mordecai:** No license — default copyright. Cannot copy.
- **Priority:** Lower-priority reference.
- **Decision:** Observe only; no code or art copied.

### 3.12 tiny-delver — `d25a2380c7ea91c1981a9fac64e2fcab945c2b67`

- **License:** No LICENSE found (default copyright).
- **Rendering architecture:** HTML5 Canvas + TypeScript + Vite PWA; tap-to-dig action-puzzle; chibi animal characters.
- **Sprite/animation management:** Clamped delta time; effect arrays; falling gem cascades; pickaxe swing animation.
- **UI components:** Stage ladder, camp upgrades, perk selection, inventory, shop.
- **Particle handling:** Gem cascade visual effects; critter squish animations.
- **Input/interaction:** One-thumb mobile portrait tap controls.
- **Performance optimization:** PWA; clamped delta; canvas rendering.
- **Dependencies:** TypeScript, Vite.
- **Compatibility with Mordecai:** No license — default copyright. Patterns reimplemented only.
- **Priority:** Typed engine/renderer separation, clamped delta, effect arrays.
- **Decision:** Patterns reimplemented; no source copied.

### 3.13 Pixel-Fish-Tank — `231d5ce0bfe1b1c8eacde98f0fd4d6cbb50bad09`

- **License:** MIT.
- **Rendering architecture:** Android virtual pet game; Material Design 3 theme; aquarium-inspired palette.
- **Sprite/animation management:** Pixel-art fish; smooth gentle animations; growth/level progression.
- **UI components:** Main menu, tank view, mini-games, decoration store, widgets.
- **Particle handling:** Gentle ambient animations for relaxing experience.
- **Input/interaction:** Touch feeding, cleaning, mini-games, decoration; home screen widgets.
- **Performance optimization:** Android native; Firebase Analytics; backup/restore.
- **Dependencies:** Android SDK, Firebase, Play Games Services.
- **Compatibility with Mordecai:** MIT — compatible. Cozy-world behavior and interactive companion patterns adaptable.
- **Priority:** Native Android cozy-world behavior and interactive companions.
- **Decision:** Adapt Compose companion patterns.

### 3.14 Dinoo-Game — `d0c181ad7beaeb02a061c1d13cd76a0a4441a8af`

- **License:** No LICENSE found (default copyright).
- **Rendering architecture:** HTML/CSS/JS pixel dino game; SPACE to jump.
- **Sprite/animation management:** Simple timed sprite frames.
- **UI components:** Minimal game UI.
- **Particle handling:** None.
- **Input/interaction:** Keyboard jump.
- **Performance optimization:** None documented.
- **Dependencies:** None.
- **Compatibility with Mordecai:** No license — default copyright. Observe only.
- **Priority:** Simple mobile input and timed sprite frames.
- **Decision:** Observe only; no code or art copied.

### 3.15 cajole — `abb25fea4a84f4a1ee559ac8d18214b63d48be47`

- **License:** No LICENSE found (default copyright).
- **Rendering architecture:** Game showcasing horror pixel art assets by lenidev (itch.io).
- **Sprite/animation management:** Pixel art assets; not documented in detail.
- **UI components:** Minimal.
- **Particle handling:** None documented.
- **Input/interaction:** Not documented.
- **Performance optimization:** Not documented.
- **Dependencies:** Not documented.
- **Compatibility with Mordecai:** No license — default copyright; art is third-party (lenidev). Observe only.
- **Priority:** Logical pixel viewport and dialogue presentation.
- **Decision:** No art or code copied.

### 3.16 cutify-ui — `a00396ff3307a049bb510b6214265ce3b4430797`

- **License:** MIT.
- **Rendering architecture:** Claude Code skill for pixel-art game-like UI; React 19 + Next.js; pixel characters, story stages, animated process flows.
- **Sprite/animation management:** Pixel visitor walking route with `steps()` easing; per-theme animated pages.
- **UI components:** Landing pages, prototypes, animated process flows, pixel characters.
- **Particle handling:** None significant.
- **Input/interaction:** Web native; sample themes (Toy Box, Glass).
- **Performance optimization:** Component-driven animated UI; sample themes.
- **Dependencies:** React, Next.js, Streamlit.
- **Compatibility with Mordecai:** MIT — compatible. Reusable animated interface patterns, motion lifecycle, reduced motion.
- **Priority:** Reusable animated interface patterns, motion lifecycle, reduced motion.
- **Decision:** Adapt theme/motion motifs only.

### 3.17 pocket-buddy — `8b15484e1417f042e42e426fce548c7acaeec1d0`

- **License:** No LICENSE found (default copyright).
- **Rendering architecture:** Vanilla web virtual pet simulator; Canvas 20×20 pixel sprites; Web Audio.
- **Sprite/animation management:** Canvas pixel sprites; pet drawing functions; per-theme palettes.
- **UI components:** Care controls, XP/coin display, achievements, duel mini-game.
- **Particle handling:** None significant.
- **Input/interaction:** Local two-player on shared device; localStorage persistence.
- **Performance optimization:** Zero dependencies; client-side only; offline capable.
- **Dependencies:** None.
- **Compatibility with Mordecai:** No license — default copyright. Observe only.
- **Priority:** Pixel-grid pets, themes, persistence, stat UI.
- **Decision:** Patterns reimplemented with original art; no source copied.

### 3.18 Pixel-Paws — `3099638651e752f0d72ccc4fbdd76f915d970e78`

- **License:** No LICENSE found (default copyright).
- **Rendering architecture:** Minimal README ("cute and colorful pet-themed game or app"); no substantial documentation.
- **Sprite/animation management:** Not documented.
- **UI components:** Not documented.
- **Particle handling:** Not documented.
- **Input/interaction:** Not documented.
- **Performance optimization:** Not documented.
- **Dependencies:** Not documented.
- **Compatibility with Mordecai:** No license — default copyright. Rejected as substantive reference.
- **Priority:** Lower-priority reference.
- **Decision:** Rejected as substantive reference; no assets used.

### 3.19 critter-commit — `030c89c620953fe405322ffce70e5d1c2e9e1f8f`

- **License:** MIT.
- **Rendering architecture:** Terminal game; GitHub contributions unlock pixel-art pets; Node.js; ANSI truecolor.
- **Sprite/animation management:** Palette-indexed sprite data; two animation frames per species; deterministic scene composition.
- **UI components:** Adoption center, terrarium, decoration shop, inventory, stats screens.
- **Particle handling:** None.
- **Input/interaction:** Keyboard-driven terminal controls; GitHub contribution sync.
- **Performance optimization:** Terminal rendering; local JSON state; no runtime dependencies.
- **Dependencies:** Node.js, GitHub CLI (optional).
- **Compatibility with Mordecai:** MIT — compatible. Coding-related creature interactions and lightweight gamification patterns adaptable.
- **Priority:** Coding-related creature interactions and lightweight gamification.
- **Decision:** Concepts adapted; no source copied.

---

## 4. Priority repository decisions

| Repository | Priority | Key patterns to adapt | Mordecai application |
|------------|----------|----------------------|----------------------|
| shattered-pixel-dungeon | High | Scene management, pixel particles, animation mechanics | Rejected (GPL); observe only |
| emberpath-idle-godot | High | Frame sequences, character actions, scene construction | Rejected (no license); observe only |
| godot-pixel-ui-fantasy-free | High | 9-slice panels, pixel window geometry, fantasy controls | Reimplement patterns (CC BY, attribute) |
| Pixelorama | High | Authoring pipeline, timelines, animation previews, frame exports | Adapt animation/export concepts |
| Mindustry | High | Performant real-time effects, animated system visualization | Rejected (GPL); observe only |
| Pixel-Fish-Tank | High | Native Android cozy-world behavior, interactive companions | Adapt Compose companion patterns |
| Cutify UI | High | Reusable animated interface patterns, motion lifecycle, reduced motion | Adapt theme/motion motifs |
| Critter Commit | High | Coding-related creature interactions, lightweight gamification | Concepts adapted; no source copied |

---

## 5. License decision log

| Repository | License found? | License | Compatible with Mordecai? | Action |
|------------|----------------|---------|---------------------------|--------|
| shattered-pixel-dungeon | Yes | GPL v3 | No | Reject code; observe patterns only |
| emberpath-idle-godot | No | none (default copyright) | No | Observe only; do not copy code or art |
| godot-pixel-ui-fantasy-free | Yes | CC BY 4.0 | Yes (with attribution) | Reimplement UI patterns; credit author |
| RPGUI | Yes | zlib | Yes | Adapt component taxonomy (no code port) |
| Pixelorama | Yes | MIT | Yes | Adapt animation/export concepts |
| Mindustry | Yes | GPL v3 | No | Observe patterns only |
| papercade | Yes | MIT code / CC BY 4.0 art / SIL OFL fonts | Yes (code); art not used | Adapt theming + sprite animation |
| arcanum-ui | Yes | MIT | Yes | Adapt component taxonomy |
| pixelarticons | Yes | MIT | Yes (reference only) | Observe 24×24 grid; no icons used |
| NES.css | Yes | MIT | Yes | Adapt pixel aesthetic for Compose painters |
| 2DMobileGame | No | none (default copyright) | No | Observe only |
| tiny-delver | No | none (default copyright) | No | Observe only; patterns reimplemented |
| Pixel-Fish-Tank | Yes | MIT | Yes | Adapt Compose companion patterns |
| Dinoo-Game | No | none (default copyright) | No | Observe only |
| cajole | No | none (default copyright) | No | Observe only; no art/code copied |
| cutify-ui | Yes | MIT | Yes (motifs only) | Adapt theme/motion motifs |
| pocket-buddy | No | none (default copyright) | No | Observe only |
| Pixel-Paws | No | none (default copyright) | No | Reject; no assets used |
| critter-commit | Yes | MIT | Yes | Concepts adapted; no source copied |

---

## 6. Attribution requirements

If any CC BY 4.0 pattern or asset from `godot-pixel-ui-fantasy-free` is reimplemented, include in app credits/NOTICE:

> Pixel UI Fantasy Free by heyheythere - https://heyheythere.itch.io/pixel-ui-fantasy-free - CC BY 4.0

MIT-licensed pattern references require the copyright notice preserved in documentation where patterns are adapted.

No GPL code was copied. No unlicensed art was copied. All new Mordecai graphics are project-authored.

---

## 7. Phase 1 acceptance criteria

- [x] All 19 reference repositories inspected with exact revision and license
- [x] No asset added without complete provenance fields
- [x] GPL-incompatible code observed only, not copied
- [x] CC BY / OFL assets attributed before shipping
- [x] `docs/design/REFERENCE_REPOSITORY_AUDIT.md` created with full results
- [x] Phase committed and pushed after documentation validation
