# Headless Mode — Mordecai OS Raspberry Pi Edition

Operate Mordecai over SSH and network without a graphical desktop.

## Included Components

- Raspberry Pi OS Lite (no desktop)
- Mordecai headless assistant (CLI + API)
- SSH server enabled
- Python, Git, SSH, essential development tools
- MCP server and plugin infrastructure
- Mordecai HTTP API on localhost:8765

## Default User Experience

On boot, the system starts Mordecai in headless mode. Users connect via SSH:
```
ssh mordecai@<pi-ip-address>
```

Mordecai is accessible via:
- CLI: `mordecai-cli` or `python3 /opt/mordecai/core/main.py --cli`
- HTTP API: `http://localhost:8765`

## Configuration

Mode is set in `/etc/mordecai-pi/mode.conf`:
```
MORDECAI_MODE=headless
```
