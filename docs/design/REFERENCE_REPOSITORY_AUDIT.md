# Mordecai AI — Reference Repository Audit

**Branch:** `cinematic-pixel-art-overhaul`
**Baseline commit:** `06e68ee88d3a49ab8dc847959720e04cf8ed76f8`
**Status:** Proposed for Phase 1
**License rule:** GPL code cannot be copied without licensing assessment. CC BY assets require attribution. Missing license information is not permission to copy. Prefer original project-owned graphics and modular dependency-light implementations.

---

## 1. Audit method

For each reference repository:
- Inspect exact revision fetched during this phase
- Document rendering architecture, sprite/animation management, UI components, particle handling, input patterns, performance optimization, licensing, dependencies, Mordecai compatibility
- Decide: adapt, reimplement, or reject

---

## 2. Repository audit table

| # | Repository | Revision inspected | License | Key techniques | Rendering architecture | Sprite/animation | UI components | Particles | Input/interaction | Performance | Dependencies | Mordecai compatibility | Decision |
|---|------------|--------------------|---------|----------------|------------------------|------------------|---------------|-----------|-------------------|-------------|--------------|------------------------|----------|
| 1 | shattered-pixel-dungeon | pending | pending | scene management, pixel particles, animation mechanics | pending | pending | pending | pending | pending | pending | pending | Android pixel game; scene/particle patterns adaptable | Reimplement patterns |
| 2 | emberpath-idle-godot | pending | pending | frame sequences, character actions, scene construction | pending | pending | pending | pending | pending | pending | pending | Godot idle game; frame sequences adaptable | Reimplement patterns |
| 3 | godot-pixel-ui-fantasy-free | pending | pending | nine-slice panels, pixel window geometry, fantasy controls | pending | pending | pending | pending | pending | pending | pending | Godot UI; nine-slice geometry adaptable | Reimplement patterns |
| 4 | RPGUI | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| 5 | Pixelorama | pending | pending | authoring pipeline, timelines, animation previews, frame exports | pending | pending | pending | pending | pending | pending | pending | Authoring tool, not runtime | Reference only |
| 6 | Mindustry | pending | GPLv3 | performant real-time effects, animated system visualization | pending | pending | pending | pending | pending | pending | pending | GPL copyleft incompatible | Reject code; observe patterns only |
| 7 | papercade | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| 8 | arcanum-ui | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| 9 | pixelarticons | pending | pending | pixel icon set | pending | pending | pending | pending | pending | pending | pending | Icon source pending license review | License-gated |
| 10 | NES.css | pending | pending | CSS pixel UI | pending | pending | pending | pending | pending | pending | pending | Web CSS reference | Reimplement patterns |
| 11 | 2DMobileGame | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| 12 | tiny-delver | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| 13 | Pixel-Fish-Tank | pending | pending | native Android cozy-world behavior, interactive companions | pending | pending | pending | pending | pending | pending | pending | Android cozy world; highly compatible | Reimplement patterns |
| 14 | Dinoo-Game | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| 15 | cajole | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| 16 | cutify-ui | pending | pending | reusable animated interface patterns, motion lifecycle, reduced motion | pending | pending | pending | pending | pending | pending | pending | Animated UI patterns; highly compatible | Reimplement patterns |
| 17 | pocket-buddy | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| 18 | Pixel-Paws | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| 19 | critter-commit | pending | pending | coding-related creature interactions, lightweight gamification | pending | pending | pending | pending | pending | pending | pending | Creature gamification; highly compatible | Reimplement patterns |

---

## 3. Priority repository notes

### Shattered Pixel Dungeon
- Scene management, pixel particles, animation mechanics
- Compatible with Android pixel-game patterns
- Decision: reimplement patterns, do not copy code without license review

### Emberpath Idle
- Frame sequences, character actions, scene construction
- Compatible with avatar and creature animation patterns
- Decision: reimplement patterns

### Pixel UI Fantasy
- Nine-slice panels, pixel-art window geometry, fantasy controls
- Directly informs `PixelNineSlice` renderer
- Decision: reimplement patterns

### Pixelorama
- Authoring pipeline, timelines, animation previews, frame exports
- Not a runtime library
- Decision: reference only for asset authoring workflow

### Mindustry
- Performant real-time effects and animated system visualization
- GPLv3 source; incompatible copyleft
- Decision: reject code, observe patterns only

### Pixel Fish Tank
- Native Android cozy-world behavior and interactive companions
- Highly compatible with Mordecai creature and environment goals
- Decision: reimplement patterns

### Cutify UI
- Reusable animated interface patterns, motion lifecycle, reduced motion
- Highly compatible with UI motion and accessibility goals
- Decision: reimplement patterns

### Critter Commit
- Coding-related creature interactions and lightweight gamification
- Highly compatible with creature contextual reactions
- Decision: reimplement patterns

---

## 4. License decision log

| Repository | License found? | License | Compatible with Mordecai? | Action |
|---|---|---|---|---|
| shattered-pixel-dungeon | pending | pending | pending | inspect LICENSE |
| emberpath-idle-godot | pending | pending | pending | inspect LICENSE |
| godot-pixel-ui-fantasy-free | pending | pending | pending | inspect LICENSE |
| RPGUI | pending | pending | pending | inspect LICENSE |
| Pixelorama | pending | pending | pending | inspect LICENSE |
| Mindustry | pending | GPLv3 | No | Observe patterns only |
| papercade | pending | pending | pending | inspect LICENSE |
| arcanum-ui | pending | pending | pending | inspect LICENSE |
| pixelarticons | pending | pending | pending | inspect LICENSE |
| NES.css | pending | pending | pending | inspect LICENSE |
| 2DMobileGame | pending | pending | pending | inspect LICENSE |
| tiny-delver | pending | pending | pending | inspect LICENSE |
| Pixel-Fish-Tank | pending | pending | pending | inspect LICENSE |
| Dinoo-Game | pending | pending | pending | inspect LICENSE |
| cajole | pending | pending | pending | inspect LICENSE |
| cutify-ui | pending | pending | pending | inspect LICENSE |
| pocket-buddy | pending | pending | pending | inspect LICENSE |
| Pixel-Paws | pending | pending | pending | inspect LICENSE |
| critter-commit | pending | pending | pending | inspect LICENSE |

---

## 5. Phase 1 acceptance criteria

- [ ] All 19 repositories have exact revision and license result
- [ ] No asset added without provenance
- [ ] Patterns reimplemented unless licensing explicitly allows reuse
- [ ] `docs/design/ASSET_LICENSE_MATRIX.md` created
- [ ] Phase committed and pushed after documentation validation
