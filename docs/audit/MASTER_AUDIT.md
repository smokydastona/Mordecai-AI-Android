# Mordecai Master Audit

**Source commit:** `e083b0d4003185284d03bfe584a422b49f675123`
**Branch:** `main`
**Audit date:** 2026-12-14
**Verdict:** NOT RELEASE READY

## Authoritative Repository State

- HEAD is directly on `main`.
- `src/mordecai/main.py` and `tests/test_api.py` contain pre-existing uncommitted package-catalog edits; they were preserved and are not attributed to T001.
- 73 Python modules exist under `src/mordecai/`.
- 49 Python test modules exist under `tests/`.
- 50 Kotlin source files exist under `android-shell/src/main/java/ai/mordecai/shell/`.
- One Compose instrumentation test and JVM unit-test groups cover Android UI, updater, pairing, credentials, devices, models and provisioning.
- The FastAPI application contains 161 route declarations in `src/mordecai/main.py`.
- Android navigation defines 17 valid destinations.
- The Gradle module is `:android-shell`; debug min SDK is 26 and target SDK is 35.

## Executed Baseline

| Gate | Result | Evidence |
|---|---|---|
| Full Python pytest suite | 385 passed, 1 skipped | `.venv/Scripts/python.exe -m pytest -q` |
| Documentation sync | PASS | `python scripts/check_docs_sync.py` |
| Android unit/APK build | PASS | `:android-shell:testDebugUnitTest :android-shell:assembleDebug` |
| Emulator SDK/device | PASS | `emulator-5554`, API 35/x86_64 |
| APK identity | PASS | `ai.mordecai.shell`, `0.1.0`, `versionCode 1` |

## Architecture Inventory

### Python Runtime

- HTTP/dashboard/API: `src/mordecai/main.py`
- Policy/proxy: `src/mordecai/policy.py`, `src/mordecai/proxy.py`
- Credential/config: `src/mordecai/config.py`, `src/mordecai/provider_pool.py`
- Provider routing: `src/mordecai/providers.py`, `src/mordecai/model_gateway.py`, `mordecai_core/provider_contracts.py`
- Coding tasks: `src/mordecai/engineering/task_manager.py`, `agent_loop.py`, `workflow.py`, `verification.py`
- Repository intelligence: `repo_intel.py`, `context_engine.py`, `patch_engine.py`, `snapshot_store.py`
- Execution isolation: `engineering/sandbox.py`
- Remote worker: `remote_worker.py`, `remote_client.py`, `worker_auth.py`
- Specialists: `specialist_agents.py`
- Android security: `action_approval.py`, `resource_leases.py`, `browser_boundary.py`, `apktool_service.py`

### Android Application

- Compose app and navigation: `android-shell/src/main/java/ai/mordecai/shell/ui/`
- Backend transport: `backend/ShellBackendClient.kt`
- Runtime lifecycle: `runtime/`
- Signed updater foundation: `update/`
- Credentials: `security/SecureCredentialStore.kt`
- Terminal/editor: `terminal/MordecaiTerminalView.kt`, `editor/MordecaiEditorView.kt`
- Pairing: `pairing/DevicePairingManager.kt`
- Voice/overlay/accessibility: `voice/`, `accessibility/`, `overlay/`

## T001 Finding Summary

| ID | Severity | Confidence | Finding | Impact | Status |
|---|---|---|---|---|---|
| T001-F01 | CRITICAL | VERIFIED | No standalone Android runtime package or real local inference evidence exists | Full Mode remains blocked | OPEN |
| T001-F02 | CRITICAL | VERIFIED | Production signing secrets, trusted public key and signed release assets are absent | Secure in-app updates remain blocked | OPEN |
| T001-F03 | CRITICAL | VERIFIED | Real cloud/local inference has not used an authorized credential and actual model | Provider/catalog success is not inference success | OPEN |
| T001-F04 | HIGH | VERIFIED | No physical-device or older-API compatibility matrix exists | Device claims remain emulator-only | OPEN |
| T001-F05 | HIGH | VERIFIED | Two-machine remote TLS/mTLS acceptance is absent | Remote workers remain external-blocked | OPEN |
| T001-F06 | HIGH | VERIFIED | Independent specialist provider/process identities are not end-to-end proven | Verifier independence remains blocked | OPEN |
| T001-F07 | HIGH | PARTIAL | Navigation inventory exists, but all destinations need live workflow acceptance | Dead or incomplete destination risk remains | OPEN |
| T001-F08 | HIGH | VERIFIED | Android backend runtime is not running in this audit shell | Live API/emulator acceptance could not be repeated in this pass | BLOCKED |

## External Infrastructure Blockers

- Real AndroidHarness plugin-manager inspect/install acceptance.
- Physical Galaxy/other attached-device matrix.
- Actual cloud credentials and live model inference.
- Compatible app-managed CPython/backend archive.
- Two-machine TLS/mTLS test infrastructure.
- Production signing key, trusted Ed25519 public key and signed assets.

## T001 Definition of Done

This audit establishes an exact source commit, worktree state, module/dependency inventory, route/navigation/provider inventory and executable evidence. Historical documents remain superseded unless they are reconciled by this commit or a later evidence commit.
