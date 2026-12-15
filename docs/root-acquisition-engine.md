# Root Acquisition and Recovery Engine

Mordecai can investigate root and bootloader options without making root a prerequisite for normal operation.

## Implemented

- Evidence-backed device fingerprint fields with source and confidence values.
- Independent discovery modules for manufacturer unlock, fastboot, established root solutions, recovery, firmware, vulnerability intelligence and existing root.
- Explicit discovery result states: verified compatible, likely compatible, possible/unverified, incompatible, unavailable, blocked by device, blocked by missing evidence and not investigated.
- A complete assessment report that preserves unresolved questions and a recovery plan.
- Provenance-backed vulnerability advisory matching across exact model, codename, Android version, kernel prefix and security patch date, with patched/potential/inconclusive/not-applicable classifications that never claim exploitability.
- Individual, expiring root consent records and second confirmation for irreversible operations.
- Typed operation contracts, durable journal state, exact procedure registry, Platform Tools discovery, artifact SHA-256 verification and serial-bound preflight adapters.
- A fail-closed mutating adapter that refuses mutation until a verified, locally authorized and physically enabled procedure exists.
- Hash-chained audit records for consent and blocked-operation decisions.
- Recovery failure classification for bootloops, restore failures, external-host needs and manufacturer service.
- Optional onboarding assessment and a persistent Devices dashboard view.
- Integrated Device Intelligence & Privilege Engineering (DIPE) report combines the device profile, root discovery, vulnerability evidence and optional APK structural analysis.
- Read-only APK inspection reports manifest presence, APKTool metadata, Smali/native/resource counts and evidence provenance from workspace-confined decoded projects.
- Android shell DIPE status is loaded through `/api/android/dipe/report`; compatibility lookups return declared reference profiles only and never infer exact-unit support.

## Fail-Closed Boundaries

Mordecai does not download, stage, reconstruct or execute exploit payloads. It does not expose arbitrary shell or partition-write commands.

Official firmware acquisition and read-only Platform Tools discovery are implemented. Mutating bootloader, partition and firmware procedures remain disabled until a verified exact-device procedure is registered and locally authorized. The operation coordinator rejects unvalidated mutation requests rather than reporting exit status as success.

## Standard Mode

The following remain available without root:

- Coding assistant and repository tools.
- Terminal support where available.
- Source editor.
- Provider integrations.
- Remote workers and paired devices.
- Device diagnostics that do not require elevated access.

## Evidence and Claims

A CVE match is not exploitability. Evidence confidence distinguishes confirmed affected, likely affected, potentially affected, not affected and unknown only from available corroborated evidence. An OEM unlock setting is not proof that unlocking will succeed. Root detection does not prove bootloader state. Exact model, regional variant, build fingerprint, kernel and security patch evidence are required before compatibility claims.

## Physical Validation

No manufacturer/device combination is advertised as universally supported. Each claim requires independently authorized test hardware and post-operation verification.
