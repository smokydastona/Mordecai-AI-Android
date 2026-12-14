# Mordecai Architecture Map

**Source revision:** `178dbe7`
**Status:** ACTIVE AUDIT

## Core Runtime

```text
FastAPI create_app
  -> configuration/credential store
  -> runtime components
  -> StateStore
  -> SafeHttpClient
  -> ProviderRouter/ModelGateway
  -> EngineeringService
  -> AgentLoop/TaskRegistry/Sandbox/Verification
  -> Android/remote/plugin surfaces
```

## Android Communication

```text
MainActivity
  -> MordecaiTheme/Compose navigation
  -> AppViewModel
  -> ShellRepository
  -> ShellBackendClient
  -> localhost Mordecai backend
```

Alternative control paths remain explicit:

- Cloud provider adapter.
- Paired-device HTTP worker.
- Termux command bridge.
- App-managed runtime manager (not real standalone runtime yet).

## Coding Task Flow

```text
Engineering API
  -> TaskRegistry
  -> CodingTask/Workflow
  -> AgentLoop
  -> SandboxRunner
  -> PatchEngine/SnapshotStore
  -> VerificationAdapter
  -> Task evidence/checkpoint
```

## Provider Flow

```text
ProviderRouter
  -> ProviderCatalog
  -> RuleBasedProvider
  -> OpenAICompatibleProvider
  -> ProviderKeyPool
  -> SafeHttpClient
```

Ollama and OpenAI-compatible discovery/probing exist in routing and runtime components. Real local and paid-provider inference remains externally gated.

## Sandbox Truth

- `ExecutionCapabilities` is the only machine-readable isolation truth.
- Bubblewrap and nsjail paths require opt-in and actual host executable discovery.
- Windows and Termux backends are restricted and do not claim filesystem/network isolation.
- Restricted fallback must not be presented as a strong sandbox.

## Durable State

- `TaskRegistry`: versioned JSON checkpoints and event logs.
- `SnapshotStore`: file snapshots and rollback integrity.
- `StateStore`: memory/goals/routines/candidates/tool/audit persistence.
- Android app private preferences and SecureCredentialStore.
- Runtime storage lifecycle and update history.
