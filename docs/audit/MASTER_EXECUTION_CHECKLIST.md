# Mordecai Master Execution Checklist

**Source baseline:** `2772066` (latest registry verification includes working-tree changes)
**Status baseline:** NOT RELEASE READY

| Task | Status | Definition of done / current evidence |
|---|---|---|
| T001 Repository audit | IMPLEMENTED | Inventory and commit-scoped status created; executable baseline recorded |
| T002 Credential audit | IMPLEMENTED_SOFTWARE | Central encrypted Python store, legacy `.env` migration/removal, status/redaction and Android Keystore unit coverage exist; physical Android and live leak instrumentation remain incomplete |
| T003 Execution isolation | IMPLEMENTED_SOFTWARE | Machine-readable capability predicate and strong-isolation denial gate exist; real host namespace/Windows/Termux acceptance remains incomplete |
| T004 Standard Mode | PARTIAL | Native UI/API exist; full no-Termux/no-PC/provider/coding/recovery acceptance remains |
| T005 Full runtime | BLOCKED | No validated packaged app-managed backend |
| T006 Runtime recovery | BLOCKED | Unit infrastructure exists; real interrupted install/crash/rollback acceptance absent |
| T008-T010 Providers/models | PARTIAL | Contracts/routing/probes exist; real inference absent |
| T011 Coding task engine | IMPLEMENTED_SOFTWARE | Canonical state/transitions and legacy recovery now exist; real process-death end-to-end acceptance remains incomplete |
| T012 Specialists | PARTIAL | Distinct profiles exist; independent execution identities not proven |
| T013 Verification | PARTIAL | Verification/report implementation exists; independent write-denied reviewer evidence absent |
| T014 Repository intelligence | IMPLEMENTED_SOFTWARE | Indexing, context, patch and expanded agent tools exist; parser coverage and live semantic acceptance remain incomplete |
| T015 Terminal/Android tools | PARTIAL | Sessions/API/UI/ADB code exists; interactive PTY and physical device acceptance incomplete |
| T016 Remote workers | BLOCKED | Loopback protocol exists; two real machines/TLS/mTLS absent |
| T017 AndroidHarness | PARTIAL | Manifest/MCP/lifecycle software exists; live plugin-manager acceptance absent |
| T018 Updates | BLOCKED | Updater code/unit tests exist; trusted key, signed assets and PackageInstaller acceptance absent |
| T019-T022 UX | PARTIAL | Compose architecture/theme/navigation/onboarding improved; live guided setup/accessibility matrix incomplete |
| T023 Resource manager | PARTIAL | Device/resource classes exist; hardware benchmark acceptance incomplete |
| T024 Regression | PARTIAL | Python/Android build evidence exists; external acceptance suites remain blocked |
| T025 Release gate | BLOCKED | External infrastructure and signed release gates remain open |
| AUD-A01 Canonical task lifecycle | PENDING | Replace free-form task status with validated persisted state machine |
| AUD-A02 Durable task recovery | PENDING | Run a real task through restart and independent verification |
| AUD-A03 Complete agent tool surface | PARTIAL | Provider schemas and specialist identities are filtered to the 10 implemented loop handlers; remaining required handlers and descriptor-level approval/audit enforcement are open |
| AUD-A04 Independent specialist executors | PENDING | Separate developer and verifier provider/process identities |
| AUD-A05 Provider adapter completion | PENDING | Add genuine adapters only after real acceptance |
| AUD-A06 Sandbox host truth | PENDING | Verify namespace/Windows/Termux/fallback isolation on actual hosts |
| AUD-A07 Interactive terminal | PENDING | Complete persistent streaming terminal and recovery |
