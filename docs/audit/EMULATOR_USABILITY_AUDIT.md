# Emulator Usability Audit

**Audit date:** 2026-12-14
**Status:** PARTIAL / evidence-backed

## Environment

- Host: Windows
- Android SDK: `%LOCALAPPDATA%\Android\Sdk`
- Emulator: `Mordecai_API35`
- Profile: API 35, `x86_64`, `sdk_gphone64_x86_64`
- Package: `ai.mordecai.shell`
- APK: `0.1.0`, `versionCode 1`
- Debug APK: `android-shell/build/outputs/apk/debug/android-shell-debug.apk`
- Emulator: `emulator-5554`
- Backend: local FastAPI on `127.0.0.1:8000`, exposed to the emulator through `adb reverse tcp:8000 tcp:8000`

## Evidence

- Fresh onboarding: `artifacts/mordecai-remediated-onboarding.xml` and `.png`
- Fresh workspace: `artifacts/mordecai-home-fresh.xml` and `.png`
- Chat result: `artifacts/mordecai-chat-result3.xml` and `.png`
- Drawer before remediation: `artifacts/mordecai-drawer-fresh.xml`
- Scrollable drawer after remediation: `artifacts/mordecai-remediated-drawer-bottom2.xml` and `.png`
- Settings after remediation: `artifacts/mordecai-remediated-settings.xml` and `.png`
- Returning user: `artifacts/mordecai-returning-user-settled.xml` and `.png`

## Feature Inventory

| Feature | Screen | Implementation | Discoverability | Usability | Runtime evidence | Status |
|---|---|---|---|---|---|---|
| Fresh onboarding | Welcome | Complete | Easy | Pass | Fresh install showed mode choices and setup steps | Verified |
| Standard mode | Onboarding | Complete | Easy | Pass | Selected by default; no silent installation | Verified |
| Full installation | Onboarding | Partial/blocked | Easy | Needs improvement | Explicitly reported BLOCKED for packaged backend | Verified |
| Optional root assessment | Onboarding/Devices | Complete software / live hardware external | Easy | Pass | Non-destructive-only disclosure | Verified UI |
| Home health status | Home | Complete | Easy | Pass | Runtime Healthy and provider shown | Verified |
| Chat | Chat | Complete against rule-based backend | Easy | Pass | `hello.` returned rule-based assistant reply | Verified |
| Coding Workspace | Coding | Partial | Moderate | Needs improvement | Backend/task controls exist; live coding acceptance not run | Static only |
| Terminal | Terminal | Partial | Moderate | Needs improvement | Termux/App-sandbox boundaries exist; live shell acceptance blocked | Static only |
| Projects/Files/Git | Drawer | Implemented | Difficult before remediation | Needs improvement | Routing inventory exists; runtime interactions not all exercised | Static only |
| Models/Providers | Drawer | Implemented | Moderate | Needs improvement | Catalog/config surfaces exist; live inference external | Static only |
| Agents/Devices | Drawer | Implemented | Moderate | Needs improvement | Contracts and UI exist; two-device acceptance external | Static only |
| Tools/Plugins | Drawer | Implemented | Moderate | Pass | Reachable after drawer remediation | Static + unit |
| Tasks/History/Diagnostics | Drawer | Implemented | Difficult before remediation | Needs improvement | Reachable after drawer remediation | Static + unit |
| Settings | Drawer | Implemented | Difficult before remediation | Pass | Reached by scrollable drawer and rendered | Verified |

## Onboarding Findings

- PASS: first launch clearly identifies Mordecai and explains Standard versus Full Installation.
- PASS: Full Installation does not imply a false success and discloses that a packaged backend is required.
- PASS: optional root assessment is clearly non-destructive.
- PASS: returning launch skips onboarding after completion.
- NEEDS IMPROVEMENT: no guided provider-configuration step before the first coding task.
- NEEDS IMPROVEMENT: no inline first-task prompt or reward after setup.

## Visual Consistency

- Before remediation, UI used default Compose behavior with inconsistent centralized styling.
- Added a centralized dark palette and `MordecaiTheme` with gold, teal, ink, panel, paper, muted, success/error-ready surfaces.
- The navigation drawer now uses `LazyColumn` and is scrollable on a 320x640 display.
- Remaining design work: typography scale, custom technical motifs and motion are not fully consolidated.

## Usability Failures

1. **P1 — Small-screen drawer reachability:** the static drawer hid Settings and later destinations on 320x640. Corrected with `LazyColumn`.
2. **P1 — Onboarding did not frame a meaningful first task:** setup copy now identifies Chat/Coding Workspace as next actions, but first-task execution remains incomplete.
3. **P2 — Provider setup is deferred and not part of onboarding:** no guided credential/model/test-connection flow is shown before workspace use.
4. **P2 — Deep feature labels repeat generic build/tool icons:** navigation is text-readable but lacks distinctive iconography.
5. **P2 — Chat retains in-memory conversation only:** process relaunch behavior may lose conversational state unless backend/history persistence is used.

## Accessibility Findings

- Navigation, buttons and text fields expose text or content descriptions in the tested UI.
- Minimum touch targets are generally represented as 56dp Material controls.
- No screen-reader workflow was executed on the emulator.
- No automated contrast or font-scaling pass was executed.

## Blocking Conditions

- Native packaged Python runtime: NOT TESTED / BLOCKED
- Real local inference: NOT TESTED / BLOCKED
- Real cloud inference with credentials: NOT TESTED / BLOCKED
- Signed updater and PackageInstaller acceptance: NOT TESTED / BLOCKED
- Physical attached-device matrix: NOT TESTED / BLOCKED
- Remote two-device TLS acceptance: NOT TESTED / BLOCKED
