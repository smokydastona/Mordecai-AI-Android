# Mordecai AI — Cross-Platform Theme Parity

**Branch:** `main`
**Current implementation baseline:** `39ae4df56bebe07a3d23dd6d87f962b8e8853fa7`
**Theme:** Lantern & Iron

## Supported surfaces

| Surface | Actual implementation | Shared tokens | Status |
|---|---|---|---|
| Android Compose shell | `android-shell/src/main/java/ai/mordecai/shell/ui/` | `design-system/tokens/*.json`, `PixelTheme`, pixel components | Migrated core shell and engineering framing |
| Android accessibility overlay | `android-shell/src/main/java/ai/mordecai/shell/overlay/MordecaiOverlay.kt` | Pixel color tokens, rectangular borders, 48dp buttons | Migrated |
| Android XML settings fallback | `android-shell/src/main/res/` and `SettingsActivity.kt` | `colors.xml`, `panel_background.xml`, `pixel_button.xml` | Migrated active fallback |
| Embedded web dashboard | `src/mordecai/dashboard.py` | CSS variables matching Lantern & Iron palette and square geometry | Migrated CSS surface; API behavior unchanged |
| CLI | `src/mordecai/engineering/core/cli.py` and `src/mordecai/engineering/` | Terminal-safe semantics | Decoration remains optional and must not affect machine-readable output |
| MordePi | `mordepi/` | Deployment and service interfaces, no fabricated GUI | No graphical shell exists in the inspected repository; scoped as headless/service parity |
| Plugin dashboards | `mordecai-plugin/` | Backend/API contracts | No standalone visual dashboard found; plugin transport remains functional and permission-bound |

## Token rules

- Base colors: midnight `#10191D`, forest `#263533`, deep wood `#594338`, brass `#D0A65B`, parchment `#E9DCC4`, sage `#789D91`, charcoal `#192326`, copper `#B66A4D`, moss `#86A56F`, lantern `#E6B96C`.
- Interactive controls use square or pixel-stepped geometry. No new fully rounded cards may be introduced.
- Technical text uses quiet charcoal surfaces and readable monospace rendering.
- Primary controls expose visible focus/pressed/disabled states and maintain 48dp/48px minimum targets where the platform supports touch targets.
- CLI and machine-readable output must not receive decorative formatting that changes parsing behavior.
- No upstream artwork is imported without per-file provenance and license review.

## Validation

- Android UI assets: `python scripts/check_ui_assets.py`
- Documentation synchronization: `python scripts/check_docs_sync.py --base origin/main`
- Dashboard syntax: `python3 -m py_compile src/mordecai/dashboard.py`
- MordePi parity: `bash mordepi/parity_check.sh`
- Android runtime visual parity requires a workflow-produced APK matching the tested source SHA; an older installed APK is not evidence for newer source.

## Scoped blockers

- No supported MordePi graphical desktop interface was found. The repository contains first-boot, service, headless, garden, recovery, update, and CLI-oriented interfaces, so no unverified GUI was invented.
- No standalone plugin dashboard was found. Plugin transport and API behavior remain in scope; a visual dashboard requires a separately scoped product surface.
