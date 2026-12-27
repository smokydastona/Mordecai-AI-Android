# Android Shell

The Android shell is the native app layer that supervises the portable Termux-backed Mordecai runtime.

## Scope

- native Android entrypoint for Phase 2
- Material 3 Compose shell over the localhost backend contract
- Navigation Compose destinations for Home, Chat, Code, Models, Tools, Plugins, History and Settings
- foreground service for runtime supervision
- wake-phrase listening through Android speech recognition
- Termux command bridge for install, start, stop, and update operations
- root-gated advanced mode toggles for Mode B enablement

## Current Implementation

- `android-shell/` is a standalone Android application module built with Kotlin and Gradle
- the launcher icon is sourced from `assets/icon.png`, packaged as `res/mipmap-nodpi/ic_launcher.png`, and used for both the application and round launcher icon; the existing vector remains assigned to the quick-settings tile and notification
- `MainActivity` launches the Compose app and keeps `ShellCoordinator` startup supervision active; install/start/stop/update/runtime controls remain available through the coordinator and Settings compatibility surfaces
- Compose destinations use real backend APIs: chat, status/provider/local-model catalogs, engineering tasks, repository summary, Gradle/APK/ADB diagnostics, tool manifest, plugin diagnostics and persisted history
- `SettingsActivity` now provides a permissions/status summary card, permission review actions, shell toggles, backend URL and wake-phrase configuration, and AI routing controls for cloud and local OpenAI-compatible endpoints
- the shell Kotlin sources now keep wake-phrase callback wiring, partial transcript callbacks, and AI profile preference constants consolidated so the Android module remains CI-compilable after the voice-session and dedicated-settings refactor
- `MordecaiShellService` polls the localhost backend and can auto-start it through Termux when offline
- `WakePhraseManager` listens for the configured wake phrase and triggers backend startup when it is heard
- `SpeechCommandProcessor` now emits partial transcript updates while capturing the next spoken command and streams the final command into the backend voice-session API instead of only dispatching through chat
- `SpeechOutput` now reports playback completion back into the backend voice-session state so background sessions can move out of speaking mode explicitly
- `VoiceSessionController` now owns the shared background voice-session lifecycle for both the foreground shell service and the accessibility overlay path, removing duplicated session caching, transcript forwarding, interruption events, playback-finished reporting, and last-reply persistence logic
- `TermuxCommandClient` invokes the Phase 1 scripts through the Termux run-command API
- `BackendSupervisor` now acts as a temporary compatibility facade over a pure localhost HTTP client (`ShellBackendClient`) and a runtime command gateway (`RuntimeCommandGateway`), so transport and Termux lifecycle work can be separated before coordinator/startup refactors land
- `ShellCoordinator` now owns the shared Android shell state snapshot while `StartupOrchestrator` performs bounded backend startup recovery and verification, so the main activity, settings screen, boot receiver, foreground shell service, and accessibility overlay consume one coordinated runtime/status view
- `RootDetector` gates advanced mode toggles so Mode B activation remains explicit
- `MordecaiTileService` gives the shell a quick-settings entrypoint for voice command activation
- `MordecaiAccessibilityService` exposes a lock-screen-safe accessibility overlay, can own voice command capture when accessibility mode is enabled, and now streams continuous perception snapshots to the backend from active windows and notification events
- `MordecaiOverlay` renders avatar feedback and backend replies through `TYPE_ACCESSIBILITY_OVERLAY` as a compact top-corner card instead of a full-width panel so the phone remains usable underneath it
- The chat and overlay can render `mordecai` or `morticia` locally from cached PNG assets; expression transitions are crossfades and profile selection persists in `mordecai-shell-prefs`
- the overlay now includes a restricted local action set for safe navigation gestures and can resolve matching voice commands locally before escalating to backend chat

## Runtime Contract

- the shell assumes the backend is exposed at a configurable localhost URL, defaulting to `http://127.0.0.1:8000`
- runtime install and lifecycle operations still flow through the Termux-managed scripts under `$HOME/mordecai/scripts`
- advanced mode updates `.env` through Termux and restarts the backend after changing mode flags
- when the accessibility service is enabled, notification and wake-phrase voice commands can delegate into the overlay path so replies, avatar emotion, and TTS stay aligned on the lock screen
- both the foreground shell service and the accessibility service now create backend voice sessions and stream wake-word, partial transcript, final transcript, interruption, and playback-finished events into `/api/voice/sessions/*`
- accessibility events now also feed `/api/android/perception`, letting the backend maintain current app, visible text, clickable action labels, and notification summaries without waiting for manual operator ingestion
- the shell now starts with a dedicated welcome screen on first launch and uses explicit rationale popups before requesting microphone, notification, or accessibility access, keeping permission escalation visible and intentional; the cog in the main shell opens a dedicated settings screen for backend URL, wake phrase, permission review, shell toggles, live status summaries, and AI profile selection
- AI settings are now applied explicitly through the shell by writing the selected provider mode and OpenAI-compatible endpoint settings into the Termux-managed runtime `.env`, then restarting the backend so cloud or local model routing changes take effect visibly
- the Compose Models screen uses `/api/local-models`, `/api/runtime/provider-registry`, and `/api/runtime/provider-health`; it exposes catalog bundles/assets, storage and checksum state, active-profile/removal controls, routing preferences, and probe diagnostics. Downloads are resumable app-private operations with cancellation/retry and measured SHA-256 verification only when the catalog supplies a real 64-character digest. No model weights are shipped in the APK.

## Build Surface

- root Gradle files: `settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`
- Gradle wrapper: `gradlew`, `gradlew.bat`, `gradle/wrapper/`
- app module: `android-shell/`

## Build And Validation

- local builds no longer require a system Gradle install because the repository ships the Gradle wrapper
- Compose architecture validation: `:android-shell:testDebugUnitTest` covers primary route validity and state modes; Android instrumentation coverage verifies `MainActivity` launches the Compose app
- Robolectric unit tests fetch Android runtime artifacts from Maven Central at `https://repo.maven.apache.org/maven2`; this avoids the HTTP 429 responses observed from Robolectric's default `repo1.maven.org` host in CI
- required local tooling is JDK 17 plus Android SDK platform 35, build-tools 35.0.0, and platform-tools
- build command on Windows: `./gradlew.bat :android-shell:assembleDebug`
- build command on Unix-like shells: `./gradlew :android-shell:assembleDebug`
- if the Android Gradle Plugin fails while parsing SDK metadata with `JAXBContext` null on a host that emits SDK XML v4, a one-invocation provider override can be used on Windows: `.\gradlew.bat --no-daemon '-Djavax.xml.bind.JAXBContextFactory=com.sun.xml.bind.v2.ContextFactory' :android-shell:testDebugUnitTest :android-shell:assembleDebug`. This does not resolve the SDK XML version warning; align Android SDK command-line tools and Android Gradle Plugin versions for a durable toolchain fix.
- CI now runs the wrapper-backed Android build and uploads the debug APK as an artifact
- pushes to `main` now also republish a rolling `android-shell-latest` GitHub release asset so the Termux installer has a stable APK download target, with the workflow staging the built APK to a deterministic filename before release publication
- the Android shell CI build now stamps each workflow run with a monotonically increasing APK `versionCode` from `github.run_number` and a commit-tagged `versionName`, so the phone installer can compare installed vs downloaded shell versions reliably across pushes
- the release-publication job now resolves the downloaded APK with `find` under the artifact directory before calling `gh release create`, which avoids path mismatches caused by retained upload directory structure
- this release-publication path handling is part of the required documentation-sync surface, because the installer depends on the rolling `android-shell-latest` asset remaining stable across CI changes
- CI provisions Android SDK packages through `android-actions/setup-android@v4` instead of a manual `sdkmanager --licenses` pipe, which avoids broken-pipe failures under `bash -o pipefail`
- the repository tracks `gradlew` with the executable bit, and Linux CI still applies `chmod +x ./gradlew` defensively before invoking it
- the app module depends on `androidx.lifecycle:lifecycle-service` because the foreground supervisor is implemented as a `LifecycleService`
- `ai.mordecai.shell.update` provides a P0 updater implementation slice for strict `mordecai-release/v1` manifests, stable GitHub release assets, resumable/cancel-aware private-cache downloads, Ed25519 key availability, APK integrity checks, PackageInstaller confirmation, history and recovery state
- `ai.mordecai.shell.runtime` provides P0/P1 provisioning infrastructure: lifecycle reporting, app-private versioned storage, resumable archive downloads, SHA-256 verification, signature-unavailable/configured hooks, staged ZIP/tar.gz extraction, cancellation/retry, active-version switching, previous-version rollback and loopback health/crash recovery hooks
- the P0 updater and P0/P1 runtime infrastructure pass local Android Kotlin compilation and `:android-shell:testDebugUnitTest`; physical PackageInstaller confirmation, real signed assets/public-key custody, a packaged native backend, real archive extraction/activation evidence and physical-device runtime acceptance remain BLOCKED and no such values are configured by default
- P0-01: Fixed Android test suite - environment & test logic: `android-shell/build.gradle.kts` now sets `java.io.tmpdir`/`user.home` to `test-workdir` and adds `org.json:json` plus `org.conscrypt:conscrypt-openjdk:2.5.2` for host-JVM unit tests (native lib is x86_64 CI only, not aarch64); `RuntimeNewComponentsUnitTest.kt` changed `FakeSupervisor.reachable` to `var` and tracks recovery state after `recover()`. Also fixed StrictJsonObject nested JSON parsing (recursive JSONObject-to-Map conversion), `StrictJsonObject.array()` return type (now `List<Any?>?`), Ed25519 SPKI public key construction (removed NULL parameter per RFC 8410), UpdateManager runtime staging directory creation (`archive.parentFile?.mkdirs()`), AvatarComponents.kt nullable default for `sha256`, MordecaiApp.kt nullable `lastWorkingDir` passed to `File()` constructor, and fixed `strictManifestParserRequiresRuntimeSignaturesWhenRuntimeAssetPresent` test fixture removal. Added regression tests for StrictJsonObject array parsing. Results: 88/150 tests pass (all non-Robolectric); remaining 62 failures are Robolectric Conscrypt UnsatisfiedLinkError on this device's OpenJDK port.
- the runtime package does not claim Chaquopy or standalone CPython support. Native provisioning fails explicitly until a real backend bundle is present; Termux remains the compatibility fallback and continues to use the existing `TermuxCommandClient` path

## Local APK Build (Guided)

Use `scripts/build_android_apk.sh` for guarded local builds. It validates
the toolchain before invoking Gradle and returns actionable diagnostics for
the first confirmed blocker:

```bash
# Validate toolchain and run unit tests
./scripts/build_android_apk.sh test

# Validate toolchain and assemble debug APK
./scripts/build_android_apk.sh assemble

# Validate toolchain, run tests, then assemble (default)
./scripts/build_android_apk.sh all
```

Required local tooling:
- JDK 17 or newer (`java -version` must report 17+)
- Android SDK platform 35 (`platforms/android-35/`)
- Android build-tools 35.0.0 (executable `aapt2` for the device ABI)
- `ANDROID_SDK_ROOT` or `ANDROID_HOME` set, or `local.properties` with `sdk.dir=`
- `gradlew` executable bit set

Known device limitation: on this aarch64 Android host, Gradle's internally
downloaded AAPT2 is an x86_64 binary (`EM_X86_64` instead of `EM_AARCH64`),
which fails at `processDebugResources`. This is tracked in
`implementation_checklist.md` as a native-platform/AAPT2 runtime setup
blocker. The system AAPT2 at `$ANDROID_SDK_ROOT/build-tools/*/aapt2` is
the correct aarch64 binary; Gradle's downloaded copy is not.

## Java 17 MCP Bridge (FastMCP4J)

A standalone Java 17 MCP bridge lives under `mcp-java/` (deliberately
outside `settings.gradle.kts` so it never enters the Android APK
dependency graph). It uses FastMCP4J 0.5.0-beta on MCP Java SDK 2.0.1
and exposes read-only diagnostics tools over MCP stdio:

```bash
cd mcp-java
./gradlew compileJava
./gradlew test
# Run the stdio MCP server
./gradlew run
```

Transport options: `.stdio()`, `.sse()`, or `.streamable()` via
`FastMCP.server(MordecaiMcpServer.class)`.

Tools exposed:
- `mordecai_health` — loopback backend health check
- `mordecai_toolchain_detect` — JDK, Gradle, Android SDK, AAPT2, D8, Python, Node, Git detection
- `mordecai_android_project_detect` — Android project and Gradle configuration detection
- `android_gradle_build` — authorized Gradle build task execution (any workspace Android project)
- `android_gradle_test` — authorized Gradle test execution
- `android_apk_inspect` — APK inspection via aapt2 dump badging (path must stay inside the project root)
- `mordecai_bridge_info` — bridge metadata and tool list

Verify with MCP Inspector:

```bash
npx @modelcontextprotocol/inspector
# Connect to: the stdio command above, or http://localhost:3001/mcp
```

The Java bridge is a separate diagnostic service. It does not replace
the Python MCP server (`mordecai-plugin/mcp/server.py`), which remains
the authoritative MCP implementation for AndroidHarness plugin
registration. No MCP dependency is added to the APK.

## ARM64 fallback: android-builder-mcp

On ARM64 Android devices (Termux + proot-distro) where the native
Android SDK only ships x86-64 build-tools, use
[alwansan/android-builder-mcp](https://github.com/alwansan/android-builder-mcp)
as the recommended fallback. It wraps the full Gradle-to-APK flow behind
MCP tools, including a Box64 aapt2 wrapper, and exposes `build_apk`,
`fix_aapt2`, `doctor`, and `diagnose_build`.

Install (opt-in, modifies the device toolchain; run only when you accept it):

```bash
curl -fsSL https://raw.githubusercontent.com/alwansan/android-builder-mcp/main/install.sh | bash
```

This is a separate MCP server for OpenCode/Claude-style clients. It is
not embedded in the Mordecai Android APK and does not replace the Python
MCP server. Use it when `scripts/build_android_apk.sh` reports an
AAPT2/native-platform blocker.

## Guarded local APK build

Use `scripts/build_android_apk.sh` for a guarded build that validates the
toolchain before invoking Gradle:

```bash
# Validate toolchain, run unit tests, then assemble debug APK
./scripts/build_android_apk.sh all

# Run unit tests only
./scripts/build_android_apk.sh test

# Assemble debug APK only
./scripts/build_android_apk.sh assemble
```

The script checks JDK 17+, the Gradle wrapper, the Android SDK root
(`ANDROID_HOME`/`ANDROID_SDK_ROOT` or `local.properties`), platform 35,
build-tools 35.0.0, and an executable AAPT2. It returns exit code 2 for
toolchain failures, 3 for build failures, and 4 for verification failures,
with actionable diagnostics for native-platform/AAPT2 blockers. It does
not install tools or modify device state automatically.

## Limitations

- the shell supervises the existing backend contract rather than replacing it with an embedded Python runtime
- Android automation remains bound by the backend policy layer and only becomes available when advanced mode is explicitly enabled
- local APK validation still depends on a configured Android SDK; without `ANDROID_HOME` or `local.properties`, `assembleDebug` cannot run on this machine
- accessibility service metadata now uses `android:accessibilityFlags` in `mordecai_accessibility_config.xml`, matching Android resource-link requirements in CI, and now subscribes to notification-state events so shell-side perception can include notification summaries
- the Java MCP bridge is a standalone diagnostic service; it is not embedded in the APK and does not replace the Python MCP server

## Debugging

For phone-specific service, overlay, battery, and APK-install debugging, use `docs/debugging-guide.md` as the primary operations guide. Perfetto is the highest-value Android-side tool for shell startup latency, overlay churn, and battery analysis, while the optional installer debug toolkit focuses on backend and network debugging inside the Linux runtime.

For the next-stage native shell cleanup, see `docs/android-shell-refactor-plan.md` for the coordinator/startup split, the duplication audit across the long-lived services, and the proposed extraction boundaries.

JDWP is an opt-in development debugging workflow only: start the JVM with
`-agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=5005` when
deliberately debugging. It is never enabled in CI or release builds.