# Dual Assistant Avatar Architecture

## Audit summary

The existing system stored the avatar as a flat `assets/avatar/*.svg` set. The SVG files are XML wrappers containing 1024x1024 RGB PNG payloads, not pure vector illustrations. The backend exposed one `AvatarProfile`, `/api/avatar`, and `avatar_emotion` in status snapshots. Android chat retained only role/text messages in memory and used no avatar composable; the accessibility overlay used a WebView and received only emotion/SVG data.

The implementation now preserves the flat Mordecai assets for compatibility and adds the explicit roots:

- `assets/avatar/mordecai/`
- `assets/avatar/morticia/`
- `android-shell/src/main/assets/avatar/mordecai/`
- `android-shell/src/main/assets/avatar/morticia/`

## Identity model

Internal profile IDs are `mordecai` and `morticia`. Display names and artwork are independent of provider/model configuration. Mordecai is the default for new and existing installations. Morticia is an original elderly illustrated character with silver hair, mature features and a dignified, sharp-witted New York sensibility.

The profile registry exposes:

- profile ID
- display name
- description
- visual style ID
- default expression
- available expressions
- asset version
- asset validation status

The legacy fields `style`, `immutable_assets`, `immutable_behavior`, `immutable_style`, `current_emotion`, `frames`, and status `avatar_emotion` remain available.

## API compatibility

- `GET /api/avatar` remains supported and now adds `profile_id`, `display_name`, `visual_style_id`, `available_emotions`, `asset_status`, `assistant_state`, and the active profile.
- `GET /api/avatar/profiles` lists available profiles.
- `POST /api/avatar/profile` accepts only `{"profile_id":"mordecai"}` or `{"profile_id":"morticia"}`.
- `POST /api/chat` accepts additive `profile_id` and `session_id` fields.
- `ChatResponse` adds `profile_id`, `avatar_emotion`, and `assistant_state` while retaining all existing fields.

Unknown profile IDs are rejected rather than silently changed.

## Expression engine

State-to-expression priority is:

1. Critical error, blocked or cancelled operation -> `concerned`.
2. Thinking or working/tool investigation -> `thinking` or `focus`.
3. Verified completion -> `proud`.
4. Conversational expression as a keyword fallback.
5. Neutral fallback. Idle standby maps to `sleep`.

The engine receives status and task/action evidence. Positive wording alone does not promote failed or blocked operations to success.

## Android persistence

The existing `mordecai-shell-prefs` SharedPreferences store persists:

- `assistant_avatar_profile`
- chat message metadata and a bounded 200-message history

Chat message metadata includes message ID, role, text, profile ID, expression ID, and timestamp. Historical messages without profile metadata fall back to Mordecai and neutral expression. Profile-specific backend sessions use `mordecai:<session>` or `morticia:<session>` so histories do not mix.

## Rendering

Android chat and the accessibility overlay load optimized 1024-square PNG resources from local application assets. A cached bitmap resolver prevents repeated asset decoding and never performs network downloads. The Compose renderer crossfades for 220 ms and suppresses animation when Android animator duration is zero.

The overlay no longer uses a WebView for avatar rendering.

## Personality profiles

`mordecai` and `morticia` each expose an independent `CharacterProfile` containing a personality prompt, speech style, catchphrases, strengths, flaws and hobbies. The active character prompt is appended to the existing system prompt for normal model chat only. Engineering tool prompts remain capability and policy controlled.

## Assets and validation

Run:

```powershell
.venv/Scripts/python.exe scripts/check_avatar_assets.py
```

The validator requires all 12 expressions in both profile roots, valid SVG/XML, a decodable embedded PNG or JPEG, and 1024x1024 dimensions. Android builds invoke the same check from Gradle before `preBuild`.

## Regenerated asset standard

The legacy flat SVG wrappers under `assets/avatar/*.svg` were removed. Production avatars now live exclusively in `assets/avatar/mordecai/` and `assets/avatar/morticia/`, with matching 1024x1024 PNG caches under `android-shell/src/main/assets/avatar/`.

Mordecai was regenerated from the original elderly neighborhood-man identity with a consistent newsboy cap, brown jacket, heavy-browed face and corrected expression distinctions. Morticia was regenerated as Mordecai's compact, sturdy, working-class neighborhood counterpart with practical gray/dark hair, leopard-print blouse, oversized cardigan, gold jewelry, sharp eyes and bold expression reads.

Morticia's `surprised` frame is the canonical character reference. Every other Morticia expression preserves its silver curly hair, reading glasses, oversized sunglasses pushed into the hair, gold earrings, gold necklace, leopard-print blouse, burgundy cardigan, face proportions, head scale and framing.

## Micro-animation sprite sheets

Each profile ships horizontal 256x256 sprite sheets for local 8/12/16-frame micro-animation:

- 8 frames: neutral, proud, concerned, unimpressed, sleep
- 12 frames: happy, intrigued, thinking, focus, wise-smirk
- 16 frames: laughing, surprised

Chat and the accessibility overlay cache sheets in memory, crop stable frame regions, and advance at 120 ms. Android reduced-motion settings use one static frame. Every frame is generated distinctly and the validator rejects duplicate frame hashes. Morticia-specific micro-effects include magical sparkles/runes/glow/dream wisps. Mordecai-specific micro-effects include glasses adjustments, proud posture and restrained unimpressed gestures.
