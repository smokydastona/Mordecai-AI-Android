# Samsung Reference Repositories

## Reuse Boundary

Mordecai uses only read-only diagnostic concepts, exact-build metadata, user-visible status design, and license-safe device catalogs from this repository set. It does not import, stage, download or execute exploit payloads, Odin packages, firmware images, root binaries, kernel modules, AT-command mutation sequences, system-property mutation scripts or microphone gain patches.

| Repository | License | Reusable concept | Excluded operations |
|---|---|---|---|
| ElXreno/cscctl | MIT | CSC read/list, dry-run diagnostics, AT-command protocol warnings | Sending protected AT sequences, CSC mutation, reboot |
| fahadalijaved/OneOS | Apache-2.0 | Read-only probe/report and compatibility evidence | Guest replacement, root shell, framework patching, screen-lock removal, data deletion |
| lab-ok/galaxy-optimization-advanced-tool | GPL-3.0 | Device diagnostics, transparent recommendations, per-app cleanup boundaries | Secure-settings mutation, Shizuku shell, app disable, GOS/Doze/reset behavior |
| MahanYTT/UniRoot-Next | MIT | Exact-build profile and device compatibility reporting | DirtyFrag, CVE payload, KernelSU patching, boot persistence, root execution |
| MasterTeniment/otg-flasher-v4 | MIT | USB/OTG capability checks and firmware slot/PIT display concepts | Odin/fastboot flashing, partition writes, ADB/Fastboot mutation |
| d3elusionn/J2-Core-Optimizer | No repository license file found | Device facts, battery/storage/SoC diagnostics and unknown-data labeling | Secure-settings changes, process termination, file deletion, CPU changes |
| d3elusionn/Galaxy-Optimizer | No repository license file found | Universal hardware snapshot, profile results and user-confirmed settings | RAM termination, secure setting writes, cache deletion |
| Egor09390/samsung-mic-boost-root | No repository license file found | Read-only microphone capability/route diagnosis | ALSA gain writes, XML mount patches, root sugrants |
| bjendaik/DexAdvanced | No repository license file found in the referenced checkout | UID-2000/Shizuku capability reporting, display/DeX diagnostics, rollback and recovery design | Privileged display, phone-screen, input, S Pen and charging mutations |
| combeng6th/DirtyInit | No repository license file found | Exploit-risk and root-status provenance only | DirtyFrag/DirtyInit payload, init namespace execution, OverlayFS, SELinux transition or root CLI |
| GanishaMGN/a50s-root | MIT for repository scripts/docs; third-party binaries remain separately licensed | SM-A507FN/A507FNXXS7DWD1 exact-build reporting and recovery warnings | Bootloader unlock, Odin flashing, recovery Magisk, initramfs patching, GSI installation or ROM ZIP flashing |

## Executable Lookup

The Unlock Intelligence module exposes `privileged_surface_reference_for(repository)` and the Samsung firmware fingerprint parser includes `privileged_surface_reference` and `privileged_surface_status` fields. The `/api/android/samsung/firmware-reference` endpoint accepts an optional `repository` value; AndroidHarness MCP accepts the same repository filter. These lookups return license, UID mode, diagnostics and excluded-operation metadata only.

## Safe Integration

- Exact model/build reference records are informational and can be unknown or unverified.
- Root status, bootloader state, Knox state, and Verified Boot remain separate fields.
- Optimizers return recommendations and observed state only.
- CSC operations require a separate, explicit, device-backed mutation flow and may never execute silently.
- OTG status reports connected device/HID/storage capabilities; it never flashes firmware from a reference repository.
- Microphone status reports route/device availability; it never elevates gain or patches mixer XML.
- DeX/Shizuku references may inform explicit UID-2000 status and reversible-setting UX; they do not grant shell or input control in Mordecai.
- A50s exact-build matches are informational and require an independent recovery/backup check before any separate operator-authorized workflow.
- DirtyInit and any comparable init/kernel exploit remain unimplemented; exploit payloads, CLI binaries and filesystem overlays are never staged or executed.

## Rejected Integration

No payload binary, ELF image, C exploit source, kernel module, shell root helper, flashing protocol implementation, CSC write sequence or mic gain patch is copied into Mordecai.
