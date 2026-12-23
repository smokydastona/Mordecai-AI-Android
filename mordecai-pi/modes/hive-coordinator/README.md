# Hive Coordinator Mode — Mordecai OS Raspberry Pi Edition

Coordinate multiple Mordecai devices in a local hive infrastructure. Shared workloads,
distributed engineering, and cross-device task orchestration.

## Included Components

- Raspberry Pi OS (Desktop or Lite)
- Mordecai Hive Coordinator service
- Device discovery and networking
- Shared task queue and workload distribution
- Cross-device plugin synchronization
- Hive status dashboard

## Default User Experience

The Pi acts as the Hive Coordinator, discovering other Mordecai devices on the
local network and coordinating tasks between them.

## Configuration

Mode is set in `/etc/mordecai-pi/mode.conf`:
```
MORDECAI_MODE=hive-coordinator
```
