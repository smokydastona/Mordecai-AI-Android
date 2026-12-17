# AndroidHarness Device Control Architecture Audit

## 1. Repository Identity

- **Repository**: `smokydastona/Mordecai-AI-Android`
- **Workspace**: `/data/user/0/com.androidharness.app/files/github-projects/Mordecai-AI-Android-8ed176cc`
- **Branch**: `main` (up to date with `origin/main`)
- **Working tree**: One modified file (`android-shell/src/main/res/values/strings.xml`) — minor subtitle text change, no functional impact

## 2. Existing Architecture

### 2.1 Application Modules

| Module | Path | Purpose |
|--------|------|---------|
| Android Shell App | `android-shell/` | Native Android application (Kotlin, Jetpack Compose, compileSdk 35) |
| AndroidHarness Plugin | `androidharness-mordecai-plugin/` | MCP stdio diagnostics plugin (Python, read-only) |
| Core Runtime | `src/mordecai/` | Python Mordecai AI runtime (FastAPI backend) |
| Core Models | `mordecai_core/` | Python model/provider/runtime abstractions |
| Providers | `providers/` | Provider implementations (local LLM, cloud LLM, shell ops, etc.) |
| Network Proxy | `net_proxy/` | HTTP proxy configuration and implementation |
| Self-Mod | `self_mod/` | Self-modification tooling (apply/propose changes, run tests) |
| Sandbox | `sandbox/` | Sandbox environment setup scripts |

### 2.2 Android Shell App Structure (`android-shell/`)

**Package**: `ai.mordecai.shell`

**Build configuration** (`android-shell/build.gradle.kts`):
- `com.android.application` + Kotlin Android + Compose plugins
- compileSdk = 35
- minSdk = 24 (inferred from defaultConfig)
- Dependencies: Compose BOM 2024.10.01, Material3, Accompanist, SQLite, SQLDelight, Ktor, kotlinx.serialization, JUnit 4, Robolectric, Espresso, Compose UI Test

**Key source files**:

| File | Responsibility |
|------|---------------|
| `MainActivity.kt` | Compose activity entrypoint; initializes ShellCoordinator and ViewModel |
| `MordecaiShellService.kt` | Foreground LifecycleService for runtime supervision |
| `ShellCoordinator.kt` | Central coordinator: backend supervision, state flow, startup orchestration, accessibility state |
| `StartupOrchestrator.kt` | App startup phase management (checking environment → starting runtime → verifying backend → ready/degraded) |
| `BackendSupervisor.kt` | Backend connection supervision with TermuxCommandClient |
| `ExecutionRouter.kt` | Routes commands to sandbox/managed runtime/paired device/cloud provider backends |
| `MordecaiAccessibilityService.kt` | AccessibilityService: gesture dispatch, event streaming/perception, voice command integration, overlay |
| `AndroidDeviceCapabilityService.kt` | Device capability catalog: battery, network, sensors, audio, clipboard, vibration, TTS, notifications |
| `RootDetector.kt` | Root detection (uid check, su binary, Magisk) |
| `ShellRepository.kt` / `HttpShellRepository.kt` | Repository interface + HTTP implementation for backend API calls |
| `AppViewModel.kt` | UI state management, chat, events, tasks, diagnostics aggregation |
| `MordecaiApp.kt` | Compose navigation host with 18 destinations |
| `MordecaiTheme.kt` | Material3 theme |
| `AvatarComponents.kt` | Avatar rendering components |
| `WorkspaceFileResolver.kt` | Workspace path security resolver |
| `MordecaiOverlay.kt` | Accessibility overlay window (TYPE_ACCESSIBILITY_OVERLAY) |
| `VoiceSessionController.kt` | Voice session management |
| `SpeechCommandProcessor.kt` | Speech command parsing and restricted action mapping |
| `SpeechOutput.kt` | Text-to-speech output |
| `WakePhraseManager.kt` | Wake phrase detection |
| `TermuxCommandClient.kt` | Termux command bridge |
| `AndroidDeviceCapabilityService.kt` | Device capability enumeration and execution |
| `MordecaiTerminalView.kt` | Terminal emulation view (Termux terminal-view) |
| `MordecaiEditorView.kt` | Source editor view (Rosemoe editor) |
| `SecureCredentialStore.kt` | Encrypted credential storage |
| `ManagedModelManager.kt` | Local model management |
| `DevicePairingManager.kt` | Paired device connection and QR pairing |
| `AndroidRuntimeManager.kt` / `RuntimeInstaller.kt` / `RuntimeStorage.kt` / `RuntimeSupervisor.kt` | Runtime lifecycle management |
| `ApkIntegrityVerifier.kt` / `GitHubReleaseClient.kt` / `ReleaseManifest.kt` / `ReleaseSignatureVerifier.kt` / `UpdateDownloader.kt` / `UpdateHistoryStore.kt` / `UpdateInstaller.kt` / `UpdateManager.kt` / `UpdateRecoveryManager.kt` | APK update pipeline |
| `SettingsActivity.kt` | Native Android settings activity |

### 2.3 Manifest Permissions (`AndroidManifest.xml`)

Declared permissions:
- `INTERNET`, `ACCESS_NETWORK_STATE`, `VIBRATE`, `REQUEST_INSTALL_PACKAGES`, `RECORD_AUDIO`, `POST_NOTIFICATIONS`, `RECEIVE_BOOT_COMPLETED`
- `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_DATA_SYNC`, `FOREGROUND_SERVICE_MICROPHONE`

Declared services:
- `MordecaiAccessibilityService` — `android.permission.BIND_ACCESSIBILITY_SERVICE`, exported
- `MordecaiShellService` — foreground service (dataSync | microphone)
- `MordecaiTileService` — quick settings tile (BIND_QUICK_SETTINGS_TILE)

Declared receivers:
- `UpdateInstallReceiver` — `ai.mordecai.shell.action.UPDATE_INSTALL`
- `BootReceiver` — `BOOT_COMPLETED`, `MY_PACKAGE_REPLACED`

### 2.4 Accessibility Configuration (`mordecai_accessibility_config.xml`)

- Event types: `typeWindowStateChanged`, `typeWindowsChanged`, `typeAnnouncement`, `typeNotificationStateChanged`
- Feedback: `feedbackSpoken` + `feedbackGeneric`
- `canPerformGestures`: true
- `canRetrieveWindowContent`: true
- Flags: `flagReportViewIds`, `flagRetrieveInteractiveWindows`
- Interactive/non-interactive UI timeout: 5000ms

### 2.5 Existing AccessibilityService Capabilities

The existing `MordecaiAccessibilityService` provides:

1. **Gesture dispatch**: `dispatchGesture()` via `GestureDescription.Builder()` — currently only center-tap implemented
2. **Accessibility event streaming**: `onAccessibilityEvent()` captures window state changes, notification events
3. **UI hierarchy perception**: `streamPerception()` walks `rootInActiveWindow`, collects visible text, action labels, focused node
4. **Restricted actions**: BACK, HOME, RECENTS, NOTIFICATIONS, QUICK_SETTINGS, TAP_CENTER (via `performRestrictedAction()`)
5. **Voice command integration**: Speech command processing through the accessibility overlay
6. **Service state detection**: `isEnabled(context)` checks `Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES`

**Limitations of existing accessibility implementation**:
- No coordinate-based tap (only center tap)
- No long press, swipe, drag-and-drop, scroll gestures
- No semantic element finding by text/content description/resource ID
- No text entry via accessibility APIs
- No focus management beyond reading focused node
- No multi-touch gesture support
- No navigation action dispatch (Back/Home/Recents) via `performGlobalAction()`
- No verification that actions succeeded
- No safety framework (rate limits, timeouts, emergency stop)

### 2.6 Plugin Architecture (`androidharness-mordecai-plugin/`)

| File | Purpose |
|------|---------|
| `plugin.json` | Plugin manifest: name `mordecai-diagnostics`, version 0.2.1, read-only diagnostics |
| `mcp/server.py` | Python stdlib MCP server with 9+ diagnostic tools |
| `mcp/test_server.py` | MCP server self-tests (15 unit tests) |
| `skills/mordecai-diagnostics/` | SKILL.md diagnostic workflow |
| `lifecycle-policy.json` | Plugin lifecycle policy |
| `release-metadata.json` | Release metadata |
| `upstream-compatibility.json` | Upstream compatibility record (BLOCKED) |
| `validate_androidharness_plugin.py` | Plugin validation script |
| `androidharness_plugin_compat.py` | Compatibility checker |

**Plugin relationship**: The plugin is a **separate, standalone Python MCP server** that communicates with the Mordecai backend over HTTP (default `http://127.0.0.1:8000`). It is **not** an Android plugin installed inside the APK. It provides read-only diagnostics to AndroidHarness host.

### 2.7 UI Navigation Destinations (`AppDestinations.kt`)

18 destinations: Home, Chat, Code, Terminal, Projects, Files, Git, Models, Providers, Agents, Devices, Tools, Plugins, Tasks, History, Diagnostics, Settings

**No existing**: Device control panel, testing dashboard, accessibility configuration UI, test scenario editor, evidence viewer.

## 3. Current Capabilities

| Capability | Status | Details |
|------------|--------|---------|
| AccessibilityService registration | PASS | Declared in manifest, configured in XML, `canPerformGestures=true`, `canRetrieveWindowContent=true` |
| Accessibility state detection | PASS | `MordecaiAccessibilityService.isEnabled()` checks `Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES` |
| Basic gesture dispatch (center tap) | PARTIAL | Only center-screen tap via `GestureDescription`; no verification of outcome |
| Accessibility event perception | PARTIAL | Streams window/notification events with visible text and focused node |
| UI hierarchy reading | PARTIAL | `streamPerception()` walks root node; no structured element query API |
| Voice commands via accessibility | PASS | Speech command processor integrated with overlay |
| Accessibility overlay UI | PASS | `MordecaiOverlay` shows status, replies, avatar sprites |
| Device capability catalog | PASS | Battery, network, sensors, audio, clipboard, vibration, TTS, notifications |
| Root detection | PASS | `RootDetector` checks uid, su binary, Magisk |
| Shell/Termux command bridge | PASS | `TermuxCommandClient` for backend communication |
| Backend supervision | PASS | `BackendSupervisor` manages runtime lifecycle |
| HTTP API client | PASS | `ShellBackendClient` + `HttpShellRepository` for backend calls |
| Compose UI test | PASS | `MordecaiComposeUiTest` verifies main activity launches |
| Unit test suite | PASS | 10+ unit test classes covering UI, backend, security, pairing, runtime, storage |
| APK update pipeline | PASS | Update manager, integrity verification, signature verification |
| MCP diagnostics plugin | PASS | Read-only diagnostics MCP server |

## 4. Missing Capabilities

| Capability | Required For | Gap |
|------------|-------------|-----|
| Device input abstraction interface | Phase 1 | No common interface for input operations across backends |
| AccessibilityService input backend | Phase 1 | Missing tap, long press, swipe, drag, scroll, global actions, text entry |
| Coordinate-based input | Phase 1 | No coordinate conversion, density handling, display orientation, window insets |
| Semantic input | Phase 1 | No element finding by text/content description/resource ID |
| Keyboard input | Phase 1 | No text entry, backspace, enter, tab, arrow navigation |
| Pointer/controller input | Phase 1 | No mouse, game controller abstraction |
| Input safety framework | Phase 1 | No emergency stop, cancellation tokens, timeouts, rate limits, operation locking |
| Screenshot capture | Phase 2 | No screenshot mechanism (MediaProjection or alternative) |
| Visual comparison | Phase 2 | No pixel-difference analysis, layout-shift detection |
| Screen-state identification | Phase 2 | No foreground app detection, dialog/error screen detection |
| Test planning layer | Phase 3 | No deterministic action-policy layer |
| Test scenarios | Phase 3 | No structured scenario format, preconditions, expected results |
| Test execution engine | Phase 3 | No sequential/conditional actions, assertions, wait-for-element, retry policies |
| Diagnostic correlation | Phase 4 | No association of diagnostic events with test actions |
| Failure classification | Phase 4 | No failure taxonomy (UI crash, ANR, assertion, timeout, etc.) |
| Randomized testing | Phase 5 | No seeded random interaction generation |
| Stress testing | Phase 5 | No rapid interaction testing, duplicate operation detection |
| Lifecycle testing | Phase 6 | No launch/background/resume/rotation test scenarios |
| Permission testing | Phase 6 | No grant/deny/revoke test scenarios |
| Network testing | Phase 6 | No offline/slow/interrupted network test scenarios |
| Input validation testing | Phase 7 | No empty/long/Unicode/boundary input tests |
| Accessibility testing | Phase 7 | No missing label, unreachable control, focus order tests |
| Interaction recording | Phase 8 | No interaction recorder with sensitive-data filtering |
| Interaction replay | Phase 8 | No scenario replay with semantic re-identification |
| Regression library | Phase 8 | No versioned reusable test library |
| Mordecai-specific test suite | Phase 9 | No onboarding, chat, model management, install, terminal, plugins, updates tests |
| Device control dashboard UI | Phase 10 | No tap/swipe/long press/screenshot/emergency stop controls |
| Testing dashboard UI | Phase 10 | No start/pause/stop testing, scenario selection, evidence export |
| Operating modes | Phase 10 | No supervised/autonomous/continuous diagnostics modes |
| Security hardening | Phase 11 | No application allowlists, action-level authorization, sensitive-data redaction, audit logs |
| Physical device validation | Phase 12 | No real-device test results recorded |

## 5. Integration Points

| Integration Point | Current State | Required Change |
|------------------|--------------|-----------------|
| `AndroidManifest.xml` | AccessibilityService declared; no MediaProjection permission | Add `MediaProjection`/`READ_EXTERNAL_STORAGE`/`WRITE_EXTERNAL_STORAGE` as needed for screenshot capture |
| `mordecai_accessibility_config.xml` | Basic config | Add `canRetrieveWindowContent=true` already set; may need `flagRequestFilterKeyEvents` for text entry |
| `ShellCoordinator.state` | ShellState with accessibilityEnabled | Add input backend availability, testing mode, active scenario, emergency stop state |
| `MordecaiAccessibilityService` | Basic gesture + perception | Extend with full input backend: tap, long press, swipe, scroll, global actions, text entry |
| `AppDestinations` | 18 destinations | Add Device Control, Testing, Evidence destinations |
| `MordecaiApp` navigation | NavigationCompose host | Add testing dashboard, device control panel, evidence viewer screens |
| `AppViewModel` | UI state flow | Add testing state, diagnostic correlation, evidence collection |
| MCP plugin (`androidharness-mordecai-plugin/`) | Read-only diagnostics | May extend with device control tool surface (subject to host authorization) |
| `AndroidDeviceCapabilityService` | Read-only capability catalog | Add input emulation capability entries |

## 6. Dependency Requirements

| Dependency | Purpose | Status |
|------------|---------|--------|
| `androidx.test:uiautomator` | UI automation for cross-app interaction | Not currently a dependency; add |
| `androidx.test:runner` | Android test runner | Already available via androidTest |
| `androidx.compose.ui:ui-test-junit4` | Compose UI testing | Already a dependency |
| `MediaProjection API` | Screenshot capture | Platform API (API 21+), no Gradle dependency |
| `AccessibilityNodeInfo` | UI hierarchy query | Platform API, already used |
| `GestureDescription` | Accessibility gestures | Platform API, already used |
| `DisplayManager` / `WindowInsets` | Display orientation, cutouts, navigation bars | Platform API |

## 7. Android Security Constraints

| Constraint | Impact | Mitigation |
|------------|--------|------------|
| AccessibilityService requires explicit user enablement in Settings | Service won't work until user toggles it | Detect state, show settings intent, explain clearly |
| `BIND_ACCESSIBILITY_SERVICE` permission | Only system can bind to the service | Already declared correctly in manifest |
| `MediaProjection` requires user consent per session | Screenshot capture needs user prompt | Use `MediaProjectionManager.createScreenCaptureIntent()` |
| Secure windows (FLAG_SECURE) block screenshots | Can't capture banking/DRM/protected apps | Detect secure windows, report limitation, never bypass |
| AccessibilityService can't inject arbitrary key events | Keyboard input limited to accessibility text entry | Use IME APIs where available; document limitations |
| Background execution restrictions (Android 8+) | Can't run tests when app is backgrounded | Require foreground app, verify before each action |
| AccessibilityService visibility restricted to interactive windows | Can't see all windows | Use `flagRetrieveInteractiveWindows` (already set) |
| Overlay drawing requires `SYSTEM_ALERT_WINDOW` | Overlay may need separate permission | Current overlay uses `TYPE_ACCESSIBILITY_OVERLAY` which is bound to the accessibility service |

## 8. Compatibility Risks

| Risk | Severity | Mitigation |
|------|----------|------------|
| AccessibilityService gestures may not work on all devices | Medium | Fallback to coordinate-based input where supported; report backend limitations |
| `displayMetrics` changes on rotation | Medium | Re-read display metrics on each action; normalize coordinates |
| Display cutouts and navigation bars shift usable area | Medium | Use `WindowInsets` to compute safe interaction region |
| Secure windows block screenshots | Low | Detect `FLAG_SECURE`, report as limitation |
| Android version differences in Accessibility APIs | Medium | Target API 35; check `Build.VERSION.SDK_INT` for version-specific behavior |
| Manufacturer-specific accessibility behavior | Low | Document per-device limitations; use capability detection |
| Plugin is separate from APK (Python MCP vs Android) | High | Clearly separate plugin diagnostics from device control; device control lives in the APK |

## 9. Remediation Plan

### Phase 0 (Complete): Repository Audit
- [x] Inspect repository structure, Gradle config, Manifest, existing plugin architecture
- [x] Identify existing accessibility infrastructure and device interaction code
- [x] Document integration points and security constraints

### Phase 1: Device Input Emulation Engine
- Create `InputBackend` interface with shared action model
- Implement `AccessibilityInputBackend` (tap, long press, swipe, scroll, global actions, text entry)
- Implement `CoordinateInputBackend` (density conversion, display orientation, window insets)
- Implement `SemanticInputBackend` (element finding by text/description/resource ID)
- Implement `KeyboardInputBackend` (text entry, backspace, enter, navigation)
- Create `InputResult` with requested action, backend, status, timestamp, target, verification
- Add input safety: emergency stop, cancellation tokens, timeouts, rate limits, operation locking
- Add foreground app verification, protected screen detection, sensitive-field protection

### Phase 2: Visual and Semantic Inspection
- Implement screenshot capture via MediaProjection
- Implement UI hierarchy extraction via AccessibilityNodeInfo
- Implement screenshot comparison with pixel-difference analysis
- Implement screen-state identification (foreground app, dialogs, errors, permission prompts)
- Add visual regression reports with configurable thresholds

### Phase 3: Autonomous Test Orchestrator
- Create deterministic action-policy layer
- Implement test scenario format (JSON/YAML) with preconditions, actions, expected results
- Implement test execution engine (sequential, conditional, assertions, wait-for-element, retry)
- Integrate AI for scenario proposal and failure interpretation (not for direct device operations)

### Phase 4: Diagnostic and Runtime Monitoring
- Correlate diagnostic events with test actions (test ID, scenario ID, action ID, timestamp)
- Classify failures (UI crash, ANR, assertion, timeout, permission, network, performance, visual regression)
- Integrate logcat, crash, ANR, memory, CPU, startup time capture

### Phase 5: Randomized and Stress Testing
- Implement seeded random interaction generation
- Implement rapid interaction testing
- Add stress-test reporting with reproducible seeds

### Phase 6: Lifecycle, Permission, Network Testing
- Lifecycle: launch, background, resume, rotation, lock/unlock
- Permission: grant, deny, revoke, restore
- Network: offline, slow, interrupted, DNS failures

### Phase 7: Input Validation and Accessibility Testing
- Input: empty, long, Unicode, special characters, boundary values
- Accessibility: missing labels, unreachable controls, focus order, touch targets

### Phase 8: Interaction Recording and Replay
- Interaction recorder with sensitive-data filtering
- Scenario replay with semantic re-identification
- Versioned regression library

### Phase 9: Mordecai-Specific Test Suite
- Onboarding, chat, model management, full install, terminal, plugins, updates, Hive groundwork

### Phase 10: Device Control and Testing Dashboard UI
- Main dashboard with device status, backends, accessibility state
- Device control panel with tap, swipe, long press, scroll, text entry, back, home, screenshot, hierarchy, emergency stop
- Testing dashboard with start/pause/stop, scenario selection, evidence export
- Three operating modes: supervised, autonomous, continuous diagnostics

### Phase 11: Security, Privacy and Reliability Audit
- Application allowlists, deny lists, action-level authorization
- Secure local storage, sensitive-data redaction, test execution isolation
- Audit logs, emergency-stop reliability verification

### Phase 12: Testing, Compatibility and Release Validation
- Unit, integration, backend, accessibility, scenario execution tests
- Physical device validation (Samsung SM-S911W, Android 17)
- Compatibility testing across screen sizes, densities, navigation types
- Build and packaging verification

### Phase 13: Final Release Audit and Documentation
- Architecture docs, input guide, testing guide, scenario reference, security doc, compatibility doc, release validation report
- Final commit and push to main

## 10. Component Responsibility Matrix

| Component | Mordecai APK | AndroidHarness Host | Mordecai AndroidHarness Plugin | Shared Libraries | Privileged Infrastructure |
|-----------|-------------|---------------------|-------------------------------|------------------|--------------------------|
| AccessibilityService | ✅ | | | | |
| Input emulation engine | ✅ | | | | |
| Screenshot capture | ✅ | | | | |
| Visual inspection | ✅ | | | | |
| Test orchestrator | ✅ | | | | |
| Test scenarios | | | | ✅ | |
| Diagnostic monitoring | ✅ | | | | |
| Diagnostic correlation | ✅ | | | | |
| MCP diagnostics | | | ✅ | | |
| Device control UI | ✅ | | | | |
| Testing dashboard UI | ✅ | | | | |
| Security/audit logs | ✅ | | | | |
| Root/su operations | | | | | ✅ (optional) |
| ADB/instrumentation | | | | | ✅ (optional) |

## 11. Known Limitations

1. **AccessibilityService is user-gated**: Must be manually enabled by the user in Android Settings; cannot be auto-enabled programmatically
2. **MediaProjection requires consent**: Screenshot capture requires user approval via system dialog
3. **Secure windows blocked**: FLAG_SECURE windows cannot be captured; limitation must be reported, never bypassed
4. **Plugin is separate from APK**: The AndroidHarness plugin (Python MCP) is distinct from the Android APK; device control features live in the APK
5. **No root assumed**: All features must work without root; root-only alternatives documented as optional
6. **No emulator assumption**: Features must work on physical devices; emulator support is secondary

---

**Next step**: Create `docs/androidharness/IMPLEMENTATION_PROGRESS.md` and commit both documents.
