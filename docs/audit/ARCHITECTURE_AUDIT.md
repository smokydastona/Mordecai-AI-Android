# Architecture Audit

## Existing Runtime

- FastAPI routes compose through `MordecaiRuntime`, `AgentOrchestrator`, `StateStore`, provider routing and engineering services.
- `CodingAgentLoop` is the bounded tool execution layer.
- `EngineeringService` owns task creation, execution and verification orchestration.
- `TaskRegistry` owns JSON checkpoints and event history.
- `RepoIndex` owns repository intelligence; `ContextEngine` now reads the real index API.
- AndroidHarness communicates through stdlib MCP and HTTP APIs.

## Current Architectural Risks

- Execution isolation policy and backend implementation are separate.
- Remote worker client transport and backend pairing are disconnected.
- Snapshot original state and applied state are not a single immutable storage service.
- MCP schema, runtime tool registry and engineering tool registry are separate contracts.
- Specialist roles share a workflow loop without independent execution identities.
- Task deadline state is invocation-local rather than process-persistent.

## Required Convergence

- Canonical execution backend interface.
- Canonical tool contract generated into API/MCP manifests.
- Canonical task repository with persistent metadata and corruption health.
- Canonical snapshot store.
- Independent specialist execution context.
- Authenticated remote worker protocol.
