# AndroidHarness Mordecai Plugin

## Transport

The plugin uses stdlib MCP over newline-delimited JSON-RPC. Backend access defaults to `http://127.0.0.1:8000`. HTTPS requires exact hosts configured in `MORDECAI_PAIRED_HTTPS_HOSTS`. Per-tool `base_url` arguments are rejected. Redirects are not followed and responses are capped.

## Tool Categories

- Diagnostics: health, config, providers, API surface, policy, logs, repo tests, device, repair plan.
- Engineering tasks: create, run, status, events, pause, resume, cancel, verify.
- Repository: summary, context, impact, search, symbol lookup, test discovery.
- Review: git diff, file changes, patch review, durable file rollback, verification evidence.
- Providers: list, health, capabilities, execution probe with authorization, resource fit.
- Remote: explicit blocked status until pairing and revocation infrastructure exists.

## Verification

`15` unittest cases pass locally, including external URL rejection, redirect blocking, oversized response limits, tool enumeration, and fail-closed remote/sensitive operations.

## Lifecycle

The plugin lifecycle is policy-gated and evidence-based:

- `androidharness-mordecai-plugin/lifecycle-policy.json` defines stable identity `mordecai-diagnostics`, the existing plugin root, accepted manifest/MCP/Python fields and approval controls.
- `scripts/validate_androidharness_plugin.py` validates semantic versioning, manifest/server/release freshness, MCP protocol compatibility, tool registry/schema/dispatch alignment and Python runtime compatibility.
- `scripts/androidharness_plugin_compat.py` reads `androidharness-mordecai-plugin/upstream-compatibility.json` and reports pinned source revision plus explicit live-acceptance status.
- `.github/workflows/androidharness-plugin.yml` runs scheduled/manual validation and uploads lifecycle and changelog/release artifacts.

Live plugin-manager inspect/install acceptance remains `BLOCKED`. No installed plugin is modified by repository scripts or CI, and no approval control is bypassed.

## Installation

AndroidHarness compatibility must be verified against the host's actual MCP discovery and tool invocation. The plugin remains a stdlib-only MCP server; live backend auth remains an external deployment contract.
