# Mordecai Transformation Baseline (Phase 0 - T0-001)

**Commit:** `2275207`  
**Branch:** `main`  
**Date:** December 2026  
**Repository:** `https://github.com/smokydastona/Mordecai-AI-Android`

---

## 1. Executive Summary

This baseline document records the complete repository inspection and module inventory for Mordecai as of commit `2275207`. It establishes the starting point for Phase 0 through Phase 7 of the Mordecai Complete System Transformation & Release Engineering Directive.

---

## 2. Repository Architecture & Module Inventory

### 2.1 Kotlin / Android Module (`android-shell/`)
- **Package:** `ai.mordecai.shell`
- **Activities & Services:**
  - `MainActivity.kt`: Main Jetpack Compose entry point and navigation host.
  - `SettingsActivity.kt`: Settings screen and preference management.
  - `MordecaiShellService.kt`: Foreground service managing background terminal and execution tasks.
  - `BackendSupervisor.kt`: Supervisor for local runtime / Python backend processes.
  - `BootReceiver.kt`: Device boot receiver for background startup orchestration.
  - `MordecaiTileService.kt`: Quick Settings tile for quick activation.
  - `accessibility/MordecaiAccessibilityService.kt`: Accessibility service for device control and observation.
- **Backend Routing & Architecture:**
  - `backend/ExecutionRouter.kt`: Routes requests between sandbox, local managed runtime, paired devices, and cloud providers.
  - `backend/AndroidSandboxBackend.kt`, `ManagedRuntimeBackend.kt`, `CloudProviderBackend.kt`, `PairedDeviceBackend.kt`, `RuntimeCommandGateway.kt`, `ShellBackendClient.kt`.
- **Runtime Management:**
  - `runtime/AndroidRuntimeManager.kt`, `RuntimeInstaller.kt`, `RuntimeSupervisor.kt`, `RuntimeCompatibility.kt`, `RuntimeStorage.kt`.
- **Terminal & Editor:**
  - `terminal/MordecaiTerminalView.kt`: PTY-backed terminal view.
  - `editor/MordecaiEditorView.kt`: Code editor component.
- **Update System:**
  - `update/UpdateManager.kt`, `GitHubReleaseClient.kt`, `ReleaseManifest.kt`, `ReleaseSignatureVerifier.kt`, `ApkIntegrityVerifier.kt`, `UpdateDownloader.kt`, `UpdateHistoryStore.kt`, `UpdateInstaller.kt`, `UpdateRecoveryManager.kt`.
- **Input & Observation:**
  - `input/*`: Input backends (accessibility, coordinate, keyboard, semantic).
  - `observation/*`: Screen state, UI hierarchy extraction, screenshot manager, visual comparator.
- **UI & Theme:**
  - `ui/MordecaiApp.kt`, `AppViewModel.kt`, `MordecaiTheme.kt`, `AvatarComponents.kt`, `MordecaiMicroAnimations.kt`, `AppDestinations.kt`, `WorkspaceFileResolver.kt`.

### 2.2 Python Core Module (`src/mordecai/` & `mordecai_core/`)
- **Agent Orchestration:**
  - `src/mordecai/agent.py`, `mordecai_core/agent.py`: Agent execution loop, task states, planning, execution.
  - `src/mordecai/action_approval.py`: Security gating and approval workflows.
  - `mordecai_core/runtime.py`, `events.py`, `provider_contracts.py`, `tool_registry.py`.
- **Tools & Operations:**
  - `mordecai_core/tools/file_ops.py`, `git_ops.py`, `web_search.py`.
- **Safety & Validators:**
  - `mordecai_core/safety/validators.py`.
- **Models & Providers:**
  - `mordecai_core/models/local_models.py`, `providers/*.py`.
- **Self-Modification & Testing:**
  - `self_mod/*.py`, `scripts/*.py`.

### 2.3 AndroidHarness Plugin (`androidharness-mordecai-plugin/`)
- `plugin.json`, `lifecycle-policy.json`, `upstream-compatibility.json`.
- `mcp/server.py`, `mcp/test_server.py`.
- `skills/`: Comprehensive skill definitions (architect, coding, debugging, diagnostics, linux-development, performance, provider-management, release-engineering, repository-intelligence, security, testing).

---

## 3. Dependency & Build Inventory

- **Build System:** Gradle (Kotlin DSL), Android Gradle Plugin 8.x, Jetpack Compose BOM.
- **Python Packaging:** `pyproject.toml`, pip, setuptools.
- **CI/CD Workflows (`.github/workflows/`):**
  - `ci.yml`, `release.yml`, `codeql.yml`, `debug-smoke.yml`, `androidharness-plugin.yml`.

---

## 4. Identified Gaps & Missing Functionality

1. **App-Managed Runtime:** Full packaging scripts and complete verification for standalone CPython/NDK runtime distribution in `scripts/runtime/`.
2. **Release Gate Verification:** CI workflow refinement to ensure mandatory checks and documentation sync strictly gate release publication.
3. **Autonomous Coding Engine:** Full implementation of remaining tool handlers and independent verification processes.
4. **Interactive Terminal PTY:** Complete PTY process integration and session persistence across process lifecycle.
5. **Update Signing & Manifest Pipeline:** Ed25519 signature generation and verification integration in `UpdateManager`.

---

## 5. Security Risks & Mitigation

- **Execution Isolation:** PRoot/Sandbox limitations on Android without root/Shizuku must be accurately represented without false strong-isolation claims.
- **Credential Storage:** Secure EncryptedSharedPreferences usage for API keys and tokens.
- **Update Integrity:** Mandatory Ed25519 signature checks and SHA-256 APK validation before installation prompts.

---

*Baseline generated successfully for Phase 0 (Task T0-001).*
