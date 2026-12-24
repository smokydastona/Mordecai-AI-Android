# Mordeflori — Garden Mode for Mordecai OS Raspberry Pi Edition

Operate and maintain a Mini Greenhouse Controller (from `smokydastona/Solar-LORA-Greenhouse-Automation`) on Mordecai OS. This is a first-class garden operating mode for Raspberry Pi 4 and Pi 5.

## What Garden Mode provides

- **Greenhouse control center** — local dashboard and API for monitoring and controlling greenhouse devices
- **MQTT telemetry** — read controller state and environmental data over MQTT
- **Home Assistant support** — optional MQTT discovery and HA integration
- **Hive tasks** — read-only telemetry aggregation across Mordecai devices
- **Firmware management** — staged firmware updates with hash verification and rollback
- **Maintenance services** — health checks, backups, diagnostics, and configuration management

## Greenhouse controller integration

Mordecai Garden Mode integrates with the Mini Greenhouse Controller through its documented local HTTP API:

- `GET /api/state` — full controller JSON state
- `GET /api/control` — control mode and actuator state
- `POST /api/control/mode` — set mode (`AUTO`, `OPEN`, `CLOSED`)
- `POST /api/control/manual` — manual output override
- `POST /api/control/actuator` — per-output actuator command
- `GET /api/settings/climate` — climate threshold profile
- `GET /api/wifi/scan` — nearby Wi-Fi APs

Firmware source and contract live in `smokydastona/Solar-LORA-Greenhouse-Automation`. Mordecai packages only the integration layer, not the C++ firmware itself.

## Safety by default

- All state-changing greenhouse actions require explicit operator confirmation.
- Actuator writes are denied when the controller reports safe mode.
- Device addresses are allowlisted; arbitrary hosts cannot be controlled.
- MQTT credentials and secrets are never exposed through tool results or logs.
- Configuration is backed up before firmware or climate changes.

## Included components

- Raspberry Pi OS Lite or Desktop
- Mordecai runtime with greenhouse provider
- MQTT client support (Mosquitto optional when Pi is broker)
- Greenhouse control center dashboard
- Plugin integration via `mordecai-plugin`
- Maintenance, health-check, backup, and firmware manager services
- Light hive task support for read-only telemetry aggregation

## Configuration

Mode is set in `/etc/mordepi/mode.conf`:

```
MORDECAI_MODE=garden
```

Greenhouse-specific configuration lives in:

```
/etc/mordepi/garden/garden-config.yaml
/opt/mordecai/garden/defaults.env
```

## Default services

- `mordecai-garden.service` — Mordeflori greenhouse control center API
- `mordecai-garden-health.timer` — periodic health checks
- `mordecai-garden-maintenance.timer` — backup and diagnostics
- `mordecai-plugin-bridge.service` — MCP stdio and HTTP servers

## Recommended hardware

- Raspberry Pi 4 or 5 (4 GB / 8 GB RAM recommended)
- Ethernet or Wi-Fi network access to the greenhouse controller
- 16 GB minimum microSD card

## Licensing

Same as the Mordecai project. See the root LICENSE file.
