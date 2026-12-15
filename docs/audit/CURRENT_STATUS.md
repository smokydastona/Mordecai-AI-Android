# Mordecai Consolidated Current Status

**Status:** NOT RELEASE READY
**Audited source commit:** `98e5a0d2567517ae653820d8db391b62bb484f5e`
**Branch:** `main`
**As of:** 2026-12-15

This is the canonical evidence summary for the latest CI-validated source
snapshot. It distinguishes software tests from connected-device and live
provider/runtime/release acceptance.
Machine-readable authority: [CURRENT_STATUS.json](CURRENT_STATUS.json). The
repository inventory and runtime map are
[here](../transformation/REPOSITORY_INVENTORY.md),
[here](../transformation/DEPENDENCY_GRAPH.md), and
[here](../transformation/RUNTIME_ARCHITECTURE.md). Older audit reports remain
historical unless explicitly reconciled below.

## Executed evidence for this source snapshot

| Gate | Status | Evidence |
|---|---|---|
| Full Python pytest suite | VERIFIED | Local `.venv\Scripts\python.exe -m pytest -q`: **402 passed, 1 skipped, 1 Starlette deprecation warning** after `0037d82`; CI run `49437905400` subsequently passed both Linux and Windows Python jobs on `98e5a0d`. |
| Documentation synchronization | VERIFIED | Documentation Sync Gate passed in CI run `49437905400` on `98e5a0d`. |
| Android JVM unit tests and APK build | VERIFIED IN CI; BLOCKED LOCALLY | Android JVM tests (including `WorkspaceFileResolverUnitTest`) and APK assembly passed in CI run `49437905400`. Local Gradle cannot start because this environment has no configured Android SDK. |
| GitHub CI on audited source | PASSED | Run `49437905400` on `98e5a0d`: documentation sync, Linux and Windows Python jobs, Android JVM tests/APK assembly, and Android release-asset publication passed. |
| Debug Smoke on audited source | PASSED | Run `49437905552`: diagnostic bundle and Android shell APK were generated and uploaded successfully. |
| Android unit-test CI | VERIFIED | `.github/workflows/ci.yml` ran `:android-shell:testDebugUnitTest` before APK assembly in run `49437905400`; the resolver regression tests passed. |
| Android instrumentation | NOT RUN | One instrumentation test file exists; the current CI workflow does not run connected-device tests. |
| Live backend/device/provider/release acceptance | NOT RUN FOR THIS SNAPSHOT | Historical results are not carried forward as current evidence. |
| Tracked-file inventory and route/destination counts | VERIFIED BY SOURCE COUNT | 410 tracked files; 163 `.py`, 103 `.md`, 61 `.kt`, 49 Python test modules, and 9 Android JVM test files; 159 explicit `@app` decorators in `main.py`; 17 Compose destinations. The RepoIndex/decomposition results remain tied to their earlier `9f51a0b` analysis snapshot. |

The earlier CI failure on `9f51a0b` was traced to platform-specific test
fixtures and missing failure-safe artifact upload conditions. The remediation,
bounded process-capture change, and T0-007 workspace-path confinement fix
passed CI on `98e5a0d`, including Android JVM tests and APK assembly. The local
Android SDK remains unavailable, and no connected-device test is claimed.
The current working tree also contains an Ollama chat-routing slice; the full
Python suite passed locally with **413 passed, 1 skipped, and 1 Starlette
deprecation warning**, and documentation sync passed. That change is not part of
this audited commit and has not yet been validated by CI.

## Implemented software behavior

- FastAPI backend, policy/proxy boundary, provider and model catalogues,
  engineering/task APIs, Android/device contracts, voice, repository indexing,
  and JSON-backed runtime state.
- Android Compose shell with 17 navigation destinations, encrypted credential
  storage, device pairing infrastructure, terminal/editor components, and
  explicit blocked status for the un-packaged full runtime.
- Coding-agent tool permissions, task lifecycle enforcement, snapshot/rollback,
  and typed verification records. Commit `0037d82` prevents non-verifier actors
  from transitioning a task to `completed`.
- AndroidHarness diagnostics plugin and lifecycle validation that do not mutate
  an installed host plugin.

These are source and test-scope statements; they do not imply live provider,
device, runtime-package, remote-worker, or release acceptance.

## Software findings

| ID | Status | Finding |
|---|---|---|
| AUD-A01 | OPEN | Completion still needs a persisted, task-linked successful verification record on every path to `completed`. |
| AUD-A02 | OPEN | Process-death recovery and no-duplicate execution need end-to-end execution evidence. |
| AUD-A03 | PARTIAL | The registered tool surface exceeds the implemented coding-loop handlers; only supported handlers are offered to specialists. |
| AUD-A04 | OPEN | Verifier role checks do not prove an independent verifier process/provider identity. |
| AUD-A05 | OPEN | At the audited commit, Ollama discovery/probing is separate from chat routing; a selected Ollama/llama profile can resolve to rule-based chat rather than real local inference. A worktree fix is pending CI. |
| AUD-A06 | OPEN | Host isolation claims require executed host-specific evidence. |
| AUD-A07 | OPEN | Interactive terminal process/output/time-limit behavior needs focused Android and backend validation. |
| AUD-A08 | OPEN | Android `ExecutionRouter` has no discovered production call site; its full-installation flag is unused. |
| AUD-A09 | VERIFIED | Android Files-screen reads and writes use canonical, component-aware workspace containment; focused JVM regression tests passed in CI. Device acceptance remains separate. |
| AUD-A10 | VERIFIED | Android sandbox commands now drain both streams concurrently into bounded buffers, enforce process timeouts, and surface incomplete-output errors; focused JVM tests pass in CI. This is software validation, not device acceptance. |
| AUD-A11 | PARTIAL | Android JVM tests and APK build now run in CI; connected-device instrumentation is not run, and local Gradle validation remains blocked by the missing SDK. |
| AUD-A12 | PARTIAL | Several Android destinations are status/profile surfaces rather than complete workflows; independent specialist execution and project lifecycle remain incomplete. |
| AUD-A13 | OPEN | The decomposition helper reports 99% uncovered code for the repository layout; its LOC/module profile is not a valid whole-repository measure. |

Source detail and evidence boundaries are maintained in
[RUNTIME_ARCHITECTURE.md](../transformation/RUNTIME_ARCHITECTURE.md) and the
active [transformation checklist](../transformation/MASTER_EXECUTION_CHECKLIST.md).

## Release-blocking gates

| Capability | Status |
|---|---|
| Verified app-managed Android runtime package | BLOCKED |
| Genuine local inference | BLOCKED |
| Authorized live cloud inference | NOT ACCEPTED |
| Production signing and trusted updater execution | BLOCKED |
| Independent specialist execution/verifier | OPEN / NOT ACCEPTED |
| Two-machine TLS/mTLS remote worker acceptance | BLOCKED |
| Supported physical Android-device matrix | BLOCKED |
| Live AndroidHarness plugin-manager acceptance | BLOCKED |
| End-to-end and accessibility acceptance for all advertised destinations | PARTIAL |

## Historical evidence

`FRESH_MAIN_AUDIT_2026-12-14.md` records commit `1f005dc`; its build/test and
live-device results are historical. Earlier status snapshots and audit reports
based on commits before `98e5a0d` are likewise not current acceptance for this
source snapshot. They are preserved as history, not silently discarded or
promoted.
