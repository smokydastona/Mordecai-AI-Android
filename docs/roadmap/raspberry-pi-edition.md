# MordePi

**Status:** Roadmap — Phase 0 Planning  
**Target:** First-class dedicated Raspberry Pi OS distribution  
**Relationship:** Mobile assistant (Android) + Desktop development environment + Dedicated Linux hardware  
**Core principle:** Not a fork. Shares the same Mordecai core and plugin infrastructure as mobile and desktop deployments.

---

## Vision

Someone should be able to flash a microSD card with a Mordecai Raspberry Pi OS `.img.xz` image, insert it into a Raspberry Pi, power it on, and have a fully working Mordecai computer without manually installing any development environment.

The Pi edition is a first-class product, not an experimental side project. It uses Raspberry Pi OS as its base, packages Mordecai preinstalled and configured, and remains synchronized with the host-independent `mordecai-plugin` architecture.

---

## Scope

Three deployment targets:

| Target | Description |
|--------|-------------|
| Mobile | Mordecai AI assistant on Android |
| Desktop | Mordecai development environment on desktop Linux |
| Raspberry Pi | Dedicated Mordecai Linux distribution on Pi hardware |

---

## Mode Definitions

| Mode | Purpose | UI | Network |
|------|---------|----|---------|
| **Desktop** | Full graphical Mordecai workstation | Graphical desktop + Mordecai assistant overlay | Wi-Fi/Ethernet |
| **Headless** | Operate over SSH and network | Command line only | SSH + network |
| **AI Server** | Host Mordecai for other devices | Minimal/local console | Network-facing API |
| **Hive Coordinator** | Coordinate multiple Mordecai devices | Hive management console | Local network mesh |
| **Development** | Full coding and engineering environment | Desktop + terminal + dev tools | Wi-Fi/Ethernet + USB |
| **Home Assistant** | Integrate smart-home devices and services | Minimal dashboard + automation | Local network + device protocols |

---

## First-Class Product Requirements

1. **Reproducible builds** — GitHub Actions produces identical `.img.xz` images from source
2. **Versioned releases** — Published through GitHub Releases with SHA-256 checksums
3. **First-boot configuration** — Wi-Fi, hostname, user creation, optional SSH
4. **Image validation** — Boot testing and automated hardware compatibility checks
5. **In-place updates** — Updates without destroying user data
6. **Recovery and rollback** — Revert to previous working image state
7. **Plugin architecture sync** — Kept synchronized with `mordecai-plugin`
8. **No paid cloud services** — All local or self-hosted
9. **Hardware feature documentation** — Explicit local vs external provider documentation
10. **Continuous parity (hard requirement)** — Windows, Ubuntu, APK and MordePi build targets
    are always in sync and released together. See [Build Target Parity](#build-target-parity-hard-requirement).

---

## Build Target Parity (Hard Requirement)

**All four build targets must always be in sync and maintain continuous parity:**

| Target | Artifact | Workflow |
|--------|----------|----------|
| **Ubuntu** | Test + validation artifacts | `.github/workflows/ci.yml` (`test` job, `Mordecai_Engineering-Ubuntu`) |
| **Windows** | Test + validation artifacts | `.github/workflows/ci.yml` (`test` job, `Mordecai_Engineering-Windows`) |
| **APK** | `Mordecai_Engineering-<version>.apk` | `.github/workflows/release.yml` |
| **MordePi** | `mordepi-<version>-arm64.img.xz` | `.github/workflows/build-mordepi-image.yml` |

### Requirements

- A single canonical version in [`mordepi/VERSION`](../mordepi/VERSION) governs all targets.
- No target ships a release without the others — a release tag `v<version>` builds **all four**.
- The `parity-check` CI job runs on every push and PR and **fails the build** when any target
  drifts from the others.
- `mordepi/parity_check.sh` is the executable contract. It verifies workflow wiring, the six
  MordePi modes, shared-core (no-fork) packaging and script syntax.

### Enforcement

```bash
# Run locally before pushing
./mordepi/parity_check.sh
```

The `parity-check` job `needs: [mordepi, android-shell, test]` and fails the entire CI pipeline
when parity is broken. Windows, Ubuntu, APK and MordePi stay synchronized by construction.

---

## Release Artifacts

| Artifact | Description |
|----------|-------------|
| `mordepi-<version>-<arch>.img.xz` | Compressed flashable disk image |
| `mordepi-<version>-sha256.txt` | SHA-256 checksums |
| `mordepi-<version>-manifest.json` | Release manifest with hardware support matrix |
| `mordepi-<version>-recovery.img.xz` | Recovery/rollback image |

---

## Build Pipeline

```
Source code → Image build (GitHub Actions) → Signed image → GitHub Release → User flash → First-boot config → Running MordePi
```

The build uses a Raspberry Pi OS chroot, installs Mordecai from the same source as mobile/desktop, configures all modes, and compresses the result as `.img.xz`.

---

## Implementation Phases

### Phase 0 — Foundation (current)

- [ ] Roadmap and architecture documentation
- [ ] Build system scaffolding (image creation scripts)
- [ ] First-boot configuration framework
- [ ] Hardware detection module
- [ ] Mode configuration templates

### Phase 1 — Image Build and CI

- [ ] GitHub Actions workflow for reproducible `.img.xz` builds
- [ ] SHA-256 checksum generation
- [ ] Release manifest generation
- [ ] Image validation and boot testing

### Phase 2 — Modes and Configuration

- [ ] Desktop mode (full graphical environment)
- [ ] Headless mode (SSH-only)
- [ ] AI Server mode (network-facing Mordecai host)
- [ ] Hive Coordinator mode (multi-device coordination)
- [ ] Development mode (full coding environment)
- [ ] Home Assistant mode (smart-home integration)

### Phase 3 — Updates and Recovery

- [ ] In-place update system (preserving user data)
- [ ] Recovery image and rollback mechanism
- [ ] Automatic update checking
- [ ] Delta updates where possible

### Phase 4 — Ecosystem Integration

- [ ] mordecai-plugin synchronization
- [ ] Shared identity across mobile/desktop/Pi
- [ ] Hive Infrastructure coordination
- [ ] Cross-platform plugin protocol

### Phase 5 — Release

- [ ] First public release (Pi 5 + Pi 4)
- [ ] Pi 3 support added
- [ ] Future Pi hardware compatibility layer
- [ ] Documentation of local vs external AI features

---

## File Layout (Planned)

```
mordepi/
├── build-image.sh              # Main image creation script
├── first-boot/                 # First-boot configuration system
│   ├── setup-wifi.sh
│   ├── setup-hostname.sh
│   ├── setup-user.sh
│   ├── setup-ssh.sh
│   └── config.yaml             # First-boot configuration schema
├── modes/                      # Operating mode definitions
│   ├── desktop/
│   ├── headless/
│   ├── ai-server/
│   ├── hive-coordinator/
│   ├── development/
│   └── home-assistant/
├── hardware/                   # Hardware detection and compatibility
│   ├── detect.py               # Pi model detection
│   ├── compatibility.yaml      # Hardware support matrix
│   └── configure.sh            # Hardware-specific configuration
├── update/                     # In-place update and rollback
│   ├── update.sh
│   ├── rollback.sh
│   └── verify.sh
├── mordecai-core/              # Symlink to shared Mordecai core
├── plugin-integration/         # mordecai-plugin bridge
│   └── plugin-bridge.sh
├── recovery/                   # Recovery image builder
│   └── build-recovery.sh
├── .github/workflows/
│   └── build-pi-image.yml      # Reproducible CI build
└── docs/
    ├── hardware-support.md     # Local vs external AI documentation
    └── first-boot-guide.md     # User-facing first-boot guide
```

---

## Key Architectural Decisions

1. **Based on Raspberry Pi OS** — Uses official Raspberry Pi OS as the base, not a custom Linux distribution
2. **Shares Mordecai core** — The same `mordecai-core` Python package used by mobile and desktop
3. **mordecai-plugin integration** — The Pi edition uses the same plugin protocol and infrastructure
4. **No forking** — MordePi OS is a distribution packaging of Mordecai, not a separate application
5. **No paid cloud services** — All AI routing uses local models or user-configured external providers

---

## Hardware Support Matrix

| Device | RAM | Status | Notes |
|--------|-----|--------|-------|
| Raspberry Pi 5 | 4 GB / 8 GB | Primary target | Full feature set |
| Raspberry Pi 4 | 4 GB / 8 GB | Primary target | Full feature set |
| Raspberry Pi 3 | 1 GB / 2 GB | Best effort | Limited AI model support |
| Future Pi hardware | TBD | Compatibility layer | Auto-detection and adaptation |

---

## Documentation Requirements

- `docs/hardware-support.md` — Which hardware features and AI models work locally vs through external providers
- `docs/first-boot-guide.md` — Step-by-step first-boot configuration
- `docs/update-guide.md` — How to update and rollback
- `docs/plugin-integration.md` — How plugins work on Pi OS edition

---

## Success Criteria

- [ ] `.img.xz` image flashes and boots on Pi 5 (4 GB/8 GB) and Pi 4 (4 GB/8 GB)
- [ ] First-boot configuration completes without manual intervention
- [ ] All six modes are configurable and switchable
- [ ] mordecai-plugin loads and executes on Pi OS
- [ ] In-place update preserves user data and configuration
- [ ] Recovery image can roll back to previous version
- [ ] GitHub Actions produces reproducible images
- [ ] SHA-256 checksums published with every release
- [ ] No paid cloud service required for basic operation
