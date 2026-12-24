# Mordecai AI — Reference Repository Audit

**Branch:** `cinematic-pixel-art-overhaul`
**Baseline commit:** `06e68ee88d3a49ab8dc847959720e04cf8ed76f8`
**Design system:** Lantern & Iron (Jetpack Compose)
**Art direction:** Stardew Valley meets Hollow Knight — original Mordecai visual identity
**License rule:** GPL code cannot be copied without licensing assessment. CC BY assets require attribution. Missing license information is not permission to copy. Prefer original project-owned graphics and modular, dependency-light implementations. No source code was copied from any reference repository; only design patterns are observed/adapted.

---

## 1. Audit method

For each reference repository:
- Inspect exact revision fetched (`git clone --depth 1`, `git rev-parse HEAD`).
- Read the LICENSE file (if present); record license name or state "no license found".
- Document rendering architecture, sprite/animation management, UI components, particle handling, input/interaction patterns, performance optimization, dependencies.
- Assess compatibility with Mordecai AI (Android Jetpack Compose app, Lantern & Iron pixel design system, original project-owned art, no GPL code copying).
- Decision: adapt patterns, reimplement patterns, observe only (license restricted), or reject.

---

## 2. Repository audit table

| # | Repository | Revision inspected | License | Decision |
|---|------------|--------------------|---------|----------|
| 1 | shattered-pixel-dungeon | f04c9b092c9ebd8f7b2bb1e23fc67c30a39c3200 | GPL v3 | reject |
| 2 | emberpath-idle-godot | f0262b76e593ef7e597ec45bed029e48e7de996a | none found | observe only |
| 3 | godot-pixel-ui-fantasy-free | 1b321ac44c8e55f89ba9aeae92f7b4feff5c2df1 | CC BY 4.0 | reimplement patterns |
| 4 | RPGUI | 048859e6e1a73bd8f5615555609db098beba4e9c | zlib | adapt patterns |
| 5 | Pixelorama | 99ffd153f5dba60ceabbbe0da36f2db284ddbc99 | MIT | adapt patterns |
| 6 | Mindustry | 40da0047a1b78bd11d384ca5ea82e5722b84e0b5 | GPLv3 | observe only |
| 7 | papercade | 0423f3d9b0dae3d7e59e2c2fc4387fe9bed76fa6 | MIT (code) / CC BY 4.0 (art) | adapt patterns |
| 8 | arcanum-ui | b9decea7c0e3c154a4cd4c06c4fb07806805803d | MIT | adapt patterns |
| 9 | pixelarticons | c9ecc2da61afde85dbe539025e3d931c6152ad75 | MIT | observe only |
| 10 | NES.css | b1cc9944aae3274461c747d7ad1cab31df45e78c | MIT | adapt patterns |
| 11 | Pixel-Fish-Tank | 231d5ce0bfe1b1c8eacde98f0fd4d6cbb50bad09 | MIT | adapt patterns |
| 12 | cutify-ui | a00396ff3307a049bb510b6214265ce3b4430797 | MIT | adapt patterns |
| 13 | 2DMobileGame | cc9448e3755ad8fd4d09afba2a5d44c6232050cc | none found | observe patterns |
| 14 | tiny-delver | d25a2380c7ea91c1981a9fac64e2fcab945c2b67 | none found | reimplement patterns |
| 15 | Dinoo-Game | d0c181ad7beaeb02a061c1d13cd76a0a4441a8af | none found | observe patterns |
| 16 | cajole | abb25fea4a84f4a1ee559ac8d18214b63d48be47 | none found (addon has own license) | observe patterns |
| 17 | pocket-buddy | 8b15484e1417f042e42e426fce548c7acaeec1d0 | none found | reimplement patterns |
| 18 | Pixel-Paws | 3099638651e752f0d72ccc4fbdd76f915d970e78 | none found | reject |
| 19 | critter-commit | 030c89c620953fe405322ffce70e5d1c2e9e1f8f | MIT | adapt patterns |

All 19 requested repository entries now have an inspected revision and license result. `cutify-ui` was audited once; the URL alias was verified as a duplicate rather than counted twice.

---

## 3. Detailed findings

### 3.1 shattered-pixel-dungeon — reject
- **Revision:** `f04c9b092c9ebd8f7b2bb1e23fc67c30a39c3200` (master)
- **License:** GNU GPL v3.0 (strong copyleft).
- **Rendering:** Java/LibGDX, custom `com.watabou.noosa` mini engine over OpenGL ES (`Scene` > `Group` > `Visual`). Not portable to Jetpack Compose.
- **Sprite/animation:** `TextureFilm` slices sprite sheets; `MovieClip` plays `Animation` (delay, frames, looped).
- **UI:** NinePatch/SkinnedBlock scalable sprites, Text/BitmapText, ScrollArea.
- **Particles:** `Emitter` with burst/pour/start modes, `PixelParticle`, freeze support.
- **Input:** `InputHandler` wrapping `Gdx.input`, `GameAction` bindings.
- **Perf:** per-frame delta cap (200 ms), texture/vertex buffer reload on context loss, density scaling.
- **Why reject:** GPL v3 copyleft conflicts with "no GPL code copying"; OpenGL ES architecture incompatible with Compose. Only high-level observation is safe.

### 3.2 emberpath-idle-godot — observe only (license restricted)
- **Revision:** `f0262b76e593ef7e597ec45bed029e48e7de996a` (main)
- **License:** no LICENSE file found — default copyright/all rights reserved.
- **Rendering:** Godot 4.7 2D side-view idle RPG; nearest-neighbor texture filter for crisp pixel art; 1280×720 viewport expanding cleanly.
- **Sprite/animation:** individual PNG frame sequences per action (`01.png`…`08.png`) with `.png.import` configs; at least 12 frames per action sequence; combat damage synchronized to frame 7 of 12-frame attacks.
- **UI:** RPG theme factory, menus, HUD, battle HUD/modals, inventory, skill tree, quest log, settings dialog.
- **Input:** idle auto-play, WASD/drag manual override, Tab backpack, F1 debug console.
- **Perf:** offline idle estimates, JSON save every 15 s, nearest-neighbor filtering.
- **Why observe only:** no license grants usage rights; Godot GDScript not portable to Compose.

### 3.3 godot-pixel-ui-fantasy-free — reimplement patterns (CC BY 4.0, attribution required)
- **Revision:** `1b321ac44c8e55f89ba9aeae92f7b4feff5c2df1` (Pixel UI Fantasy Free 1.0.2)
- **License:** CC BY 4.0 — permits use/derivatives/commercial with attribution; full paid pack under separate license.
- **Rendering:** Godot 4.x GUI theme addon, `.tres` theme resources, 9-slice panel textures, BitmapFont, icons; nearest-neighbor filter; whole-number viewport scale.
- **UI:** panels, buttons (normal/hover/pressed/disabled), checkboxes, radio, sliders, progress bars, tabs, text fields, windows, tooltips, popup menus, scroll bars, rarity slots.
- **Perf:** static theme resource, no per-frame CPU cost, plain PNG with 9-slice borders.
- **Applied to Mordecai:** Lantern & Iron nine-slice panels, buttons, status bars, and rarity slots reimplemented in Compose with attribution to the author. No code copied.

### 3.4 RPGUI — adapt patterns (zlib, permissive)
- **Revision:** `048859e6e1a73bd8f5615555609db098beba4e9c` (master)
- **License:** zlib — permissive; attribution appreciated, not required.
- **Rendering:** CSS-first DOM/CSS, no canvas/WebGL.
- **UI:** containers/windows with frame variants, buttons (default/golden), sliders, progress bars (HP/mana style), dropdowns, checkboxes, radio, draggable containers.
- **Icons:** built-in sprite icons (sword, shield, potions, slots).
- **Applied to Mordecai:** class/modifier component taxonomy and progress-bar states ported to Compose custom pixel components. Reimplemented, not ported.

### 3.5 Pixelorama — adapt patterns (MIT)
- **Revision:** `99ffd153f5dba60ceabbbe0da36f2db284ddbc99` (master)
- **License:** MIT.
- **Rendering:** Godot 4.8 GDScript, 2D canvas/viewport, custom shaders, tilemap layers.
- **Sprite/animation:** ordered `Frame` objects with per-layer `BaseCel`, `AnimationTag` named ranges, cel types (pixel/audio/group/tilemap/3D), layers with effects/masks/blend modes; PNG/APNG/spritesheet/GIF/video export.
- **UI:** dockable panels, timeline, color pickers, palette, preferences.
- **Applied to Mordecai:** frame/layer/tag animation model, cel-based sprites, onion-skinning concepts, and sprite-sheet export inform the animation registry and frame-export tooling. Rewritten in Compose.

### 3.6 Mindustry — observe only (GPLv3)
- **Revision:** `40da0047a1b78bd11d384ca5ea82e5722b84e0b5` (master)
- **License:** GPLv3 — code must NOT be copied.
- **Rendering:** Java/libGDX, texture atlases, build-time code generation (`mindustry.gen`).
- **Sprite/animation:** content-driven entities; animations tied to entity state, not frame-sequence tools.
- **Particles:** entity effects/particle system in the game loop.
- **Applied to Mordecai:** content/entity-component structure and build-time asset packing observed only as design references. No code copied.

### 3.7 papercade — adapt patterns (MIT code / CC BY 4.0 art)
- **Revision:** `0423f3d9b0dae3d7e59e2c2fc4387fe9bed76fa6` (main)
- **License:** MIT code; CC BY 4.0 graphics; SIL OFL fonts.
- **Rendering:** CSS custom properties (`--px-*` tokens from DTCG `tokens.json` via Style Dictionary), light-DOM web components, motion via CSS custom properties.
- **Sprite/animation:** `<px-sprite>` uniform sprite sheet with `frames`×`rows`, cell size, `row` state, `fps`, `paused`; pure CSS playback.
- **UI:** paper/screen surfaces, HUD labels, buttons, cards, dialogue, quest, chip, XP/HP meters.
- **Input:** keyboard Tab+Enter/Space, `aria-pressed`, focus-visible ring, `prefers-reduced-motion` freezes sprite on frame 1.
- **Applied to Mordecai:** design-token theming and sprite-sheet row/frame animation map to Compose `LocalTheme`, `ImageBitmap` animation, state-driven widgets. Original project art only (CC-BY graphics not used).

### 3.8 arcanum-ui — adapt patterns (MIT)
- **Revision:** `b9decea7c0e3c154a4cd4c06c4fb07806805803d` (main)
- **License:** MIT code; bundled fonts SIL OFL 1.1.
- **Rendering:** CSS-first, zero runtime dependencies, cascade layers, custom properties, procedural SVG border-image frames.
- **UI:** panels (framed/bevel), windows, slots/wells with rarity borders, bars (hp/mp/xp/str/dex/int/vit), inputs, checkboxes, radios, sliders, context menu, tooltip, overlay/modal, toast, tabs, list/table, scrollbars.
- **Applied to Mordecai:** panel/slot/bar/window/modal/tooltip/rarity taxonomy transfers directly to Compose custom components. Reimplemented in Compose.

### 3.9 pixelarticons — observe only (MIT, icon library)
- **Revision:** `c9ecc2da61afde85dbe539025e3d931c6152ad75` (master)
- **License:** MIT.
- **Content:** 1036 free icons (5497 Pro), strict 24×24 grid, pure `<path>`, `fill="currentColor"`, no anti-aliasing.
- **Applied to Mordecai:** style/grid reference only (24×24 pixel icon grid, currentColor theming). Mordecai ships original art; no icons incorporated.

### 3.10 NES.css — adapt patterns (MIT)
- **Revision:** `b1cc9944aae3274461c747d7ad1cab31df45e78c` (develop)
- **License:** MIT code; docs under Creative Commons.
- **Rendering:** CSS-only (SCSS), zero JavaScript, hard-edged pixel aesthetic, box-shadow pixel drawings.
- **UI:** buttons, panels/frames, form controls, progress bars, labels, badges, typography.
- **Applied to Mordecai:** NES hard-edged pixel aesthetic informs Compose custom painters/vector drawables; reimplemented in Compose, not ported.

### 3.11 2DMobileGame — observe patterns (no license)
- **Revision:** `cc9448e3755ad8fd4d09afba2a5d44c6232050cc` (`MainBranch`)
- **License:** no repository license found.
- **Rendering:** Unity 2D/C# scenes, sprites, Rigidbody2D/Collider2D and Unity UI.
- **Animation/particles:** Unity Animator controllers and pooled ParticleSystem effects.
- **Applied to Mordecai:** object pooling and separated animation state are useful concepts; no Unity code or assets copied.

### 3.12 tiny-delver — reimplement patterns (no license)
- **Revision:** `d25a2380c7ea91c1981a9fac64e2fcab945c2b67` (`main`)
- **License:** no repository license found.
- **Rendering:** TypeScript HTML5 Canvas renderer separated from engine and DOM/CSS presentation.
- **Animation/particles:** time-based bobbing, squash/stretch, camera interpolation and explicit short-lived effect arrays.
- **Perf:** device-pixel-ratio cap, visible-row clipping and clamped delta time.
- **Applied to Mordecai:** renderer/state separation, typed effect lists and grid coordinates reimplemented conceptually in Compose.

### 3.13 Dinoo-Game — observe patterns (no license)
- **Revision:** `d0c181ad7beaeb02a061c1d13cd76a0a4441a8af` (`main`)
- **License:** no repository license found.
- **Rendering:** single HTML5 Canvas with DOM controls.
- **Animation/input:** timed run/fly sprite frames, requestAnimationFrame, keyboard/touch/mouse controls, nearest-neighbor rendering.
- **Applied to Mordecai:** simple mobile input and sprite timing observed only; no code or assets copied.

### 3.14 cajole — observe patterns (no project license)
- **Revision:** `abb25fea4a84f4a1ee559ac8d18214b63d48be47` (`main`)
- **License:** no root license; bundled Dialogue Manager addon has its own license.
- **Rendering/UI:** Godot 4 scene-based 2D rendering, nearest-neighbor logical viewport, dialogue balloon UI.
- **Applied to Mordecai:** pixel viewport and dialogue presentation observed only; no source or assets copied.

### 3.15 pocket-buddy — reimplement patterns (no license)
- **Revision:** `8b15484e1417f042e42e426fce548c7acaeec1d0` (`main`)
- **License:** no repository license found.
- **Rendering:** vanilla HTML/CSS/JavaScript with 20×20 Canvas pixel-grid pets and semantic DOM UI.
- **Animation/UI:** CSS bounce, stat bars, themes, achievements, persistence and import/export state.
- **Applied to Mordecai:** pet-state, theme, achievement and persistence concepts are reimplemented in project-owned Compose code.

### 3.16 Pixel-Paws — reject (no license)
- **Revision:** `3099638651e752f0d72ccc4fbdd76f915d970e78` (`main`)
- **License:** no repository license found.
- **Rendering:** minimal DOM/CSS pet display; no sprite animation manager or particle system.
- **Applied to Mordecai:** only a comparison point for selected-pet state; no code/assets used.

### 3.17 critter-commit — adapt patterns (MIT)
- **Revision:** `030c89c620953fe405322ffce70e5d1c2e9e1f8f` (`main`)
- **License:** MIT.
- **Rendering:** Node terminal truecolor cell renderer with palette-indexed 28×18 sprites and separated state/art/screen layers.
- **Animation:** two-frame sprites, deterministic habitat composition, procedural plants/rocks/decorations.
- **Applied to Mordecai:** palette-indexed sprite data, deterministic scene composition and render-layer separation are adapted conceptually; terminal output remains machine-safe.

### 3.18 Pixel-Fish-Tank — adapt patterns (MIT)
- **Revision:** `231d5ce0bfe1b1c8eacde98f0fd4d6cbb50bad09` (master)
- **License:** MIT.
- **Rendering:** Native Android Jetpack Compose, Material 3, MVVM, Hilt DI, DataStore, Firebase.
- **Sprite/animation:** Compose `Image` with `painterResource`, per-mood drawables, `ColorFilter.tint` tinting, frame-independent movement via `animateFloatAsState`/`infiniteRepeatable`, flip animation by direction.
- **UI:** `FishDisplay`, `DailyTasksCard`, `ActionButton`, `CachedImage`, `FoodItem`, settings/decoration-store screens.
- **Input:** `detectTapGestures`, clickable modifiers, state-hoisted composables.
- **Perf:** `ImageCacheManager`, `remember`/`LaunchedEffect`, recomposition scoping, baseline profiles, R8/proguard.
- **Applied to Mordecai:** closest platform match (Android Compose, cute pixel-art companions). State-driven tinted pixel sprites, Compose animation loops, stat widgets, and settings screens map directly onto Lantern & Iron. Rewritten in Compose.

### 3.12 cutify-ui — adapt patterns (MIT, visual motifs only)
- **Revision:** `a00396ff3307a049bb510b6214265ce3b4430797` (main; actual repo `slyf0xx97/cutify-ui`)
- **License:** MIT.
- **Rendering:** Claude Code skill generating web UI (React/Next/Vue/Svelte/Astro/HTML/Tailwind).
- **UI:** 8 themes (incl. "Lantern Night"), pixel characters, motion style, component catalog, accessibility-checked contrast.
- **Applied to Mordecai:** theme/motion motifs (incl. "Lantern Night" echoing Lantern design system) inspire Lantern/Iron; all Compose implementation rewritten since source is a web skill.

---

## 4. Priority application to Mordecai

| Priority repository | Mordecai application |
|---------------------|----------------------|
| Shattered Pixel Dungeon | observe scene/particle concepts only (GPL — reject code) |
| Emberpath Idle | observe frame sequences & state machine only (no license) |
| Pixel UI Fantasy | reimplement nine-slice panels, buttons, bars, rarity slots (CC BY 4.0 + attribution) |
| Pixelorama | animation registry, frame/cel/tag model, sprite-sheet export |
| Mindustry | observe content/entity-component & sprite packing only (GPLv3) |
| Pixel-Fish-Tank | Compose companion creatures, state-driven tinted sprites, stat widgets |
| Cutify UI | Lantern/Iron theme & motion motifs |
| Critter Commit | (pending inspection) |

---

### 3.19 cutify-ui duplicate — already covered in §3.12 of the original audit set

## 5. License decision log

| Repository | License found? | License | Compatible with Mordecai? | Action |
|---|---|---|---|---|
| shattered-pixel-dungeon | Yes | GPL v3 | No | Reject code; observe patterns only |
| emberpath-idle-godot | No | none (default copyright) | No | Observe only; do not copy code or art |
| godot-pixel-ui-fantasy-free | Yes | CC BY 4.0 | Yes (with attribution) | Reimplement UI patterns; credit author |
| RPGUI | Yes | zlib | Yes | Adapt component taxonomy (no code port) |
| Pixelorama | Yes | MIT | Yes | Adapt animation/export concepts |
| Mindustry | Yes | GPLv3 | No | Observe patterns only |
| papercade | Yes | MIT / CC BY 4.0 / SIL OFL | Yes (code); art not used | Adapt theming + sprite animation |
| arcanum-ui | Yes | MIT | Yes | Adapt RPG UI taxonomy |
| pixelarticons | Yes | MIT | Yes (reference only) | Observe 24×24 grid; no icons used |
| NES.css | Yes | MIT | Yes | Adapt pixel aesthetic for Compose painters |
| Pixel-Fish-Tank | Yes | MIT | Yes | Adapt Compose companion patterns |
| cutify-ui | Yes | MIT | Yes (motifs only) | Adapt theme/motion motifs |

---

## 6. Phase 1 acceptance criteria

- [x] All priority repositories inspected with exact revision and license
- [x] No asset added without provenance
- [x] GPL-incompatible code observed only, not copied
- [x] CC BY / OFL assets attributed before shipping (Pixel UI Fantasy author credited in ASSET_LICENSE_MATRIX.md)
- [x] `docs/design/REFERENCE_REPOSITORY_AUDIT.md` created
- [x] Phase committed and pushed after documentation validation
