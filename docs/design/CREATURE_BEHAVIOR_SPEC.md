# Mordecai AI — Creature Behavior Specification

**Branch:** `cinematic-pixel-art-overhaul`
**Baseline commit:** `06e68ee88d3a49ab8dc847959720e04cf8ed76f8`
**Status:** Proposed for Phase 6
**Design principle:** Creatures are a core feature, not optional decoration. All behavior is state-driven, contextual, and non-blocking.

---

## 1. Creature catalog

| # | Creature | Sprite size | Primary movement | Habitat | Personality |
|---|----------|-------------|------------------|---------|-------------|
| 1 | Small moth | 16x16 | fly, land, circle | Near lanterns | Drawn to light |
| 2 | Firefly | 8x8 | drift, glow pulse | Air above surfaces | Gentle bioluminescence |
| 3 | Forest beetle | 16x16 | walk, turn, climb | Wooden ledges | Obstacle-aware |
| 4 | Tiny mouse | 16x16 | peek, watch, retreat | Behind panels | Cautious observer |
| 5 | Sleepy cat | 24x24 | sleep, breathe, wake | Warm surfaces | Heavy sleeper |
| 6 | Curious frog | 20x20 | hop, land, sit | Near water or edges | Alert |
| 7 | Small bird | 16x16 | fly, perch, look | Beams and shelves | Flighty |
| 8 | Mushroom creature | 24x24 | sway, glow, pulse | Forest corners | Quiet |
| 9 | Workshop spider | 12x12 | climb, descend, retreat | Corners and beams | Patient |
| 10 | Little mechanical automaton | 24x24 | tick, turn, whir | Workbench | Clockwork |

---

## 2. Creature states

Every creature supports the applicable subset of:

- `idle` — natural resting behavior
- `look_around` — head or eye movement
- `blink` — eyelid change
- `walk` — ground traversal
- `hop` — ground jump
- `fly` — air traversal
- `land` — arrival posture
- `sleep` — low-energy posture
- `wake` — transition to active
- `react_to_touch` — unique response to tap
- `react_to_particles` — response to nearby effects
- `react_to_user_action` — response to build, connection, error
- `exit_scene` — leave the viewport
- `reenter_scene` — return to viewport

State transitions must be deterministic and contextual. No behavior may be a single repeating translation of a static image.

---

## 3. Creature behaviors

### 3.1 Small moth
- Idle: drifts slowly in air
- Approaches lantern: moves toward active lantern
- Circles: orbits lantern briefly
- Lands: settles on lantern or nearby surface
- Rests: subtle wing vibration
- Departs: flies away after rest period

### 3.2 Firefly
- Idle: drifts with gentle sine motion
- Glow pulse: brightness ramps up and down
- Reacts to touch: brief flare, then resumes drift

### 3.3 Forest beetle
- Walk: leg positions change per frame
- Turns: body rotates toward new direction
- Stops at obstacle: pauses, turns, changes direction
- Climbs: vertical movement on wood edges

### 3.4 Tiny mouse
- Peek: emerges from behind panel edge
- Watch: tracks nearby event or particle
- Retreats: returns behind panel
- Reappears: periodic re-emergence

### 3.5 Sleepy cat
- Sleep: controlled breathing, subtle posture change
- Wake: stretches or shifts, opens eyes
- React to touch: one eye opens, then sleeps again

### 3.6 Curious frog
- Hop: compression then extension
- Land: settles with brief bounce
- Sit: alert posture, watches surroundings

### 3.7 Small bird
- Fly: wing shape changes per flap
- Perch: lands on beam or shelf
- Look: head turns toward events

### 3.8 Mushroom creature
- Sway: gentle side-to-side movement
- Glow: subtle cap illumination
- Pulse: slow brightness cycle

### 3.9 Workshop spider
- Climb: vertical silk movement
- Descend: lowers on thread
- Retreat: pulls back to corner

### 3.10 Little mechanical automaton
- Tick: small joint movement
- Turn: head or body rotates
- Whir: brief mechanical sound cue (optional)

---

## 4. Contextual reactions

| Application state | Creature reaction | Evidence source |
|---|---|---|
| Build succeeds | Brief celebratory reaction from one creature | Real build result |
| Build fails | Creature startled or hides | Real build failure |
| Device connected | Small creature investigates node | Real telemetry |
| Device disconnected | Creature retreats from node | Real telemetry |
| Assistant idle | Creatures settle, reduced activity | Real assistant state |
| Assistant working | Workshop life slightly more active | Real assistant state |
| Error | Some decorations dim or change expression | Real error state |
| Automation light on | Window/light glows in miniature house | Real device state |
| Automation light off | Light dims or extinguishes | Real device state |

No fabricated progress, connection indicators, or success indicators.

---

## 5. Interaction rules

- Tap triggers: unique reaction animation, optional speech bubble, optional soft sound, brief decorative effect
- Core functionality never depends on creature interaction
- Creatures never block controls, input fields, or screen readers
- Touch targets remain 48dp minimum where touchable
- Decorative creatures excluded from accessibility navigation

---

## 6. Animation quality

Every creature animation must pass the global animation quality gate:

- No duplicate authored frames
- Meaningful subject motion
- Continuity and loop closure
- Documented frame count appropriate to motion
- Android and backend copies agree

---

## 7. Phase 6 acceptance criteria

- [ ] All 10 creatures have original sprites
- [ ] Each creature has a documented state machine
- [ ] Contextual reactions connect to real application state
- [ ] Touch interactions are accessible and non-obstructive
- [ ] All creature animations pass automated quality gates
- [ ] Phase committed and pushed after behavior and regression tests
