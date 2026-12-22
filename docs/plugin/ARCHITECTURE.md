# Mordecai Plugin Architecture

**Plugin:** mordecai-plugin
**Display name:** Mordecai Engineering
**Canonical identity:** mordecai-plugin
**MCP protocol:** 2024-11-05
**Transports:** MCP stdio + MCP Streamable HTTP
**Authentication:** bearer-token (MORDECIA_MCP_TOKENS); missing/empty config fails closed at startup; sessions bound to authenticated principals with expiry/revocation validation and token rotation.

---

## 1. High-level architecture

The plugin is a thin integration layer that exposes existing Mordecai services through MCP. It does **not** duplicate Mordecai backend services — it calls them through the authenticated backend contract.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      MCP Client (AndroidHarness / ChatGPT / other)      │
└─────────────────────────────────────────────────────────────────────────┘
                                  │
              ┌───────────────────┴───────────────────┐
              │                                       │
      ┌───────▼─────────┐                   ┌─────────▼──────────┐
      │ MCP stdio       │                   │ MCP Streamable HTTP│
      │ server.py       │                   │ http_server.py     │
      │ (stdlib only)   │                   │ (Starlette+uvicorn)│
      └───────┬─────────┘                   └─────────┬──────────┘
              │                                       │
              └───────────────┬───────────────────────┘
                              ▼
                    ┌─────────────────────┐
                    │  Shared tool registry│
                    │  mcp/registry.py    │
                    │  76 canonical tools  │
                    └──────────────┬──────┘
                                   │
              ┌────────────────────┼────────────────────┐
              │                    │                    │
   ┌──────────▼─────────┐  ┌──────▼───────┐  ┌────────▼────────┐
   │  server.py handlers │  │  auth.py     │  │  http_server.py │
   │  (103 tool entries) │  │  (bearer auth)│ │  (HTTP adapter) │
   └──────────┬─────────┘  └──────┬───────┘  └────────┬────────┘
              │                    │                    │
              └────────────────────┴────────────────────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │   Mordecai backend (FastAPI) │
                    │   /api/* endpoints           │
                    │   + local filesystem checks   │
                    └───────────────────────────────┘
```

---

## 2. Transport-independent shared registry

`mcp/registry.py` defines `ToolEntry` with:

- **name** — canonical MCP tool name
- **aliases** — backward-compatible names (e.g., `device_inventory` → alias `mordecai_device_inventory`)
- **description** — human-readable for tool-selection guidance
- **schema** — JSON Schema input definition with `additionalProperties: false`
- **permissions** — required permission strings
- **risk** — `read`, `low_mutation`, `high_mutation`, `destructive`, `remote_execution`, `device_operation`, `home_automation`
- **approval** — whether explicit host approval is required
- **read_only** — whether the tool performs no state changes
- **host_compatible** — whether the tool works outside AndroidHarness
- **result_contract** — guaranteed envelope fields
- **annotations** — MCP tool annotations (readOnlyHint, destructiveHint, idempotentHint, title, deprecated)
- **personality** — optional personality configuration schema

Both `server.py` (stdio) and `http_server.py` (Streamable HTTP) import from this single registry. No duplicate tool definitions between transports.

---

## 3. MCP stdio transport

`mcp/server.py`:
- Python standard library only — no dependencies to install
- Server identity: `mordecai-plugin`, version `1.0.0`
- Protocol: `2024-11-05`
- Methods: `initialize`, `ping`, `tools/list`, `tools/call`
- 103 tool entries in its `TOOLS` dict (superset of the 76 registered canonical tools)
- Honesty contract: results carry `status` (verified/blocked/error/partial/approval_required/not_run) with verbatim evidence
- Configuration via env: `MORDECAI_BASE_URL` (loopback HTTP or paired HTTPS), `MORDECAI_REPO_DIR`

---

## 4. MCP Streamable HTTP transport

`mcp/http_server.py`:
- Starlette + uvicorn
- Endpoint: `/mcp`
- Default bind: `127.0.0.1:8765`
- Authentication: bearer tokens via `MORDECIA_MCP_TOKENS` env var (JSON map of token_id → {token, scopes, user, expires_at})
- Scopes: `mcp:read`, `mcp:write`, `mcp:execute`, `mcp:device`, `mcp:home`
- Shares the same registry, handlers, authorization, and result contracts as stdio
- No SSE notifications (request/response JSON-RPC only)
- Bounded request/response sizes, timeouts, concurrent request support

---

## 5. Authentication and authorization

`mcp/auth.py`:
- `AuthManager` loads tokens from `MORDECIA_MCP_TOKENS`
- Token validation: SHA-256 hash lookup, revocation check, expiry check
- Scope checking: `has_scope(token, scope)` with `mcp:admin` as super-scope
- Token creation, rotation, and revocation
- Never embeds secrets in the manifest; never returns secrets through tool output

Authorization is enforced at the service boundary — not relying on caller-provided `authorized=true` booleans alone. Tools requiring approval also need `authorized=true` or `confirm=true` in their arguments.

---

## 6. Personality engine

Preserves existing `mordecai` and `morticia` character profiles. Personality is presentation-only — it never changes provider selection, credentials, tool permissions, privacy, or system policy.

Configurable per profile:
- Character, sass, sarcasm, humour, warmth, directness, formality, profanity, profanity intensity, catchphrase frequency, response length, task seriousness, voice expressiveness

Modes: Formal, Soft, Efficient, Diagnostic, Casual, Smartass, Professional, Home Assistant, Coding, Serious, Quiet, Custom

Profanity vocabulary is configurable: individual terms on/off, custom phrases, categories, intensity levels, import/export, reset. Global disable overrides all individual settings. Profanity never alters code, tool arguments, file contents, shell commands, logs, or user input.

Personality tools: `mordecai_personality_get`, `mordecai_personality_list_profiles`, `mordecai_personality_update`, `mordecai_personality_set_mode`, `mordecai_personality_get_vocabulary`, `mordecai_personality_update_vocabulary`, `mordecai_personality_add_term`, `mordecai_personality_remove_term`, `mordecai_personality_reset`.

---

## 7. Home automation

Integrates with the existing Mordecai home automation path:
- Home Assistant REST API (entity listing, scene listing, light toggling, scene activation)
- Philips Hue local CLIP v2 bridge API

Safeguards: explicit enablement, host allowlists, entity/scene allowlists, confirmation for state-changing actions, fail-closed behavior.

Personality responses reflect actual execution results — success or failure is reported truthfully.

---

## 8. Security controls

- Permission enforcement at the service boundary
- Risk classifications: read-only, low-mutation, high-mutation, destructive, remote execution, device operation, home automation
- SSRF protection: `MORDECAI_BASE_URL` restricted to loopback HTTP or explicitly paired HTTPS hosts
- Secret redaction on all responses
- Stop switch integration
- Sandbox and protected paths
- Patch validation and rollback
- Worker authentication and revocation
- Rate limits, request-size limits, session isolation (HTTP transport)
- Prompt injection protection: untrusted content never overrides system policy

---

## 9. Result contract

Every tool result includes:
- `tool` — tool name
- `status` — `verified` | `blocked` | `error` | `partial` | `approval_required` | `not_run`
- `summary` — human-readable summary
- `checked_at` — timestamp
- `evidence` — verbatim evidence from the underlying operation
- `issues` — any issues encountered

Never reports success based solely on a successful HTTP response. `blocked` is never a pass.

---

## 10. Backward compatibility

- Legacy short names (e.g., `device_inventory`, `device_inspect`, `device_capabilities`) are preserved as aliases on canonical `mordecai_*` tools
- Deprecated names are documented via `annotations.deprecated`
- Existing clients using short names continue to work through `by_alias()` resolution
- No existing tool names are casually removed
