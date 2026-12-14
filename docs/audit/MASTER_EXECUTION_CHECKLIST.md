# Master Execution Checklist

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
