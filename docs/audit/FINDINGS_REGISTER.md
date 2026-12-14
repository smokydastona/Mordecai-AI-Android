# Mordecai Findings Register

**Starting commit:** `b19f85d969d2d6de8ce62f1eed02e2dac5a2d18f`
**Transformation branch:** `transformation/nuclear-standalone-audit`
**Audit date:** 2026-12-14
**Verdict:** NOT RELEASE READY

## P0 Remediation Status

- NUCLEAR-002 has a partial implementation: Android provider secrets use Android Keystore AES-GCM, legacy SharedPreferences are migrated/deleted, Pydantic representations redact secrets, and provider shell interpolation is encoded/structured. Real Android Keystore instrumentation and standalone runtime encrypted configuration remain required.

## NUCLEAR-001 — Mandatory Termux/proot runtime dependency

- **Priority:** P0 CRITICAL
- **Affected files:** `scripts/start.sh`, `scripts/proot-setup.sh`, `scripts/first_boot.sh`, `android-shell/src/main/java/ai/mordecai/shell/TermuxCommandClient.kt`, `android-shell/src/main/java/ai/mordecai/shell/BackendSupervisor.kt`
- **Immediate cause:** Backend startup requires `proot-distro login ubuntu-24.04` and validates a proot virtualenv.
- **Underlying cause:** The backend distribution has never been proven as an app-managed Android-native runtime.
- **Architectural cause:** The Android app is a command-launch supervisor for an external Linux environment rather than an embedded product runtime.
- **Process cause:** Emulator acceptance proved UI/backend lifecycle but not standalone phone operation.
- **Concrete implementation:** Add a standalone Android runtime manager, packaged compatible backend bundle, first-run provisioning, health supervision, recovery, versioned storage, and a Termux compatibility fallback.
- **Partial implementation (2026-12-14):** Added `AndroidRuntimeManager`, `RuntimeInstaller`, `RuntimeSupervisor`, `RuntimeCompatibility`, and `RuntimeStorage` with the complete lifecycle enum, app-private versioned layout, resumable staging/checksum/signature hooks, staged extraction, atomic switch/previous retention and health diagnostics. JVM tests pass for transitions, storage separation, mismatch/cancellation/interruption/rollback. Native install is intentionally blocked without a real packaged backend; Chaquopy and standalone CPython remain unclaimed and Termux support is preserved.
- **Dependencies:** Python runtime integration, dependency wheel/build strategy, ABI support matrix, storage/runtime packaging.
- **Validation:** Emulator test with Termux absent; full backend health, chat, coding task, and process recovery using only app-private files.
- **Definition of Done:** Core Mordecai starts, restarts, serves `/health`, and completes a coding task with no Termux, proot, Ubuntu, root, or PC setup.

## NUCLEAR-002 — Plaintext/shared credential configuration and shell interpolation

- **Priority:** P0 CRITICAL
- **Affected files:** `src/mordecai/config.py`, `android-shell/src/main/java/ai/mordecai/shell/SettingsActivity.kt`, `android-shell/src/main/java/ai/mordecai/shell/TermuxCommandClient.kt`, `src/mordecai/providers.py`
- **Immediate cause:** API keys/tokens are stored in `SharedPreferences` and a Termux `.env`, and raw values are inserted into shell/Python heredoc strings.
- **Underlying cause:** No Android Keystore-backed credential abstraction or structured argument boundary exists.
- **Architectural cause:** Configuration crosses UI, Kotlin, shell, Python, and provider layers without a typed/redacted credential contract.
- **Process cause:** Shell metacharacter, newline, quote, Unicode, rollback, and secret-leak tests do not cover this end-to-end path.
- **Concrete implementation:** Replace shell string interpolation with a structured runtime configuration API; add Android Keystore-backed encrypted storage; reject invalid URLs/configuration; redact credentials and implement atomic rollback.
- **Dependencies:** Android settings UI, backend configuration endpoints, secure-storage library, migration for existing `.env` values.
- **Validation:** Unit/instrumentation tests for metacharacters, quotes, newlines, Unicode, traversal, malformed URLs, invalid credentials, secret leakage, process recovery, and rollback.
- **Definition of Done:** Credentials never enter shell text or logs, remain encrypted at rest, are migratable, and malformed changes leave the prior configuration intact.

## NUCLEAR-003 — No signed GitHub APK/updater implementation

- **Priority:** P0 CRITICAL
- **Affected files:** `.github/workflows/ci.yml`, `android-shell/build.gradle.kts`, `android-shell/src/main/java/ai/mordecai/shell/**`, `scripts/update.sh`
- **Immediate cause:** CI publishes a rolling unsigned debug APK; no app PackageInstaller release manifest or signature verification module exists.
- **Underlying cause:** Release plumbing stops at artifact publication and shell update scripts, with no in-app version/manifest state machine.
- **Architectural cause:** APK and backend/model/plugin versions are not represented by an atomic compatibility manifest.
- **Process cause:** Existing CI/release evidence proves build publication, not secure install/update/recovery.
- **Concrete implementation:** Create signed release manifest, Ed25519 verification, PackageInstaller update flow, APK/package/certificate checks, update history, cancellation and rollback recovery.
- **Current implementation status:** PARTIAL. The native updater classes, strict parser, stable-GitHub release client, resumable downloader, PackageInstaller receiver, history and recovery implementation now compile, and the local 7-test updater suite passes. No production public key or signed release asset exists in the repository; physical PackageInstaller confirmation and real compatibility acceptance remain BLOCKED.
- **Dependencies:** Offline signing key policy, public-key embedding, stable/beta manifest workflows, GitHub assets/checksums.
- **Validation:** Upgrade, downgrade rejection, signature mismatch, corrupted asset, package mismatch, cancellation, process death and data-preservation tests.
- **Definition of Done:** User-confirmed PackageInstaller update downloads only a verified compatible signed release and preserves application data.

## NUCLEAR-004 — No app-private runtime provisioner or state machine

- **Priority:** P0 CRITICAL
- **Affected files:** `android-shell/src/main/java/ai/mordecai/shell/**`, `scripts/proot-setup.sh`, `scripts/start.sh`, `scripts/update.sh`
- **Immediate cause:** There is no Android `RuntimeManager`, provisioning state, resumable download, hash verification, or atomic runtime switch.
- **Underlying cause:** Runtime installation is implemented as shell scripts and external Linux bootstrap.
- **Architectural cause:** Mutable runtime, user data, models and executable files share no Android storage contract.
- **Process cause:** Interrupt/retry/rollback recovery is not exercised as a phone lifecycle.
- **Concrete implementation:** Implement `NOT_INSTALLED` through `RECOVERING` states, app-private versioned directories, staged downloads, SHA-256 and signature checks, resumable transfer, checkpoints and active-version switching.
- **Dependencies:** Standalone backend packaging, storage monitoring, foreground service lifecycle, migration checkpoints.
- **Validation:** Interrupted provisioning, disk pressure, cancellation, retry, corrupted archive, restart, rollback and data-preservation instrumentation tests.
- **Definition of Done:** Installation is resumable, reversible and reports real progress; active runtime switching never corrupts user data.

## NUCLEAR-005 — Native UI is Activities/XML, not the required Compose product architecture

- **Priority:** P1 HIGH
- **Affected files:** `android-shell/src/main/java/ai/mordecai/shell/MainActivity.kt`, `SettingsActivity.kt`, `activity_main.xml`, `activity_settings.xml`, `android-shell/build.gradle.kts`
- **Immediate cause:** The app uses view binding/XML with separate Activities and no Navigation Compose/ViewModels/StateFlow module.
- **Underlying cause:** UI and runtime orchestration evolved around shell supervision instead of a cohesive app architecture.
- **Architectural cause:** Navigation, state, provider settings, runtime health and coding work are not separated by a repository/ViewModel contract.
- **Process cause:** UI validation is currently screenshot/UIAutomator-oriented rather than Compose/state instrumentation coverage.
- **Concrete implementation:** Add Compose, Navigation, ViewModels, repositories and state-flow surfaces for Home, Chat, Code, Models, Tools, History and Settings.
- **Dependencies:** Runtime/API contract, onboarding design, coding task UI, update state, permission status.
- **Validation:** Compose unit/UI tests, screen-reader checks, phone/tablet layouts, process-death restoration and dead-navigation scan.
- **Definition of Done:** One cohesive native app with working destinations and lifecycle-aware state; no inert controls or separate external runtime launcher behavior.

## NUCLEAR-006 — Mandatory model/cloud/local inference acceptance is incomplete

- **Priority:** P1 HIGH
- **Affected files:** `src/mordecai/model_gateway.py`, `src/mordecai/providers.py`, `src/mordecai/engineering/routing.py`, `src/mordecai/local_models.py`, `android-shell/src/main/java/ai/mordecai/shell/SettingsActivity.kt`
- **Immediate cause:** Provider routing and model registry exist, but real local inference, cloud credentials and an actual model health test are not part of release evidence.
- **Underlying cause:** Capability declaration, provider execution and on-device model installation are separate and unevaluated surfaces.
- **Architectural cause:** No end-to-end first-run provider/model health gate controls READY status.
- **Process cause:** Unit/mock tests are not treated as inference execution evidence.
- **Concrete implementation:** Model manager, resumable downloads, hash verification, capabilities, provider health tests and READY gating after a real inference round trip.
- **Dependencies:** Standalone runtime, secure credentials, storage, network status and compatible model catalog.
- **Validation:** Real GGUF/local inference, real user-approved cloud inference, timeout/cancel/failure recovery and provider fallback without paid-model selection.
- **Definition of Done:** Cloud and local choices can execute real inference and pass explicit capability checks before READY.

## NUCLEAR-007 — Independent specialist execution separation is not proven

- **Priority:** P1 HIGH
- **Affected files:** `src/mordecai/engineering/specialist_agents.py`, `src/mordecai/engineering/agent_loop.py`, `src/mordecai/engineering/agent_service.py`, `tests/test_specialist_identity.py`
- **Immediate cause:** Specialist role boundaries exist, but independent provider/process executors and verifier separation are not demonstrated end to end.
- **Underlying cause:** Specialist identities are contract objects rather than isolated execution identities.
- **Architectural cause:** Executor, verifier and tool permission provenance are not independently enforced by process/session identity.
- **Process cause:** Existing tests verify configuration and permissions, not two distinct execution identities.
- **Validation:** Submit a task with separate architecture, implementation and verifier identities; prove provider/process provenance and verifier write denial; test verifier tampering detection.
- **Definition of Done:** Independent specialist executors and a write-denied verifier are demonstrated with execution evidence.

## NUCLEAR-008 — Two-machine worker acceptance remains blocked

- **Priority:** P1 HIGH
- **Affected files:** `src/mordecai/engineering/remote_worker.py`, `remote_client.py`, `worker_auth.py`, `tests/test_remote_worker.py`, `tests/test_remote_client.py`
- **Immediate cause:** Loopback protocol and mocked sockets pass, but real LAN/HTTPS/mTLS two-machine acceptance is absent.
- **Underlying cause:** Network infrastructure and machine identities are external dependencies.
- **Architectural cause:** Worker approval/pairing/revoke exists, but lifecycle evidence does not cross real hosts.
- **Process cause:** No attached second machine or signed test certificate exchange has been recorded.
- **Validation:** Two-host pairing, task submit/status/cancel, nonce replay rejection, revoke, TLS/mTLS and network interruption recovery.
- **Definition of Done:** A real remote worker is paired and executes/cancels/checkpoints a task across two machines.

## NUCLEAR-009 — Physical older-device compatibility matrix remains blocked

- **Priority:** P1 HIGH
- **Affected files:** `android-shell/build.gradle.kts`, manifest/resources, `docs/CODING_AGENT_DEVICE_MATRIX.md`
- **Immediate cause:** Only API 35 emulator evidence exists.
- **Underlying cause:** No physical compatibility samples or resource/battery/background measurements exist.
- **Architectural cause:** Advertised API/ABI support has no acceptance evidence.
- **Process cause:** Real-hardware and older-device test matrix is not available in this environment.
- **Validation:** Physical API 29–35 devices across arm64 and x86/x86_64 where available, cold/health/foreground/background/model/task/update tests.
- **Definition of Done:** Compatibility is advertised only with actual devices/APIs/ABIs and resource evidence.

## Confirmed Working Baseline

- 305 Python pytest tests pass.
- 16 MCP stdlib tests pass.
- Python package build passes.
- API 35 emulator install/launch/permission/adb reverse/backend lifecycle pass.
- Debug APK builds successfully with Gradle.
- Documentation sync gate passes.
- Existing policy, sandbox, patch, snapshot, engineering, repository intelligence and AndroidHarness diagnostic surfaces should be preserved and extended.
