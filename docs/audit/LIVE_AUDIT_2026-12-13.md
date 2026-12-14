# Live Repository Audit - 2026-12-13

**Authoritative baseline:** `b9cec5cfe0fc334d748bb8869536ddc7189d9b6e`
**Branch:** `main`
**Evidence source:** local source inspection, 299 Python tests, 16 MCP tests, AndroidHarness upstream manifest/plugin documentation, GitHub Actions run state.

## Audit Verdict

NOT RELEASE READY. The repository has substantial implementation, but critical release blockers remain in plugin compatibility, remote worker authentication, execution-backend authority, independent specialist execution, and infrastructure acceptance.

## Findings

| ID | Severity | Status | Evidence |
|---|---|---|---|
| LIVE-001 | CRITICAL | RESOLVED | `androidharness-mordecai-plugin/plugin.json` contains unsupported `format` and incorrect MCP/skills shape for the current AndroidHarness plugin schema. |
| LIVE-002 | CRITICAL | PARTIAL | Remote worker pairing still uses an automatically approving callback and a bearer secret, without challenge-response identity or mTLS. |
| LIVE-003 | CRITICAL | PARTIAL | `sandbox.py` reports a protocol abstraction but executes one fallback implementation and only wraps bubblewrap directly. |
| LIVE-004 | HIGH | PARTIAL | Specialist roles are descriptions and role toolsets, not independent model/provider execution identities. |
| LIVE-005 | HIGH | PARTIAL | Project-aware verification is not uniformly adapter-based for Android, JS/TS, Rust, Go and C/C++. |
| LIVE-006 | HIGH | RESOLVED | Canonical runtime cache reset is split across bootstrap and core runtime caches. |
| LIVE-007 | HIGH | BLOCKED | Two-device TLS, physical-device and independent worker acceptance remain unavailable. |

## Live Evidence

- Full pytest: 299 passed, 1 deprecation warning.
- MCP unittest: 16 passed.
- Documentation sync: passed.
- Package build: passed.
- Android SDK is unavailable on the local workstation.
- Current worktree has only `.vscode/` untracked.

## Plugin Compatibility Findings

The actual AndroidHarness plugin schema requires a root `plugin.json` with:

- `name`
- `version`
- optional `description`, `author`, `homepage`
- `instructions`, `skills`, `hooks`, or `mcp`
- `entry` required when hooks exist
- unknown fields rejected

The current manifest must be rewritten to this format and validated against the upstream schema.

## Immediate Priority

1. Repair plugin manifest and MCP server naming.
2. Replace remote-worker auto-approval and add cryptographic challenge/pairing state.
3. Split execution backends and make strict isolation fail closed.
4. Implement independent specialist execution identities and evidence provenance.
5. Complete project adapters and Android lifecycle tools.
