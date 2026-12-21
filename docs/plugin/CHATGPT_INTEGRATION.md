# ChatGPT MCP Integration — mordecai-plugin

This document describes how to connect ChatGPT to the mordecai-plugin
MCP server using the Streamable HTTP transport.

## Supported Transport

- **MCP Streamable HTTP** (2024-11-05) at `/mcp`
- **MCP stdio** (existing, unchanged) at `mcp/server.py`

Both transports share the same tool registry, handlers, authorization,
and result contracts. No duplicate implementation.

## Endpoint

```
POST https://<your-host>/mcp
```

## Authentication

The remote MCP endpoint is never exposed unauthenticated.

### Bearer Token (private deployments)

Configure tokens via the `MORDECIA_MCP_TOKENS` environment variable:

```json
{
  "chatgpt-user-1": {
    "token": "<opaque-bearer-token>",
    "scopes": ["mcp:read", "mcp:write", "mcp:home"],
    "user": "chatgpt-user-1",
    "expires_at": 1798771200
  }
}
```

Send the token in the `Authorization` header:

```
Authorization: Bearer <opaque-bearer-token>
```

### Scopes

| Scope | Meaning |
|-------|---------|
| `mcp:read` | Read-only tools (diagnostics, inventory, status) |
| `mcp:write` | State-changing tools (edits, git, installs) |
| `mcp:execute` | Remote execution (provider probes, builds) |
| `mcp:device` | Device operations (ADB, root, APK install) |
| `mcp:home` | Home automation (lights, scenes) |

Tools requiring explicit approval also need `authorized=true` or
`confirm=true` in their arguments, regardless of scope.

## Private Network Access

### Remote HTTPS Deployment

Run the MCP server on an authenticated remote HTTPS endpoint with
TLS and restricted access. Use appropriate network controls.

### Private Local Deployment (Recommended for Home Use)

Keep Mordecai running on a private machine or home network. Use a
supported Secure MCP Tunnel (or equivalent) when connecting to
ChatGPT. Do not open arbitrary public inbound ports. Do not expose
the entire home network.

A private local stdio server is **not** directly accessible to
ChatGPT web. A tunnel is required.

## Connection Procedure (ChatGPT)

1. Deploy the mordecai-plugin HTTP server:
   ```bash
   cd mordecai-plugin/mcp
   MORDECIA_MCP_TOKENS='{"...": "..."}' python3 http_server.py
   ```

2. Expose it via HTTPS (remote) or a Secure MCP Tunnel (local).

3. In ChatGPT, open Settings > Connections > Custom MCP Connection.

4. Enter the Streamable HTTP endpoint URL.

5. Provide the bearer token.

6. ChatGPT will discover tools via `tools/list` and invoke them via
   `tools/call`.

## Tool Permissions

Tools are classified by risk:

| Risk | Examples | Approval Required |
|------|----------|-------------------|
| read | mordecai_health, device_inventory, home.list_entities | No |
| low_mutation | mordecai_write_file, home.toggle_light | Yes |
| high_mutation | mordecai_git_commit, mordecai_android_apk_install | Yes |
| destructive | mordecai_delete_file | Yes |
| home_automation | home.toggle_light, home.activate_scene | Yes |

High-risk and destructive tools fail closed unless explicitly
authorized.

## Testing Procedure

1. Start the HTTP server locally:
   ```bash
   cd mordecai-plugin/mcp
   python3 http_server.py
   ```

2. Run the self-tests:
   ```bash
   python3 test_http_server.py
   ```

3. Verify MCP initialize, tools/list, and tools/call work against
   `http://127.0.0.1:8765/mcp`.

4. Test with MCP Inspector:
   ```bash
   npx @modelcontextprotocol/inspector
   ```

5. Connect via ChatGPT custom MCP connection (requires
   ChatGPT Plus/Team/Enterprise with custom MCP enabled).

## Known Limitations

- **ChatGPT account/workspace dependent:** Custom MCP connections
  are not available on all ChatGPT plans or regions.
- **ChatGPT mobile:** Custom MCP connections may not be supported
  on mobile clients.
- **No SSE notifications:** The HTTP transport supports request/response
  JSON-RPC but not server-sent events for unsolicited notifications.
- **No universal availability:** Do not assume every ChatGPT user can
  connect to a private MCP endpoint.

## Troubleshooting

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| Connection refused | Server not running | Start `mcp/http_server.py` |
| 401 Unauthorized | Missing or invalid bearer token | Check `Authorization` header |
| 403 Approval required | Tool needs `authorized=true` | Add approval flag to arguments |
| 404 Method not found | Unknown MCP method | Use initialize, tools/list, tools/call, ping |
| tools/list returns empty | Missing `mcp:read` scope | Add scope to token |
| Tool call times out | Backend unreachable or slow | Check `MORDECIA_BASE_URL` and network |

## Installation Instructions

```bash
# From the plugin directory
cd mordecai-plugin/mcp

# Set tokens (JSON mapping token_id -> {token, scopes, user, expires_at})
export MORDECIA_MCP_TOKENS='{"chatgpt": {"token": "sk-...", "scopes": ["mcp:read", "mcp:write"], "user": "chatgpt"}}'

# Start the server
python3 http_server.py

# Server listens on http://127.0.0.1:8765/mcp by default
# Configure host/port with MORDECIA_MCP_HOST and MORDECIA_MCP_PORT
```

## Repository

Plugin directory: `mordecai-plugin/`
Canonical identity: `mordecai-plugin`
Display name: Mordecai Engineering
