# Mordecai Master Execution Checklist

**Source commit:** `e083b0d4003185284d03bfe584a422b49f675123`
**Status baseline:** NOT RELEASE READY

| Task | Status | Definition of done / current evidence |
|---|---|---|
| T001 Repository audit | IMPLEMENTED | Inventory and commit-scoped status created; executable baseline recorded |
| T002 Credential audit | IMPLEMENTED_SOFTWARE | Central encrypted Python store, legacy `.env` migration/removal, status/redaction and Android Keystore unit coverage exist; physical Android and live leak instrumentation remain incomplete |
| T003 Execution isolation | PARTIAL | Sandbox/backend capabilities and unit tests exist; real host isolation acceptance remains incomplete |
| T004 Standard Mode | PARTIAL | Native UI/API exist; full no-Termux/no-PC/provider/coding/recovery acceptance remains |
| T005 Full runtime | BLOCKED | No validated packaged app-managed backend |
| T006 Runtime recovery | BLOCKED | Unit infrastructure exists; real interrupted install/crash/rollback acceptance absent |
| T008-T010 Providers/models | PARTIAL | Contracts/routing/probes exist; real inference absent |
| T011 Coding task engine | IMPLEMENTED_SOFTWARE | Persistent state exists; complete restart/recovery acceptance incomplete |
| T012 Specialists | PARTIAL | Distinct profiles exist; independent execution identities not proven |
| T013 Verification | PARTIAL | Verification/report implementation exists; independent write-denied reviewer evidence absent |
| T014 Repository intelligence | IMPLEMENTED_SOFTWARE | Indexing, context, patch and verification exist; parser coverage still incomplete |
| T015 Terminal/Android tools | PARTIAL | Sessions/API/UI/ADB code exists; interactive PTY and physical device acceptance incomplete |
| T016 Remote workers | BLOCKED | Loopback protocol exists; two real machines/TLS/mTLS absent |
| T017 AndroidHarness | PARTIAL | Manifest/MCP/lifecycle software exists; live plugin-manager acceptance absent |
| T018 Updates | BLOCKED | Updater code/unit tests exist; trusted key, signed assets and PackageInstaller acceptance absent |
| T019-T022 UX | PARTIAL | Compose architecture/theme/navigation/onboarding improved; live guided setup/accessibility matrix incomplete |
| T023 Resource manager | PARTIAL | Device/resource classes exist; hardware benchmark acceptance incomplete |
| T024 Regression | PARTIAL | Python/Android build evidence exists; external acceptance suites remain blocked |
| T025 Release gate | BLOCKED | External infrastructure and signed release gates remain open |
