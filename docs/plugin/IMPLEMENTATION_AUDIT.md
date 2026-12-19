# Mordecai Plugin Implementation Audit

**Repository:** https://github.com/smokydastona/Mordecai-AI-Android
**Target branch:** `main`
**Target plugin directory:** `mordecai-plugin/` (currently `androidharness-mordecai-plugin/`)
**Audit date:** 2026-12-14 (initial)
**Audited against:** Mission specification Phases 0–17 + Final Acceptance Criteria

---

## 1. Repository State Summary

### 1.1 Git state

| Item | Value |
|------|-------|
| HEAD SHA | `59bad7e8bb25efec1dd68a18b1b4728c04aadf99` |
| Branch | `main` |
| Remote tracking | `origin/main` (up to date) |
| Remote URL | `https://github.com/smokydastona/Mordecai-AI-Android.git` |
| Working tree | Clean (only `.harness/` and `.harness-scratch/` untracked; app/runtime scratch, not source) |
| Uncommitted source changes | None |

### 1.2 Recent commits (last 10)

| SHA | Subject |
|-----|---------|
| `59bad7e` | fix(updater): repair release-manifest contract and fail-closed runtime verification |
| `83177a7` | docs: record transformation-phase evidence in execution checklist |
| `012c0c4` | fix(security): keep B64 env-var transport for API key, no plaintext export to backend |
| `d462894` | fix(local-models): wire version tracking into model install; fix asset indentation |
| `1cec079` | docs: satisfy docs-sync gate for release engineering changes |
| `645da9f` | fix(security): stop exporting API keys as plaintext env vars into backend runtime |
| `5d589a0` | feat(coding-engine): independent verification process + dedicated tool handler tests |
| `25395bf` | feat(runtime): wire Ed25519 runtime signature verification into android-shell runtime management |
| `5aba206` | feat(terminal): PTY session persistence across process lifecycle |
| `d64d19b` | fix(installer): add pinned SHA-256 verification for shell-APK sideload path |

### 1.3 CI / GitHub Actions

Workflows present in `.github/workflows/`:
- `androidharness-plugin.yml` — plugin manifest + MCP + lifecycle validation (weekly schedule + manual dispatch)
- `ci.yml` — general CI
- `codeql.yml` — static analysis
- `debug-smoke.yml` — debug smoke tests
- `release.yml` — release engineering

The `androidharness-plugin.yml` job runs on `ubuntu-latest`, Python 3.12, validates the plugin lifecycle policy, runs MCP stdio tests, runs focused pytest on AndroidHarness plugin tests, and records upstream compatibility status (recorded as `BLOCKED` pending live plugin-manager inspect/install evidence).

### 1.4 Python and Android build environments

- Python runtime: 3.14 (Linux userspace, Termux-derived)
- `pyproject.toml`: project `mordecai-ai` v0.1.0, `requires-python >=3.12`, package layout `src/mordecai`, `mordecai_core`, `providers`, `self_mod`, `net_proxy`, `voice`
- FastAPI backend present (`src/mordecai/main.py` and related)
- Gradle/Kotlin Android application present under `android-shell/`
- No JDK/Android SDK confirmed installed at audit time (toolchain detection pending Phase 5)

### 1.5 Existing test results (baseline, run at audit time)

| Test scope | Result |
|------------|--------|
| Engineering tests (`tests/test_engineering_*.py`, `test_patch_engine.py`, `test_remote_client.py`, `test_remote_worker.py`, `test_sandbox_apply.py`, `test_snapshot_store.py`, `test_specialist_identity.py`, `test_tool_handlers.py`, `test_tool_contracts.py`, `test_worker_auth.py`) | **181 passed** |
| MCP server tests (`androidharness-mordecai-plugin/mcp/test_server.py`) | **16 passed** |
| AndroidHarness plugin manifest/lifecycle tests | **12 passed** |
| Plugin lifecycle validation (`scripts/validate_androidharness_plugin.py`) | `status=verified`, `acceptanceStatus=BLOCKED` |
| Full `tests/` suite | Collection errors on many modules due to a **pre-existing pydantic/Python 3.14 incompatibility** (`ForwardRef._evaluate() missing 1 required keyword-only argument: 'recursive_guard'`). This is an environment/dependency issue present at HEAD, not introduced by this audit. |

### 1.6 Existing plugin lifecycle state

- Directory: `androidharness-mordecai-plugin/`
- Manifest identity: `mordecai-diagnostics`, version `0.2.1`
- MCP protocol: `2024-11-05`, stdio transport
- Python minimum: 3.12
- Acceptance status: `BLOCKED` (no live AndroidHarness plugin-manager inspect/install evidence; never fabricated)
- Upstream compatibility: `BLOCKED`, `acceptedByPluginManager=false`

---

## 2. Existing Plugin Audit

### 2.1 Files present

| File | Purpose |
|------|---------|
| `plugin.json` | Manifest: name `mordecai-diagnostics`, skills, MCP stdio server |
| `mcp/server.py` | Stdlib-only MCP diagnostics server (16 tools) |
| `mcp/test_server.py` | MCP stdio self-tests against stub backend + closed port |
| `instructions.md` | Agent instructions for diagnostics use |
| `skills/mordecai-diagnostics/SKILL.md` | Skill documentation (diagnostics workflow, honesty contract) |
| `lifecycle-policy.json` | Plugin lifecycle policy v1 |
| `release-metadata.json` | Release metadata v1 (status BLOCKED) |
| `upstream-compatibility.json` | Upstream compatibility record (status BLOCKED) |
| `CHANGELOG.md` | Changelog through 0.2.1 |

### 2.2 MCP tools exposed (diagnostics-only)

The server exposes read-only diagnostics tools against a running Mordecai backend plus local repository/device checks:
`mordecai_health`, `mordecai_config`, `mordecai_providers`, `mordecai_api_surface`, `mordecai_policy`, `mordecai_logs`, `mordecai_repo_tests`, `mordecai_vulnerability_cve_lookup`, `mordecai_vulnerability_assessment`, `mordecai_root_assessment`, `mordecai_root_platform_tools`, `mordecai_root_procedures`, `mordecai_root_artifact_verify`, `mordecai_apktool_method`, `mordecai_repair_plan`.

Honesty contract: every tool returns `status` in {`verified`, `blocked`, `error`}; `blocked` is never a pass. Secret redaction is implemented.

### 2.3 Plugin assessment

| Aspect | Status |
|--------|--------|
| Identity | Diagnostics-only (`mordecai-diagnostics`), not engineering |
| Transport | MCP stdio only |
| Dependencies | Python stdlib only (no third-party deps) |
| Backend dependency | Most tools require a live Mordecai backend; fails closed/blocked when absent |
| Engineering capabilities | None (diagnostics/observability only) |
| Coding operations | None |
| APK operations | None (read-only device/APK state inspection only) |
| Toolchain management | None |
| Device lab | None |
| Standalone CLI | None |
| VS Code extension | None |
| Distributed workers | None |
| Test coverage | 16 MCP tests pass (genuine, evidence-based) |

### 2.4 Gaps vs target (Phase 1)

- Must be renamed `androidharness-mordecai-plugin/` → `mordecai-plugin/`
- Identity must change `mordecai-diagnostics` → `mordecai-engineering`
- Must expose full engineering capability set, not just diagnostics
- Diagnostics must be retained as a specialist module (not removed)
- Needs authoritative capability registry, manifest, release manifest
- Needs migration documentation for existing AndroidHarness installation paths

---

## 3. Existing Engineering Subsystem Audit

The engineering subsystem lives under `src/mordecai/engineering/`. Below is a module-by-module audit.

### 3.1 Module inventory and assessment

| Module | Lines (approx) | Implemented functionality | Assessment |
|--------|---------------|---------------------------|------------|
| `__init__.py` | ~30 | Lazy exports for EngineeringService, TaskRegistry, ToolRegistry, ContextEngine, SPECIALISTS, Orchestrator | Working, backwards-compatible shim |
| `agent_service.py` | ~560 | `EngineeringService`: create/run/pause/resume/cancel/get/verify tasks; delegates to `CodingAgentLoop`; checkpoint persistence; independent verification | **Implemented** (core service present) |
| `agent_loop.py` | ~1000 | Bounded tool-calling agent loop over provider layer; read_file/search_files/write_file/run_command tools; workspace confinement; paid-provider gating; sandboxed commands | **Implemented** |
| `android_tools.py` | — | Android tooling helpers | Present, scope needs clarification |
| `apktool_service.py` (at `src/mordecai/apktool_service.py`) | ~335 | `ApktoolService`: decode/build/search APK projects; workspace confinement; authorization gates; SHA-256 recording | **Partially implemented** (decode/build only; no inspect/sign/align/verify/runtime) |
| `catalogue.py` | — | Capability/tool catalogue | Present |
| `cli.py` | — | CLI entry point sketch | Present, not a standalone `mordecai` CLI |
| `context_engine.py` | — | Context selection for coding | Present |
| `discovery.py` | — | Project/tool discovery | Present |
| `knowledge.py` | — | Knowledge base | Present |
| `patch_engine.py` | ~390 | `PatchEngine`: unified-diff application with context validation, dry-run, per-hunk diagnostics, sandbox integration | **Implemented** |
| `permissions.py` | ~60 | `TaskPermissions`, `GlobalPermissions`, `effective_permissions` (intersection, no escalation) | **Implemented** |
| `plugin_contract.py` | — | Plugin contract definitions | Present |
| `remote_client.py` | — | Remote worker client | Present |
| `remote_worker.py` | ~339 | `RemoteWorkerServer`: authenticated stdlib HTTP worker server, pairing, TLS option, task assignment | **Partially implemented** |
| `repo_intel.py` | ~660 | `RepoIndex`/`build_index`: incremental indexing, Python AST symbols, heuristic fallback for Kotlin/Java/TS/JS/etc., import graph, test-source mapping, change impact, context selection | **Implemented** (Python precise; others heuristic, documented) |
| `routing.py` | — | Provider routing, paid-provider gating | Present |
| `sandbox.py` | ~620 | `SandboxRunner`: argv-only execution, allowlist, workspace confinement, timeout, kill-tree, bounded output, secret redaction, resource limits, JSONL audit log | **Implemented** |
| `snapshot_store.py` | — | Snapshot/rollback store | Present |
| `specialist_agents.py` | — | Specialist identities + Orchestrator | Present |
| `stop_switch.py` | — | Engineering stop switch | Present |
| `task_manager.py` | ~300 | `TaskRegistry`: persistent tasks, events, checkpoints, corruption detection/recovery, load_all | **Implemented** |
| `tool_registry.py` | ~820 | `ToolRegistry`/`ToolDescriptor`: typed validated registry, permission scopes, risk levels, timeouts, approval requirements | **Implemented** |
| `verification.py` | ~450 | Verification levels (syntax→independent_review), project verification adapters (Python/Gradle/JS/Rust/Go/Java/CMake/Native), `discover_project_verification` | **Implemented** |
| `voices.py` | — | Voice output integration | Present |
| `worker_auth.py` | — | Worker authentication store/identity | Present |
| `workflow.py` | ~650 | `CodingTask`/`Workflow`: repair cycle state machine, roles, evidence gates, commit gate | **Implemented** |

### 3.2 Implemented functionality (verified by tests)

181 engineering tests pass, covering:
- Repository indexing (`test_engineering_repo_intel.py`)
- Context/sandbox/knowledge (`test_engineering_knowledge_sandbox.py`)
- Permissions enforcement (`test_engineering_permissions.py`)
- Routing/workflow (`test_engineering_routing_workflow.py`)
- Verification levels/adapters (`test_engineering_verification.py`)
- Patch application (`test_patch_engine.py`)
- Remote client/worker (`test_remote_client.py`, `test_remote_worker.py`)
- Snapshot store (`test_snapshot_store.py`)
- Specialist identity (`test_specialist_identity.py`)
- Tool contracts/handlers (`test_tool_contracts.py`, `test_tool_handlers.py`)
- Worker auth (`test_worker_auth.py`)

### 3.3 Partially implemented functionality

| Capability | Current state | Gap |
|------------|---------------|-----|
| APK engineering | `apktool_service.py` decode + build only | No inspect (metadata/permissions/components), no sign, no align, no verify, no runtime testing, no modification workflow |
| Remote workers | `remote_worker.py` HTTP server exists | No worker discovery/pairing flow in CLI/MCP, no capability/hardware reporting, no revocation enforcement in adapters, no scoped credentials |
| Standalone CLI | `cli.py` sketch exists | No installed `mordecai` entry point, no full command set per mission |
| MCP server | Diagnostics-only server | No engineering tools (code, build, git, apk, toolchain, device, task) |
| VS Code extension | None | Not present |
| Toolchain Manager | None | No detection/validation/install of JDK/SDK/Gradle/Node/etc. |
| Android Device Lab | None | No ADB/device management |
| Engineering core host-independence | Core imports from `mordecai.engineering.*` only (good) | But no standalone configuration, no CLI/MCP adapter boundary fully enforced |
| Coding engine | Agent loop + patch engine + repo intel present | No multi-language parser precision beyond Python AST; no large-repo incremental strategy beyond content-hash caching; no repair workflow exposed via adapters |

### 3.4 Missing functionality (not present at all)

| Capability | Status |
|------------|--------|
| Standalone `mordecai` CLI | NOT IMPLEMENTED |
| Universal MCP engineering server | NOT IMPLEMENTED (diagnostics only) |
| VS Code extension | NOT IMPLEMENTED |
| AndroidHarness adapter (engineering) | NOT IMPLEMENTED (diagnostics plugin only) |
| APK inspect/sign/align/verify/runtime | NOT IMPLEMENTED |
| Toolchain Manager | NOT IMPLEMENTED |
| Android Device Lab | NOT IMPLEMENTED |
| Distributed workers (full) | PARTIAL (server only) |
| 15 specialist roles with full orchestration | PARTIAL (identities exist, full orchestration not connected) |
| `docs/plugin/` documentation set | NOT IMPLEMENTED (only generic docs/ exist) |

### 3.5 Duplicate functionality

- Two verification level enums (`Level` and `VerificationLevel`) in `verification.py` — overlapping concepts that should be unified.
- `repo_intel.py` and `discovery.py`/`knowledge.py` may overlap in project discovery.
- `remote_client.py` and `remote_worker.py` — client/server split is reasonable, but no unified worker management surface.

### 3.6 Disconnected services

- The `CodingAgentLoop` (agent_loop.py) is documented as "not fully connected to the chat API" — the architectural gap acknowledged in the mission.
- `EngineeringService` exists but is not exposed through any host adapter (no CLI, no MCP engineering tools, no VS Code).
- `ApktoolService` exists at `src/mordecai/apktool_service.py` but is not wired into the engineering service or any adapter.
- `remote_worker.py` server exists but no adapter exposes worker management.

### 3.7 Unused or under-used tools

- `android_tools.py`, `catalogue.py`, `discovery.py`, `knowledge.py`, `plugin_contract.py`, `voices.py` — present but unclear integration with the engineering service/adapters.

### 3.8 Inconsistent contracts

- `verification.py` has two parallel level enums (`Level` StrEnum and `Level` Enum).
- Plugin manifest uses `stableIdentity` `mordecai-diagnostics` while mission requires `mordecai-engineering`.
- Lifecycle policy `pluginRoot` is `androidharness-mordecai-plugin` — must change to `mordecai-plugin`.

### 3.9 Missing permissions / unsafe execution paths

- Sandbox network access is declared as a policy flag but "enforced for real only when an isolation backend like bubblewrap is present" — honest about the limitation, but needs optional real isolation backends (Phase 14).
- No secret redaction in MCP engineering tool outputs (not yet built — must be added).
- No approval workflow exposed via adapters (must be added in Phase 14).

### 3.10 Incorrect verification claims

None found in the engineering tests — the codebase is honest about `verified`/`blocked`/`error` and does not fabricate evidence. The plugin release metadata correctly records `BLOCKED` pending live evidence.

### 3.11 Missing tests

- APK engineering: no tests for inspect/sign/align/verify/modify/runtime.
- Toolchain Manager: no tests (not built).
- Device Lab: no tests (not built).
- CLI: no tests (not built).
- MCP engineering server: no tests beyond diagnostics (not built).
- VS Code extension: no tests (not built).
- AndroidHarness engineering adapter: no tests (not built).
- Distributed workers: pairing/revocation tests limited.

### 3.12 Incomplete integrations

- Coding loop not connected to chat API (acknowledged gap).
- APK tooling not connected to engineering service.
- Remote workers not connected to CLI/MCP/adapters.
- No host-independent engineering core boundary with standalone configuration.

---

## 4. Gap Analysis vs Target Architecture

| Target requirement | Current state | Gap |
|--------------------|---------------|-----|
| Single host-independent engineering core | Core exists under `src/mordecai/engineering/` but no standalone config/boundary | Refactor + standalone config (Phase 2) |
| Multiple independent adapters (AndroidHarness, VS Code, MCP, CLI, Mordecai app) | Diagnostics MCP server only; no CLI/VS Code/adapters | Build all adapters (Phases 7–11) |
| Authoritative capability registry | `tool_registry.py` exists (coding tools) | Expand to full capability registry with schemas, permissions, risk, tests, host compatibility (Phase 2/8) |
| APK Engineering Lab | `apktool_service.py` decode/build only | Build inspect/sign/align/verify/modify/runtime (Phase 4) |
| Toolchain Manager | None | Build (Phase 5) |
| Android Device Lab | None | Build (Phase 6) |
| Standalone `mordecai` CLI | Sketch only | Build (Phase 7) |
| Universal MCP server | Diagnostics only | Build engineering MCP server (Phase 8) |
| VS Code extension | None | Build (Phase 9) |
| AndroidHarness adapter | Diagnostics plugin only | Convert to engineering adapter (Phase 10) |
| Mordecai app integration | App exists separately | Integrate without replacing (Phase 11) |
| 15 specialist roles | Identities exist partially | Full orchestration (Phase 12) |
| Distributed workers | Worker server only | Full pairing/revocation/scoped credentials (Phase 13) |
| Security/reliability review | Sandbox honest about limits | Optional isolation backends, approval workflow, audit (Phase 14) |
| Testing/acceptance | 181+16+12 tests pass | Full integration workflows A–F (Phase 15) |
| CI/CD for all targets | Plugin workflow only | Multi-target workflows (Phase 16) |
| Documentation | Generic docs/ only | `docs/plugin/` set (Phase 17) |

---

## 5. Conclusion

The repository contains a solid, honest, test-covered engineering foundation (`src/mordecai/engineering/`) and a diagnostics-only AndroidHarness plugin (`androidharness-mordecai-plugin/`). The foundation includes task management, patch engineering, repository intelligence, sandboxed execution, permissions, verification, and specialist identities — all with passing tests.

What is missing to meet the mission: the rename to `mordecai-plugin/`, the host-independent engineering core boundary, the standalone CLI, the universal MCP engineering server, the VS Code extension, the AndroidHarness engineering adapter, the APK Engineering Lab, the Toolchain Manager, the Android Device Lab, full specialist orchestration, distributed workers, security hardening, full test coverage, CI/CD for all targets, and documentation.

No existing functionality will be removed. The diagnostics plugin is retained as a specialist module. The existing Mordecai Android application is preserved completely.

---

**Next step:** Commit this audit and create `docs/plugin/MASTER_IMPLEMENTATION_CHECKLIST.md`, then begin Phase 1 (plugin rename).
