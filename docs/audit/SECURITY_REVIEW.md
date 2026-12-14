# Mordecai Security Review

**Source revision:** `178dbe7`
**Status:** ACTIVE REVIEW

## Protected Boundaries

- Self-improvement only stages changes in protected/sandboxed candidates.
- Core policy paths are protected from autonomous modification.
- Android control remains allowlist-based and opt-in.
- Direct UI input and checkout flows are blocked for arbitrary Android automation.
- Outbound network requests use allowlist, commerce and personal-data controls.
- Engineering writes and commands require task/global permission intersections.
- Browser targets require origin/file authorization.
- APKtool operations remain workspace-confined.
- Root mutation operations remain fail-closed and destructive operations are not authorized by models.

## Credential Findings

- Pydantic secret fields use `repr=False`.
- Android provider secrets use Android Keystore AES-GCM where the production path is available.
- Backend secrets now use the centralized Fernet credential store.
- Legacy plaintext `.env` secret keys are stripped during settings initialization.
- Provider API keys are not inserted into Android heredoc source; the start path uses an encoded ephemeral environment value.

### Remaining Credential Acceptance

- Process restart and key migration across real devices are not fully proven.
- Live secret leakage must be tested across logs, exceptions and API representations.
- Key revocation/rollback and process-death recovery require targeted acceptance.
- Android physical Keystore behavior requires instrumentation tests on a real/emulated Android runtime.

## Remote Worker Security

- Challenge-response pairing, bearer scopes, nonce replay prevention and revoke are implemented.
- TLS/mTLS options exist but have no real two-machine acceptance evidence.
- Loopback tests must not be treated as remote-worker production readiness.

## Sandbox Security

- Restricted fallback reports no filesystem/network/process/resource isolation.
- Agent and verification tool calls must remain deny-by-default outside granted permissions.
- Host namespace isolation and Windows process-tree/resource controls require real host evidence.
- Output limits and cancellation exist, but strong disk quotas and kernel isolation remain backend-dependent.
