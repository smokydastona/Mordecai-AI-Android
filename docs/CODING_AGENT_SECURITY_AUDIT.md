# Coding-Agent Security Audit

## Verified Controls

- Workspace-confinement path checks in agent and rollback operations.
- File write opt-in remains configuration-gated.
- Binary file modification is rejected.
- MCP loopback-only HTTP default and explicit paired-HTTPS allowlist.
- Embedded URL credentials are rejected.
- MCP redirects are blocked and responses are capped at 1 MiB.
- Provider execution requires explicit authorization and paid usage remains opt-in.
- Corrupt checkpoints are quarantined and reported structurally.
- Verification requires executed pytest evidence.

## Remaining Risks

- Namespace isolation availability and execution backend remain distinct; status must not be represented as stronger than actual argv allowlisting.
- Remote worker endpoints do not exist and must not be exposed on a network listener.
- MCP task tools depend on backend authentication that is still a development contract, not a completed remote pairing protocol.
- AndroidHarness local repository commands execute in the plugin process and must remain bounded by host permissions.

## Validation

- External URL, redirect, oversized response tests passed.
- Session isolation and store/API tests passed.
- Verification pass/fail tests passed.
- Restart rollback tests passed.
