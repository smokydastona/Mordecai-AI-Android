# Mordecai Transformation Audit

> Historical pre-reconciliation worktree snapshot: this audit examined a dirty
> tree that had unintentionally lost features and tests present in `90d1ecf`.
> Its counts, findings, and worktree claims do not describe the reconciled tree.

**Audit time:** 2026-12-15T10:43:52Z

**Branch:** `main`

**Starting commit:** `90d1ecf4132639057de7e1ccc228297c17b3d5ea`

**Fetched `origin/main`:** `90d1ecf4132639057de7e1ccc228297c17b3d5ea`

**Worktree:** pre-existing dirty changes and untracked files; preserved

**Decision:** NOT RELEASE READY

**Overall health:** 5/10 — substantial software foundations and green Python tests, but multiple user-promised runtime/release capabilities remain unverified or incomplete.

This is a fresh source-and-worktree audit. Historical reports remain historical unless explicitly reconciled below. The audit does not claim that compile/test success proves a working Android terminal, model inference, runtime installation, or release acceptance.

## Executive assessment

The repository is a substantial, policy-oriented hybrid application: a Python/FastAPI runtime and an Android Compose shell, with task/checkpoint, provider-routing, repository-index, sandbox, updater, pairing, and AndroidHarness plugin foundations. The current backend suite is green, and the Android Gradle build task succeeds in this environment. This worktree now binds coding-task completion to persisted successful execution evidence and verifier approval, confines self-improvement file changes to the workspace, and blocks candidate tests unless strong isolation is available. The main release risks remain: the visible terminal starts a shell session scoped to a Compose view rather than a durable service; model/provider operation is not proven by a catalog or rule-based response; no verified strong candidate-test backend is available; and no supported-device or production-signed update acceptance is available here.

The source already contains meaningful security controls: argv-only sandbox execution, an allowlist, workspace path checks, output redaction, explicit task permissions, and a capability model that does not label the Windows fallback strongly isolated. These controls do not establish kernel isolation or Android/Linux runtime containment.

## Current inventory and validation

| Measure | Observed |
|---|---:|
| Tracked files | 413 |
| Tracked Python files | 164 |
| Tracked Kotlin files | 61 |
| Tracked test files matching inventory patterns | 59 |
| FastAPI route decorators in `src/mordecai/main.py` | 159 |
| Compose destinations in `MordecaiApp.kt` | 17 |
| Engineering modules | 25 |
| Android production Kotlin files | 51 |

These are tracked-file/source counts, not statements that every destination or module is complete.

| Command/evidence | Result | Boundary |
|---|---|---|
| Baseline `.venv\Scripts\python.exe -m pytest -q` | Exit 0; 403 passed, 1 skipped, 1 Starlette deprecation warning; 116.59s | Before the current implementation changes |
| Completion-gate full suite | Exit 0; 404 passed, 1 skipped, 1 warning; 113.52s | Historical intermediate run after persisted-verification changes |
| Final `.venv\Scripts\python.exe -m pytest -q` | Exit 0; 408 passed, 1 skipped, 1 Starlette deprecation warning; 113.31s | Current worktree, including fail-closed candidate-test isolation |
| Focused lifecycle/verification suite | Exit 0; 55 passed | `tests/test_engineering_routing_workflow.py tests/test_engineering_verification.py` |
| Focused self-improvement/sandbox/policy/API suite | Exit 0; 91 passed, 1 warning | `tests/test_self_improvement.py tests/test_engineering_knowledge_sandbox.py tests/test_policy_protection.py tests/test_api.py tests/test_sandbox_apply.py` |
| `python scripts/check_docs_sync.py` | Exit 0; passed | Checks committed Git history (`base...HEAD`), not the dirty working tree |
| Dirty-worktree documentation coverage | Exit 0; passed for 69 changed/untracked paths | Separate manual invocation of `validate_docs_sync()` against all dirty paths |
| Registry validation | Exit 0; 18 unique task IDs, all dependency references and required task fields valid | `docs/audit/MORDECAI_MASTER_TASK_REGISTRY.json` |
| `git diff --check` | Exit 0 | CRLF conversion warnings only; no whitespace errors |
| `.\gradlew.bat --no-daemon '-Djavax.xml.bind.JAXBContextFactory=com.sun.xml.bind.v2.ContextFactory' :android-shell:testDebugUnitTest :android-shell:assembleDebug` | Exit 0; `BUILD SUCCESSFUL`, 45 tasks up-to-date | Gradle test task was up-to-date, so this invocation did not freshly execute the JVM tests; SDK XML-v4 compatibility warning remains |
| `adb devices` | No attached devices | Physical/emulator acceptance unavailable in this environment |
| Docker daemon probe | Unavailable (daemon not responding) | No Docker-based integration infrastructure |
| Node.js | `v24.23.0` available | No `package.json`, Playwright config, or Playwright test files found |

Prior API 35 emulator results recorded in the existing status/UX reports remain valid historical evidence for that specific build and flow; they are not a current device connection or full destination acceptance.

## Dependency and runtime graph

```text
Android Compose shell
  ├─ ShellRepository / BackendSupervisor ── loopback HTTP ── FastAPI runtime
  ├─ Terminal view ── Termux terminal emulator/session ── Android shell process
  ├─ Android execution router ── app-private / managed-runtime / paired-device backends
  ├─ Runtime manager ── staged archive + compatibility/signature hooks
  └─ UpdateManager ── GitHub Release API/assets ── manifest signature + APK identity checks
                                                        └─ Android PackageInstaller confirmation

FastAPI runtime
  ├─ provider/model routing ── rule-based / Ollama / llama.cpp / OpenAI-compatible endpoints
  ├─ EngineeringService ── CodingAgentLoop ── registry-filtered handlers
  │                              ├─ RepoIndex / context / patches / snapshots
  │                              ├─ SandboxRunner ── platform-dependent isolation backends
  │                              └─ TaskRegistry ── JSON checkpoints + task events
  ├─ policy/config/state ── outbound proxy / provider secrets / Android control boundaries
  └─ AndroidHarness diagnostics MCP ── loopback or explicitly paired transport

GitHub Actions
  ├─ CI / docs-sync / Android build and rolling debug APK publication
  ├─ signed-release workflow ── release APK + v1 signed manifest
  └─ AndroidHarness lifecycle checks ── repository policy/MCP checks; no live manager acceptance
```

The arrows describe source-level ownership and configured paths, not proof that every remote service, device, model, installer, or isolation backend is operational.

## Confirmed findings

| ID | Priority | Finding / root cause | Affected source | Current impact |
|---|---|---|---|---|
| AUD-001 | Critical | The prior verifier-role transition did not require a task-linked persisted `VerificationRecord`; completion could be represented without durable command/exit-code evidence. | `src/mordecai/engineering/workflow.py`, `src/mordecai/engineering/agent_service.py`, `src/mordecai/engineering/task_manager.py` | **FIXED IN WORKTREE**: completion now requires persisted successful evidence and verifier approval bound to the exact evidence. Recovery and independent-verifier acceptance remain open. |
| AUD-002 | Critical | The Android terminal creates an interactive Termux `TerminalSession` in a Compose `remember` scope and calls `finishIfRunning()` on disposal; session client callbacks are no-ops. No persistent session/process registry or foreground-service ownership is established by this view. | `android-shell/src/main/java/ai/mordecai/shell/terminal/MordecaiTerminalView.kt`, `MordecaiShellService.kt` | A visible shell is not acceptance evidence for persistent multi-session PTY/process management, recovery, or complete terminal controls. |
| AUD-003 | Critical | Provider capability profiles and routes exist, but actual independent provider/model inference acceptance is absent; the default rule-based profile is deterministic fallback behavior. Native provider-specific Anthropic/Gemini adapters are not established by the inspected shared OpenAI-compatible route. | `src/mordecai/engineering/routing.py`, `src/mordecai/providers.py`, `docs/audit/CURRENT_STATUS.md` | Do not describe registered/configured providers as operational or model replies as inference without a real request and evidence. |
| AUD-004 | Critical | The agent tool registry has typed descriptors and specialist allowlists, but only tools with live coding-loop handlers are offered. The required complete repository/terminal/Git/verification/Android tool families are not all implemented as authorized, audited handlers. | `src/mordecai/engineering/tool_registry.py`, `src/mordecai/engineering/agent_loop.py` | The registry is a constrained subset, not the complete requested coding toolchain. |
| AUD-005 | High | Repository indexing is incremental and uses Python AST, while many other-language symbol/import extractors are explicitly heuristic. Import resolution and cross-language impact remain approximate; optional parser tools are probed, not installed or integrated as canonical parsers. | `src/mordecai/engineering/repo_intel.py` | Useful repository intelligence exists but does not satisfy uniformly accurate multi-language parsing or semantic cross-language analysis. |
| AUD-006 | Critical | Release client fetches the latest stable GitHub release only. The v1 manifest schema contains package/version/hash/certificate/asset fields but no signed repository, channel, commit, publication time, or declared size; there is no stable/beta/nightly selector. The release workflow does not run its own test/static-analysis matrix before publishing. | `android-shell/src/main/java/ai/mordecai/shell/update/GitHubReleaseClient.kt`, `ReleaseManifest.kt`, `UpdateManager.kt`, `.github/workflows/release.yml` | Some signature, host, digest, certificate, and package checks exist, but updater requirements and production release acceptance are incomplete. |
| AUD-007 | Critical | The verifier role exists in-process and can be selected as a specialist profile; role selection does not prove a separate process/provider or prevent the same orchestrator from authoring and approving work. | `src/mordecai/engineering/agent_service.py`, `src/mordecai/engineering/specialist_agents.py`, `src/mordecai/engineering/workflow.py` | **OPEN**: role separation and evidence binding are useful controls but are not independent-verifier acceptance. |
| AUD-008 | Critical | App-managed runtime provisioning has a state machine and staging primitives but no validated packaged Android-compatible backend or on-device installation evidence. | `android-shell/src/main/java/ai/mordecai/shell/runtime/`, `android-shell/src/main/java/ai/mordecai/shell/backend/` | Full standalone runtime and local inference remain blocked; preserve explicit blocked-state reporting. |
| AUD-009 | High | Seventeen Compose destinations are declared, but full onboarding-to-first-task, navigation, responsive/accessibility, and functional acceptance across all destinations is incomplete. | `android-shell/src/main/java/ai/mordecai/shell/ui/MordecaiApp.kt`, `AppDestinations.kt`, `docs/audit/UX_REMEDIATION_TRACKER.md` | A destination count must not be presented as complete workstation behavior. |
| AUD-010 | Critical | Remote pairing/worker protocol and TLS/pinning hooks exist, but two-machine authenticated task execution has no live acceptance evidence. | `src/mordecai/engineering/remote_worker.py`, `remote_client.py`, `worker_auth.py`, `android-shell/src/main/java/ai/mordecai/shell/pairing/` | Remote execution remains blocked for release claims. |
| AUD-011 | High | AndroidHarness identity `mordecai-diagnostics` and plugin source are preserved; repository manifest/MCP/lifecycle checks run in CI, but live upstream plugin-manager inspection/install acceptance is intentionally blocked and must remain so until approved host evidence exists. | `androidharness-mordecai-plugin/`, `.github/workflows/androidharness-plugin.yml`, `scripts/androidharness_plugin_compat.py` | Software compatibility evidence is not upstream manager acceptance. |
| AUD-012 | High | The current Windows sandbox backend reports restricted capability and does not provide the strong-isolation guarantees required for an Android/Linux execution sandbox. | `src/mordecai/engineering/sandbox.py`, `src/mordecai/engineering/verification.py` | Continue to block strong-isolation claims on this host; never describe PRoot as a kernel sandbox. |
| AUD-013 | Critical | Before the current worktree fix, self-improvement path checks matched protected-path names but did not confine arbitrary change paths to the configured workspace; candidate creation also read existing target content before rejecting a blocked path. The current implementation resolves paths and blocks traversal/symlink escapes before reads or writes. | `src/mordecai/policy.py`, `src/mordecai/self_improvement.py`, `tests/test_self_improvement.py` | **FIXED IN WORKTREE** with traversal and saved-candidate path regression tests; not yet committed. |
| AUD-014 | Critical | The prior candidate runner used direct host `subprocess.run()` in a copied workspace. The current runner routes through the shared strong-isolation gate; the existing bubblewrap/nsjail configurations still expose readable host files and are not accepted as strong filesystem isolation. | `src/mordecai/self_improvement.py`, `src/mordecai/engineering/sandbox.py` | **PARTIALLY FIXED / ACCEPTANCE BLOCKED** — weak backends are now denied and capability reporting no longer calls them strongly isolated; a verified strong backend and its host/network/resource acceptance evidence remain unavailable. |

## Security and integrity assessment

- **Positive controls observed:** argv-only execution (no `shell=True` in the sandbox runner), allowed-command checks, workspace path confinement, bounded output, secret redaction, scrubbed environment, execution audit log, per-task permissions, protected Android/root mutation boundaries, and explicit unknown-app install confirmation.
- **Self-improvement path update:** workspace containment now resolves paths before candidate preview, staging, promotion, and rollback; candidate preview does not read targets when the request is blocked. Candidate tests use a strong-isolation gate and are blocked on unsupported hosts; no current backend has passed the required strong-isolation acceptance.
- **Unverified boundaries:** effective filesystem/network isolation on each production host; Android runtime process containment; physical-device lifecycle and credential behavior; remote TLS/mTLS; real updater key custody and signing certificate continuity.
- **Material release risks:** independent verifier execution and restart-safe end-to-end task recovery remain unaccepted; provider/tool catalogs can overstate capability if detached from measured execution; terminal process lifetime is tied to UI composition; candidate tests lack a verified strong sandbox; updater metadata/channel identity is narrower than the requested signed contract.
- **No exploit reproduction or active probing was performed.** This is an engineering integrity audit, not a penetration test.

## Environmental limitations

1. No ADB device was attached at audit time, preventing current Android install/interactive acceptance.
2. Docker CLI/daemon capability was unavailable; API tests use existing hermetic test infrastructure.
3. Node.js is present, but the repository has no Playwright setup or E2E suites. Browser validation remains a planned capability, not a baseline result.
4. Android Gradle required the explicit JAXB provider override; the successful invocation reported test/build tasks up-to-date, so it is not counted as a freshly executed test run.
5. Production release signing secrets, live model credentials/endpoints, and AndroidHarness plugin-manager approvals were not available or exercised.

## Audit outcome

The backend test baseline is healthy, and several important security and recovery foundations are already implemented. The release score remains **5/10** because release-critical claims lack the evidence and end-to-end execution required by the acceptance standard. The ordered remediation tasks, exact validation expectations, and stop conditions are in [MORDECAI_MASTER_IMPLEMENTATION_PLAN.md](MORDECAI_MASTER_IMPLEMENTATION_PLAN.md) and [MORDECAI_MASTER_TASK_REGISTRY.json](MORDECAI_MASTER_TASK_REGISTRY.json). Release acceptance is tracked separately in [MORDECAI_RELEASE_ACCEPTANCE.md](MORDECAI_RELEASE_ACCEPTANCE.md).
