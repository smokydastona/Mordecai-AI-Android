# First-Boot Guide — Mordeflori Raspberry Pi OS Edition

## Overview

On first boot, Mordecai OS Raspberry Pi Edition runs a first-boot configuration system that
sets up Wi-Fi, hostname, user account, and optional SSH. After first boot completes, the
system will not reconfigure unless you trigger it manually.

## Before First Boot

1. Flash the `.img.xz` image to a microSD card using Raspberry Pi Imager or Balena Etcher
2. Insert the microSD card into your Raspberry Pi
3. Connect power

## During First Boot

The first-boot service runs automatically. It:

1. **Sets the hostname** (default: `mordepi`)
2. **Configures Wi-Fi** (if SSID/password provided in `config.yaml`)
3. **Creates a user account** (default: `mordecai`)
4. **Optionally enables SSH** (disabled by default for security)
5. **Configures Mordecai** for the selected operating mode

## Configuration File

Edit `/etc/mordepi/first-boot/config.yaml` before first boot to customize:

```yaml
hostname: "mordepi"
wifi_ssid: "your-network"
wifi_password: "[redacted]"
username: "mordecai"
enable_ssh: false
mordecai_mode: "garden"
```

## After First Boot

Once first boot completes:

- The pending flag is removed (`/etc/mordepi/first-boot/pending`)
- Mordecai service starts automatically
- You can log in with the created user account
- Mordecai is accessible via desktop, CLI, or HTTP API (port 8765)

## Reconfiguring First Boot

To run first-boot configuration again:

```bash
sudo touch /etc/mordepi/first-boot/pending
sudo systemctl start mordepi-first-boot.service
sudo reboot
```

## Operating Modes

The current mode is stored in `/etc/mordepi/mode.conf`:

```
MORDECAI_MODE=desktop
```

Available modes:
- **desktop** — Full graphical workstation
- **headless** — SSH and network only
- **ai-server** — Host Mordecai for other devices
- **hive-coordinator** — Coordinate multiple Mordecai devices
- **development** — Full coding environment
- **home-assistant** — Smart-home integration
- **garden** — Greenhouse control and automation center
