# Emulator Usability Audit

**Audit date:** 2026-12-14
**Status:** PARTIAL / evidence-backed

> **Latest current-worktree status:** The standalone API 35 emulator is now targetable. The rebuilt APK was installed and launched after approved app-data clearing; the fresh welcome screen was visually inspected. See the 2026-12-15 addendum below. Earlier screenshots and interactions remain historical.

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
| Chat | Chat | Backend submission and in-memory conversation | Easy | Needs improvement | Latest prompt reached local rule-based provider, but its generic reply did not answer the question; composer-clear fix awaits build/runtime validation | Partial |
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

## Current-worktree audit addendum — 2026-12-14

### Environment and APK identity

- Repository branch/HEAD: `main` / `90d1ecf`; the worktree already contained unrelated uncommitted changes and no commit was created.
- Host: Windows; Android SDK: `%LOCALAPPDATA%\Android\Sdk`.
- Device: `emulator-5554`, Android 15/API 35, `x86_64`, model `sdk_gphone64_x86_64`, 320x640 at 160 dpi.
- AVD system image: `google_apis` / `x86_64`; fingerprint `google/sdk_gphone64_x86_64/emu64xa:15/AE3A.240806.043/12960925:userdebug/dev-keys`.
- Package: `ai.mordecai.shell`, label `Mordecai Shell`, version `0.1.0` / versionCode `1`, minSdk `26`, targetSdk `35`.
- The APK installed with approval before the source fixes had SHA-256 `E58DE8E1F2212B40BE0EE7A04CC606BE1829249C1055C96A9568BF8AC65EB366`.
- The post-fix debug APK was rebuilt at `android-shell/build/outputs/apk/debug/android-shell-debug.apk`; size 26,806,117 bytes; SHA-256 `E92BE808DB1B1C0C15785D2BD55CCD70E65E5387736C9395D3BC82C37CDA74FA`. It was installed successfully and verified on-device as version `0.1.0`, versionCode `1`, minSdk `26`, targetSdk `35`; it was not launched.

The emulator was connected. Both the earlier APK and the post-fix APK were installed successfully; the post-fix update used `adb install -r` and did not clear application data. Computer Use repeatedly listed Android Studio but not an Android Emulator window; even after the user reported exposing the emulator, it remained untargetable. No Mordecai launch, touch/keyboard interaction, fresh screenshot, or app log was captured in this run.

### Current source feature inventory

The following is a static inventory of the current source, not a claim of runtime success:

| Feature | Screen | Source implementation | Discoverability | Current-run runtime evidence |
|---|---|---|---|---|
| Onboarding and operating modes | Welcome | Standard/Full choices, storage/ABI disclosure, optional non-destructive root assessment, persisted completion; provider setup and a first task are deferred | Easy | NOT TESTED |
| Home/status | Home | Backend, provider, resource, task, activity and update summaries | Easy | NOT TESTED |
| Chat | Chat | Sends messages through the backend repository; shell conversation state is in memory | Easy | NOT TESTED |
| Coding tasks | Coding Workspace / Tasks | Creates, runs, verifies and cancels engineering tasks; offers Gradle build and unit-test actions | Moderate | NOT TESTED |
| Terminal | Terminal | App-sandbox terminal component; not a full Linux runtime | Moderate | NOT TESTED |
| Files | Files | Workspace editor plus Storage Access Framework Open/Save As; path resolution and explicit Load behavior were repaired in source | Moderate | NOT TESTED after repair |
| Projects and Git | Projects / Git | Displays repository and Git status snapshots with refresh | Moderate | NOT TESTED |
| Providers and models | Providers / Models / Settings | Provider configuration exists in SettingsActivity; provider health/catalog screens are primarily read-only; model routing and managed-model actions exist | Difficult | NOT TESTED |
| Agents | Agents | Displays a fixed list of identity labels without per-agent execution controls | Moderate | NOT TESTED |
| Devices and pairing | Devices | Read-only device/root assessment surfaces, guarded confirmation UI, capability reads and pairing controls | Moderate | NOT TESTED |
| Tools and plugins | Tools / Plugins | Displays manifests, package/plugin diagnostics and skills; most entries are informational | Difficult | NOT TESTED |
| History and diagnostics | History / Diagnostics | Displays persisted runtime records and diagnostic snapshots | Difficult | NOT TESTED |
| Settings | Settings / native SettingsActivity | Shell toggles, permission explanations and provider fields/actions | Moderate | NOT TESTED |

### Current-worktree findings and remediation

- **P0 — Workspace file containment regression (fixed in source):** the pre-existing Files screen used a string-prefix test on canonical paths, which can accept a sibling path such as `workspace-outside`. Restored component-aware canonical path resolution that rejects absolute paths, traversal, the workspace root as a file, and symlink escapes. Added four focused JVM tests; the symlink test was skipped by the host test environment. Emulator verification remains outstanding.
- **P1 — SAF Open content could be overwritten (fixed in source):** `LaunchedEffect(selectedName)` reloaded workspace content after opening a SAF document or changing the filename. Initial load now runs once, and workspace reload is an explicit Load action. Build/unit validation passed; UI behavior remains outstanding.
- **P1 — First-use setup is incomplete (open):** onboarding does not guide provider selection, model selection, connection testing, or completion of a first coding task. Provider fields exist later in SettingsActivity.
- **P2 — Agent discovery is misleading (open):** the Agents destination lists fixed labels but offers no agent-specific action.
- **P2 — Repeated navigation iconography and refresh affordance (open):** several destinations reuse generic icons, and the top-bar refresh action uses a Settings glyph.

Historical emulator evidence above remains useful for the earlier APK/worktree only. It must not be used as post-fix acceptance evidence.

## Standalone emulator retry — 2026-12-15

- **Environment:** `Mordecai_API35`, Android 15/API 35, `google_apis` x86_64 userdebug, 320x640 at 160 dpi. The prior instance had been started with `-no-window`; after the user restarted it, the standalone window was visible and targetable.
- **Initial APK:** SHA-256 `E92BE808DB1B1C0C15785D2BD55CCD70E65E5387736C9395D3BC82C37CDA74FA`. With approval, cleared Mordecai's emulator-only app data, launched the app, scrolled onboarding, selected the existing Standard Mode default, and continued to Home. Home reported an unavailable backend; Chat showed an empty conversation. Files opened and showed the editor, whose white background contrasts sharply with the dark shell. No message was sent.
- **Finding UX-016:** The initial welcome title and introductory text appeared nearly black against the dark background. While scrolling, content also appeared under the status bar. A themed `Surface` and system-bar padding were added to the onboarding root.
- **Rebuilt APK:** SHA-256 `1A4748DB44304D08D955EEF1E33CC4A16D02A0D17E23A315DEEB4AB7B01D8017`, package `ai.mordecai.shell` 0.1.0 / versionCode 1. Installed, cleared app data with separate approval, and launched again. The initial welcome heading and text are now visibly light on dark and start below the status bar. Evidence: `artifacts/api35-onboarding-20261215.png` (SHA-256 `161B24000D96D3023DC8F45E421C9441D3EB0B5F2A4BD4AB345DEA54A21D0773`).
- **Limits:** The screenshot is visual evidence, not a measured contrast ratio. Post-fix scrolling and onboarding completion were not repeated because Computer Use reported intervening user input. Provider setup, first coding task, failure cases, TalkBack, font scaling, tablet and older-device checks remain NOT TESTED. The user-approved app-data clear removed the emulator app's prior local settings and data; repository files were not cleared.

## Chat follow-up — 2026-12-15

- The local FastAPI backend was healthy and exposed to the emulator with `adb reverse tcp:8000 tcp:8000`. After explicit user approval, the Chat screen sent `Explain in one sentence what a Python function does.` once and rendered a reply attributed to the `rule-based` provider.
- The reply was generic Mordecai identity/runtime context and did not answer the request. This is not evidence of local/cloud model inference. Provider setup and real inference remain open.
- The sent prompt remained visible in the composer after the earlier pre-fix reply. The UI now binds the field and Send state only to the ViewModel draft (UX-018). Android unit/build validation passed using the explicit JAXB provider override, and the rebuilt APK was installed on API 35 without clearing app data. The exact approved prompt was sent; the assistant reply appeared and the composer cleared. See [EMULATOR_VALIDATION_REPORT.md](EMULATOR_VALIDATION_REPORT.md).
- UX-019 tracks the mismatch between an open-ended chat prompt and the current deterministic rule-based response.
