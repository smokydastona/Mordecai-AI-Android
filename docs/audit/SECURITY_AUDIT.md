# Master Security Audit

## Verified Controls

- Workspace read/write confinement and symlink checks exist.
- MCP backend URLs are restricted to loopback or explicitly paired HTTPS hosts.
- MCP redirects are blocked and response reads are bounded.
- Secret-looking environment variables are filtered or redacted.
- Coding writes, commands, paid providers, and Android control require explicit flags or policy gates.

## Confirmed Security Gaps

- `use_namespace_isolation=True` may execute through argv allowlist only when bubblewrap is missing.
- Remote worker transport is not implemented.
- Snapshot rollback does not verify external modifications by SHA-256 before every restore.
- MCP dispatch does not enforce a per-tool server-side schema.
- Repo/task APIs expose mutations through backend routes that need stronger authentication than loopback-only trust.

## Required Prevention

- Fail closed on declared isolation profiles.
- Mutually authenticated worker identity and revocation.
- Immutable snapshot records and hash-checked rollback.
- Individual MCP schemas and permission scopes.
- Cross-platform sandbox, redirect, replay, and path-traversal tests.
