# Mordecai Design System

**Phase 5 — Handcrafted Visual Design System**
**Branch:** `main` (only)
**Repository:** `smokydastona/Mordecai-AI-Android`

---

## 1. Art Direction

Mordecai AI’s visual language is inspired by the warmth, craftsmanship, charm and
personality of carefully made indie games — an original direction that does not
copy any existing game’s assets, characters, layouts, textures or proprietary artwork.

The result feels like its own original game-inspired world: a cozy workshop or
neighborhood office belonging to an experienced, slightly grumpy but knowledgeable
old man (Mordecai) and his grounded, sharp-witted counterpart (Morticia).

**Core materials:** warm wood, aged brass, parchment, deep forest green, muted
botanical accents, warm amber lighting, muted cream text, handcrafted decorative
details, vintage-inspired typography, subtle illustrated textures.

The existing dark technical identity is preserved but softened into a warmer, more
inviting environment. Technical readability (code, logs, terminal output,
diagnostics) is never sacrificed for decoration.

---

## 2. Colour Palette

| Role | Hex | Description |
|---|---|---|
| Ink / background | `#161B1D` | Deep forest near-black — primary background |
| Panel | `#2A3330` | Weathered wood — elevated surfaces |
| Panel Light | `#35403C` | Lighter wood — cards, inputs |
| Parchment | `#E8DCC8` | Aged parchment — primary text / paper |
| Cream | `#D8CBBF` | Muted cream — secondary text |
| Muted | `#8B7D6B` | Dusty sage — muted supporting text |
| Brass | `#C9A227` | Aged brass — primary accent |
| Brass Dark | `#8F731E` | Darker brass — primary container |
| Amber | `#E6B85C` | Warm amber — lighting accents |
| Forest | `#2C3E2E` | Deep forest green — success |
| Botanical | `#6B8E5E` | Muted botanical — secondary accents |
| Copper | `#B45F3E` | Warm copper — error |
| Sage | `#9CA88F` | Sage green — surface variant |
| Outline | `#5A635B` | Subtle borders |

---

## 3. Typography

| Role | Size | Weight | Style |
|---|---|---|---|
| Display (hero titles) | 32 sp | Bold | `MordecaiTypeDisplay` |
| Screen headings | 24 sp | SemiBold | `MordecaiTypeHeadline` |
| Section headings | 18 sp | Medium | `MordecaiTypeSection` |
| Card titles | 16 sp | Medium | `MordecaiTypeSection` (medium variant) |
| Body | 16 sp | Normal | `MordecaiTypeBody` |
| Supporting text | 13 sp | Normal | `MordecaiTypeSupporting` |
| Technical / mono | 14 sp | Normal | `MordecaiTypeMono` |

A vintage-inspired display face pairs with a clean body face and a monospace face
for code, logs and terminal output. Readability is preserved at all font scales.

---

## 4. Shape Tokens

| Token | Radius | Usage |
|---|---|---|
| Small | 4 dp | Buttons, chips, small controls |
| Medium | 8 dp | Cards, inputs, dialogs |
| Large | 12 dp | Panels, modal sheets |
| Full | 20 dp | Avatars, hero cards |

---

## 5. Components

All components share the same design language:

- **Cards:** weathered wood surfaces with brass outlines, medium rounding.
- **Buttons:** aged brass fill with ink text; hover/pressed states lighten to amber.
- **Navigation:** text-labelled drawer entries with brass accent indicators.
- **Input fields:** parchment text on wood panels, brass focus outlines.
- **Tabs:** brass underlines on ink surfaces.
- **Dialogs/sheets:** wood panels with brass dividers, explicit confirmation actions.
- **Progress indicators:** brass/amber sweeping arcs with warm glow.
- **Status displays:** forest green (success), botanical (info), copper (error/warning).
- **Chat bubbles:** wood panels with brass sender indicators; assistant messages include the animated avatar.
- **Code panels:** ink background with parchment text, botanical syntax highlights.
- **Empty states:** illustrated wood panels with botanical motifs and warm amber accents.
- **Loading states:** gentle brass pulse on parchment background.
- **Error states:** copper-tinted panels with parchment recovery text.

---

## 6. Mordecai’s Environment

The application feels like an inhabited workshop:

- Illustrated wooden panels with visible grain and brass corner brackets.
- Small decorative borders in aged brass.
- Section dividers as thin brass rules with botanical flourishes.
- Warm amber lighting accents around active controls.
- Illustrated empty states: old books, desk lamps, wooden furniture, paper notes,
  coffee mugs, tools, plants, vintage office objects.
- Character-themed tooltips on wood-grain cards.
- Distinctive navigation indicators as brass pins.
- Custom icons drawn in a warm, handcrafted line style.

Details support the interface; they never compete with functionality.

---

## 7. Responsive Support

| Breakpoint | Layout approach |
|---|---|
| 320×640 | Stacked controls, single column, bottom input above keyboard |
| Modern phone | Two-column where appropriate, drawer navigation |
| Large phone | Expanded cards, wider content area |
| Tablet | Multi-column grid, persistent side navigation |
| Portrait | Vertical scrolling |
| Landscape | Side-by-side panels, reduced vertical scroll |
| Large font scaling | Token-based spacing scales, no clipped text |
| Keyboard-open | Bottom sheet inputs pinned above IME |

Tested at 320×640, typical modern phone, large phone, tablet, portrait,
landscape, large font scaling and keyboard-open states.

---

## 8. Implementation

- `MordecaiTheme.kt` — centralised Compose Material 3 colour scheme, typography and shape tokens.
- All screens consume tokens from `MordecaiTheme`; no arbitrary colours or dimensions are scattered throughout the application.
- Reduced-motion support: all animations respect the system animator duration scale and can be disabled entirely.
- Older and lower-powered devices remain usable; animation is never required for core functionality.

---

## 9. Current Implementation Review — 2026-12-17

The Compose shell previously used a restrained dark technical theme (`#0D0F13`
ink, `#1C1F26` panel, `#C59A49` gold). The warm indie-game overhaul replaces it
with the palette above, adds dedicated typography scales (including monospace for
technical content) and shape tokens, and documents the full design system in this
file.

The theme is fully implemented in `MordecaiTheme.kt` and is consumed by all
redesigned screens (Phase 6).
