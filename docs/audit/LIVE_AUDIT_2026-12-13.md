# Live Repository Audit - 2026-12-13

**Starting audit baseline:** `b9cec5cfe0fc334d748bb8869536ddc7189d9b6e`
**Remediation commit:** `18c7807c119c27bdbf7783f9f858d028aebba054`
**Branch:** `main`
**Evidence source:** local source inspection, 299 Python tests, 16 MCP tests, AndroidHarness upstream manifest/plugin documentation, GitHub Actions run state.

## Audit Verdict

NOT RELEASE READY. The repository has substantial implementation, but critical release blockers remain in plugin compatibility, remote worker authentication, execution-backend authority, independent specialist execution, and infrastructure acceptance.

## Findings

| ID | Severity | Status | Evidence |
|---|---|---|---|
| LIVE-001 | CRITICAL | RESOLVED | Manifest now uses AndroidHarness-compatible `name`, `version`, `instructions`, `skills` and namespaced stdio `mcp` fields. |
| LIVE-002 | CRITICAL | PARTIAL | Challenge-response pairing, host approval, task ownership and idempotency are implemented; two-machine TLS/mTLS acceptance remains unavailable. |
| LIVE-003 | CRITICAL | PARTIAL | Backend discovery now selects bubblewrap/nsjail/Windows/Termux/restricted profiles; cross-host backend acceptance remains incomplete. |
| LIVE-004 | HIGH | PARTIAL | Immutable role identities and verifier write denial exist; independent provider/process executors remain incomplete. |
| LIVE-005 | HIGH | PARTIAL | Concrete verification adapters exist for Python, Gradle, JavaScript, Rust, Go and CMake; Android/Java/C/C++ parity and evidence integration remain incomplete. |
| LIVE-006 | HIGH | RESOLVED | Runtime composition caches now expose one reset path that clears settings and runtime/component caches together. |
| LIVE-007 | HIGH | BLOCKED | Two-device TLS, physical-device and independent worker acceptance remain unavailable. |

## Live Evidence

- Full pytest: 305 passed, 1 deprecation warning.
- CI cross-platform defect: repaired the missing-ADB test by isolating SDK/PATH discovery; Ubuntu and Windows no longer assume adb is unavailable based on runner host state.
- MCP unittest: 16 passed.
- Documentation sync: passed.
- Package build: passed.
- Main CI for `18c7807`: run 49307009711 SUCCESS across docs, Android Shell Build, Ubuntu/Windows test matrix and release publication.
- Debug Smoke for `18c7807`: run 49307009424 SUCCESS with preserved debug bundle and diagnostics artifacts.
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
