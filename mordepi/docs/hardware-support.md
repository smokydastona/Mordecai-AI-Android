# Hardware Support — Mordeflori Raspberry Pi OS Edition

This document explains exactly which hardware features and AI models work locally versus
through external providers on each supported Raspberry Pi model.

## Supported Hardware

| Model | RAM | Status | Local AI | External Providers | Recommended Modes |
|-------|-----|--------|----------|-------------------|-------------------|
| Raspberry Pi 5 | 4 GB / 8 GB | Primary | Full | Optional (cloud LLMs, remote MCP) | All modes |
| Raspberry Pi 4 | 4 GB / 8 GB | Primary | Full | Optional (cloud LLMs, remote MCP) | All modes |
| Raspberry Pi 3 | 1 GB / 2 GB | Best effort | Limited (small models only) | Required for large models | Headless, AI Server, Home Assistant, Garden |

## Local AI Capabilities

### Raspberry Pi 5 (4 GB / 8 GB)
- **Ollama**: Fully supported
- **Local models**: Small, medium, and large model sizes supported
- **Local inference**: All Mordecai AI features can run locally
- **External providers**: Optional — can route to cloud LLMs or remote MCP servers

### Raspberry Pi 4 (4 GB / 8 GB)
- **Ollama**: Fully supported
- **Local models**: Small and medium model sizes supported
- **Local inference**: Most Mordecai AI features run locally
- **External providers**: Optional — for large models or cloud features

### Raspberry Pi 3 (1 GB / 2 GB)
- **Ollama**: Limited — small models only
- **Local models**: Small model sizes only
- **Local inference**: Limited — headless mode recommended
- **External providers**: Required for large language models and complex AI tasks

## Hardware Features by Model

| Feature | Pi 5 | Pi 4 | Pi 3 |
|---------|------|------|------|
| GPIO | Supported | Supported | Supported |
| I2C | Supported | Supported | Supported |
| SPI | Supported | Supported | Supported |
| USB | Supported | Supported | Supported |
| Bluetooth | Supported | Supported | Supported |
| Wi-Fi | Supported | Supported | Supported |
| Ethernet | Supported | Supported | Supported |
| Camera (CSI-2) | Supported | Supported | Supported |
| Display (HDMI/DSI) | Supported | Supported | Supported |

## External Provider Requirements

The following features require external providers (paid or free):
- Large language models on Pi 3
- Cloud-based LLM inference (any model)
- Remote MCP server connections
- Cloud sync and backup (optional)

No paid cloud services are required for basic Mordecai operation on Pi 4 or Pi 5.

## Future Hardware

Future Raspberry Pi hardware is supported through a maintainable compatibility layer.
The hardware detection system reads `/proc/device-tree/model` and automatically
configures the system for unknown Pi models with conservative defaults.
