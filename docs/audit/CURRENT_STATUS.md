# Mordecai Consolidated Current Status

**Status:** NOT RELEASE READY
**Canonical source commit:** `2772066`
**Branch:** `main`
**As of:** 2026-12-14

This file supersedes historical audit counts and branch snapshots. Machine-readable authority: [CURRENT_STATUS.json](CURRENT_STATUS.json).
The latest verification also includes registry-derived coding-agent tool changes in the working tree; those changes are not represented by source commit `2772066` until committed.

## Executed Evidence

| Gate | Status | Evidence |
|---|---|---|
| Full Python pytest suite | VERIFIED | 400 passed, 1 skipped, 1 deprecation warning |
| Coding-agent tool contract slice | VERIFIED | 45 passed across permissions and routing/workflow tests |
| Documentation sync | PENDING | Previous check failed before the README/doc follow-up; rerun after the documentation commit |
| Android unit/APK build | VERIFIED | `:android-shell:testDebugUnitTest :android-shell:assembleDebug` BUILD SUCCESSFUL |
| Local Android SDK/emulator | VERIFIED | API 35/x86_64 `Mordecai_API35`, `emulator-5554` |
| APK identity | VERIFIED | `ai.mordecai.shell` 0.1.0 (`versionCode 1`) |
| Backend live at audit point | BLOCKED | Host backend was stopped; `/health` was not reachable |

## Implemented and Verified at the Current Audit Point

- 17 Compose Android destinations.
- Centralized Compose theme and scrollable navigation drawer.
- FastAPI runtime/API, policy, repository, engineering and security surfaces.
- Provider catalog, key pool, health/probe surfaces and rule-based fallback.
- Durable task registry, patches, snapshots, sandbox runner and verification adapters.
- Remote-worker loopback protocol, challenge/nonce/auth and persistent task state.
- Android updater, runtime-provisioning and managed-model infrastructure.
- AndroidHarness plugin lifecycle policy and diagnostics.
- Security boundaries, approvals, leases, browser authorization and APKtool confinement.
- Central encrypted Python credential store, legacy `.env` migration/removal and Android Keystore-backed provider credentials.
- Machine-readable sandbox capabilities and strong-isolation policy gate.
- Registry-derived provider tool schemas and per-specialist filtering to implemented coding-loop handlers and effective task grants (working-tree verification; not yet in `2772066`).

## Release-Blocking Status

| Capability | Status |
|---|---|
| App-managed standalone runtime | BLOCKED |
| Real local inference | BLOCKED |
| Authorized live cloud inference | BLOCKED |
| Production signed updater/release | BLOCKED |
| Independent specialist execution/verifier | OPEN/BLOCKED |
| Two-machine remote worker TLS/mTLS | BLOCKED |
| Physical attached-device matrix | BLOCKED |
| Live AndroidHarness plugin-manager acceptance | BLOCKED |
| Complete live destination workflow evidence | PARTIAL |

## Historical Documents

The following are historical unless reconciled here or in later commit-scoped evidence: `MASTER_AUDIT.md`, `FINDINGS_REGISTER.md`, `MASTER_EXECUTION_CHECKLIST.md`, `IMPLEMENTATION_ROADMAP.md`, `TEST_EVIDENCE.md`, `NUCLEAR_AUDIT.md`, `IMPLEMENTATION_EVIDENCE.md`, and `RELEASE_READINESS.md`.
