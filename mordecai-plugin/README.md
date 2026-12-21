# Mordecai Engineering — AndroidHarness Plugin

A universal engineering integration between **AndroidHarness** and **Mordecai** (`ai.mordecai.shell` + FastAPI backend). It exposes the host-independent Mordecai engineering core (repository intelligence, coding operations, patch application, verification, APK engineering, toolchain management, Android device lab, task management, specialist orchestration, configurable personality, and home automation) through MCP.

**Canonical identity:** `mordecai-plugin`
**Display name:** Mordecai Engineering
**Version:** 2.0.0
**MCP protocol:** 2024-11-05
**Transports:** MCP stdio + MCP Streamable HTTP

---

## What it exposes

The plugin maintains one **shared, transport-independent tool registry** (`mcp/registry.py`) with **76 registered canonical tools** (plus backward-compatible aliases for legacy short names such as `device_inventory`, `device_inspect`, `device_capabilities`). The same registry serves both the stdio MCP server (`mcp/server.py`, Python standard library only) and the Streamable HTTP MCP server (`mcp/http_server.py`).

### Capability categories

| Category | Tools | Description |
|----------|-------|-------------|
| Diagnostics | 7 | Health, config, providers, API surface, policy audits, logs, repository tests — all read-only with verified/blocked/error results |
| Device engineering | 20 | Inventory, inspect, capabilities, bootloader, root status, health, eligibility, compatibility, method research, operation plan/approve/status, root permissions, backup, recovery, connections |
| Home automation | 4 | `home.list_entities`, `home.list_scenes`, `home.toggle_light`, `home.activate_scene` — policy-gated, allowlisted, confirmation-required |
| Android / APK | 4 | ADB devices, APK install, app launch, logcat (via backend) |
| Engineering tasks | 8 | Create, run, status, events, pause, resume, cancel, verify persistent engineering tasks |
| Repository intelligence | 7 | Summary, context, impact, search, symbol lookup, test discovery, blast radius |
| Personality | 9 | Get/list/update/set_mode/get_vocabulary/update_vocabulary/add_term/remove_term/reset — Mordecai & Morticia profiles |
| Providers & models | 6 | List, health, capabilities, execution probe, model resource fit, measured models |
| Plugin & runtime | 3 | Skills catalog, plugin runtime, plugin archive install |
| Remote workers | 6 | Workers, pair, status, submit task, cancel task, revoke |
| Other | 2 | Repair plan, toolchain detect |

Every tool result carries a structured envelope: `status` (verified/blocked/error/partial/approval_required/not_run), tool name, summary, timestamp, evidence, and issues. `blocked` is never reported as success.

### Honesty contract

- `verified` is emitted only when the underlying check actually ran and produced expected evidence.
- `blocked` (backend unreachable, repo missing, binary absent, authorization denied) is never presented as a pass.
- Provider/model registration is reported exactly as served and is **never** claimed as proof that inference works.
- Home automation state changes require explicit confirmation where configured; personality never conceals failures.
- Secrets are never embedded in the manifest and never returned through tool output.

---

## Transports

### 1. MCP stdio (AndroidHarness + generic MCP clients)

Launched by AndroidHarness through `plugin.json` or directly:

```bash
python3 mordecai-plugin/mcp/server.py
```

Protocol: MCP over stdio, newline-delimited JSON-RPC 2.0. Methods: `initialize`, `ping`, `tools/list`, `tools/call`.

### 2. MCP Streamable HTTP (ChatGPT + remote clients)

```bash
cd mordecai-plugin/mcp
export MORDECIA_MCP_TOKENS='{"chatgpt": {"token": "...", "scopes": ["mcp:read", "mcp:write"], "user": "chatgpt"}}'
python3 http_server.py
```

Server listens on `http://127.0.0.1:8765/mcp` by default (configurable via `MORDECIA_MCP_HOST` / `MORDECIA_MCP_PORT`).

The remote endpoint requires bearer-token authentication (configured via `MORDECIA_MCP_TOKENS` environment variable). It is **never** exposed unauthenticated.

For private local deployments, use a supported secure MCP tunnel rather than opening arbitrary public inbound ports. ChatGPT web cannot directly access a local stdio server.

---

## Personality engine

The plugin includes a configurable personality engine with two independent character profiles:

- **Mordecai** — gruff but warm, quick-witted, skeptical, practical, dryly humorous
- **Morticia** — sharp-witted, observant, confident, sarcastic, direct, protective

Personality is configurable per profile:
- Character, sass, sarcasm, humour, warmth, directness, formality, profanity, profanity intensity, catchphrase frequency, response length, task seriousness, voice expressiveness

Modes: Formal, Soft, Efficient, Diagnostic, Casual, Smartass, Professional, Home Assistant, Coding, Serious, Quiet, Custom

Profanity is a real configurable vocabulary system — individual words and phrases can be toggled, custom entries added/removed, global disable supported. Profanity never alters code, tool arguments, file contents, or technical data.

Personality tools: `mordecai_personality_get`, `mordecai_personality_list_profiles`, `mordecai_personality_update`, `mordecai_personality_set_mode`, `mordecai_personality_get_vocabulary`, `mordecai_personality_update_vocabulary`, `mordecai_personality_add_term`, `mordecai_personality_remove_term`, `mordecai_personality_reset`.

Personality is presentation only — it never changes provider selection, credentials, tool permissions, privacy, or system policy.

---

## Home automation

Integrates with the existing Mordecai home automation path:

- **Home Assistant REST API** — entity listing, scene listing, light toggling, scene activation
- **Philips Hue local CLIP v2 bridge API** — light control, scenes

Safeguards: explicit enablement, host allowlists, entity/scene allowlists, outbound proxy, policy enforcement, explicit confirmation for state-changing actions, fail-closed behavior.

No webhook subscriptions, no live state synchronization, no unrestricted device discovery.

Personality responses reflect actual execution results — success or failure.

---

## Configuration

| Env var | Default | Meaning |
|---------|---------|---------|
| `MORDECAI_BASE_URL` | `http://127.0.0.1:8000` | Mordecai backend base URL (loopback HTTP or paired HTTPS only) |
| `MORDECAI_REPO_DIR` | auto-detect | Mordecai checkout for repo/device checks |
| `MORDECIA_MCP_TOKENS` | unset | JSON map of token_id → {token, scopes, user, expires_at} for HTTP transport auth |
| `MORDECIA_MCP_HOST` | `127.0.0.1` | HTTP transport bind host |
| `MORDECIA_MCP_PORT` | `8765` | HTTP transport bind port |
| `MORDECAI_PAIRED_HTTPS_HOSTS` | unset | Comma-separated paired HTTPS hosts |

---

## Lifecycle and compatibility

The repository has a repository-owned lifecycle policy at `lifecycle-policy.json`. `scripts/validate_androidharness_plugin.py` validates manifest semver/freshness, MCP protocol and tool-schema/registry dispatch, Python runtime compatibility, release metadata and explicit blocked/approval states. The `.github/workflows/androidharness-plugin.yml` workflow runs it on a weekly schedule and by manual dispatch.

The pinned source and upstream compatibility record is `upstream-compatibility.json`. It records `BLOCKED` until live AndroidHarness plugin-manager inspect/install evidence exists.

```bash
python scripts/validate_androidharness_plugin.py
python scripts/androidharness_plugin_compat.py --json
```

---

## Install (AndroidHarness)

Install from this source (owner/repo `smokydastona/Mordecai-AI-Android`, plugin root = `mordecai-plugin/`) via the Plugins page / `app_plugins` inspect→install flow, or point the MCP client at `mcp/server.py` directly with `python3`.

---

## Self-test

```bash
cd mcp && python3 -m unittest test_server -v
cd mcp && python3 -m unittest test_http_server -v
```

The stdio tests spawn the real server over stdio JSON-RPC against a stub Mordecai backend. The HTTP tests exercise the Streamable HTTP transport, authentication, tool listing, and tool calls.

---

## Layout

```
mordecai-plugin/
├── plugin.json                       plugin manifest (skills + MCP stdio + HTTP transports)
├── instructions.md                   agent instructions
├── CHANGELOG.md                      lifecycle changelog
├── release-metadata.json             release metadata (source revision, status, acceptance)
├── upstream-compatibility.json       upstream compatibility record (BLOCKED pending live evidence)
├── lifecycle-policy.json             repository-owned lifecycle policy
├── README.md                         this file
├── skills/mordecai-diagnostics/      SKILL.md — diagnostic workflow & honesty rules
├── mcp/
│   ├── server.py                     MCP stdio server (stdlib only, 103 tool entries)
│   ├── http_server.py                MCP Streamable HTTP server (shares registry)
│   ├── auth.py                       bearer-token auth with scopes, rotation, revocation
│   ├── registry.py                   shared authoritative tool registry (76 canonical tools)
│   ├── test_server.py                stdio self-tests
│   └── test_http_server.py           HTTP transport self-tests
```

---

## Known limitations

- **Live AndroidHarness acceptance:** `BLOCKED` — requires live plugin-manager inspect/install evidence.
- **ChatGPT availability:** Custom MCP connections depend on ChatGPT plan, region, and client (web/desktop/mobile). Not universally available.
- **Home automation:** No webhook subscriptions, no live state sync, no unrestricted discovery. Entity/scene allowlists are enforced.
- **APK engineering:** Decoding and rebuilding supported when tooling (apktool, aapt2, apksigner, zipalign) is available. Missing tooling is reported honestly. No original source recovery from decompiled APKs.
- **Personality:** Preserves existing Mordecai/Morticia profiles; does not create a competing personality system.
