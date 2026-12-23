# Mordecai Repository Inventory

This document records the tracked file inventory for the Mordecai repository as of commit `cd98156` (CI `49635339678` and Debug Smoke `49635341313`). It serves as the authoritative source for file counts, distribution by type, and key structural elements. All counts are derived from the current source tree and are subject to change with repository evolution.

## File Distribution by Type

| Type | Count | Description |
|------|-------|-------------|
| Python (.py) | 163 | Core implementation modules, including engine, providers, and utilities |
| Kotlin (.kt) | 103 | Android shell and UI components |
| Markdown (.md) | 103 | Documentation files, including audit reports, design documents, and guides |
| Python test modules | 49 | Pytest test files organized by functionality |
| Android JVM test files | 9 | Robolectric and instrumentation tests for Android components |
| Compose destinations | 17 | Navigation destinations in the Android Compose shell |
| Other files | 32 | Configuration files, scripts, and miscellaneous assets |

## Key Structural Elements

### Main Application Modules
- `android-shell/` - Native Android app shell with Compose UI and lifecycle management
- `mordecai_core/` - Logical core of the AI runtime with API definitions and provider contracts
- `src/mordecai/` - Packaged implementation of the Mordecai runtime

### Core Implementation Submodules
- `src/mordecai/agent.py` - Main agent loop and task execution engine
- `src/mordecai/android_control.py` - Android device control hooks and permissions
- `src/mordecai/config.py` - Configuration management and settings
- `src/mordecai/dashboard.py` - Dashboard interface and status display
- `src/mordecai/git_tools.py` - Git integration for backups and status
- `src/mordecai/main.py` - Application entry point and orchestration
- `src/mordecai/models.py` - Model management and registry
- `src/mordecai/policy.py` - Policy engine and safety enforcement
- `src/mordecai/providers.py` - Provider management and tool registration
- `src/mordecai/proxy.py` - Network proxy and outbound filtering
- `src/mordecai/self_improvement.py` - Self-improvement and code modification workflow
- `src/mordecai/store.py` - Persistent storage management
- `src/mordecai/voice.py` - Voice processing and synthesis
- `src/mordecai/watchdog.py` - System monitoring and health checks

### Android Shell Components
- `android-shell/src/main/java/ai/mordecai/shell/` - Shell application implementation
- `android-shell/src/main/java/ai/mordecai/shell/backend/` - Backend services and API endpoints
- `android-shell/src/main/java/ai/mordecai/shell/ui/` - UI components and Compose destinations
- `android-shell/src/main/java/ai/mordecai/shell/runtime/` - Runtime management and installation
- `android-shell/src/main/java/ai/mordecai/shell/terminal/` - Terminal session management

### Scripts and Utilities
- `scripts/proot-setup.sh` - Proot-distro setup for portable Mode A deployment
- `scripts/first_boot.sh` - First boot verification and setup
- `scripts/start.sh` - Backend startup and smoke check
- `scripts/stop.sh` - Backend shutdown and cleanup
- `scripts/update.sh` - Update management and release operations

### Documentation
- `docs/architecture.md` - High-level architectural overview
- `docs/android_setup.md` - Android device setup instructions
- `docs/android-shell.md` - Android shell build and deployment guide
- `docs/debugging-guide.md` - Debugging procedures and common issues
- `docs/home_automation.md` - Home automation configuration and usage
- `docs/phase1-contract.md` - Phase 1 contract and requirements
- `docs/phase1-install.md` - Phase 1 installation instructions
- `docs/modeA-vs-modeB.md` - Mode A and Mode B operational differences
- `docs/persona.md` - Assistant persona definitions
- `docs/mordecai_persona.md` - Detailed persona documentation

## Tracked File Inventory

The repository contains **404 tracked files** across the following categories:

- **163 Python files** (.py) - Core implementation modules
- **103 Kotlin files** (.kt) - Android shell and UI components  
- **103 Markdown files** (.md) - Documentation and guides
- **49 Python test modules** - Pytest test files
- **9 Android JVM test files** - Robolectric and instrumentation tests
- **17 Compose destinations** - Navigation destinations in the Android shell
- **32 Other files** - Configuration, scripts, and miscellaneous assets

## Runtime Architecture Snapshot

The runtime architecture is source-anchored with the following key components:

- **Execution Engine**: `src/mordecai/agent.py` and `src/mordecai/engineering/agent_loop.py`
- **Provider System**: `src/mordecai/providers.py` with registry-backed tool descriptors
- **Sandbox System**: `src/mordecai/engineering/sandbox.py` with argv-allowlisted execution
- **API Layer**: `docs/transformation/RUNTIME_ARCHITECTURE.md` documents the complete request/response flow
- **Evidence Tracking**: All execution and verification events are recorded with task-linked timestamps and executor identity

The inventory is updated through automated analysis tools and manual verification. All file counts and distribution metrics are derived from the current source tree without heuristic estimation.
