# Mordecai AI — Animation Registry

**Branch:** `cinematic-pixel-art-overhaul`
**Baseline commit:** `06e68ee88d3a49ab8dc847959720e04cf8ed76f8`
**Registry format:** machine-readable animation inventory
**Policy:** every authored animation frame must meaningfully advance its intended motion. No duplicate frames. No fake motion.

---

## 1. Registry schema

Each animation entry records:

| Field | Meaning |
|---|---|
| `id` | Stable animation identifier |
| `category` | `avatar`, `creature`, `environment`, `particle`, `ui`, `screen-transition` |
| `profile` | `mordecai`, `morticia`, `creature:<name>`, `scene:<name>`, `ui` |
| `expression` or `behavior` | Animation name within category |
| `source_path` | Authored source asset or code file |
| `android_path` | Deployed Android asset path |
| `backend_path` | Deployed backend asset path |
| `frame_count` | Number of authored frames |
| `frame_size` | Width x height in pixels |
| `sheet_size` | Sprite sheet width x height |
| `duration_ms` | Per-frame or total duration |
| `loop` | `true` if seamless loop |
| `reduced_motion_fallback` | Static or reduced variant |
| `status` | `proposed`, `implemented`, `automated-pass`, `visual-approved`, `rejected`, `blocked` |
| `duplicate_free` | Automated check result |
| `meaningful_motion` | Automated check result |
| `continuity_valid` | Automated check result |
| `manifest_synced` | Android/backend copies agree |
| `last_verified_commit` | Commit at which validation passed |
| `review_evidence` | Link to contact sheet or playback preview |
| `blocker` | Blocker reason if status is blocked |

---

## 2. Avatar animations (baseline)

All entries below use 12 expressions x 16 frames x 256x256 = 384 frames total. Sheet size 4096x256 per expression.

| ID | Profile | Expression | Source | Android path | Backend path | Frames | Duration | Loop | Status | Duplicate-free | Meaningful motion | Continuity | Manifest synced | Last verified |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `avatar/mordecai/neutral` | mordecai | neutral | `assets/avatar/mordecai/neutral.svg` | `android-shell/src/main/assets/sprites/mordecai/neutral.png` | `assets/avatar/sprites/mordecai/neutral.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/mordecai/happy` | mordecai | happy | `assets/avatar/mordecai/happy.svg` | `.../mordecai/happy.png` | `assets/avatar/sprites/mordecai/happy.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/mordecai/thinking` | mordecai | thinking | `assets/avatar/mordecai/thinking.svg` | `.../mordecai/thinking.png` | `assets/avatar/sprites/mordecai/thinking.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/mordecai/focus` | mordecai | focus | `assets/avatar/mordecai/focus.svg` | `.../mordecai/focus.png` | `assets/avatar/sprites/mordecai/focus.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/mordecai/concerned` | mordecai | concerned | `assets/avatar/mordecai/concerned.svg` | `.../mordecai/concerned.png` | `assets/avatar/sprites/mordecai/concerned.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/mordecai/intrigued` | mordecai | intrigued | `assets/avatar/mordecai/intrigued.svg` | `.../mordecai/intrigued.png` | `assets/avatar/sprites/mordecai/intrigued.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/mordecai/surprised` | mordecai | surprised | `assets/avatar/mordecai/surprised.svg` | `.../mordecai/surprised.png` | `assets/avatar/sprites/mordecai/surprised.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/mordecai/laughing` | mordecai | laughing | `assets/avatar/mordecai/laughing.svg` | `.../mordecai/laughing.png` | `assets/avatar/sprites/mordecai/laughing.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/mordecai/proud` | mordecai | proud | `assets/avatar/mordecai/proud.svg` | `.../mordecai/proud.png` | `assets/avatar/sprites/mordecai/proud.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/mordecai/sleep` | mordecai | sleep | `assets/avatar/mordecai/sleep.svg` | `.../mordecai/sleep.png` | `assets/avatar/sprites/mordecai/sleep.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/mordecai/unimpressed` | mordecai | unimpressed | `assets/avatar/mordecai/unimpressed.svg` | `.../mordecai/unimpressed.png` | `assets/avatar/sprites/mordecai/unimpressed.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/mordecai/wise-smirk` | mordecai | wise-smirk | `assets/avatar/mordecai/wise-smirk.svg` | `.../mordecai/wise-smirk.png` | `assets/avatar/sprites/mordecai/wise-smirk.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/morticia/neutral` | morticia | neutral | `assets/avatar/morticia/neutral.svg` | `.../morticia/neutral.png` | `assets/avatar/sprites/morticia/neutral.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/morticia/happy` | morticia | happy | `assets/avatar/morticia/happy.svg` | `.../morticia/happy.png` | `assets/avatar/sprites/morticia/happy.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/morticia/thinking` | morticia | thinking | `assets/avatar/morticia/thinking.svg` | `.../morticia/thinking.png` | `assets/avatar/sprites/morticia/thinking.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/morticia/focus` | morticia | focus | `assets/avatar/morticia/focus.svg` | `.../morticia/focus.png` | `assets/avatar/sprites/morticia/focus.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/morticia/concerned` | morticia | concerned | `assets/avatar/morticia/concerned.svg` | `.../morticia/concerned.png` | `assets/avatar/sprites/morticia/concerned.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/morticia/intrigued` | morticia | intrigued | `assets/avatar/morticia/intrigued.svg` | `.../morticia/intrigued.png` | `assets/avatar/sprites/morticia/intrigued.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/morticia/surprised` | morticia | surprised | `assets/avatar/morticia/surprised.svg` | `.../morticia/surprised.png` | `assets/avatar/sprites/morticia/surprised.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/morticia/laughing` | morticia | laughing | `assets/avatar/morticia/laughing.svg` | `.../morticia/laughing.png` | `assets/avatar/sprites/morticia/laughing.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/morticia/proud` | morticia | proud | `assets/avatar/morticia/proud.svg` | `.../morticia/proud.png` | `assets/avatar/sprites/morticia/proud.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/morticia/sleep` | morticia | sleep | `assets/avatar/morticia/sleep.svg` | `.../morticia/sleep.png` | `assets/avatar/sprites/morticia/sleep.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/morticia/unimpressed` | morticia | unimpressed | `assets/avatar/morticia/unimpressed.svg` | `.../morticia/unimpressed.png` | `assets/avatar/sprites/morticia/unimpressed.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |
| `avatar/morticia/wise-smirk` | morticia | wise-smirk | `assets/avatar/morticia/wise-smirk.svg` | `.../morticia/wise-smirk.png` | `assets/avatar/sprites/morticia/wise-smirk.png` | 16 | 120ms | true | baseline-passed | yes | yes | yes | yes | `06e68ee` |

**Totals:**
- Avatar sequences: 24
- Avatar frames: 384
- Baseline automated status: PASS per `artifacts/animation-quality-report.md`

---

## 3. UI animations (baseline)

| ID | Category | Component | Source | Duration | Easing | Status | Notes |
|---|---|---|---|---|---|---|---|
| `ui/button-press` | ui | PixelButton | `PixelComponents.kt` | 120ms | steps(2) | baseline | Pixel-step press |
| `ui/panel-appear` | ui | PixelPanel/PixelCard | `PixelComponents.kt` | 200ms | steps(4) | baseline | Panel appear |
| `ui/success-pulse` | ui | PixelSuccessPulse | `PixelAnimations.kt` | 200ms | smooth | baseline | Active-controlled fade |
| `ui/fade-in` | ui | General | `AnimatedVisibility` | 200ms | smooth | baseline | Generic enter |
| `ui/fade-out` | ui | General | `AnimatedVisibility` | 200ms | smooth | baseline | Generic exit |

---

## 4. Proposed new animations (not yet implemented)

| ID | Category | Profile/Scene | Planned frames | Duration | Status | Notes |
|---|---|---|---|---|---|---|
| `creature/moth/idle` | creature | moth | TBD | TBD | proposed | Approaches lantern |
| `creature/firefly/idle` | creature | firefly | TBD | TBD | proposed | Drifting light |
| `creature/beetle/walk` | creature | beetle | TBD | TBD | proposed | Crosses ledge |
| `creature/mouse/peek` | creature | mouse | TBD | TBD | proposed | Peeks from panel |
| `creature/cat/sleep` | creature | cat | TBD | TBD | proposed | Breathing posture |
| `creature/frog/hop` | creature | frog | TBD | TBD | proposed | Hop and land |
| `creature/bird/fly` | creature | bird | TBD | TBD | proposed | Short flight |
| `creature/mushroom/idle` | creature | mushroom-creature | TBD | TBD | proposed | Gentle sway |
| `creature/spider/idle` | creature | workshop-spider | TBD | TBD | proposed | Web movement |
| `creature/automaton/idle` | creature | mechanical-automaton | TBD | TBD | proposed | Clockwork motion |
| `environment/workshop/scene` | environment | home | TBD | TBD | proposed | Lanterns, dust |
| `environment/chat/scene` | environment | chat | TBD | TBD | proposed | Dialogue atmosphere |
| `environment/coding/scene` | environment | coding | TBD | TBD | proposed | Tools, scrolls |
| `environment/terminal/scene` | environment | terminal | TBD | TBD | proposed | Instrument panel |
| `environment/devices/scene` | environment | hive | TBD | TBD | proposed | Device nodes |
| `environment/automation/scene` | environment | home-automation | TBD | TBD | proposed | Miniature house |
| `environment/models/scene` | environment | models | TBD | TBD | proposed | Library |
| `environment/settings/scene` | environment | settings | TBD | TBD | proposed | Ledger |

---

## 5. Validation policy

- No authored frame may be pixel-identical to another authored frame in the same sequence.
- First and last stored frames must not be identical.
- Motion must occur in the subject region, not only background or irrelevant particles.
- Loop closure must be temporally continuous without identical stored endpoints.
- Android and backend sprite copies must agree by SHA-256.
- Every sequence requires both automated pass and visual/semantic review before `visual-approved`.

---

## 6. Current validation results

| Check | Result |
|---|---|
| `scripts/check_avatar_assets.py` | PASS — 24 sequences, 384 frames |
| `scripts/animation/validate_all.py` | PASS — 27 registered sequences, 396 frames |
| `tests/test_animation_validation.py tests/test_avatar_profiles.py` | 30 passed |
| `artifacts/animation-validation-report.md` | PASS — duplicate, continuity, meaningful-motion and sync gates |

The prior loop-closure exception test was replaced by `test_every_sprite_frame_is_distinct_including_loop_closure`; all 16 stored avatar frames must be unique, including the final stored frame.

The Android Gradle `preBuild` task now depends on `validateAllAnimations`, so CI Android builds reject animation-registry failures before resource compilation.

**Current status:** Phase 3 validator and Phase 4 character reconstruction gates pass automated checks. Visual/semantic review and Android CI compilation remain required before release approval.
