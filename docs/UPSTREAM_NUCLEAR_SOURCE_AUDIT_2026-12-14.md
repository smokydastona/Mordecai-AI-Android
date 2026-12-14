# Upstream Nuclear Source Audit

Date: 2026-12-14

This audit inventoried and read source from eleven upstream repositories. It does not vend upstream root payloads, bootloader bypass implementations, firmware mutation scripts or exploit binaries into Mordecai.

## Repository Evidence

| Repository | HEAD | License | Result |
|---|---|---|---|
| `Taku-OS/taku-os` | `a53742f8b624f72a8a830ed13bbbf2215771a0c3` | Apache-2.0 | Capability facade, task broker, virtual-display and memory patterns reviewed |
| `MlgmXyysd/Xiaomi-HyperOS-BootLoader-Bypass` | `d339462672f4a8b51a0d922bc0b423f74201b309` | No license found | Status tracker/read-only reference only; bypass payload excluded |
| `Mangi-11/Eta` | `0fbbd4b0b1a3559815bbc3f2cb830db529775e95` | GPL-3.0 | ROM adapters, native assistant and shared runtime concepts reviewed |
| `maruos/maruos` | `239a42844548f766a360f5088241af705341fc98` | Apache-2.0 / NOTICE | Desktop/windowing concepts reviewed |
| `1hakr/AnExplorer` | `e856926de57c4e403b8678bf3b289ac618065648` | GPL-3.0 | SAF and storage-provider concepts independently implemented; source not copied |
| `JingOS-team/JingOS` | `98f394db390e00e8cc572eded6aee8fa030876f4` | Mixed license/components | Convergent desktop concepts reviewed only |
| `svga/SVGAPlayer-iOS` | `2e469f1c90c66a54dc41f421c1fd80453aabf37d` | Apache-2.0 | Rendering lifecycle concepts reviewed |
| `fahadalijaved/OneOS` | `02627f8e9f9349a10803b4ac0a454b841071aec4` | Apache-2.0 / NOTICE | Integrity, symlink, isolation and compatibility concepts reviewed |
| `osudroid/osu-droid` | `577ccee3420b6ce6d65a71bbeb90b16607f2ad3f` | Apache-2.0 with bundled licenses | Rendering, scheduling and resource lifecycle concepts reviewed |
| `Hakky54/ayza` | `d509f5c43bab766dbb3bb1bfce7590b1f8942670` | Apache-2.0 | TLS/mTLS trust concepts confirmed against existing implementation |
| `Giton22/kyllene` | `2beabc9a568522809ad646cb47fa3ae7497556a2` | MIT | Approval, task state and archive/session concepts reviewed |

## Adopted Safe Patterns

- SAF/open-document/create-document file access with no raw storage permission.
- Explicit capability catalog entries for user-selected storage operations.
- Versioned capability and tool manifests retained as the authority for Android and backend capabilities.
- Persistent task and session lifecycle states with pause, resume, cancel and verification events.
- Certificate fingerprint pinning and optional mTLS client certificates retained for remote workers.
- Recovery and compatibility matrices tied to exact device/build evidence.
- Independent, bounded integrity and symlink validation for workspace and update operations.

## Rejected or Excluded Patterns

- Bootloader bypass payloads and hidden privilege escalation.
- Arbitrary downloaded scripts or unknown binaries.
- Partition, boot, firmware, recovery or userdata mutation.
- GPL source copying without a source-review decision; this audit did not copy GPL implementation into Mordecai.
- Hidden persistence, covert startup, accessibility abuse or unapproved network exposure.
- Universal Android/device support claims.

## Physical Evidence Boundary

Source audit and Android compilation do not prove physical-device parity or repair success. SAF behavior, fastboot, recovery, package installation and remote pairing require authorized test-hardware acceptance.
