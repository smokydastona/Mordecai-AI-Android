# Mordecai Coding-Agent Architecture

## Canonical Runtime

`MordecaiRuntime` owns settings, state, conversation sessions, provider routing, engineering services, policy, and the agent orchestrator. FastAPI routes consume the runtime/container established by `bootstrap.py` and `mordecai_core/runtime.py` instead of constructing unrelated services inside endpoints.

## Chat Contract

`ChatRequest` inherits the typed `ChatTurnOptions` model: mode, session ID, request ID, write/command authorization, and paid-provider authorization. `MordecaiRuntime.chat()` and `AgentOrchestrator.chat()` propagate these options; conversation entries persist a session ID and history is filtered by that ID.

## Engineering Lifecycle

Engineering tasks use `CodingTask`, `TaskRegistry`, `EngineeringService`, `CodingAgentLoop`, `SandboxRunner`, `RepoIndex`, and evidence/verification models. Tasks persist steps, evidence, execution records, events, and durable file snapshots. Completion requires persisted verification records linked to the task, with successful execution/build evidence, zero exit status, no timeout, and a verifier approval audit entry. Each verification attempt replaces prior records so stale success cannot authorize a later failed run; test collection alone is insufficient. Legacy completed checkpoints without valid evidence are downgraded to blocked. The state machine rejects `completed` transitions from non-verifier roles, including operator status updates; these software controls do not themselves prove a separate verifier process or provider.

Completion now checks a digest of the most recently checkpointed verification records, and new verifier approval events bind to that digest. Existing legacy approval events remain readable without a digest and therefore do not gain retroactive tamper detection. Direct registry status/state keyword updates are rejected.

On registry startup, interrupted execution, testing, repair, review, or verification tasks are checkpointed as paused and receive a recovery event. Completed steps and evidence are retained; resuming resets only in-progress steps to pending. Such a step may replay tool operations, so recovery is at-least-once for arbitrary side effects and is not an exactly-once guarantee. Task events persist the specialist identity that executed each tool.

## Coding-Agent Tool Surface

Provider schemas are generated from registered tool descriptors, then filtered by the specialist toolset and task permissions. Implemented read-only tools include repository-tree listing, bounded multi-file reads, relevance-ranked source context with citations, literal documentation search, dependency inspection, literal reference search, file metadata, project-manifest detection, sandbox capability reporting, and Git status/diff/log/branch inspection. File reads and metadata resolve inside the workspace; multi-file reads allow at most five files and return at most 4,000 characters per file. Repository context includes excerpts capped by a 12,000-character budget. Documentation search is case-insensitive and literal, scans at most 100 indexed documentation files and 64,000 characters per file, and returns at most 20 snippets of 160 characters. Dependency inspection parses PEP 621 `pyproject.toml`, npm `package.json`, and root `requirements*.txt` manifests only; it caps manifest count/size and result output, and reports unsupported formats and unresolved entries instead of following include directives or running package tools. Git tools take no model-supplied arguments and use fixed argv-only `git` commands through `SandboxRunner`, with network disabled, system/global configuration suppressed, optional index locks disabled, a timeout of at most 10 seconds, and bounded outputs (status 12,000 characters, diff 8,000, log 12,000 for up to 20 commits, and branches 8,000 for up to 100 entries). Diff uses `git diff HEAD` with external diff and text conversion disabled. These tools require file-read permission and are granted only to the architect, repository analyst, developer, and verifier toolsets. Reference search escapes model input as a literal rather than a regular expression. Unsupported registered tools remain hidden until their handler and authorization path exist.

## Execution Boundary

File writes are workspace-confined and require operator configuration. Commands run argv-only through `SandboxRunner`, and namespace isolation status is honest about unavailable backends. Binary file writes are refused.

## AndroidHarness

AndroidHarness communicates with Mordecai through a strict loopback or explicitly paired HTTPS MCP transport. It exposes diagnostics, task control, repository discovery, diff review, provider metadata/probes, and rollback routes. Remote worker tools fail closed until pairing infrastructure exists.
