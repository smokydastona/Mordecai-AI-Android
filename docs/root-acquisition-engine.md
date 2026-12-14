# Root Acquisition and Recovery Engine

Mordecai can investigate root and bootloader options without making root a prerequisite for normal operation.

## Implemented

- Evidence-backed device fingerprint fields with source and confidence values.
- Independent discovery modules for manufacturer unlock, fastboot, established root solutions, recovery, firmware, vulnerability intelligence and existing root.
- Explicit discovery result states: verified compatible, likely compatible, possible/unverified, incompatible, unavailable, blocked by device, blocked by missing evidence and not investigated.
- A complete assessment report that preserves unresolved questions and a recovery plan.
- Individual, expiring root consent records and second confirmation for irreversible operations.
- A fail-closed operation coordinator that refuses mutation until a verified local mutation backend exists.
- Hash-chained audit records for consent and blocked-operation decisions.
- Recovery failure classification for bootloops, restore failures, external-host needs and manufacturer service.
- Optional onboarding assessment and a persistent Devices dashboard view.

## Fail-Closed Boundaries

Mordecai does not download, stage, reconstruct or execute exploit payloads. It does not unlock bootloaders, flash firmware or partitions, erase userdata or change Verified Boot configuration.

The operation coordinator currently returns `BLOCKED` for every mutation request. The result is intentional until a verified, documented, exact-device procedure and signed artifact pipeline exist.

## Standard Mode

The following remain available without root:

- Coding assistant and repository tools.
- Terminal support where available.
- Source editor.
- Provider integrations.
- Remote workers and paired devices.
- Device diagnostics that do not require elevated access.

## Evidence and Claims

A CVE match is not exploitability. An OEM unlock setting is not proof that unlocking will succeed. Root detection does not prove bootloader state. Exact model, regional variant, build fingerprint, kernel and security patch evidence are required before compatibility claims.

## Physical Validation

No manufacturer/device combination is advertised as universally supported. Each claim requires independently authorized test hardware and post-operation verification.
