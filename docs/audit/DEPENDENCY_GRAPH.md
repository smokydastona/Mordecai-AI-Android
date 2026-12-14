# Mordecai Dependency Graph

## Canonical Runtime Path

```mermaid
graph TD
    API[FastAPI main.py] --> RT[MordecaiRuntime]
    API --> SW[SafeHttpClient]
    RT --> ORCH[AgentOrchestrator]
    RT --> STORE[StateStore]
    RT --> POLICY[PolicyEngine]
    RT --> PROVIDER[ProviderRouter]
    ORCH --> CHAT[ConversationSessionManager]
    ORCH --> GATEWAY[ModelGateway]
    RT --> ENGINE[EngineeringService]
    ENGINE --> TASKS[TaskRegistry]
    ENGINE --> LOOP[CodingAgentLoop]
    LOOP --> SANDBOX[SandboxRunner]
    LOOP --> REPO[RepoIndex]
    ENGINE --> VERIFY[VerificationService]
```

## Key Couplings

- `src/mordecai/main.py` owns route composition and currently calls `get_runtime_components()` and `build_runtime()` through shared bootstrap helpers.
- `MordecaiRuntime.chat()` and `AgentOrchestrator.chat()` share a chat signature but session storage is not session-aware.
- `EngineeringService` depends on `TaskRegistry`, `CodingAgentLoop`, `RepoIndex`, `SandboxRunner`, and verification commands.
- `TaskRegistry` owns task checkpoints but not durable file snapshots or provider/tool evidence schemas.
- AndroidHarness MCP calls Mordecai HTTP endpoints and also executes local repository commands; local command execution and remote backend transport are currently coupled in the server process.
- CI depends on docs sync, Android SDK/JDK setup, Python package install/build, pytest, and the rolling APK release job.
