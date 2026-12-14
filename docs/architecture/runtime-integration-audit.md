# Runtime integration audit

Baseline: fetched `origin/main` at `1be73758d9145a8877592cfacb2db02839737453`. This is a source-level audit, not a claim that every route or device was exercised.

## Dependency graph

```mermaid
graph TD
  Shell[Android shell] --> API[FastAPI main]
  Harness[AndroidHarness diagnostics] --> API
  API --> Components[Core runtime components]
  Components --> Runtime[MordecaiRuntime]
  Components --> Registry[Tool registry and event bus]
  Runtime --> Store[StateStore]
  Runtime --> Router[ProviderRouter]
  Runtime --> Proxy[SafeHttpClient]
  Router --> Catalog[ProviderCatalog]
  Catalog --> Models[Rule-based / OpenAI-compatible providers]
  Models --> Proxy
  Proxy --> Policy[PolicyEngine]
  API --> Planner[Planner, perception, voice sessions]
  Planner --> Registry
  API --> Android[AndroidController]
  Android --> Policy
  Components --> Improve[Self-improvement manager]
  Improve --> Policy
  Engineering[Engineering coding loop] --> Sandbox[SandboxRunner]
  Engineering --> EngineeringRouting[Engineering provider routing]
  Engineering --> Repo[Repository index]
```

## Component map

| Area | Source and responsibility |
| --- | --- |
| Runtime and API | `src/mordecai/main.py` registers routes; `bootstrap.py` constructs the cached runtime; `mordecai_core/runtime.py` assembles tools and events; `agent.py` handles chat and memory extraction. |
| Providers | `providers.py` selects and falls back; `mordecai_core/provider_contracts.py` defines provider contracts and implementations; `engineering/routing.py` separately implements engineering provider routing. |
| Agents and engineering | `planner.py` plans tool calls; `engineering/agent_loop.py` has a bounded tool-calling loop; `agent_service.py`, `workflow.py`, `task_manager.py`, `repo_intel.py`, `sandbox.py`, `knowledge.py`, and `verification.py` provide or describe engineering services. |
| Memory and sessions | `store.py` persists the shared conversation and structured memories. `voice_sessions.py` manages voice session state; it is not an isolated text conversation store. |
| Security and self-improvement | `policy.py`, `proxy.py`, `self_improvement.py`, and `mordecai_core/tool_registry.py` enforce outbound, tool, Android, and candidate-change controls. Engineering sandbox restrictions are a separate execution boundary. |
| Device and UI | `android_control.py`, `perception.py`, `local_models.py`, `voice.py`, `dashboard.py`, and `android-shell/` implement device, perception, model, voice, dashboard, and native shell surfaces. |
| AndroidHarness | `androidharness-mordecai-plugin/mcp/server.py` offers diagnostic HTTP tools against the local backend; it is not a coding agent transport. |

## Traces and integration findings

1. Chat source path: `POST /api/chat` in `main.py` calls `MordecaiRuntime.chat`, which appends the user message, extracts memory, builds context, handles explicit override/search/fetch branches or calls `ProviderRouter.generate`, appends the reply, and returns it. Provider HTTP requests go through `SafeHttpClient` and `PolicyEngine`. The configured provider may fall back to the rule-based provider on failure.
2. Coding request: there is no verified HTTP chat-to-coding-loop path. `CodingAgentLoop.run` accepts a provider profile and messages, requests tool calls from `engineering.routing.chat_completion_tools`, then dispatches reads/searches/writes/commands through `execute_tool` and the engineering sandbox. `EngineeringService` describes a workflow but does not instantiate or call this loop; its workflow dependencies include placeholder behavior. No live coding request is claimed.
3. At the baseline, normal imports of `mordecai.engineering` failed at an invalid `@file-block` marker in `engineering/task_manager.py`. Voice imported `engineering.voices`, so the same failure prevented application startup. Six files contained this marker.
4. Text chat uses a shared conversation history, while voice sessions and engineering task state are separate concepts. `ProviderRouter` and engineering routing have different capabilities and network paths; a unified interface must not silently bypass the existing proxy and policy. `MordecaiRuntime` combines orchestration, context construction, persistence, and routing. The core tool registry and engineering tool loop are separate dispatch systems.
5. No complete graph-wide cycle analysis has been performed. The inspected bootstrap/chat path has no demonstrated import cycle; the package import failure above is a syntax error, not evidence of a cycle.

## Preservation boundaries

Keep the existing `/api/chat` response contract, shared conversation history, command branches, provider fallback behavior, outbound policy, tool permission enforcement, and sandbox-first self-improvement. Do not claim multi-session isolation, provider capabilities, live coding-agent operation, or OS sandboxing without executable evidence.

## Changes and execution evidence

The runtime now delegates chat turns to `AgentOrchestrator`, stores the existing shared history through `ConversationSessionManager`, and delegates model requests through `ModelGateway` to the existing `ProviderRouter`. `ModelCapability` records reflect the current catalog rather than a separate hardcoded list. These interfaces do not provide isolated sessions or connect the coding loop to chat. Permission denials are now surfaced instead of being masked by provider fallback; non-policy provider failures retain fallback.

The invalid markers were removed and the engineering package now defers optional imports. The focused API tests executed a real in-process HTTP chat request using the rule-based provider. The existing scripted coding-loop test executed a request through a fake provider transport, read and wrote files in a temporary workspace, ran an allowlisted command, and returned tool results to the loop. It did not use a live model or establish API connectivity. A combined component, provider, API, and engineering-routing run passed 69 tests; compilation of the shipped Python surfaces also passed. Engineering service placeholders and the separate direct engineering provider transport remain outside this change.