# Desktop Mode — Mordecai OS Raspberry Pi Edition

Full graphical Mordecai workstation with desktop environment, Mordecai assistant overlay,
terminal, coding environment, and all development tools.

## Included Components

- Raspberry Pi OS Desktop (LXDE or XFCE)
- Mordecai desktop assistant UI
- Mordecai terminal and coding environment
- Python, Git, SSH, essential development tools
- Android development toolchain (optional)
- MCP server and plugin infrastructure
- Full desktop productivity applications

## Default User Experience

On boot, the user sees the Mordecai desktop with:
- Mordecai assistant accessible from the panel
- Terminal and code editor available
- System settings accessible via desktop menu
- All Mordecai services running locally

## Configuration

Mode is set in `/etc/mordecai-pi/mode.conf`:
```
MORDECAI_MODE=desktop
```
