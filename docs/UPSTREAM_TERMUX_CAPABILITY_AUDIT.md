# Upstream Termux and Mobile Capability Audit

**Audit date:** 2026-12-14
**Repository branch:** `main`
**Evidence scope:** shallow current-source snapshots in `C:\Temp\mordecai-upstream-audit`

This audit is evidence-first. It does not copy upstream source, assets or proprietary branding. GPL-AGPL/GPL source is not mechanically incorporated into Mordecai. Reusable patterns are independently implemented under Mordecai's existing licenses and policy.

## Source Snapshots

| Repository | HEAD | License | Source map |
|---|---|---|---|
| `termux/termux-app` | `29e2f153cbc2434c7a448b16125cd800889ccf15` | `LICENSE.md` | PTY, foreground service, terminal view/emulator, session lifecycle, bootstrap, plugins |
| `termux/termux-packages` | `f094b45929e695367c32fc943dbaa94f23e84d8d` | `LICENSE.md` | Android cross-build scripts, package metadata, NDK/toolchain setup, proot/QEMU support, package repository model |
| `termux/termux-api` | `7d907a41dc4812a0177c0afa1afe2263c7bd165c` | GPL-3.0 | Permission-gated Android APIs, socket/intent bridge, battery, location, sensors, notification, SMS, clipboard, camera, USB and TTS surfaces |
| `Hax4us/TermuxBlack` | `c819e03c356a719a1e782b9e4714faae0c33d45b` | GPL-3.0 | Package repository/theme pattern only; hacking package payloads excluded |
| `sabamdarif/termux-desktop` | `717671b456955b05a4edf2164658632acdc31ec4` | GPL-3.0 | Desktop environments, X11/VNC, proot/container, hardware acceleration and app-store patterns |
| `fx1codes/Fx1-white-hacker` | `028b2de29c9b8644bae175d492cb6325cf750bf3` | MIT | Authorization declarations, administrative sessions, signed service identity, replay protection, learning/assessment workflow |
| `kukirin-ui/meridian-releases` | `c7f21149f01b3cdbffb47be2dc939f7ecf9cc79e` | No repository license file | Release signatures/checksums, proof ledger, recipes/sandbox, caretaker and evidence catalog patterns |
| `luojiayiainioooo/my_au_nas` | `6774fd88026907926516e3fc6b4c2694b32624b3` | GPL-3.0 | Rust static hub, TLS, certificate pinning, HMAC replay, DNS/SSRf/zip protections, NAS sync, offline backup, health history |
| `Patrick-9936/rikkahub-agent` | `5ea5e3d78ba00fcd733ec8cc736f9fa0b12cf17d` | AGPL-3.0 | Tool approval, MCP namespacing, URL guards, loopback restrictions, subagents, background jobs, SSH/SFTP, local llama.cpp/LiteRT, sub-agent context |
| `gauchitodev/Arch-Magic` | `81b177a6e5d332e37e81dd68259f473152970769` | MIT + NOTICE | Arch/proot/chroot GPU and desktop architecture; root/kernel/bootloader mutation excluded |

## Safe Adopted Patterns

- Foreground service owns long-running terminal/work/background lifecycle; activity destruction does not terminate service state.
- Terminal sessions have stable IDs, cwd, shell, execution profile, timeout, resize, input/output, exit state and process cancellation.
- Android APIs are permission-bound and feature-specific. Read-only device capabilities are separate from volume, clipboard, vibration, TTS and notification controls.
- Sensitive reads do not expose clipboard content through tool output.
- MCP tools remain namespaced, schema-bounded and approval-gated.
- MCP loopback endpoints are blocked for headless contexts and remote endpoints require HTTPS/allowlist policy.
- Package discovery is architecture-aware and explicitly reports missing versus available binaries.
- Package installation remains blocked until a verified app-managed runtime package repository exists.
- A terminal hardline rejects destructive/root, encoded shell, reboot, mkfs and disk-write patterns before stdin.
- NAS/TLS patterns inform certificate pinning, scoped credentials, replay windows and SHA-256 integrity; no upstream server is copied verbatim.
- Recovery state retains last-known-good runtime/task state and explicit rollback.

## Explicit Exclusions

- TermuxBlack exploit payloads, APK trojans, RAT/honeypot/penetration tooling and offensive package payloads.
- GhostLock, kernel exploits, temporary root, bootloader unlocking, ROM flashing, debloat/root mutation and `/dev` disk mutation.
- Credential, SMS, contact, call-log, vault, notification or clipboard exfiltration outside explicit operator approval.
- Unauthenticated LAN sockets or hidden network command bridges.
- Silent plugin/runtime/package/self-modification or bypass of AndroidHarnss host approval.
- Copying GPL/AGPL/third-party source or proprietary assets into Mordecai without independent implementation and license review.
- Presenting APK build, catalog registration or provider registration as inference, release or package-install evidence.

## Implemented Now

- Typed execution backends and central router.
- App-sandbox process execution and bounded terminal output.
- Real maintained Sora and Termux terminal-view/emulator dependencies.
- Pydantic runtime/terminal/package/device contracts.
- Terminal hardline policy.
- Android battery, network, sensors, audio, vibration, clipboard, TTS and notification capability catalog.
- Architecture-aware package discovery for Git, Python, Node, compilers, build tools, SSH and archives.
- Challenge-response pairings and ownership for remote tasks/terminals.
- Signed release workflow scaffolding and no-fabrication manifest generation.

## Still Blocked

- Native Android CPython/Chaquopy/embedded Linux userland package archive.
- Real package installation in a non-Termux runtime.
- Desktop/X11/Wayland userland.
- Real local inference and model execution.
- Live TLS/mTLS pairing across two physical devices.
- Physical Android/ABI/ROM device matrix.
- AndroidHarnss live plugin-manager installation acceptance.
- Signed production release assets and PackageInstaller acceptance.

## Definition of Done for Termux-Free Parity

A supported unrooted Android device must prove package discovery and installation, PTY process execution, long-running foreground sessions, app-private workspace boundaries, real build/test tools, local inference, Android APIs, SSH/SFTP, desktop or remote desktop, recovery and updates without Termux, root or a separate PC.
