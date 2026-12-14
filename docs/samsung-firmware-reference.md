# Samsung Firmware and Galaxy Reference Integration

## Purpose

Mordecai maintains a narrow, evidence-based catalog for Samsung model and firmware identifiers. It is intended for diagnosis and exact-build identification, not for kernel exploitation or bootloader mutation.

## Supported Reference Records

| Model | Build | Android | Kernel | Source class |
|---|---|---|---|---|
| SM-X520 | X520XXSBCZI2 | 16 / One UI 8 | 6.6.102-android15-8-abX520XXSBCZI2-4k | Public repository hardware report |
| SM-G990B | G990BXXSLIZH2 | 16 / One UI 8 | 5.4.289-qgki-32192773-abG990BXXSLIZH2 | Public repository hardware report |

A model or build that is not cataloged is reported as unknown or not cataloged. Missing evidence is never inferred from a Galaxy codename.

## API

- `GET /api/android/samsung/firmware-reference?model=SM-X520&incremental_build=X520XXSBCZI2`

The response includes:

- Exact reference metadata when matched.
- `exploit_payload_integration=false`.
- `modifying_operation_allowed=false`.
- Known limitations and source provenance.

## AndroidHarness MCP

- `mordecai_samsung_firmware_reference`

This tool is read-only and requires bounded `model` and `incremental_build` arguments.

## Root Status

Android root reporting distinguishes:

- `uid0_verified`
- `su_binary_present_unverified`
- `magisk_present_unverified`
- `uidN_not_root`
- `unknown`

A su binary or Magisk directory does not prove uid 0 or bootloader state. Root, bootloader lock, Verified Boot, and OEM unlock remain separate fields.

## Explicit Exclusions

Mordecai does not:

- Download or stage kernel exploit payloads.
- Execute timerfd, GhostLock, Dirty Frag or other exploit chains.
- Reconstruct kernel offsets or symbol layouts.
- Flash firmware or write boot/recovery/vbmeta partitions.
- Unlock or relock the bootloader.
- Open Download Mode, Odin, or an exploit-only shell.
- Bypass SELinux or secure boot.
- Persist root across reboot.

## License Boundary

- Time-My-Galaxy: GPL-2.0-only.
- Samsung Firmware Analyzer: GPL-3.0-or-later.
- Galaxy Tab S10 FE temporal-root repository: Apache-2.0.
- GhostLock SM-G990B: Apache-2.0.
- Awesome Android Root Exploits: no repository license file was found and therefore no code or payload is reused.

The implementation copies no upstream source or payload. It adapts only provenance and diagnostic concepts already consistent with Mordecai's safety model.
