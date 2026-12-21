# Mordecai Engineering — AndroidHarness Plugin

**Canonical identity:** `mordecai-plugin`  
**Display name:** Mordecai Engineering  
**Version:** 1.0.0  
**MCP protocol:** 2024-11-05  
**Transport:** MCP over stdio (Python standard library only)

A universal engineering integration between **AndroidHarness** and **Mordecai**
(`ai.mordecai.shell` + FastAPI backend). It exposes the host-independent
Mordecai engineering core through MCP so compatible AI agents can perform real
engineering work: repository intelligence, coding operations, patch application,
verification, APK engineering, toolchain management, Android device lab, task
management, and specialist orchestration.

The read-only **diagnostics** capability is retained as a specialist module
(`skills/mordecai-diagnostics/`). Every check reports
`verified` / `blocked` / `error` with verbatim evidence; `blocked` is never
presented as passed.

## What it exposes

An MCP server (`mcp/server.py`, stdio, no dependencies to install) with **103
registered tools** across these categories:

| Category | Examples |
|----------|----------|
| Diagnostics | `mordecai_health`, `mordecai_config`, `mordecai_providers`, `mordecai_api_surface`, `mordecai_policy`, `mordecai_logs`, `mordecai_repo_tests`, `mordecai_repair_plan`, CVE lookup, root assessment |
| Device engineering | Device inventory, inspection, capabilities, bootloader, root status, health, eligibility, compatibility, operation plan/approve/status, root permissions, backup, recovery, connection |
| Coding & repository | Repo summary/context/impact/search/symbol/test-discovery/blast-radius, stop switch, file read/write/delete/rename, diff/patch/review/apply/rollback, verification evidence |
| Git | Status, branches, history, commit, push (mutations require authorization) |
| Android & APK | Environment, project detect, Gradle build/test, ADB devices, APK inspect/decode/rebuild/inspect-project/signing-verify/install/launch/logcat, Apktool search, Smali method context |
| Security & research | Samsung firmware references, CVE lookup, vulnerability assessment, root assessment, platform tools, root procedures, artifact verification, resource leases, browser target authorization |
| Providers & models | Provider list/health/capabilities, execution probe, model resource-fit, measured models |
| Plugin & workers | Skills catalog, plugin runtime, archive install, remote workers, pairing, status, submit/cancel/revoke task |

Mutating operations (file writes, Git writes, device operations, provider
execution probes, plugin archive installs, remote worker mutations) require
`authorized=true` and are gated server-side. A caller-supplied
`authorized=true` boolean is not sufficient proof of authorization.

## Backend dependencies

Most tools call the Mordecai backend (`MORDECAI_BASE_URL`, default
`http://127.0.0.1:8000`). When the backend is unreachable those tools return
`blocked` — never a fabricated pass. Local checks (toolchain detection, device
inventory via adb/getprop, repository checks) run without the backend.

Required external tooling is detected honestly (Apktool, JADX, AAPT2, smali,
baksmali, apksigner, zipalign, Gradle, Kotlin, etc.); missing tooling is
reported as missing, never guessed.

## Authorization

- Home automation (`home.toggle_light`, `home.activate_scene`) is disabled
  unless `MORDECAI_ENABLE_HOME_AUTOMATION=true`, requires explicit host/entity/
  scene allowlists, and requires `MORDECAI_HOME_AUTOMATION_REQUIRE_CONFIRMATION=true`.
- State-changing home automation and device operations fail closed without
  confirmation.
- No Home Assistant token, GitHub token, provider key, or administrative secret
  is ever embedded in the plugin manifest or returned through tool output.

## Integration surfaces

### AndroidHarness

Preserved plugin bundle: `plugin.json`, `instructions.md`, `skills/`,
`mcp/server.py`. Validated by
`scripts/validate_androidharness_plugin.py` (manifest semver/freshness, MCP
protocol, tool-schema/registry dispatch, Python runtime, release metadata,
blocked/approval states). Live AndroidHarness plugin-manager acceptance is
`BLOCKED` until inspect/install evidence exists.

### Generic MCP

The stdio server implements `initialize`, `ping`, `tools/list`, `tools/call`
over newline-delimited JSON-RPC 2.0 and works with any MCP-compatible client
without AndroidHarness.

### ChatGPT

A separate **MCP Streamable HTTP** remote transport (`/mcp`) is available for
ChatGPT-compatible custom MCP connections when the user's account and workspace
permit it. It shares the tool registry, handlers, schemas, authorization, and
result contracts with the stdio server. It is authenticated (bearer token for
controlled private deployments; OAuth 2.0/OIDC where required and practical)
and must not be exposed as an unauthenticated public endpoint. A local stdio
server is not directly accessible to ChatGPT web; use a supported secure tunnel
for private local deployment.

See `docs/plugin/CHATGPT_INTEGRATION.md` for setup, authentication, tunnel
guidance, tool permissions, and limitations. ChatGPT account/workspace-dependent
features are marked accordingly; universal availability is not promised.

## Personality

Mordecai and Morticia remain independent character profiles (presentation
only; they never change providers, credentials, tool permissions, privacy, or
system policy). Personality configuration — sass, sarcasm, humour, warmth,
directness, formality, profanity, intensity, catchphrase frequency, response
length, task seriousness, voice expressiveness — persists per profile and is
exposed through authorized plugin tools. Configurable profanity controls
conversational language only and never alters tool arguments, code, file
contents, shell commands, logs, user input, or technical quotations.

See `docs/plugin/PERSONALITY_ENGINE.md` and
`docs/plugin/PROFANITY_CONFIGURATION.md`.

## Home automation

Policy-gated Home Assistant REST API and Philips Hue local CLIP v2 bridge API
support: list allowlisted entities and scenes, toggle allowlisted lights,
activate allowlisted scenes. No auto-discovery, no live state sync, no wildcard
control. Personality responses reflect the actual verified action result.

See `docs/plugin/HOME_ASSISTANT_PERSONALITY.md`.

## Known limitations

- No Streamable HTTP transport in this baseline (added separately; see
  CHATGPT_INTEGRATION.md).
- No webhook subscriptions or live home automation state sync.
- No CLI entry point; MCP stdio is the transport.
- No original source recovery from decompiled APKs.
- Provider registration does not imply successful inference.
- Live AndroidHarness acceptance is BLOCKED without install evidence.

## Layout

```
plugin.json             plugin manifest (skills + MCP stdio server)
instructions.md         agent instructions
lifecycle-policy.json   AndroidHarness-owned manifest lifecycle policy
README.md               this file
CHANGELOG.md            phase changelog
release-metadata.json   release metadata (sourceRevision = current HEAD)
upstream-compatibility.md pinned upstream compatibility record
mcp/server.py           MCP stdio server (103 tools)
mcp/test_server.py      stdio self-tests against a stub backend
skills/                 skill bundles (diagnostics retained as specialist module)
```

## Self-test

```bash
cd mcp && python3 -m unittest test_server -v
```

The tests spawn the real server over stdio JSON-RPC against a stub Mordecai
backend and a closed port, proving both the `verified` paths (including secret
redaction and policy-probe interpretation) and the `blocked` paths.

```bash
python scripts/validate_androidharness_plugin.py
python scripts/androidharness_plugin_compat.py --json
```

## Install (AndroidHarness)

Install from this source (owner/repo `smokydastona/Mordecai-AI-Android`,
plugin root = this directory) via the Plugins page / `app_plugins`
inspect→install flow, or point the MCP client at `mcp/server.py` directly
with `python3`.
