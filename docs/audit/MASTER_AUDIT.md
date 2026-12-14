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

## Complete Repository Audit

**Source revision:** `178dbe7`

The exact audit revision must be updated by the commit that adds this audit. The inventory below is based on the repository at the T002 credential implementation.

### Inventory Summary

| Area | Inventory |
|---|---|
| Python source | `src/mordecai/` (73 modules), `mordecai_core/`, `providers/`, `self_mod/`, `net_proxy/`, `voice/` |
| Python tests | 49 test modules under `tests/` |
| Android source | 50 Kotlin files under `android-shell/src/main/java/` |
| Android tests | JVM unit tests and Compose instrumentation test |
| FastAPI routes | 161 route declarations |
| Android destinations | 17 Compose destinations |
| MCP/plugin | `androidharness-mordecai-plugin/` |
| CI | docs sync, Android build/release, Ubuntu/Windows test matrix |

### Confirmed Implementation

- Central task permissions and persisted task checkpoints.
- Unified-diff patch engine with confinement, symlink, context and line-count checks.
- Snapshot store and rollback surfaces.
- Bounded process-tree cancellation and output streaming.
- Bubblewrap/nsjail/Windows/Termux/restricted backend discovery.
- Task registry and JSONL checkpoint persistence.
- Repair workflow state stages and independent-verifier role.
- Provider key pool, OpenAI-compatible adapter and rule-based fallback.
- Ollama model discovery/probe support.
- Android Compose app, backend transport, runtime provisioning classes and updater classes.
- Android SecureCredentialStore and backend FernetCredentialStore.

### Confirmed Findings

| ID | Severity | Category | Evidence | Status |
|---|---|---|---|---|
| AUD-A01 | CRITICAL | orchestration | `CodingTask.status` remains a free string and has no required created/queued/inspecting/planning/executing/testing/verifying/completed state machine | OPEN |
| AUD-A02 | CRITICAL | recovery | Task registry persists checkpoints/events, but restart recovery does not prove an authoritative end-to-end coding task loop | OPEN |
| AUD-A03 | HIGH | coding engine | `CodingAgentLoop` exposes read/search/write/command/diff/rollback, not the complete project engineering tool surface | OPEN |
| AUD-A04 | HIGH | verification | Specialist profiles and write-denied verifier construction exist; no independent provider/process executor is demonstrated | OPEN |
| AUD-A05 | HIGH | provider | Unified routing exists, but Anthropic, Gemini, Hugging Face and AndroidHarness providers are not a demonstrated real-adapter set | OPEN |
| AUD-A06 | HIGH | sandbox | Namespace capability classes exist and restricted fallback is truthfully reported; real Linux namespace isolation and Windows Job Object isolation are not execution-evidence complete | OPEN |
| AUD-A07 | HIGH | terminal | Backend terminal sessions exist, but the Android UI remains a maintained terminal component rather than proven interactive PTY/session parity | OPEN |
| AUD-A08 | HIGH | UX | 17 destinations exist, but live workflow coverage is incomplete across Projects, Files, Terminal, Agents, Tasks and Devices | OPEN |
| AUD-A09 | CRITICAL | release | Full runtime, real inference, signed production update, physical devices and two-machine workers remain external-blocked | BLOCKED |
| AUD-A10 | CRITICAL | credentials | Physical Android Keystore, process restart and live secret-log leak acceptance remain external | BLOCKED |

## Import and Dependency Graph

- FastAPI entrypoint: `main.py -> bootstrap/runtime/components -> policy/store/providers/engineering`.
- Android UI: `MainActivity -> AppViewModel -> ShellRepository -> ShellBackendClient`.
- Android runtime: `StartupOrchestrator -> ShellCoordinator -> BackendSupervisor -> HTTP/Termux adapters`.
- Engineering API: `main.py -> TaskRegistry/AgentLoop/Workflow/Sandbox/Verification`.
- Remote workers: `remote_worker.py <-> remote_client.py`, authenticated by `worker_auth.py`.
- AndroidHarness: repository-owned MCP/plugin manifest, stdio/HTTP runtime and lifecycle policy.

## Required Next Work

1. Stabilize the task state machine and persisted recovery contract.
2. Complete provider/capability and real inference acceptance.
3. Complete transactional patch and agent-loop tool coverage.
4. Build independent specialist executors and verifier separation.
5. Complete terminal, remote-worker and Android workflow evidence.
