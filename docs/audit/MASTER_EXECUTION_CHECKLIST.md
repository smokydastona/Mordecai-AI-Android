# Master Execution Checklist

## Nuclear Transformation Tasks

| ID | Priority | Status | Evidence/Next Gate |
|---|---|---|---|
| P0-01 | CRITICAL | BLOCKED | Secure credentials/shell interpolation remediation not implemented |
| P0-02 | CRITICAL | PARTIAL | Provisioning state/storage/installer/supervisor/compatibility infrastructure compiles and unit-tests; no Chaquopy or packaged standalone CPython backend exists, and Termux-free acceptance remains BLOCKED |
| P0-03 | CRITICAL | PARTIAL | Android updater classes, strict manifest parser, integrity/history/recovery state and PackageInstaller receiver compile; local updater unit suite passes. Production Ed25519 public key, signed release assets and physical PackageInstaller acceptance remain BLOCKED. |
| P0-04 | CRITICAL | BLOCKED | Remote-worker two-machine acceptance not demonstrated |
| P1-01 | HIGH | PARTIAL | Runtime state, diagnostics and retry/rollback APIs exist; persistent operator jobs/recovery UI and process instrumentation are incomplete |
| P1-02 | HIGH | PARTIAL | Separate signed APK updater and runtime installer infrastructure exist; unified real updater/backend archive publication and staged end-to-end acceptance remain BLOCKED |
| P1-03 | HIGH | PARTIAL | API 35 onboarding exists, but real standalone onboarding/device assessment is blocked |
| P1-04 | HIGH | BLOCKED | Real local/cloud inference acceptance not complete |
| P1-05 | HIGH | BLOCKED | Physical-device acceptance remains blocked |
| P2-01 | HIGH | BLOCKED | Compose navigation/app architecture not migrated |
| P2-02 | HIGH | PARTIAL | Unified Python/API/runtime contracts exist; Android managed contract is not complete |
| P2-03 | HIGH | PARTIAL | Runtime package now separates app-private downloads, archives, staging, versions, active, previous and diagnostics, with versioned switch/rollback units; product integration and storage-capacity instrumentation are incomplete |
| P2-04 | HIGH | PARTIAL | AndroidHarness plugin exists; upstream compatibility lifecycle/installation update acceptance remains |
| P3-01 | HIGH | PARTIAL | Coding engine exists; end-to-end native coding UI is incomplete |
| P3-02 | MEDIUM | BLOCKED | Modern responsive/accessibility-focused design not complete |
| P3-03 | MEDIUM | BLOCKED | Older-device performance/battery evidence unavailable |
| P3-04 | MEDIUM | PARTIAL | Audit/docs exist; standalone setup/update/rollback docs remain |
| P4-01 | CRITICAL | BLOCKED | Production APK, manifest, runtime bundle and complete release gate unavailable |

## Earlier Remediation Snapshot

> **HISTORICAL SNAPSHOT — NOT CURRENT AUTHORITY**
> Task statuses below are from earlier remediation checkpoints. Use [CURRENT_STATUS.md](CURRENT_STATUS.md) and [CURRENT_STATUS.json](CURRENT_STATUS.json) for the current evidence source.

| Order | Task | Status | Evidence/Blocker |
|---|---|---|---|
| 1 | T0-01 Sandbox isolation | PARTIAL | Process-group/Windows tree termination and bounded streaming implemented; container/Job Object and namespace parity still require host evidence |
| 2 | T0-02 Worker authentication | PARTIAL | HMAC pairing primitive/replay/expiry/revoke pass; real listener/TLS remains |
| 3 | T0-03 Durable snapshot | PARTIAL | SnapshotStore/repeated-write/external conflict tests pass; worker checkpoint retrieval and restart UI remain |
| 4 | T0-04 MCP schemas | COMPLETED | Per-tool schemas and dispatch-time validation pass 16 MCP tests |
| 5 | T0-05 Windows CI | PARTIAL | Exact Windows test passes locally; GitHub rerun not green locally |
| 6 | T1-05 Corruption health | PARTIAL | JSONL health and restart tests pass; restoration UI/process remains |
| 7 | T1-04 Repository/task lifecycle | PARTIAL | Absolute deadline/corruption persistence pass; stale index invalidation and resume edge tests remain |
| 8 | T1-01 Specialist agents | PARTIAL | Role tool boundaries pass; independent execution identities/trace remain |
| 9 | T1-02 Android execution | PARTIAL | JDK/SDK/project/APK discovery passes; build/device smoke remains |
| 10 | T1-03 Remote workers | PARTIAL | Loopback listener, scoped HMAC auth, nonce replay, revoke, task submission/status/checkpoints and persistent client state pass; two-device TLS/device acceptance remains |
| 11 | T2-01 Provider/resource routing | PARTIAL | Explicit provider capabilities/context repair pass; hardware routing incomplete |
| 12 | T2-02 Unified tool contracts | PARTIAL | MCP individual contracts pass; runtime/API parity incomplete |
| 13 | T3-01 Autonomous workflow | PARTIAL | Task lifecycle exists; specialist/UI/streaming gaps remain |
| 14 | T3-02 Dashboard UI | PARTIAL | Persisted coding-task summary panel added; pause/resume/cancel controls and live event streaming remain |
| 15 | T3-03 Evaluation suite | PARTIAL | Unit suites exist; benchmark suite unavailable |
| 16 | T3-04 Documentation reconciliation | COMPLETED | Audit set and status docs present; keep synchronized |
| 17 | T4-01 Release validation | PARTIAL | Python/plugin/package validation pass; main CI and Android APK artifact builds pass; physical-device matrix and two-device worker acceptance remain infrastructure gates |
