# Mordecai Consolidated Current Status

**Status:** NOT RELEASE READY

**Canonical baseline:** `afc32878fbaea36e52daeeac82982a47af5653b7`
**Branch:** `main`
**As of:** 2026-12-13

This document is the current evidence source for implementation status. Older audit and roadmap documents are historical records unless this file or the canonical JSON explicitly says otherwise.

## Evidence Summary

| Gate | Status | Evidence |
|---|---|---|
| Full Python pytest suite | VERIFIED | 299 passed, 1 deprecation warning |
| MCP stdio suite | VERIFIED | 16 tests passed |
| Documentation sync | VERIFIED | `scripts/check_docs_sync.py` passed |
| Python package build | VERIFIED | sdist and wheel generated |
| Main CI | FAILURE | GitHub Actions run 49242627770 for commit afc3287: Documentation Sync Gate failed because the remediation commit did not update README/live audit docs. |
| Android Debug Smoke | FAILURE | GitHub Actions run 49242627620 for commit afc3287: the shell stopped before bundle upload at a redirected diagnostic command; the workflow is repaired to preserve and upload all output on future runs. |
| Android APK build | VERIFIED in CI | Debug APK/rolling release evidence produced by GitHub Actions |
| Local Android SDK | BLOCKED | No SDK is configured on the local workstation |
| Physical Android device matrix | BLOCKED | No attached-device install/launch evidence |
| Remote two-device pairing | PARTIAL/BLOCKED | Loopback auth/task protocol is implemented and tested; two-device TLS evidence is unavailable |
| Independent specialist identities | PARTIAL | Role tool boundaries exist; independent provider/execution identities are not fully proven |

## Historical Count Rule

Counts such as 240, 246, 250, 266, 269, 278, 281, 285, and 299 are test snapshots from earlier commits or environments. They are not authoritative for the current baseline. Only current commands and the commit/branch associated with them may be used for release claims.

## Implemented at the Current Baseline

- Centralized task permissions persisted with engineering checkpoints.
- Unified-diff patch engine with context, line-count, traversal and symlink checks.
- Optional engineering bearer boundary and per-tool MCP argument validation.
- Project-aware verification discovery for Python, Gradle, JavaScript, Rust, Go and CMake.
- Bounded sandbox output and process-group/process-tree timeout termination.
- SnapshotStore external-modification and rollback integrity checks.
- Loopback remote-worker listener with challenge-response pairing, scoped HMAC auth, nonce replay prevention and revoke.
- Dashboard persisted coding-task summary view.
- Authoritative execution-backend discovery for bubblewrap, nsjail, Windows, Termux and restricted fallback.
- Immutable specialist identities and typed verification/provider capability contracts.
- Samsung exact-build and read-only privileged-surface catalog, including DeX UID-2000, DirtyInit exclusions and A50s recovery exclusions.

## Release-Blocking Remainers

1. Demonstrate authenticated remote pairing and execution across two real machines.
2. Demonstrate independent specialist execution identities and verifier separation end to end.
3. Complete physical Android API/device install/launch/runtime acceptance.
4. Complete benchmark and resource-routing acceptance evidence.
5. Preserve a final green CI result for the release commit.

## Historical Documents

The following remain useful but are snapshot records, not current authority:

- `docs/audit/MASTER_AUDIT.md`
- `docs/audit/IMPLEMENTATION_EVIDENCE.md`
- `docs/audit/RELEASE_READINESS.md`
- `docs/audit/MASTER_EXECUTION_CHECKLIST.md`
- `docs/audit/NUCLEAR_AUDIT.md`
- `docs/CODING_AGENT_IMPLEMENTATION_AUDIT.md`
- `docs/CODING_AGENT_IMPLEMENTATION_STATUS.md`
- `docs/HARNESS_EXECUTION_STATUS.md`
- `docs/HARNESS_DEFECT_REGISTER.md`
