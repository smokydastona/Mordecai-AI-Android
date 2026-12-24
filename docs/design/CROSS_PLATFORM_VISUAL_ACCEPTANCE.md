# Mordecai AI — Cross-Platform Visual Acceptance

**Branch:** `cinematic-pixel-art-overhaul`
**Baseline commit:** `06e68ee88d3a49ab8dc847959720e04cf8ed76f8`
**Status:** Proposed for Phase 8

---

## 1. Surfaces in scope

| Surface | Implementation | Shared tokens | Graphical? | Status |
|---|---|---|---|---|
| Android Compose shell | `android-shell/src/main/java/ai/mordecai/shell/ui/` | `design-system/tokens/*.json`, `PixelTheme` | Yes | Migrated core shell |
| Android accessibility overlay | `android-shell/src/main/java/ai/mordecai/shell/overlay/MordecaiOverlay.kt` | Pixel color tokens, rectangular borders, 48dp buttons | Yes | Migrated |
| Android XML fallback settings | `android-shell/src/main/res/` | `colors.xml`, `panel_background.xml`, `pixel_button.xml` | Yes | Active fallback |
| Embedded web dashboard | `src/mordecai/dashboard.py` | CSS variables matching Lantern & Iron palette | Yes | CSS surface |
| CLI | `src/mordecai/engineering/core/cli.py` | Terminal-safe semantics | No | Decoration optional, must not affect machine-readable output |
| MordePi | `mordepi/` | Deployment and service interfaces | No GUI found | Headless/service parity only |
| Plugin dashboards | `mordecai-plugin/` | Backend/API contracts | No standalone dashboard | Transport functional |

---

## 2. Token parity rules

- Base colors: midnight `#10191D`, forest `#263533`, deep wood `#594338`, brass `#D0A65B`, parchment `#E9DCC4`, sage `#789D91`, charcoal `#192326`, copper `#9E583E`, moss `#86A56F`, lantern `#E6B96C`.
- Interactive controls use square or pixel-stepped geometry. No new fully rounded cards.
- Technical text uses charcoal surfaces and readable monospace rendering.
- Primary controls expose visible focus/pressed/disabled states and maintain 48dp/48px minimum targets.
- CLI and machine-readable output must not receive decorative formatting that changes parsing behavior.
- No upstream artwork imported without per-file provenance and license review.

---

## 3. Acceptance checks

| Check | Method | Status |
|---|---|---|
| Android UI assets | `python scripts/check_ui_assets.py` | Baseline pass |
| Docs sync | `python scripts/check_docs_sync.py --base origin/main` | Baseline pass |
| Dashboard syntax | `python3 -m py_compile src/mordecai/dashboard.py` | To verify |
| MordePi parity | `bash mordepi/parity_check.sh` | To verify |
| Runtime visual parity | APK matching tested source SHA | Requires device access |

---

## 4. Scoped blockers

- No supported MordePi graphical desktop interface found. Headless/service parity only.
- No standalone plugin dashboard found. Plugin transport remains in scope; visual dashboard is a separate product surface.
- CLI output must remain terminal-friendly; no decorative Unicode or animation in machine-readable output.

---

## 5. Phase 8 acceptance criteria

- [ ] Shared token contract verified across Android, web, and CLI surfaces
- [ ] Web CSS and Android semantic colors agree
- [ ] CLI, JSON, logs, and API responses remain machine-readable
- [ ] Missing graphical surfaces documented as scoped blockers
- [ ] Phase committed and pushed after parity tests
