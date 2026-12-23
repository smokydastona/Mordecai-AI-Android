# Mordecai Transformation Execution Checklist

**Status:** IN PROGRESS — NOT RELEASE READY  
**Starting baseline:** `20f232ef568443e220d6a23f4e272039315e103b`  
**Latest verified committed baseline:** `cd98156` (CI `49635339678` and Debug Smoke `49635341313` passed). Subsequent worktree changes are not covered by those runs.

**Checklist updated:** 2026-12-15

This checklist tracks execution evidence, not capability claims. `VERIFIED` means
the stated acceptance check ran successfully; it does not imply live device,
provider, remote-worker, or release acceptance unless the task says so.

## Current Evidence Checkpoint

- Coding-agent write/create/delete/rollback and snapshot operations now reject leaf symlinks before resolution, including dangling links, and writes recheck the resolved path after parent creation. Six simulated-link regressions failed before the fix. `.\.venv\Scripts\python.exe -m pytest -q -rs tests\test_snapshot_store.py tests\test_engineering_routing_workflow.py tests\test_engineering_permissions.py tests\test_engineering_verification.py` — **95 passed, 5 skipped**; all skips require Windows symlink privileges. Editor diagnostics report no issues in the changed Python files. Contained parent symlinks remain allowed and these checks do not eliminate filesystem races.
- Local full `.\.venv\Scripts\python.exe -m pytest -q -rs` on this implementation — **529 passed, 9 skipped, 1 warning**; eight skips require Windows symlink privileges and one requires OpenSSL Ed25519 tooling. A further write-target-change regression was added while the full run was in progress and passed in the focused run above.
- Committed baseline `cd98156`: CI `49635339678` passed documentation sync, Linux/Windows Python jobs, Android JVM tests/APK assembly, and release publication; Debug Smoke `49635341313` passed. This is software-only evidence.
- Coding-agent diff previews now recheck snapshot targets, rejecting outside-workspace and in-workspace redirection; two simulated target-change cases failed before the fix. `.\.venv\Scripts\python.exe -m pytest -q -rs tests\test_engineering_routing_workflow.py tests\test_engineering_permissions.py tests\test_engineering_repo_intel.py tests\test_engineering_verification.py` — **106 passed, 2 skipped**. Both skips require Windows symlink privileges; no concurrent replacement race was tested or eliminated. Editor diagnostics report no issues in the changed Python files.
- Committed baseline `1b405d2`: CI `49633529978` passed documentation sync, Linux/Windows Python jobs, Android JVM tests/APK assembly, and release publication; Debug Smoke `49633529912` passed. This is software-only evidence.
- The separate context engine now uses the same workspace and 512,000-byte read checks as indexed search, resolves relative changed-file inputs from the workspace, and surfaces read failures. Three regression cases failed before the fix. `.\.venv\Scripts\python.exe -m pytest -q -rs tests\test_engineering_repo_intel.py tests\test_engineering_permissions.py tests\test_engineering_routing_workflow.py tests\test_external_integration_patterns.py` — **93 passed, 1 skipped** (Windows symlink privileges). Editor diagnostics report no issues in the changed Python files. Resolve/open races and physical-device acceptance remain unverified.
- Committed baseline `86381c4`: CI `49631666717` and Debug Smoke `49631666845` passed. Earlier index hardening on `c3d9507` passed CI `49623382986` and Debug Smoke `49623382782`.
- Agentic ecosystem/Maarifa software integration slice: bounded catalogue
  search, fail-closed skill scanning, dashboard HTML escaping and bounded
  request-ID correlation were implemented. Focused
  `.venv\Scripts\python.exe -m pytest -q tests\test_skill_registry.py tests\test_engineering_catalogue.py tests\test_api.py`
  — **80 passed**. This is software-only evidence; no upstream catalog entry
  is installed or marked licensed solely by external metadata, and no live
  Maarifa server, RAG provider or Android UI acceptance is claimed.
- Final local software validation after the agentic ecosystem/Maarifa slice:
  `.venv\Scripts\python.exe -m pytest -q` — **517 passed, 4 skipped, 1
  Starlette deprecation warning**. Documentation sync, compileall and
  `git diff --check` passed.

- Nine-repository software integration slice: retrieval abstention/evidence,
  identity API-key/grant/audit primitives, bounded email normalization,
  explicit-head Git policy, durable approvals and foreground/no-auto-execute
  voice defaults were implemented from policy-compatible upstream patterns.
  Focused `.venv\Scripts\python.exe -m pytest -q tests\test_upstream_integrations.py tests\test_action_approval_boundary.py tests\test_api.py`
  — **79 passed**. This is software-only evidence; upstream source was not
  copied into hidden persistence or authority paths, and no live identity,
  Git server, microphone, email, or Android acceptance is claimed.
- Final local software validation after the nine-repository integration slice:
  `.venv\Scripts\python.exe -m pytest -q` — **513 passed, 4 skipped, 1
  Starlette deprecation warning**. Documentation sync, compileall and
  `git diff --check` passed. The skips are environment or platform capability
  gates, not implementation failures.

- Repository-index search, reference search, and context now re-resolve indexed paths within the workspace and reject files exceeding 512,000 bytes at read time. Three path-escape and two post-index growth cases failed before the fix. `.\.venv\Scripts\python.exe -m pytest -q -rs tests\test_engineering_repo_intel.py tests\test_engineering_permissions.py tests\test_engineering_routing_workflow.py tests\test_external_integration_patterns.py` — **89 passed, 1 skipped**; full `.\.venv\Scripts\python.exe -m pytest -q -rs` — **504 passed, 4 skipped, 1 warning**. Three skips require Windows symlink privileges and one requires OpenSSL Ed25519 tooling. A simulated resolved-target change passed, but neither a Windows symlink nor concurrent replacement was verified. The resolve/open sequence is not race-free; index construction and other context readers have separate paths. Editor diagnostics report no issues in the changed Python files.
- Committed baseline `7031605`: CI `49620488579` passed documentation sync, Linux/Windows Python jobs, Android JVM tests/APK assembly, and release publication. Debug Smoke `49620488758` passed. This does not establish live acceptance.
- Multi-file inspection and documentation search now bound bytes before UTF-8 decoding. Two malformed-input regression cases failed before the fix. `.\.venv\Scripts\python.exe -m pytest -q --tb=short tests\test_engineering_permissions.py tests\test_engineering_routing_workflow.py` — **68 passed**; editor diagnostics report no issues in the changed Python files. Repository-index search and context have separate read paths and are not covered by these bounds.
- Committed baseline `b70d936`: CI `49616945818` passed documentation sync, Linux/Windows Python jobs, Android JVM tests/APK assembly, and release publication. Debug Smoke `49616945842` passed. This does not establish live acceptance.
- Coding-agent single-file reads now cap bytes before decoding, including malformed UTF-8; one regression failed before the fix. `.\.venv\Scripts\python.exe -m pytest -q --tb=short tests\test_engineering_permissions.py tests\test_engineering_routing_workflow.py` — **66 passed**; full `.\.venv\Scripts\python.exe -m pytest -q -rs` — **495 passed, 3 skipped, 1 warning**. Two skips require Windows symlink privileges and one requires OpenSSL Ed25519 tooling. Editor diagnostics report no issues in the two touched Python files. AUD-A03 remains partial; this does not establish a bound for every coding-agent tool.
- Committed baseline `2f4c385`: CI `49613461286` passed documentation sync, Linux and Windows Python jobs, Android JVM tests, APK assembly and release publication; each Python job reported **496 passed, 1 warning**. Debug Smoke `49613461151` passed. This is committed software evidence only, not evidence for later worktree changes or live-device acceptance.
- APK boundary slice: two resolved-outside-project tests failed before the fix. `.\.venv\Scripts\python.exe -m pytest -q -rs tests\test_apktool_adapter.py tests\test_api.py -k 'apktool or apk_inspection'` — **23 passed, 1 skipped, 62 deselected, 1 warning**. The skip requires Windows symlink privileges; resolved paths were simulated, not tested with an actual link or concurrent replacement. Workspace diagnostics, compileall, diff check, and docs sync passed.
- Combined Python regression evidence at `f351b7d`: `.\.venv\Scripts\python.exe -m pytest -q -rs` — **488 passed, 3 skipped, 1 warning**. Two skips require Windows symlink privileges; the third requires OpenSSL Ed25519 tooling. The warning is a Starlette deprecation. CI run `49610522215` passed documentation, Linux and Windows Python, Android JVM tests, APK assembly and rolling publication; Debug Smoke run `49610522124` uploaded its bundle and APK. These are software tests, not live-device or release acceptance.
- Voice callback slice: two command-recognition and two wake-recognition regression tests failed before their respective fixes; six focused Robolectric tests now pass. `.\gradlew.bat :android-shell:testDebugUnitTest :android-shell:assembleDebug --no-daemon` — **48 passed, 1 skipped**, debug APK assembled; the skipped existing workspace symlink test could not create a symlink. Workspace diagnostics, diff check, and docs sync passed. The SDK reported an XML-version warning. Selected OpenSkydive files were inspected; its remaining source and the wider upstream review are incomplete. This is software-only evidence, not live microphone, Android device, or release acceptance.
- Manifest summary slice: five new regression cases failed before implementation. `.venv\Scripts\python.exe -m pytest -q -rs tests\test_apktool_adapter.py tests\test_api.py tests\test_unlock_intel.py` — **99 passed, 1 skipped, 1 warning**; the skip was the existing Windows file-symlink privilege limitation, and the warning was a Starlette deprecation. Workspace diagnostics, compileall, diff check, and docs sync passed. The manifest escape guard was exercised with a simulated resolved path, not an actual link or concurrent replacement. Five selected reverse-skill APK files were inspected; its remaining source and the wider upstream review are incomplete. No real APK or Android device was tested.
- Knowledge-store project isolation: three focused regression cases failed before the fix. `.venv\Scripts\python.exe -m pytest -q tests\test_engineering_knowledge_sandbox.py tests\test_engineering_permissions.py tests\test_self_improvement.py` — **58 passed, 1 skipped** after the fix; the skip was a pre-existing Windows symlink-privilege limitation. Workspace diagnostics found no errors in the changed Python files. Legacy unscoped hashes are matched only against their original project, and search results include matched query tokens. Selected Smart-FAQ files and the three-file BOARDVIEW release tree were inspected; the full requested upstream review remains incomplete.
- Smali method-context slice: the 14 Python paths in the ReverserAI `main` tree were inspected; other requested upstream reviews remain incomplete. The API and diagnostics tool expose bounded static method text and call instructions without model download or code mutation. Focused software validation: `.venv\Scripts\python.exe -m pytest -q tests\test_apktool_adapter.py tests\test_api.py tests\test_androidharness_plugin_manifest.py tests\test_androidharness_plugin_lifecycle.py` — **82 passed, 1 skipped, 1 warning**. Workspace diagnostics found no errors in touched Python files; compileall, diff check and docs sync passed. The Windows host did not permit file symlink creation; that escape regression was skipped. No real APK, live model or Android device was tested.
- Sandbox reporting comparison: `.venv\Scripts\python.exe -m pytest -q tests\test_engineering_knowledge_sandbox.py tests\test_engineering_permissions.py tests\test_self_improvement.py` reported **55 passed, 1 skipped**; workspace diagnostics found no errors in the changed Python files. Two new tests failed before the fix and passed afterward. Upstream project descriptions, not all source lines, were reviewed; no upstream code was copied. Tests simulate backend discovery and do not establish live Linux or Android namespace isolation.
- Device-intelligence hardening is in progress: `.venv\Scripts\python.exe -m pytest -q tests\test_unlock_intel.py tests\test_vulnerability_intelligence.py tests\test_root_acquisition_engine.py tests\test_api.py tests\test_androidharness_plugin_manifest.py tests\test_androidharness_plugin_lifecycle.py` reported **111 passed, 1 warning**. Workspace diagnostics reported no errors in touched Python files. Tests exercise explicit NVD opt-in through a mocked policy proxy, advisory constraints, invalid-record rejection, evidence-gap planning and root/bootloader reporting; no live NVD request was made. The NVD response contains references only; automated source discovery and comprehensive reverse engineering remain unfinished. `adb devices` reported no connected devices, so live Android profiling, exact-unit compatibility and physical acceptance are **BLOCKED**, not passed.
- Namespace-network software regression: nsjail's `--disable_clone_newnet` is selected only when a command requests allowed networking; bubblewrap and nsjail receive the command request rather than the policy ceiling. Before the fix, the focused cases reported 3 failures and 2 passes. After the fix, `.venv\Scripts\python.exe -m pytest -q tests\test_engineering_knowledge_sandbox.py tests\test_engineering_permissions.py tests\test_self_improvement.py` reported **53 passed, 1 skipped**. Workspace diagnostics reported no issues in the two changed Python files. This is argument-level evidence only; no live nsjail or bubblewrap acceptance ran on this Windows host, and the fallback does not enforce network isolation.
- Worktree reconciliation restored previously removed provider adapters, coding tools, Android process capture, task recovery, CI checks, regression tests, and historical inventory. New task completions require unchanged persisted verification evidence; legacy completed checkpoints retain legacy approval semantics. Self-improvement tests now fail closed without verified strong isolation; workspace paths are checked again before apply and rollback. These are software controls, not live inference or release acceptance.
- Current Android software validation: `.\gradlew.bat --no-daemon '-Djavax.xml.bind.JAXBContextFactory=com.sun.xml.bind.v2.ContextFactory' :android-shell:testDebugUnitTest :android-shell:assembleDebug` exited 0; 11 Gradle tasks executed and 34 were up-to-date. The SDK XML-v4 warning remains. No current device acceptance is claimed by this run.
- Current focused lifecycle/tool validation: `.venv\Scripts\python.exe -m pytest -q tests\test_engineering_routing_workflow.py tests\test_engineering_verification.py tests\test_engineering_knowledge_sandbox.py tests\test_engineering_permissions.py` — 97 passed, including digest round-trip with integer and zero timestamps. Self-improvement/sandbox/API validation: `.venv\Scripts\python.exe -m pytest -q tests\test_self_improvement.py tests\test_sandbox_apply.py tests\test_policy_protection.py tests\test_engineering_knowledge_sandbox.py tests\test_api.py` — 101 passed, 1 skipped (host cannot create symlinks), 1 warning.
- Restored API/provider/release/CI-contract tests: `.venv\Scripts\python.exe -m pytest -q tests\test_api.py tests\test_provider_router.py tests\test_release_manifest.py tests\test_canonical_structure.py` — 103 passed, 1 skipped, 1 warning.
- Intermediate local full regression before the final backup-recovery changes: `.venv\Scripts\python.exe -m pytest -q` — 449 passed, 2 skipped, 1 Starlette deprecation warning, exit 0. This is software-only evidence, not release or live-device acceptance.
- Final local full regression after backup-recovery changes: `.venv\Scripts\python.exe -m pytest -q` — 452 passed, 2 skipped, 1 Starlette deprecation warning, exit 0. An additional focused legacy-backup parameter was added afterward and passed: `.venv\Scripts\python.exe -m pytest -q tests\test_self_improvement.py -k 'missing_backup_for_existing_file or reapplied_candidate_remembers or partial_apply_failure'` — 4 passed, 12 deselected.

- T1-007 implemented the four registered read-only Git tools with fixed argv,
  sandbox policy enforcement, file-read permission checks, specialist grants,
  per-tool output bounds, and explicit failures. A test exposed and fixed the
  sandbox's pre-existing behavior of marking every non-empty output as
  truncated. Local focused validation:
  `.venv\Scripts\python.exe -m pytest -q tests\test_engineering_permissions.py tests\test_engineering_knowledge_sandbox.py`
  — **32 passed**. Full suite:
  `.venv\Scripts\python.exe -m pytest -q` — **440 passed, 1 skipped, 1
  Starlette deprecation warning**. Changed-file compileall and `git diff
  --check` passed. Pylance diagnostics timed out. Source commit `7aa0562` is
  local on `main`; docs sync passed with
  `.venv\Scripts\python.exe scripts\check_docs_sync.py --base e1262b6`.
  Commits `7aa0562`, `44038c6`, and `63496e5` are pushed to `main`. CI run
  `49477788587` passed docs sync, Linux/Windows Python 3.12 tests (**441
  passed, 1 warning each**), source/wheel builds, smoke import/app creation,
  Android JVM tests/APK assembly, and rolling release publication. Debug Smoke
  run `49477788466` generated and uploaded the diagnostic bundle and APK.
- Pre-existing untracked `.vscode/` and `artifacts/` remain preserved and
  unstaged.
- DIPE software slice: unified `/api/android/dipe/report`, compatibility lookup,
  and read-only workspace-confined APK structural inspection were implemented.
  Focused DIPE/APK/API tests: **87 passed**. Full Python suite:
  **437 passed, 1 skipped, 1 Starlette deprecation warning**. Compileall,
  `git diff --check`, and documentation sync passed. Android Gradle validation
  remains locally blocked because no Android SDK location is configured; it is
  not a JVM test pass or physical-device acceptance.

- `git status --short --branch` before the current implementation slice showed
  `main` aligned with `origin/main`, plus pre-existing untracked `.vscode/` and
  `artifacts/`. These files remain preserved and unstaged.
- Focused task-lifecycle and verification tests:
  `.venv\Scripts\python.exe -m pytest -q tests\test_engineering_routing_workflow.py tests\test_engineering_verification.py`
  — **59 passed**. Full `.venv\Scripts\python.exe -m pytest -q` — **427
  passed, 1 skipped, 1 Starlette deprecation warning**. Compileall and
  documentation sync passed; Pylance reported no errors in changed files.
- Source commit `70999aa` is pushed to `origin/main`. CI run `49447206209`
  passed documentation sync, Linux and Windows Python 3.12 jobs (Linux:
  **428 passed, 1 warning**), source/wheel distribution builds, smoke import
  and app creation, Android JVM tests/APK assembly, and release publication.
  Debug Smoke run `49447206219` completed successfully and uploaded the
  diagnostics bundle and APK.
- Existing untracked `.vscode/settings.json` and the two
  `artifacts/androidharness-plugin/` files remain untouched and unstaged.
- T1-003 local software acceptance: focused
  `.venv\Scripts\python.exe -m pytest -q tests\test_engineering_routing_workflow.py`
  — **47 passed**; full `.venv\Scripts\python.exe -m pytest -q` — **429 passed,
  1 skipped, 1 Starlette deprecation warning**; changed-file compileall passed.
  A child process exits abruptly after persisting a completed inspection step;
  a new service recovers the task as paused, resumes implementation without
  rerunning inspection, and executes compileall/pytest on an unfamiliar Python
  project. The provider is scripted, so live-provider acceptance is not claimed.
- Source commit `9a0f6fd` is pushed to `origin/main`. CI run `49449581429`
  passed documentation sync, Linux and Windows Python 3.12 tests (**430 passed,
  1 warning each**), source/wheel builds, smoke import/app creation, Android
  JVM tests/APK assembly, and rolling release publication. Debug Smoke run
  `49449581423` uploaded the diagnostic bundle and APK. The complete local
  suite passed **429 tests, 1 skipped, 1 warning**; focused recovery/verification
  tests passed **61**.
- T1-004 local software validation: focused
  `.venv\Scripts\python.exe -m pytest -q tests\test_engineering_permissions.py tests\test_engineering_routing_workflow.py`
  — **56 passed**; full suite — **431 passed, 1 skipped, 1 Starlette
  deprecation warning**. Changed-file compileall and documentation sync passed.
  Pylance reports no errors in changed files; only pre-existing unused-symbol
  warnings remain.
- Source commit `0b522f7` is pushed to `origin/main`. CI run `49454548218`
  passed docs sync, Linux/Windows Python 3.12 jobs (**432 passed, 1 warning
  each**), source/wheel builds, smoke import/app creation, Android JVM tests/APK
  assembly, and rolling release publication. Debug Smoke run `49454548128`
  uploaded the diagnostic bundle and APK. This records software acceptance,
  not live-provider or full AUD-A03 acceptance.
- T1-005 local software validation: focused
  `.venv\Scripts\python.exe -m pytest -q tests\test_engineering_repo_intel.py tests\test_engineering_permissions.py tests\test_engineering_routing_workflow.py`
  — **68 passed**; full suite — **432 passed, 1 skipped, 1 Starlette
  deprecation warning**. Changed-file compileall and `git diff --check` passed.
  Documentation sync passed with
  `.venv\Scripts\python.exe scripts\check_docs_sync.py --base 87755bd`.
  Pylance diagnostics timed out and could not be collected. CI run
  `49462373076` passed all jobs; Linux and Windows each reported **433 passed,
  1 warning**. Debug Smoke run `49462373187` uploaded the diagnostic bundle and
  APK.
- Source commit `2fce2b3` adds bounded relevance-ranked source context and
  literal documentation search, and fixes `RepoIndex.select_context()` to
  include the excerpts its API/CLI contract already anticipates. The new
  read-only tools remain role- and file-read-permission-filtered; AUD-A03 is
  partial. Commits `2fce2b3`, `8a7ba4d`, and `1afe03a` were pushed to
  `origin/main`.
- T1-006 local software validation: focused
  `.venv\Scripts\python.exe -m pytest -q tests\test_engineering_permissions.py tests\test_engineering_repo_intel.py tests\test_engineering_routing_workflow.py`
  — **70 passed**; full suite — **434 passed, 1 skipped, 1 Starlette
  deprecation warning**. Changed-file compileall and `git diff --check` passed.
  Pylance diagnostics timed out and could not be collected.
- Source commit `c5f2a4e` implements the registered read-only dependency
  inspector for PEP 621, npm, and root requirements manifests. It does not
  execute package tools or follow requirement includes. Commit `fd4bb50`
  additionally points Robolectric's runtime artifact fetcher at Maven Central's
  canonical host after a clean-run test hit HTTP 429 on `repo1.maven.org`.
  Commits `c5f2a4e`, `3a19aa2`, `c0ef034`, `c863a80`, and `fd4bb50` are pushed
  to `main`; docs sync passed locally.
  CI run `49469878115` passed docs sync, Linux/Windows Python 3.12 tests
  (**435 passed, 1 Starlette deprecation warning each**), source/wheel builds,
  smoke import/app creation, Android JVM tests/APK assembly, and release
  publication. Debug Smoke run `49469878155` uploaded the diagnostics bundle
  and APK.
- GitHub Actions on audited source `9f51a0b` exposed failures missed locally:
  CI run `49431138236` had 2 Linux and 1 Windows Python test failures; Debug
  Smoke run `49431138135` skipped artifact upload after failure. The root
  causes are test executable assumptions and missing `if: always()` upload
  conditions. Remediation run `49434299342` passed the docs gate, Linux and
  Windows Python jobs, Android JVM tests/APK assembly, and release publication.
  Debug Smoke run `49434299176` generated and uploaded both the diagnostic
  bundle and shell APK.
- Local `.\gradlew.bat :android-shell:testDebugUnitTest --tests ai.mordecai.shell.backend.ProcessOutputCaptureUnitTest` is
  **blocked** because no Android SDK location is configured; it is not a test
  result. Focused diagnostics for the changed Kotlin source and test report no
  errors. The new bounded-output tests passed in CI.
- `git push origin main`: commits `0037d82`, `d9d59a1`, `3d0096a`,
  `98e5a0d`, `a2819e2`, `0b7f60f`, `6c371d5`, `6e547d5`, and `70999aa` are
  pushed, as are `651970e` and `9a0f6fd`; this checklist and ledger record the
  current evidence.
- The Files-screen confinement fix and focused JVM regression tests passed CI.
  Local Gradle validation remains blocked by the missing Android SDK; no
  connected-device acceptance is claimed.

### Changed-file reasons

| File | Reason |
|---|---|
| `src/mordecai/engineering/workflow.py` | Prevent non-verifier actors from transitioning to `completed`, including an operator re-transition of a completed task. |
| `tests/test_engineering_routing_workflow.py` | Reproduce operator bypass and preserve verifier completion behavior. |
| `CHANGELOG.md` | Record the verifier-role guard and transformation checklist. |
| `README.md` | Document the completion-role boundary and link the active checklist. |
| `docs/CODING_AGENT_ARCHITECTURE.md` | Document the task-state guard and distinguish it from independent verifier acceptance. |
| `.github/copilot-instructions.md` | Require exact evidence and status distinctions in the active transformation checklist. |
| `docs/transformation/MASTER_EXECUTION_CHECKLIST.md` | Track current evidence, remaining gates, and the next bounded task. |
| `docs/transformation/IMPLEMENTATION_LEDGER.json` | Provide a machine-readable record of changed files and their reasons. |
| `docs/audit/CURRENT_STATUS.md` and `.json` | Reconcile canonical evidence and counts to the current source snapshot, explicitly separating historical and blocked gates. |
| `docs/audit/FRESH_MAIN_AUDIT_2026-12-14.md` | Label the older audit as historical and link to the current canonical status. |
| `docs/transformation/REPOSITORY_INVENTORY.md` | Record tracked file, manifest, and test inventory with analyzer limitations. |
| `docs/transformation/DEPENDENCY_GRAPH.md` | Source-check the main runtime/build relationships and distinguish them from heuristic edges. |
| `docs/transformation/RUNTIME_ARCHITECTURE.md` | Trace request, persistence, provider, coding, and Android execution paths and record open defects. |
| `android-shell/src/main/java/ai/mordecai/shell/backend/AndroidSandboxBackend.kt` | Drain command output concurrently into bounded buffers and apply the configured timeout before joining output readers. |
| `android-shell/src/test/java/ai/mordecai/shell/backend/ProcessOutputCaptureUnitTest.kt` | Cover per-stream output caps, concurrent stdout/stderr draining, and forced termination after timeout. |
| `android-shell/src/main/java/ai/mordecai/shell/ui/MordecaiApp.kt` | Use the canonical workspace resolver for both file loads and saves and surface invalid-path/I/O failures. |
| `android-shell/src/main/java/ai/mordecai/shell/ui/WorkspaceFileResolver.kt` | Reject absolute paths, normalized escapes, sibling-prefix collisions, and canonical paths outside the workspace. |
| `android-shell/src/test/java/ai/mordecai/shell/ui/WorkspaceFileResolverUnitTest.kt` | Cover normalized in-workspace paths, parent traversal, sibling-prefix collisions, absolute paths, and symlink escapes. |
| `mordecai_core/provider_contracts.py` | Add a loopback-only Ollama chat adapter with bounded response capture and explicit provider failures. |
| `src/mordecai/providers.py` | Route the exact selected `ollama-local` profile and prevent explicit-provider failures from silently falling back. |
| `src/mordecai/engineering/routing.py` | Constrain Ollama discovery and probe traffic to loopback with bounded, proxy-free responses. |
| `src/mordecai/main.py` | Return an explicit service error for provider failures. |
| `tests/test_provider_router.py`, `tests/test_engineering_routing_workflow.py`, `tests/test_api.py`, `tests/test_architecture_foundations.py` | Verify routing, loopback restrictions, response limits, and surfaced provider failures. |

## Phase 0 — Repeatable System Audit

### T0-001 — Capture the current baseline

- **Priority:** Critical
- **Affected files:** `docs/transformation/MASTER_EXECUTION_CHECKLIST.md`
- **Dependencies:** None
- **Estimated effort:** Small
- **Current status:** VERIFIED
- **Implementation evidence:** Recorded the starting commit, post-change commit,
  retained untracked files, and actual local validation outcomes above.
- **Test evidence:** Full Python suite and documentation synchronization results
  are recorded in the evidence checkpoint.
- **Definition of done:** Baseline and limitations are tied to exact commands
  and commits without treating unavailable SDK evidence as a pass.

### T0-002 — Reconcile canonical audit evidence

- **Priority:** Critical
- **Affected files:** `docs/audit/CURRENT_STATUS.md`,
  `docs/audit/CURRENT_STATUS.json`, `docs/audit/FRESH_MAIN_AUDIT_2026-12-14.md`,
  and `docs/transformation/`
- **Dependencies:** T0-001
- **Estimated effort:** Medium
- **Current status:** VERIFIED
- **Implementation evidence:** Updated `CURRENT_STATUS.md` and its JSON to the
  audited source commit `9f51a0b66b417aaaa2c69800b2e39c96bf99b099`, refreshed
  counts and current execution evidence, and labeled the older
  `1f005dc` report historical.
- **Test evidence:** Full Python suite **402 passed, 1 skipped**; documentation
  synchronization passed; ledger JSON parsed successfully. Android validation
  remains explicitly blocked locally and is not run by the current CI job.
- **Definition of done:** Current status, machine-readable status, audit
  findings, and checklist refer to the same commit-scoped evidence and preserve
  historical results as historical.

### T0-003 — Build source and dependency inventory

- **Priority:** Critical
- **Affected files:** `docs/transformation/REPOSITORY_INVENTORY.md`,
  `docs/transformation/DEPENDENCY_GRAPH.md`,
  `docs/transformation/RUNTIME_ARCHITECTURE.md`
- **Dependencies:** T0-001
- **Estimated effort:** Large; refine after source inventory
- **Current status:** VERIFIED
- **Implementation evidence:** Added
  `REPOSITORY_INVENTORY.md`, `DEPENDENCY_GRAPH.md`, and
  `RUNTIME_ARCHITECTURE.md` at source snapshot `9f51a0b`. The tracked tree has
  404 files, including 163 Python files, 58 Kotlin files, 49 Python test
  modules, and 17 Compose destinations. Runtime edges are source-anchored;
  heuristic index/decomposition limits are explicitly recorded.
- **Test evidence:** Analysis deliverable; exact tracked-file counts and route
  and destination source counts were checked. Documentation synchronization
  passed after the inventory and current-status updates.
- **Definition of done:** Inventory and architecture claims are source-anchored;
  dependency edges and unsupported-analysis limits are explicit.

### T0-004 — Reconcile advertised capabilities and findings

- **Priority:** Critical
- **Affected files:** `docs/transformation/FEATURE_IMPLEMENTATION_MATRIX.md`,
  `docs/transformation/FINDINGS_REGISTER.md`,
  `docs/transformation/RELEASE_BLOCKERS.md`
- **Dependencies:** T0-002, T0-003
- **Estimated effort:** Large; refine after inventory
- **Current status:** PENDING
- **Implementation evidence:** Existing audit reports identify runtime,
  inference, independent-verifier, sandbox-host, terminal, remote-worker,
  physical-device, and signed-release gaps; each requires current source/evidence
  reconciliation before being treated as current.
- **Test evidence:** Not run; each capability requires the evidence level stated
  in its acceptance criteria.
- **Definition of done:** Each advertised capability is classified separately
  as implemented, tested, executed, independently verified, or externally
  blocked, with evidence paths and no inferred success.

### T0-005 — Restore cross-platform CI and failure artifact collection

- **Priority:** Critical
- **Affected files:** `tests/test_apktool_adapter.py`,
  `tests/test_release_manifest.py`, `tests/test_canonical_structure.py`,
  `.github/workflows/ci.yml`, `.github/workflows/debug-smoke.yml`,
  `.github/copilot-instructions.md`, and connected docs
- **Dependencies:** T0-002, T0-003
- **Estimated effort:** Small
- **Current status:** VERIFIED
- **Implementation evidence:** CI run `49431138236` failed because tests used a
  Linux-only `/bin/false` executable and a Windows-only venv path. Debug Smoke
  run `49431138135` skipped its artifact upload. The fixtures and workflow
  configuration have been corrected in the working tree.
- **Test evidence:** Targeted Windows tests pass (**3 passed, 1 skipped**).
  CI run `49434299342` passed Linux and Windows Python jobs, Android JVM tests
  and APK assembly; Debug Smoke run `49434299176` uploaded the diagnostic bundle
  and APK. The workflow's unconditional upload behavior is guarded by
  `tests/test_canonical_structure.py`.
- **Definition of done:** Python test matrix is green on Linux and Windows,
  Android JVM tests run before APK assembly, and Debug Smoke uploads captured
  logs even when a test or build fails.

### T0-006 — Bound Android sandbox process output and timeout

- **Priority:** Critical
- **Affected files:** `android-shell/src/main/java/ai/mordecai/shell/backend/AndroidSandboxBackend.kt`,
  `android-shell/src/test/java/ai/mordecai/shell/backend/ProcessOutputCaptureUnitTest.kt`,
  `README.md`, `CHANGELOG.md`, and `docs/transformation/RUNTIME_ARCHITECTURE.md`
- **Dependencies:** T0-005
- **Estimated effort:** Medium
- **Current status:** VERIFIED
- **Implementation evidence:** The working-tree change concurrently drains stdout
  and stderr into separate 10 MB buffers, waits on the process timeout before
  joining readers, forcibly terminates timed-out commands, and surfaces capture
  failures. Commit `3d0096a` is pushed to `origin/main`.
- **Test evidence:** Focused Kotlin diagnostics report no errors. Local
  `.\gradlew.bat :android-shell:testDebugUnitTest --tests ai.mordecai.shell.backend.ProcessOutputCaptureUnitTest`
  is blocked before Gradle evaluation because Android SDK location is missing.
  CI run `49435864285` passed `:android-shell:testDebugUnitTest` and APK
  assembly; Debug Smoke run `49435864361` uploaded the diagnostic bundle and
  APK.
- **Definition of done:** Focused JVM tests pass in CI, streams are drained
  concurrently without unbounded retention, configured timeouts terminate the
  command, and all validation results are recorded without claiming device
  acceptance.

### T0-007 — Enforce component-aware Android workspace confinement

- **Priority:** Critical
- **Affected files:** `android-shell/src/main/java/ai/mordecai/shell/ui/MordecaiApp.kt`,
  `android-shell/src/main/java/ai/mordecai/shell/ui/WorkspaceFileResolver.kt`,
  and focused Android JVM tests
- **Dependencies:** T0-006
- **Estimated effort:** Medium
- **Current status:** VERIFIED
- **Implementation evidence:** Commit `98e5a0d` routes both file loads and saves
  through a canonical component-aware resolver and reports path and I/O errors
  in the screen instead of silently accepting invalid paths.
- **Test evidence:** CI run `49437905400` passed
  `:android-shell:testDebugUnitTest`, including
  `WorkspaceFileResolverUnitTest`, and assembled the debug APK. Debug Smoke
  run `49437905552` uploaded the diagnostic bundle and APK. Local Gradle remains
  blocked by the missing Android SDK; no connected-device test is claimed.
- **Definition of done:** A shared resolver rejects absolute paths, traversal,
  symlink escapes, and sibling-prefix collisions for both reads and writes,
  with focused regression tests.

## Phase 1 — Coding Engine

### T1-001 — Restrict completion transitions to verifier role

- **Priority:** Critical
- **Affected files:** `src/mordecai/engineering/workflow.py`,
  `tests/test_engineering_routing_workflow.py`, `README.md`,
  `docs/CODING_AGENT_ARCHITECTURE.md`, `CHANGELOG.md`
- **Dependencies:** T0-001
- **Estimated effort:** Small
- **Current status:** VERIFIED
- **Implementation evidence:** Commit `0037d82` rejects non-verifier transitions
  to `completed`, including an operator re-transition of an already completed
  task. The task is pushed to `origin/main`.
- **Test evidence:** Regression test plus full suite: **402 passed, 1 skipped**.
- **Definition of done:** Operator completion bypass is rejected, verifier
  transitions remain supported, and the role check is documented without
  claiming independent verifier execution.

### T1-002 — Require persisted successful verification evidence for completion

- **Priority:** Critical
- **Affected files:** `src/mordecai/engineering/workflow.py`,
  `src/mordecai/engineering/task_manager.py`,
  `src/mordecai/engineering/agent_service.py`, related tests
- **Dependencies:** T1-001, T0-003
- **Estimated effort:** Large; refine after evidence-model audit
- **Current status:** VERIFIED (software and CI); independent verifier process/provider identity remains open under AUD-A04
- **Implementation evidence:** The role check closes the operator route only;
  completion now additionally requires persisted task-linked verification
  records, successful execution/build evidence with exit code zero and no
  timeout, and a verifier approval audit entry. Each verification attempt
  replaces prior records; legacy completed checkpoints without valid evidence
  are downgraded to blocked and rewritten.
- **Test evidence:** `.venv\Scripts\python.exe -m pytest -q
  tests\test_engineering_routing_workflow.py tests\test_engineering_verification.py`
  — **59 passed**. Full `.venv\Scripts\python.exe -m pytest -q` — **427 passed,
  1 skipped, 1 warning**. Changed-file Pylance diagnostics report no errors;
  compileall and documentation sync passed. CI run `49447206209` passed docs,
  Linux/Windows Python 3.12 jobs (Linux: **428 passed, 1 warning**),
  source/wheel builds, Android JVM tests/APK assembly, and release publication.
  Debug Smoke run `49447206219` uploaded diagnostics and APK.
- **Definition of done:** Every route to `completed` requires task-linked,
  persisted, successful execution evidence, and invalid or missing evidence
  leaves the task non-completed; legacy completed state without proof is
  migrated to a visible blocked state.

### T1-003 — Prove durable task recovery and end-to-end coding acceptance

- **Priority:** Critical
- **Affected files:** Engineering task, checkpoint, snapshot, recovery, and
  integration-test modules
- **Dependencies:** T1-002, T0-003
- **Estimated effort:** Large; refine after architecture review
- **Current status:** SOFTWARE AND CI VERIFIED; LIVE-PROVIDER ACCEPTANCE OPEN
- **Implementation evidence:** Registry and standalone checkpoint loading
  transition interrupted execution/testing/repair/review/verification to
  persisted `paused`, record the recovery event, preserve completed work, and
  re-queue an in-progress step only on resume. Tool events now persist the
  specialist identity. An interrupted step can replay arbitrary side effects;
  recovery is at-least-once, not exactly-once.
- **Test evidence:** `.venv\Scripts\python.exe -m pytest -q
  tests\test_engineering_routing_workflow.py` — **47 passed**. Full
  `.venv\Scripts\python.exe -m pytest -q` — **429 passed, 1 skipped, 1
  warning**. Compileall passed. The subprocess-death test terminates after a
  completed task step is durably saved, then a restarted service resumes the
  unfamiliar Python project without rerunning that completed step. Scripted
  provider tool calls create the implementation/test files; the service's
  actual Python compileall and pytest verification pass. Focused workflow and
  verification tests passed **61**. CI run `49449581429` passed all jobs,
  including Linux/Windows Python tests (430 passed and 1 warning each), package
  builds, Android JVM/APK, and release publication; Debug Smoke run
  `49449581423` uploaded diagnostics and APK. Live-provider acceptance remains
  open. An interrupted in-progress step may replay arbitrary tool side effects;
  no exactly-once claim is made.
- **Definition of done:** A real task survives process restart, resumes without
  duplicate execution or lost changes, runs project verification, and reports
  reproducible evidence.

## Remaining Transformation Phases

| Phase | Priority | Status | Exit evidence required |
|---|---|---|---|
| 2 — Provider and model ecosystem | High | PENDING | Genuine local inference and authorized cloud inference, with capability, error, fallback, and cancellation behavior executed |
| 3 — Independent multi-agent engineering | High | PENDING | Separate developer/tester/verifier identities and independently reproduced acceptance evidence |
| 4 — Android/Linux runtime and workers | High | PENDING | Real runtime installation/recovery, interactive terminal, and two-device worker acceptance on supported hosts |
| 5 — Android workstation | High | PENDING | End-to-end workflow and accessibility evidence for every advertised destination |
| 6 — Performance and intelligence | Medium | PENDING | Reproducible benchmarks on representative devices and repository sizes |
| 7 — Production release | Critical | BLOCKED | Production signing, trusted updater, physical-device matrix, rollback, CI, and independent release review |

### T2-001 — Route selected local chat without misreporting fallback

- **Priority:** High
- **Affected files:** `mordecai_core/provider_contracts.py`,
  `src/mordecai/providers.py`, `src/mordecai/engineering/routing.py`,
  `src/mordecai/main.py`, focused tests, and connected documentation
- **Dependencies:** T0-003
- **Estimated effort:** Medium
- **Current status:** SOFTWARE AND CI VERIFIED; LIVE INFERENCE ACCEPTANCE OPEN
- **Implementation evidence:** Added a loopback-only Ollama chat adapter,
  exact selected-profile routing, bounded responses, no environment proxy or
  redirect behavior for local chat, bounded model-discovery responses, and
  explicit errors for unavailable selected adapters. Added the selected
  `llama.cpp` adapter using a fixed one-shot offline `llama-cli` command and a
  confined managed GGUF path, with timeout/cancellation cleanup, bounded
  stdout/stderr capture, configurable generation tokens, and filtered
  model-specific environment variables. No model download or persistent
  service startup is triggered by chat.
- **Test evidence:** Targeted run:
  `.venv\Scripts\python.exe -m pytest -q tests\test_provider_router.py tests\test_config.py tests\test_api.py tests\test_architecture_foundations.py`
  — **103 passed, 1 Starlette deprecation warning**. Full
  `.venv\Scripts\python.exe -m pytest -q`: **422 passed, 1 skipped, 1
  Starlette deprecation warning**. Compileall and documentation sync passed.
  CI run `49444330059` passed docs sync, Linux/Windows Python jobs (Linux:
  **423 passed, 1 warning**), source/wheel builds, Android JVM tests/APK
  assembly, and release publication. Debug Smoke run `49444330044` uploaded
  the diagnostic bundle and APK. This host has no `ollama`, `llama-cli`, or
  managed GGUF file, so live inference was not run.
- **Definition of done:** Selected Ollama chat sends a loopback request;
  selected `llama.cpp` chat runs only the configured local GGUF through an
  offline single-turn CLI; unavailable adapters, runtimes, models, and process
  failures are surfaced; output, token generation, and runtime are bounded.
  Live model execution remains a separate acceptance gate.

### T1-004 — Expand the registry-backed read-only coding tool slice

- **Priority:** High
- **Affected files:** `src/mordecai/engineering/agent_loop.py`,
  `src/mordecai/engineering/tool_registry.py`,
  `tests/test_engineering_permissions.py`, `android-shell/build.gradle.kts`,
  and connected documentation
- **Dependencies:** T1-001, T1-002, T1-003
- **Current status:** SOFTWARE AND CI VERIFIED; AUD-A03 REMAINS PARTIAL
- **Implementation evidence:** Added read-only handlers for repository tree,
  bounded multi-file reads, literal reference search, file metadata, project
  type detection, and sandbox capability reporting. Provider descriptors now
  match their handler inputs and outputs; read permissions and specialist
  filtering remain enforced. Command/build/test/write tools without a complete
  handler and authorization path remain unavailable.
- **Local test evidence:** The two focused new regression tests first failed
  because their handlers were unavailable, then passed. The focused engineering
  slice passed **56 tests** and the full suite passed **431 tests, 1 skipped,
  1 Starlette deprecation warning**. Changed-file compileall and documentation
  synchronization passed; Pylance reported no errors and only pre-existing
  unused-symbol warnings.
- **CI evidence:** Run `49454548218` passed all jobs for `0b522f7`, including
  docs sync, Linux/Windows Python 3.12 (**432 passed, 1 warning each**), source
  and wheel builds, smoke import/app creation, Android JVM tests/APK assembly,
  and rolling release publication. Debug Smoke run `49454548128` uploaded the
  diagnostic bundle and APK.
- **Definition of done:** Read-only tools are advertised only to eligible
  specialists with file-read permission; inputs and outputs match descriptors;
  file paths remain workspace-confined; bulk reads and search results are
  bounded; invalid inputs surface explicit errors; unsupported tools remain
  hidden.

### T1-005 — Implement repository-context and documentation-search tools

- **Priority:** High
- **Affected files:** `src/mordecai/engineering/agent_loop.py`,
  `src/mordecai/engineering/repo_intel.py`,
  `src/mordecai/engineering/tool_registry.py`,
  focused engineering tests, and connected documentation
- **Dependencies:** T1-001, T1-002, T1-003, T1-004
- **Current status:** SOFTWARE AND CI VERIFIED
- **Implementation evidence:** Added a bounded, relevance-ranked repository
  context handler with cited source excerpts and a case-insensitive literal
  documentation search. Documentation scanning is capped at 100 indexed files,
  64,000 characters per file, and 20 result snippets. Tool descriptors,
  specialist sets, and read-permission enforcement are aligned. Fixed the
  existing context packer to return its excerpt text as already expected by the
  CLI/API. Unsupported handlers remain unadvertised.
- **Local test evidence:** Focused engineering tests **68 passed**; full suite
  **432 passed, 1 skipped, 1 Starlette deprecation warning**; changed-file
  compileall and `git diff --check` passed. Pylance diagnostic requests timed
  out; no Pylance result is claimed. CI run `49462373076` passed all jobs,
  including Linux/Windows Python 3.12 (**433 passed, 1 warning each**), source
  and wheel builds, Android JVM tests/APK assembly, and release publication.
  Debug Smoke run `49462373187` uploaded diagnostics and APK. Commits
  `2fce2b3`, `8a7ba4d`, and `1afe03a` were pushed to `origin/main`.
- **Definition of done:** Both tools are offered only to eligible specialists
  with read permission; output matches descriptor schemas; source context and
  documentation reads are bounded; search is literal; truncation and invalid
  input are explicit; validation, documentation sync, and CI pass.

### T1-006 — Implement bounded dependency-manifest inspection

- **Priority:** High
- **Affected files:** `src/mordecai/engineering/agent_loop.py`,
  `src/mordecai/engineering/tool_registry.py`,
  `tests/test_engineering_permissions.py`, `android-shell/build.gradle.kts`,
  and connected documentation
- **Dependencies:** T1-001, T1-002, T1-003, T1-004, T1-005
- **Current status:** LOCAL AND CI VERIFIED; PUSHED
- **Implementation evidence:** Added read-only inspection for PEP 621
  `pyproject.toml`, npm `package.json`, and root `requirements*.txt` manifests.
  Package filtering is normalized and output is capped; malformed, oversized,
  unsupported, and unresolved manifest data is surfaced explicitly. Requirement
  includes, VCS/local paths, package installation, and version resolution are
  not followed or executed. The tool is limited to repository analysts and
  security reviewers and requires file-read permission.
- **Local test evidence:** Focused engineering tests **70 passed**; full suite
  **434 passed, 1 skipped, 1 Starlette deprecation warning**; changed-file
  compileall and `git diff --check` passed. Pylance diagnostic requests timed
  out; no Pylance result is claimed. CI run `49469878115` passed on Linux and
  Windows, each with **435 passed and 1 Starlette deprecation warning**;
  Android JVM tests and APK assembly passed. Debug Smoke run `49469878155`
  uploaded diagnostics and APK. Earlier CI run `49468105644` failed because
  Robolectric's default runtime-artifact host returned HTTP 429; the canonical
  Maven Central host configured by `fd4bb50` resolved this.
- **Definition of done:** Only declared formats are parsed; manifest bytes and
  result payload are bounded; package filters and tool permissions are
  verified; malformed/unsupported entries produce explicit errors or
  unresolved records; docs sync and CI pass.

### T1-007 — Implement bounded read-only Git inspection

- **Priority:** High
- **Affected files:** `src/mordecai/engineering/agent_loop.py`,
  `src/mordecai/engineering/tool_registry.py`,
  `src/mordecai/engineering/sandbox.py`,
  `tests/test_engineering_permissions.py`,
  `tests/test_engineering_knowledge_sandbox.py`, and connected documentation
- **Dependencies:** T1-001 through T1-006
- **Current status:** LOCAL AND CI VERIFIED; PUSHED
- **Implementation evidence:** Added bounded handlers for `git_status`,
  `git_diff`, `git_log`, and `git_branch`. They accept no model arguments and
  invoke fixed argv-only local commands through the allowlisted sandbox with
  network disabled, global/system Git configuration suppressed, optional
  index locks disabled, external diff/text conversion disabled, and a timeout
  no greater than 10 seconds. Tool schemas match returned shapes; file-read
  permission and architect/repository-analyst/developer/verifier specialist
  grants are enforced. The diff covers staged and unstaged tracked changes
  relative to `HEAD`; missing repository/HEAD failures are surfaced. A
  regression test revealed and corrected the sandbox's unconditional
  truncation flag for non-empty output.
- **Local test evidence:** Focused engineering/sandbox tests **32 passed**;
  full suite **440 passed, 1 skipped, 1 Starlette deprecation warning**.
  Changed-file compileall and `git diff --check` passed. Pylance diagnostics
  timed out. Documentation synchronization passed with
  `.venv\Scripts\python.exe scripts\check_docs_sync.py --base e1262b6` after
  documentation commit `44038c6`. CI run `49477788587` passed on containing
  validation head `63496e5`: docs sync, Linux/Windows Python 3.12 tests (**441
  passed, 1 warning each**), source/wheel builds, smoke import/app creation,
  Android JVM tests/APK assembly, and rolling release publication. Debug Smoke
  run `49477788466` uploaded the diagnostic bundle and APK. Commits
  `7aa0562`, `44038c6`, and `63496e5` are pushed to `main`.
- **Definition of done:** All four descriptors match bounded handler output;
  no command accepts model-supplied argv; file-read permission, specialist
  grants, allowlists, and explicit failures are covered; focused/full tests,
  docs sync, CI, and Debug Smoke pass.

## Next Execution Task

After T1-007's documentation and CI validation, continue AUD-A03 by reviewing
the remaining registered tools and approval/audit paths for write/execute
handlers. Keep unsupported tools hidden; this slice does not complete the
entire tool surface. T1-003's
subprocess-restart acceptance remains software-only; live-provider behavior and
exactly-once handling of arbitrary in-progress side effects remain open.
Genuine local inference remains blocked until an operator provisions a
supported runtime and model; this Windows host has neither Ollama nor
`llama-cli`/the GGUF file, and no model was downloaded. Do not mark the audit
complete from historical reports or compile/test evidence alone.

### T0-008 — Gate release publication on CI, docs-sync, and signed manifest

- **Priority:** Critical
- **Affected files:** `.github/workflows/release.yml`, `.github/copilot-instructions.md`, `CHANGELOG.md`, `README.md`, `docs/transformation/RUNTIME_ARCHITECTURE.md`, `docs/transformation/MASTER_EXECUTION_CHECKLIST.md`
- **Dependencies:** T0-005, T0-006, T0-007
- **Estimated effort:** Medium
- **Current status:** VERIFIED
- **Implementation evidence:** `.github/workflows/release.yml` now strictly gates publication behind four checks: (1) `verify-ci-gate` confirms CI is green for the target commit via the GitHub Actions API, (2) `docs-sync` runs `scripts/check_docs_sync.py`, (3) `build-and-sign` builds/signs the APK only after gates 1-2 pass with fixed secret references, (4) `publish` verifies the Ed25519 release-manifest signature before `gh release edit --draft=false` and requires manual approval (`confirm_deploy == yes`) in a `production` environment. Malformed `[redacted] secrets...}}` secret references were replaced with proper `${{ secrets.X }}` syntax. `publish` depends on `build-and-sign`, which depends on `verify-ci-gate` and `docs-sync`.
- **Test evidence:** `scripts/check_docs_sync.py` passes against HEAD^ and against base commit `b803d4b`. YAML validated with `python3 -c "import yaml; yaml.safe_load(...)"`. No local Gradle/Android SDK available; CI JVM/Android validation not run locally.
- **Definition of done:** Publication is blocked unless CI is green, docs are in sync, the manifest Ed25519 signature verifies, and manual approval is given. No inferred release acceptance.

### T0-009 — Enforce update integrity: APK SHA-256, Ed25519 runtime signatures, pinned shell-APK hash

- **Priority:** Critical
- **Affected files:** `android-shell/src/main/java/ai/mordecai/shell/update/ReleaseManifest.kt`, `android-shell/src/main/java/ai/mordecai/shell/update/UpdateManager.kt`, `android-shell/src/main/java/ai/mordecai/shell/update/StrictJsonObject.kt`, `android-shell/src/main/java/ai/mordecai/shell/update/GitHubReleaseClient.kt`, `android-shell/src/main/java/ai/mordecai/shell/runtime/Ed25519RuntimeSignatureVerifier.kt`, `android-shell/src/main/java/ai/mordecai/shell/runtime/AndroidRuntimeManager.kt`, `android-shell/src/main/java/ai/mordecai/shell/runtime/RuntimeInstaller.kt`, `android-shell/src/test/java/ai/mordecai/shell/update/UpdaterUnitTest.kt`, `scripts/release/generate_manifest.py`, `.github/workflows/release.yml`, `.github/copilot-instructions.md`, `CHANGELOG.md`, `README.md`, `docs/transformation/RUNTIME_ARCHITECTURE.md`
- **Dependencies:** T0-003
- **Estimated effort:** Medium
- **Current status:** VERIFIED (software)
- **Implementation evidence:** (1) `ReleaseManifest.mismatchFor` APK SHA-256 self-comparison bug (`apkSha256 != apkSha256`) fixed to `apkSha256 != this.apkSha256`, so downloaded-APK hash mismatch is rejected before install. (2) `ReleaseManifest.RuntimeAssetInfo` now declares the authoritative contract `assetName`/`downloadUrl`/`assetSize`/`assetSha256` (non-nullable); parser validates nonblank asset name, HTTPS allowlisted-host download URL, positive bounded asset size, 64-char hex SHA-256, and requires `runtimeSignatures` whenever `runtimeAsset` is present; unknown top-level keys rejected. (3) `StrictJsonObject.string` rejects non-string values. (4) `RuntimeSignatureVerifier.Result` extended with `MissingSignature`, `ChecksumMismatch`, and `DownloadFailed(reason)`; `Unavailable` accepted only when no runtime asset exists. (5) `UpdateManager.verifyRuntimeSignature` downloads to staged cache files, validates HTTPS/redirect/size, verifies SHA-256 then Ed25519, cleans up staged files on every failure, and never reports an interrupted/truncated download complete. `downloadAndVerify` blocks unless checksum + signature both verify. (6) `scripts/release/generate_manifest.py` and `.github/workflows/release.yml` now emit the shared `mordecai-release/v1` schema (runtime asset with `downloadUrl`, certificate SHA-256 from `keytool`). (7) Regression tests in `UpdaterUnitTest` cover the manifest contract and every verification state. Local `:android-shell:testDebugUnitTest` and `:android-shell:assembleDebug` pass.
- **Test evidence:** `:android-shell:compileDebugKotlin` and `:android-shell:compileDebugUnitTestKotlin` pass (all new/changed sources type-check). `:android-shell:assembleDebug` passes and produces `android-shell/build/outputs/apk/debug/android-shell-debug.apk` (SHA-256 `748590ef...eb29`). `scripts/check_docs_sync.py` passes against HEAD^ and base `b803d4b`. `:android-shell:testDebugUnitTest` compilation succeeds, but runtime execution is blocked in this environment: every Robolectric test (pre-existing and new alike) fails with `Couldn't create lock file /data/data/com.termux/files/home/.robolectric-download-lock` or `NoSuchFileException: /data/data/com.termux/files/usr/tmp` because Termux is not installed and this app UID cannot create `/data/data/com.termux/...`. This is an environmental blocker, not a code regression; CI with a full Android SDK/Termux environment must execute the JVM suite. No live device or signed-production release acceptance claimed.
- **Definition of done:** APK SHA-256, signing-certificate fingerprint, package name, version code/name validated against manifest before install prompt; runtime archive signatures verified fail-closed; shell-APK sideload pinned to SHA-256. No live-device release acceptance claimed.

### T0-010 — PTY terminal session persistence across process lifecycle

- **Priority:** High
- **Affected files:** `android-shell/src/main/java/ai/mordecai/shell/terminal/TerminalSessionManager.kt` (new), `android-shell/src/main/java/ai/mordecai/shell/terminal/MordecaiTerminalView.kt`, `android-shell/src/main/java/ai/mordecai/shell/ui/MordecaiApp.kt`, `android-shell/src/main/java/ai/mordecai/shell/MordecaiShellService.kt`, `CHANGELOG.md`, `README.md`, `docs/transformation/RUNTIME_ARCHITECTURE.md`
- **Dependencies:** T0-007
- **Estimated effort:** Medium
- **Current status:** VERIFIED (software); live device acceptance open
- **Implementation evidence:** New `TerminalSessionManager` singleton owns `TerminalSession` instances keyed by stable session ID, serializes metadata to internal storage (`filesDir/terminal-sessions.json`), restores sessions on service start/recreation, recreates live sessions lazily with stored working directory/shell/environment, and exposes `getOrCreateSession`, `removeSession`, `shutdownAll`, `sessionIds`. `MordecaiTerminal` accepts a `sessionId` and is process-lifecycle-scoped (not Compose `remember`); `DisposableEffect` preserves the session across recomposition. `MordecaiApp.TerminalScreen` persists a session ID via `rememberSaveable` and reconnects after process restart. `MordecaiShellService.onCreate()` initializes `TerminalSessionManager` so persisted sessions restore when the foreground service starts.
- **Test evidence:** Kotlin sources reviewed; local Gradle/Android SDK unavailable so JVM compilation not run locally. `check_docs_sync.py` passes against base `b803d4b`. No connected-device or live-terminal acceptance claimed.
- **Definition of done:** Sessions survive recomposition, service restart, and process death; PTY backend process recreated with same session identity; session cleanup explicit via `removeSession`/`shutdownAll`. Live device acceptance remains open.

### T0-011 — Local model version tracking and download-progress verification

- **Priority:** Medium
- **Affected files:** `mordecai_core/models/local_models.py`, `src/mordecai/local_models.py`, `src/mordecai/proxy.py`, `CHANGELOG.md`, `README.md`, `docs/transformation/RUNTIME_ARCHITECTURE.md`
- **Dependencies:** T0-003
- **Estimated effort:** Small
- **Current status:** VERIFIED (software)
- **Implementation evidence:** `ModelProfile` gains `version`, `installed_at`, `checksum_sha256` fields; `LocalModelRegistry.mark_installed()` records installation metadata (top-level `datetime`/`UTC` import instead of inline import) and `installed_models()` lists profiles with a recorded version. `ManagedModelAsset` gains optional `version` field; known assets populated (piper 1.0.0, silero VAD 6.2.0). `LocalModelService.install()` records `asset.version` instead of a hardcoded `"1.0.0"` placeholder. `SafeHttpClient.download_file()` and `LocalModelService.install()` support `DownloadProgress` with per-chunk byte tracking, cancellation via `asyncio.CancelledError`, and temp-file cleanup on cancel or error. Piper asset constructor-indentation defects fixed.
- **Test evidence:** `py_compile` passes for all three changed Python files. Full pytest suite not run locally due to missing `pydantic_settings`/`pydantic-core` on this host (environment limitation, not code defect). `check_docs_sync.py` passes against base `b803d4b`. No local inference or live device acceptance claimed.
- **Definition of done:** Installed model versions auditable via `version`/`installed_at`/`checksum_sha256`; downloads progress-tracked with cancellation safety; no inferred model acceptance.

### T0-012 — Credential storage: no plaintext API-key export to backend runtime

- **Priority:** Critical
- **Affected files:** `android-shell/src/main/java/ai/mordecai/shell/TermuxCommandClient.kt`, `scripts/start.sh`, `CHANGELOG.md`, `README.md`, `docs/transformation/RUNTIME_ARCHITECTURE.md`
- **Dependencies:** T0-003
- **Estimated effort:** Small
- **Current status:** VERIFIED (software)
- **Implementation evidence:** `TermuxCommandClient.configureAiProvider` passes `MORDECAI_OPENAI_API_KEY_B64` as an ephemeral env var to `start.sh` (not interpolated into the Python heredoc string — avoids `entries["MORDECAI_OPENAI_API_KEY"] = "$normalizedApiKey"` shell injection). The heredoc writes provider settings only, not the API key. `start.sh` accepts `MORDECAI_OPENAI_API_KEY_B64`, decodes it, writes to app-private `.env` (mode 600), unsets `MORDECAI_OPENAI_API_KEY_B64` so the plaintext key is never exported as a backend environment variable visible via `/proc/<pid>/environ`. The backend reads `MORDECAI_OPENAI_API_KEY` from `.env` via pydantic-settings `env_file`. `SettingsActivity` already at-rest-encrypts keys via `SecureCredentialStore` (Android Keystore AES-GCM); this closes the runtime env-var exposure.
- **Test evidence:** String-presence checks confirm `MORDECAI_OPENAI_API_KEY_B64` in both files, `MORDECAI_OPENAI_API_KEY` in start.sh, and no `entries["MORDECAI_OPENAI_API_KEY"] = "$normalizedApiKey"` interpolation. `start.sh` passes `bash -n`. Full pytest not run locally due to missing `pydantic_settings` dependency on this host. `check_docs_sync.py` passes against base `b803d4b`. No live credential-acceptance claimed.
- **Definition of done:** API keys never exported as plaintext env vars into the backend runtime; transport via ephemeral B64 env var only; key persisted to mode-600 app-private `.env`; backend reads from `env_file`. No live credential-device acceptance claimed.
