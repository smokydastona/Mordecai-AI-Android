# Mordecai Release Readiness

**Source baseline:** `2772066` (registry-alignment changes are verified in the working tree, not yet committed)
**Decision:** NOT RELEASE READY

## Gate Summary

| Gate | Status | Evidence |
|---|---|---|
| Backend | PARTIAL | 400 Python tests pass and Android unit/APK build passes; live backend and durable task recovery require acceptance |
| AI | BLOCKED | Provider/adapters/probes exist; real local/free/paid inference and tool-call workflows are not verified |
| Coding | PARTIAL | Registry-derived schemas expose only implemented role-approved loop handlers; patch, snapshot, task and verification software exists, while end-to-end repair and independent review remain incomplete |
| Android | PARTIAL | API 35 emulator and Compose evidence exist; provider setup, accessibility, tablet and older-device evidence remain incomplete |
| Execution | BLOCKED | Sandbox truth exists; real namespace/Job Object isolation and two-machine worker acceptance remain incomplete |
| Production | BLOCKED | No trusted production key, signed assets, real PackageInstaller acceptance or standalone runtime |

## No-Release Conditions

- Do not represent rule-based fallback or provider catalog entries as real inference.
- Do not represent Termux/proot operation as standalone app-managed Full Mode.
- Do not represent unit or compile success as physical-device, sandbox or plugin-manager acceptance.
- Do not represent specialist profiles as independent providers/processes.
- Do not represent signed-updater code as a trusted production release.

## Required Evidence

1. Complete host isolation acceptance for Linux/Windows/Android.
2. Complete durable task lifecycle and restart recovery.
3. Execute real provider and local-model tool-call workflows.
4. Execute multi-file coding, repair, rollback and independent verification.
5. Execute Android and physical-device acceptance.
6. Execute authenticated two-machine TLS/mTLS acceptance.
7. Configure trusted production signing and signed update assets.
8. Run complete regression and documentation synchronization.
