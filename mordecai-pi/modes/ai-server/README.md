# AI Server Mode — Mordecai OS Raspberry Pi Edition

Host Mordecai AI for other devices on the network. Optimized for local model inference
and serving Mordecai capabilities to remote clients.

## Included Components

- Raspberry Pi OS Lite or Desktop (user choice)
- Mordecai AI Server with local model support
- Ollama for local LLM inference
- MCP server for tool/plugin exposure
- Network-facing Mordecai API
- Model management and downloading tools

## Default User Experience

Mordecai AI Server listens on the network and serves:
- Mordecai API: `http://<pi-ip-address>:8765`
- MCP stdio and HTTP endpoints
- Local model serving via Ollama

## Configuration

Mode is set in `/etc/mordecai-pi/mode.conf`:
```
MORDECAI_MODE=ai-server
```
