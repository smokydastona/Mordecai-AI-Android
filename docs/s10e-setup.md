# Galaxy S10e Setup

This document defines the target baseline for the S10e device that hosts Mordecai in its advanced-device role. For the generic multi-phone Phase 1 install flow, use `docs/phase1-install.md`.

## Device Goals

- Stable daily-driver Android base
- Recoverable root path
- Reliable Termux and proot environment
- Minimal background noise from unwanted OEM or carrier software

## Recommended Baseline

1. Start from a clean, supportable ROM path.
2. Enable developer options and USB debugging.
3. Validate ADB connectivity from a trusted host machine.
4. Install Termux and confirm package updates complete cleanly.
5. Prepare the Linux sandbox used by Mordecai.

## ROM And Root Notes

- Mordecai must remain fully usable in Mode A without root.
- The optional root assessment is non-destructive and reports module coverage, evidence, compatibility, unresolved questions and recovery needs before any user choice.
- Individual consent expires and irreversible operations require a second explicit confirmation. The current operation coordinator is fail-closed and does not execute unlock, flash or exploit operations.
- Before any privileged workflow, Mordecai inventories existing UID-0/root binaries, Magisk/KernelSU, Shizuku/wireless ADB, the exact-model official OEM unlock route, vendor recovery/fastboot options and corroborated public research.
- The inventory is research-only. Exploit payload download, staging, reconstruction or execution is prohibited, and flashing, bootloader unlocking or partition/data mutation requires a separate explicit user-approved destructive-operation flow.
- Every cataloged route is presented through an acknowledgment dialog with irreversible risks and mutation status. Cancellation or missing confirmation stops before any privileged action.
- Root status, bootloader lock state and official unlock eligibility are separate fields and must not be inferred from one another.
- Prefer a debloated, maintainable Android build over a feature-heavy one.
- Only enable root if Android control or deeper automation requires it.
- Keep a known-good recovery path before enabling experimental automation.

## Base Environment

- Termux installed and updated
- Python available inside the sandbox
- Git available inside the sandbox
- Enough persistent storage for model caches, logs, and candidate workspaces

## Repo Entry Points

- `android/` contains phone-specific setup notes and future helper scripts.
- `scripts/proot-setup.sh` is the canonical public bootstrap entry point for the portable Termux backend.
- `scripts/start.sh` is the canonical service launcher for Phase 1.
- `sandbox/proot-setup.sh` remains a compatibility wrapper for older sandbox references.