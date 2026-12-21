# Mordecai Engineering Plugin — Architecture

**Plugin:** `mordecai-plugin` (Mordecai Engineering)  
**Canonical identity:** `mordecai-plugin`  
**Branch:** `main`  
**Baseline HEAD:** `9cf175fdd3cd0401fa29c99286a83efc86716917`

## 1. Design principle

The plugin is the primary way compatible AI agents interact with Mordecai's existing capabilities. It reuses the existing Mordecai services (coding, repository analysis, provider routing, personality, voice, avatar, home automation, device management, task management, workers) and does not duplicate them. It exposes them through a coherent, secure MCP tool interface.

Personality is presentation-only: it never changes provider selection, credentials, tool permissions, privacy, or system policy.

## 2. Integration surfaces

### 2.1 AndroidHarness integration

- Manifest: `mordecai-plugin/plugin.json` (name, version, description, instructions, skills, MCP stdio server)
- Lifecycle policy: `mordecai-plugin/lifecycle-policy.json` (AndroidHarness-owned manifest policy)
- Skills: `mordecai-plugin/skills/` (diagnostics retained as specialist module)
- MCP server: `mordecai-plugin/mcp/server.py` (stdio, `python3 {plugin:root}/mcp/server.py`)

### 2.2 Generic MCP integration

- Local MCP over stdio, newline-delimited JSON-RPC 2.0
- Protocol `2024-11-05`
- Methods: `initialize`, `ping`, `tools/list`, `tools/call`
- One shared tool registry serves all transports

### 2.3 ChatGPT integration (Phase 3)

- Additional MCP Streamable HTTP transport at `/mcp`
- Same registry, handlers, schemas, authorization, permissions, result contracts, task persistence, audit logging as stdio
- Authentication: bearer token for controlled private deployments; OAuth 2.0/OIDC where required and practical
- Remote HTTPS deployment or private local deployment via secure tunnel; no arbitrary public inbound ports
- Local stdio is NOT directly accessible to ChatGPT web

### 2.4 Existing Mordecai integration

- Reuses `src/mordecai/` runtime: `MordecaiRuntime`, `PolicyEngine`, `ModelGateway`, `ProviderRouter`, `SafeHttpClient`, `StateStore`, `GitService`, `ConversationSessionManager`, `Watchdog`
- Reuses `src/mordecai/engineering/`: coding agent, task registry, tool registry, repo indexing, context engine, patch engine, sandbox, verification, snapshots, specialist orchestration
- Reuses `src/mordecai/avatar.py`, `src/mordecai/voice.py`, `src/mordecai/agent.py`
- Reuses `providers/home_automation.py`, `providers/accessibility.py`
- Reuses `mordecai_core/` provider adapters, registry, policy, quota

## 3. MCP server structure (`mcp/server.py`)

- `SERVER_NAME = "mordecai-plugin"`, `SERVER_VERSION = "1.0.0"`, `PROTOCOL_VERSION = "2024-11-05"`
- `TOOLS`: dict mapping tool name -> `(handler_function, description)`; 103 registered entries at baseline
- `TOOL_DEFINITIONS`: JSON Schema input schemas (`additionalProperties: false`)
- `TOOLS_LIST`: MCP `tools/list` output built from `TOOLS`
- `_envelope(name, status, summary, evidence, issues)`: structured result with `tool`, `status`, `summary`, `timestamp`, `evidence`, `issues`
- `_handle(msg)`: dispatches `initialize`, `ping`, `tools/list`, `tools/call`
- `main()`: reads newline-delimited JSON-RPC from `sys.stdin`, writes responses to `sys.stdout`

### Result statuses

- `verified` — check ran and produced expected evidence
- `blocked` — check could not run (backend unreachable, repo missing, binary missing); never a pass
- `error` — check ran but result unexpected
- `partial`, `approval_required`, `not_run` — added in Phase 2

## 4. Authorization model

- Mutating tools gate on `args.get("authorized") is not True` -> `approval_required`
- Caller-provided `authorized=true` is NOT sufficient proof; enforcement happens at the service boundary
- Home automation state-changing tools require `home_automation_require_confirmation` (server-side)
- Engineering stop/resume require `confirmed=true`
- Git mutations require authorization; no force-push by default

## 5. Personality architecture

- Profiles `mordecai` and `morticia` in `src/mordecai/avatar.py` (`PROFILE_REGISTRY`)
- Selection persisted to `state_dir/avatar-profile.json`
- `active_character_system_prompt()` composes system prompt + character personality_prompt + "presentation only" disclaimer
- Modes: Formal (default), Soft, Efficient, Diagnostic
- Phase 4 extends with configurable sliders (sass, sarcasm, humour, warmth, directness, formality, profanity, intensity, catchphrase frequency, response length, task seriousness, voice expressiveness) and new modes/presets
- Configurable profanity vocabulary controls conversational language only; never tool args, code, file contents, commands, logs, user input, technical quotations

## 6. Home automation architecture

- `providers/home_automation.py`: `HomeAutomationService`, `HomeAssistantAutomationClient`, Philips Hue CLIP v2 client
- Tools: `home.list_entities`, `home.list_scenes`, `home.toggle_light`, `home.activate_scene`
- Disabled unless `MORDECAI_ENABLE_HOME_AUTOMATION=true`; backend mode `home-assistant`/`philips-hue`/`both`
- Host, entity, scene allowlists; `confirmation_policy="always"`, `safe_mode_behavior="deny"`; fails closed when confirmation off
- No webhook subscriptions, no live state sync, no wildcard discovery

## 7. Provider architecture

- `mordecai_core/`: provider registry, discovery, adapters (native Gemini), policy, quota, verification, seed
- Free-only policy where configured; no mandatory paid provider
- States distinguished: registered, configured, reachable, healthy, tested, capable
