# Dependency Graph

**Source snapshot:** `9f51a0b66b417aaaa2c69800b2e39c96bf99b099`
**Graph type:** Manually checked component relationships; not a generated,
complete import graph.

## Runtime component graph

```mermaid
flowchart TD
    AndroidUI["Android Compose UI"] --> ShellClient["ShellBackendClient"]
    ShellClient -->|"HTTP / JSON on configured base URL"| FastAPI["FastAPI: mordecai.main"]
    AndroidUI -->|"local Android terminal/editor components"| AndroidLocal["App-private Android surfaces"]

    FastAPI --> Components["mordecai_core.runtime RuntimeComponents"]
    Components --> Runtime["MordecaiRuntime / ModelGateway"]
    Components --> Store["StateStore: JSON files"]
    Components --> Proxy["SafeHttpClient / proxy / policy"]
    Components --> Engineering["Engineering services"]
    FastAPI --> Lifecycle["RuntimeLifecycle"]
    FastAPI --> Terminal["TerminalService"]
    FastAPI --> Device["Device pairing and worker services"]

    Runtime --> Router["ProviderRouter"]
    Router --> ProviderContracts["Provider contracts and adapters"]
    Router --> Proxy
    Router --> Store

    Engineering --> AgentLoop["CodingAgentLoop"]
    Engineering --> TaskRegistry["TaskRegistry / task checkpoints"]
    AgentLoop --> ToolRegistry["Tool registry and effective permissions"]
    AgentLoop --> RepoIndex["RepoIndex / context assembly"]
    AgentLoop --> Snapshots["Snapshots / rollback"]
    AgentLoop --> Verification["Verification adapters and records"]

    Plugin["AndroidHarness MCP diagnostics plugin"] -->|"read-only diagnostics API"| FastAPI
```

The arrows represent source-supported composition or protocol calls, not
guaranteed deployment or live connectivity. The Android base URL and service
availability are configuration/runtime conditions.

## Package and build relationships

| Source | Depends on | Evidence and interpretation |
|---|---|---|
| `android-shell` | FastAPI contract over HTTP/JSON | `ShellBackendClient` calls `/health`, `/api/status`, `/api/chat`, and other `/api` endpoints. It is not a Python package dependency. |
| `src/mordecai/main.py` | `mordecai_core.runtime`, application services, contracts | `create_app()` constructs runtime components and attaches lifecycle, terminal, model, voice, planner, device, and engineering services. |
| `mordecai_core/runtime.py` | `src/mordecai` services and top-level `providers` | It composes the runtime from application modules and provider implementations. The `mordecai_core` name therefore does not imply a dependency-free inner core. |
| `src/mordecai` | `mordecai_core` contracts/registry and other top-level packages | API and engineering modules use core runtime contracts, the tool registry, proxy, provider, voice, and persistence code. |
| `providers` | Core and application provider contracts | Provider adapters are consumed through the runtime routing layer; catalog/discovery alone is not proof of working inference. |
| `androidharness-mordecai-plugin` | Backend diagnostics surface | Separate MCP process; its lifecycle checks do not install the plugin or grant host approval. |
| `tests` | Python runtime and service packages | 49 tracked Python test modules. |
| `android-shell/src/test` | Android app and JVM test libraries | Seven JVM test files; CI does not currently run their test task. |
| `android-shell/src/androidTest` | Installed Android app/device | One instrumentation test file; current CI does not run device instrumentation. |

There is a **package-level two-way dependency** between `src/mordecai` and
`mordecai_core`: the application imports core contracts/runtime, while
`mordecai_core/runtime.py` imports application services to assemble the runtime.
This is an architectural layering concern, not evidence of an import-time
failure. The composition boundary is partly lazy and must be considered when
refactoring package ownership.

## External dependency groups

- **Python runtime:** FastAPI/Pydantic settings/uvicorn for service and API;
  httpx and the repository proxy/policy surface for outbound calls;
  cryptography for credential protection; PyYAML for configuration; psutil on
  non-Android hosts.
- **Android:** AndroidX/Compose, navigation/lifecycle, Rosemoe editor, Termux
  terminal components, ZXing QR support, and JUnit/Robolectric test libraries.
- **Build and CI:** Gradle wrapper and Android SDK for the APK; Python 3.12 and
  the package build/test toolchain for backend validation.
- **External services:** configured model providers, GitHub, optional device
  and worker endpoints. Their credentials, network reachability, and live
  acceptance are not implied by declared dependencies.

## Dependency-analysis boundaries

- The repository index reported 387 indexed files and 2,942 symbols after
  explicit exclusions. Its Kotlin and cross-component edges are heuristic.
- The decomposition helper's profile had only 8 files/3 modules and warned of
  99% uncovered code. It is not a valid complete dependency graph for this
  layout.
- The graph above includes only checked high-level relationships. It does not
  claim exhaustive Python import resolution, Android call graphs, runtime
  plugin loading, or external provider connectivity.
- Source anchors: [main.py](../../src/mordecai/main.py),
  [runtime.py](../../mordecai_core/runtime.py),
  [ShellBackendClient.kt](../../android-shell/src/main/java/ai/mordecai/shell/backend/ShellBackendClient.kt),
  [ProviderRouter](../../src/mordecai/providers.py),
  [CodingAgentLoop](../../src/mordecai/engineering/agent_loop.py),
  [TaskRegistry](../../src/mordecai/engineering/task_manager.py).
