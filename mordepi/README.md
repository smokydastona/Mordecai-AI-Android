# Mordeflori

**Mordeflori** is the gardening Raspberry Pi OS edition of Mordecai: a dedicated, flashable Raspberry Pi OS distribution for greenhouse automation — not an Android app
that happens to support Raspberry Pi. This is a first-class Linux distribution built on
Raspberry Pi OS, sharing the same Mordecai core and plugin infrastructure as the mobile
and desktop deployments.

## Three Deployment Targets

| Target | Description |
|--------|-------------|
| Mobile | Mordecai AI assistant on Android |
| Desktop | Mordecai development environment on desktop Linux |
| Raspberry Pi | Dedicated Mordecai Linux distribution |

## Quick Start

1. Download the latest `.img.xz` image from [GitHub Releases](https://github.com/smokydastona/Mordecai-AI-Android/releases)
2. Verify the SHA-256 checksum
3. Flash to microSD card with Raspberry Pi Imager or Balena Etcher
4. Insert into Raspberry Pi and power on
5. Complete first-boot configuration (Wi-Fi, hostname, user, SSH)

## Supported Hardware

| Model | RAM | Status |
|-------|-----|--------|
| Raspberry Pi 5 | 4 GB / 8 GB | Primary |
| Raspberry Pi 4 | 4 GB / 8 GB | Primary |
| Raspberry Pi 3 | 1 GB / 2 GB | Best effort |

## Operating Modes

- **Desktop** — Full graphical Mordecai workstation
- **Headless** — SSH and network operation
- **AI Server** — Host Mordecai for other devices
- **Hive Coordinator** — Coordinate multiple Mordecai devices
- **Development** — Full coding and engineering environment
- **Home Assistant** — Smart-home integration
- **Garden** — Greenhouse control and automation center

## Mordecai AI model family

Mordeflori uses the same model-family contract as Android and desktop deployments:

- `mordecai-lumina` — lightweight phone and Pi conversation/automation
- `mordecai-omnis` — general reasoning and tool orchestration
- `mordecai-caelum` — coding and engineering workloads
- `mordecai-spectrum` — vision and screen analysis
- `mordecai-neuralis` — cloud and distributed workloads

The Hive Coordinator may delegate work to a worker only after checking its
reported RAM, disk, GPU, network, thermal, and acceptance capabilities. A model
being installed or executable is not sufficient for production routing;
production routing requires explicit inference-tested or production-accepted
status. No model weights are embedded in the Mordeflori image by default.

## Project Structure

```
mordepi/
├── build-image/           # Image creation scripts
├── first-boot/            # First-boot configuration
├── modes/                 # Operating mode definitions
├── hardware/              # Hardware detection & compatibility
├── update/                # In-place update & rollback
├── plugin-integration/    # mordecai-plugin bridge
├── recovery/              # Recovery image builder
├── garden/                # Greenhouse integration services
└── docs/                  # Documentation
```

## Requirements

- Raspberry Pi 4 or 5 (recommended)
- microSD card (16 GB minimum)
- Power supply (official Raspberry Pi PSU recommended)
- Ethernet or Wi-Fi for network connectivity

## License

Same as the Mordecai project. See the root LICENSE file.
