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

## Nuclear Standalone Target Dependencies

```mermaid
graph TD
    UI[Native Android UI] --> VM[ViewModels and Repositories]
    VM --> SEC[Keystore credential repository]
    VM --> UPDATE[Signed update manager]
    VM --> RUNTIME[Managed runtime supervisor]
    RUNTIME --> PACK[Versioned backend package]
    RUNTIME --> PY[Android-compatible Python bridge]
    PACK --> API[Existing FastAPI contracts]
    API --> ENGINE[EngineeringService]
    API --> PROVIDER[Provider and model routing]
    RUNTIME --> DATA[App-private data/models/history]
    UPDATE --> PM[Android PackageInstaller]
    UPDATE --> MF[Signed release manifest]
```

P0-01 secure credentials precedes P0-02 runtime decisions. P0-02 runtime packaging precedes P0-03 provisioning and app onboarding. Signed updater depends on stable package/runtime compatibility metadata. Compose migration consumes the existing API rather than replacing the engineering engine. Two-machine worker and physical-device evidence remain external validation dependencies.

## Key Couplings

- `src/mordecai/main.py` owns route composition and currently calls `get_runtime_components()` and `build_runtime()` through shared bootstrap helpers.
- `MordecaiRuntime.chat()` and `AgentOrchestrator.chat()` share a chat signature but session storage is not session-aware.
- `EngineeringService` depends on `TaskRegistry`, `CodingAgentLoop`, `RepoIndex`, `SandboxRunner`, and verification commands.
- `TaskRegistry` owns task checkpoints but not durable file snapshots or provider/tool evidence schemas.
- AndroidHarness MCP calls Mordecai HTTP endpoints and also executes local repository commands; local command execution and remote backend transport are currently coupled in the server process.
- CI depends on docs sync, Android SDK/JDK setup, Python package install/build, pytest, and the rolling APK release job.
