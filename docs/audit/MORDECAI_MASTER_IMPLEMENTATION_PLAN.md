# Mordecai Master Implementation Plan

> Historical pre-reconciliation plan. Task IDs and completion claims below are
> not the authoritative current execution ledger; the audited dirty tree had
> unintentionally lost features and tests present in the committed baseline.

**Audit baseline:** `90d1ecf4132639057de7e1ccc228297c17b3d5ea` on `main`

**Fetched `origin/main`:** same SHA

**Plan state:** implementation in progress; NOT RELEASE READY

**Authority:** task definitions and current status are in [MORDECAI_MASTER_TASK_REGISTRY.json](MORDECAI_MASTER_TASK_REGISTRY.json).

## Approach

Preserve the existing FastAPI runtime, Compose shell, policy gates, task/checkpoint format, terminal emulator, updater, and AndroidHarness plugin identity. Make incremental changes behind the established APIs. Complete software-enforceable invariants first, then close subsystem gaps, and only accept capabilities after real execution evidence at the level required by the release criteria. Do not fork a competing coding-agent loop, advertise unimplemented tools, introduce hidden persistence/startup behavior, or treat a catalog, compile, mock, or rule-based reply as runtime acceptance.

### Critical path

```text
T1-002 persisted completion evidence
  -> T1-003 restart-safe coding task and recovery acceptance
  -> T1-004 independent verifier execution
T1-005 agent tool authorization/handler parity
T1-006 workspace-confined self-improvement file operations
  -> T1-007 strong candidate-test isolation (currently fail-closed; backend acceptance blocked)
  -> Android workstation / terminal acceptance
  -> managed runtime and measured provider inference
  -> signed updater, device matrix, and production release gate
```

Repository indexing accuracy, remote worker TLS, AndroidHarness live acceptance, and accessibility testing proceed as explicit dependent workstreams. They do not waive the gates above.

## Ordered phases

### Phase 0 — Baseline and evidence reconciliation

1. Preserve the existing working tree and pin starting commit, fetched commit, commands, outcomes, and environment limitations.
2. Replace stale current claims only when source or executed evidence supports the update. Keep historical evidence clearly dated.
3. Maintain `docs/transformation/MASTER_EXECUTION_CHECKLIST.md` and the implementation ledger alongside code.

**Exit:** current status, audit, plan, task registry, and release acceptance refer to the same baseline; no stale result is silently relabeled current.

### Phase 1 — Coding lifecycle integrity

1. Bind task completion to a persisted, task-linked verification bundle containing successful execution/build records with command, exit code, timing, timeout state, output, executor identity, and environment.
2. Require verifier approval over the exact persisted evidence; preserve the verifier-only transition guard and legacy checkpoint compatibility.
3. Execute developer and verifier work under independently identifiable, restricted processes/providers. Prevent self-approval.
4. Close live tool-handler and descriptor-authorization gaps; do not expose catalog-only tools.
5. Keep self-improvement paths inside the workspace for preview, staging, apply, and rollback. This path-confinement change is implemented and regression-tested in the current worktree.
6. Route candidate tests through the shared strong-isolation gate; fail closed on weak backends and report namespace-only backends as insufficient while readable host files remain accessible. No verified strong backend is currently accepted.
7. Prove replay-safe task recovery and an end-to-end coding task on an unfamiliar project.

**Exit:** direct transition, API/registry, retry, checkpoint reload, and orchestrated execution paths all fail closed without current successful evidence and verifier approval.

### Phase 2 — Repository intelligence and verification

1. Retain Python AST indexing and introduce verified parsers only where supported and justified; make capability gaps explicit.
2. Test symbol, import/dependency, reverse-dependency, API/config/test mapping, deleted-file invalidation, and diff-impact behavior.
3. Expand project verification adapters only with safe command discovery, proper sandbox authorization, bounded output, and persisted records.

**Exit:** supported-language claims map to real parser capability and reproducible index/impact tests; unsupported semantics are reported, not guessed.

### Phase 3 — Providers and agent orchestration

1. Implement provider-specific adapters only where a maintained contract and test path exist; preserve OpenAI-compatible, Ollama, llama.cpp, and rule-based behavior.
2. Measure health, model identity, context/tool capabilities, streaming, cancellation, retry, rate-limit, latency, and request budgets through real provider exchanges.
3. Add structured specialist results and independent verifier execution; isolate each specialist's tools.

**Exit:** real local and explicitly authorized cloud inference, real tool-call acceptance, cancellation/fallback evidence, and separate verifier identity are recorded. Provider registration alone is insufficient.

### Phase 4 — Android terminal and runtime

1. Move process/session ownership out of Compose into a lifecycle-aware persistent session manager/service; maintain the existing Termux emulator where compatible.
2. Add PTY-backed streaming, multiple sessions/directories, control-key semantics, bounded output, cancellation, background jobs, cleanup, and recoverable state.
3. Keep app-private execution, managed Linux userland, and optional Termux/Shizuku/root paths distinct. Report the actual backend and honest isolation level.
4. Package a compatible runtime only after architecture/API/storage/resource verification and provenance/integrity checks.

**Exit:** actual supported-device acceptance for interactive shell/TUI, execution, interruption, background process, restoration, and resource boundaries. No root-required baseline claim.

### Phase 5 — Android workstation and user journeys

1. Complete provider/runtime onboarding, project selection, first coding task, errors, recovery, and permissions.
2. Integrate explorer/editor/terminal/chat/task/diff/test/Git status in responsive layouts.
3. Validate every advertised destination, 320dp layout, modern phone/tablet, accessibility labels, dynamic text, and reduced motion.

**Exit:** executed evidence for each claimed workflow; no empty destination or onboarding lock-in.

### Phase 6 — Signed update and release

1. Evolve the v1 update contract compatibly; sign and validate repository, channel, version, commit, asset name/size/digest, package identity, certificate, and APK version.
2. Add stable/beta/nightly discovery only with explicit opt-in and allowlisted redirect/download behavior, timeout/rate-limit handling, retry, offline verified cache, resumable transfer, and staged-file recovery.
3. Add release preflight tests/static checks, signed APK identity checks, independent manifest signature verification, provenance, immutable versioned publication, and stable-channel metadata.
4. Exercise PackageInstaller confirmation, install outcomes, interrupted updates, and previous verified download recovery on a supported device.

**Exit:** production key custody and certificate verified; no unsigned/debug artifact accepted as trusted update; no success until PackageInstaller confirms completion.

### Phase 7 — AndroidHarness, remote workers, final release gate

1. Keep `mordecai-diagnostics` identity, diagnostics honesty, MCP schemas, and lifecycle policy. Track upstream changes without modifying an installed plugin or bypassing host approval.
2. Perform live plugin-manager inspect/install acceptance only through the supported, user-approved host flow.
3. Validate remote workers with two real devices, authenticated TLS/mTLS, replay protection, cancellation, revocation, and persistent task ownership.
4. Run the complete regression, security/integrity review, supported-device matrix, signed release pipeline, and release acceptance checklist.

**Exit:** all [MORDECAI_RELEASE_ACCEPTANCE.md](MORDECAI_RELEASE_ACCEPTANCE.md) mandatory gates pass with attached evidence; otherwise release remains NOT READY.

## Testing strategy

### Application type and critical journeys

**Application type:** hybrid Android Compose client + FastAPI JSON API + server-rendered HTML dashboard.

1. First launch → explain permissions → configure a provider/runtime → select a project.
2. Coding request → inspect/plan → explicitly authorize changes/commands → apply edits → execute tests → independent verifier → durable completion.
3. Open/edit/save a workspace file → run an interactive terminal command → inspect real Git diff/status.
4. Discover a signed release → validate metadata/signature/APK → user-confirmed install → recover interrupted/failed update.
5. Pair a second device → submit/observe/cancel/revoke a scoped remote task.

### Validation stack and independent capability axes

| Axis | Primary | Fallback / current state | Gap |
|---|---|---|---|
| Python unit/API | Existing pytest suite and FastAPI `TestClient` | Hermetic/in-memory adapters for external services | Live production provider/backend behavior remains untested. |
| Android JVM/build | Gradle unit tests and assemble tasks | Host JAXB provider override is currently needed | No current device is attached; JVM/build evidence cannot prove UI/runtime behavior. |
| Infrastructure | Docker-backed real dependencies only where a feature introduces them | Existing hermetic mocks/in-memory storage; Docker daemon currently unavailable | No external-service fidelity for those suites. Docker absence does not suppress browser or Android validation. |
| Browser | Playwright for dashboard HTML if installed/configured | Framework-native HTTP tests only when browser tooling cannot be installed; record rendering gap | Node 24 is available, but no package manifest, Playwright config, or E2E specs exist. |
| Android UI/runtime | Instrumented/emulator flows plus supported physical devices | Unit tests/builds are software checks only | No ADB device attached at this audit time; live install/process/lifecycle behavior remains blocked. |
| Provider | Real local provider and separately authorized cloud endpoint | Injected transports for deterministic unit tests only | Mocks do not qualify as inference acceptance. |
| Remote worker | Two real devices over authenticated TLS/mTLS | Unit/protocol tests | Single-process tests cannot qualify two-machine acceptance. |

### Test data, modules, and review

- Seed isolated temporary workspaces and unique task/session IDs; tear them down after each test.
- Use the existing test fixtures and dependency injection for provider/GitHub/APK operations; tests must not require manual setup.
- Cross-boundary HTTP contracts use typed request/response tests and an injectable transport; add contract/mock-server tests where independent service boundaries are introduced.
- Every implementation task runs its narrow module tests and reports exact exit code/counts; failures block completion.
- No legacy browser E2E test files were found. Existing pytest and Android JVM suites remain the canonical suites for their modules.
- Reviewers confirm that each claimed capability was executed at the required level, failed/blocked states remain explicit, test commands exited 0, and no fallback on one capability axis unjustifiably drops another.
