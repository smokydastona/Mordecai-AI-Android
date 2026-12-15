# Mordecai Consolidated Current Status

**Status:** NOT RELEASE READY
**Audited source commit:** `fd4bb50d1f04126f494f17021844bc543d997c41`
**Validation head:** `fd4bb50d1f04126f494f17021844bc543d997c41`
**Branch:** `main`
**As of:** 2026-12-15

This is the canonical evidence summary for the dependency-inspection source
snapshot and its containing validation head. CI and Debug Smoke passed for
validation head `fd4bb50`; this remains software and CI evidence, not connected-
device or live provider/runtime/release acceptance.
Machine-readable authority: [CURRENT_STATUS.json](CURRENT_STATUS.json). The
repository inventory and runtime map are
[here](../transformation/REPOSITORY_INVENTORY.md),
[here](../transformation/DEPENDENCY_GRAPH.md), and
[here](../transformation/RUNTIME_ARCHITECTURE.md). Older audit reports remain
historical unless explicitly reconciled below.

## Executed evidence for this source snapshot

| Gate | Status | Evidence |
|---|---|---|
| Full Python pytest suite | LOCAL AND CI VERIFIED | Local `.venv\Scripts\python.exe -m pytest -q` on `c5f2a4e`: **434 passed, 1 skipped, 1 Starlette deprecation warning**. CI run `49469878115` on `fd4bb50`: Linux and Windows each **435 passed, 1 Starlette deprecation warning**. |
| Documentation synchronization | LOCAL AND CI VERIFIED | `.venv\Scripts\python.exe scripts\check_docs_sync.py --base e172161` passed locally after `fd4bb50`; CI run `49469878115` passed the Documentation Sync Gate. |
| Android JVM unit tests and APK build | CI VERIFIED; LOCAL SDK UNAVAILABLE | Android JVM tests and APK assembly passed in CI run `49469878115` on `fd4bb50`. Local Gradle cannot start because this environment has no configured Android SDK. |
| GitHub CI on audited source | VERIFIED | Run `49469878115` on `fd4bb50`: docs sync, Linux/Windows Python tests, source/wheel builds, smoke import/app creation, Android JVM tests/APK assembly, and release publication all passed. |
| Debug Smoke on audited source | VERIFIED | Run `49469878155` on `fd4bb50` generated and uploaded the diagnostics bundle and Android shell APK. |
| Android unit-test CI | VERIFIED | `.github/workflows/ci.yml` ran `:android-shell:testDebugUnitTest` before APK assembly in run `49469878115`; tests passed after the Robolectric artifact endpoint fix. |
| Coding-agent tool slice | LOCAL AND CI VERIFIED; AUD-A03 PARTIAL | Focused permission/repository/workflow tests: **70 passed**. Nine read-only handlers were added across three increments; 19 supported loop handlers are schema-backed and filtered by role/read permission. Unsupported registered tools remain unadvertised. |
| Task process-restart/software acceptance | PARTIAL | Subprocess-death and scripted-provider end-to-end tests passed locally and in CI. The unfamiliar Python project passed actual compileall/pytest verification after a new service resumed without rerunning the completed inspection step. Live-provider acceptance and exactly-once side effects for interrupted steps remain open. |
| Android instrumentation | NOT RUN | One instrumentation test file exists; the current CI workflow does not run connected-device tests. |
| Live backend/device/provider/release acceptance | NOT RUN FOR THIS SNAPSHOT | Historical results are not carried forward as current evidence; no local Ollama or `llama-cli` runtime/model is installed, so live inference was not run. |
| Tracked-file inventory and route/destination counts | VERIFIED BY SOURCE COUNT | 410 tracked files; 163 `.py`, 103 `.md`, 61 `.kt`, 49 Python test modules, and 9 Android JVM test files; 159 explicit `@app` decorators in `main.py`; 17 Compose destinations. The RepoIndex/decomposition results remain tied to their earlier `9f51a0b` analysis snapshot. |

The earlier CI failure on `9f51a0b` was traced to platform-specific test
fixtures and missing failure-safe artifact upload conditions. The remediation,
bounded process-capture change, T0-007 workspace-path confinement fix, local
chat routing, persisted task-completion verification gate, task process-restart
recovery, and the repository-context/documentation-search slice in source
commit `2fce2b3` passed CI on containing push `1afe03a`. Source commit
`c5f2a4e` adds bounded dependency-manifest inspection. A later clean-run Android
test hit HTTP 429 fetching Robolectric's runtime artifact from `repo1.maven.org`;
commit `fd4bb50` configures the canonical Maven Central host. CI run
`49469878115` and Debug Smoke run `49469878155` passed on `fd4bb50`.
Local Gradle remains blocked by the missing Android SDK, no connected-device
test is claimed, and live local inference has not been run.

## Implemented software behavior

- FastAPI backend, policy/proxy boundary, provider and model catalogues,
  engineering/task APIs, Android/device contracts, voice, repository indexing,
  and JSON-backed runtime state.
- Android Compose shell with 17 navigation destinations, encrypted credential
  storage, device pairing infrastructure, terminal/editor components, and
  explicit blocked status for the un-packaged full runtime.
- Coding-agent tool permissions, task lifecycle enforcement, snapshot/rollback,
  and typed verification records. Commit `0037d82` prevents non-verifier actors
  from transitioning a task to `completed`; commit `70999aa` also requires
  persisted task-linked successful execution/build records and verifier
  approval evidence on every completion path. Commit `9a0f6fd` recovers
  interrupted work as paused, preserves completed steps, and records
  specialist identities in tool events; arbitrary side effects in a resumed
  in-progress step remain at-least-once. Commit `0b522f7` adds bounded
  multi-file inspection, literal reference search, metadata, project
  detection, and sandbox capability reporting. Commit `2fce2b3` adds bounded
  relevance-ranked source context and documentation search, and fixes context
  retrieval to return excerpt text. The broader registry remains intentionally
  partial. Commit `c5f2a4e` adds bounded dependency inspection for PEP 621,
  npm, and root requirements manifests. Commit `fd4bb50` configures Robolectric
  to use Maven Central's canonical host after an HTTP 429; CI and Debug Smoke
  passed on validation head `fd4bb50`.
- Selected `ollama-local` chat uses a loopback-only Ollama adapter; selected
  `llama.cpp-qwen2.5-3b` chat runs an offline, one-shot `llama-cli` process
  against the managed local GGUF path with bounded runtime, generation, and
  output. Provider availability and process failures are surfaced. This is
  software implementation evidence, not live inference acceptance.
- AndroidHarness diagnostics plugin and lifecycle validation that do not mutate
  an installed host plugin.

These are source and test-scope statements; they do not imply live provider,
device, runtime-package, remote-worker, or release acceptance.

## Software findings

| ID | Status | Finding |
|---|---|---|
| AUD-A01 | VERIFIED | Every completion path requires persisted task-linked successful execution/build evidence and verifier approval; failed, timed-out, collection-only, and foreign-task records are rejected. Local/CI regression tests cover restart persistence and stale legacy checkpoints. Separate verifier process/provider identity remains tracked under AUD-A04. |
| AUD-A02 | PARTIAL | Subprocess-death and scripted-provider end-to-end regressions pass, including actual project verification after restart. Live-provider acceptance remains open, and an interrupted in-progress step can replay arbitrary side effects. |
| AUD-A03 | PARTIAL | Nine read-only handlers added across three increments expanded the loop to 19 supported tools; specialist and task-read-permission filtering remains fail-closed. CI run `49469878115` and Debug Smoke run `49469878155` passed on validation head `fd4bb50`. Other registered tools remain unimplemented/unadvertised, and approval/audit paths for future write/execute tools still need review. |
| AUD-A04 | OPEN | Verifier role checks do not prove an independent verifier process/provider identity. |
| AUD-A05 | PARTIAL | The selected `ollama-local` profile routes to a loopback-only Ollama chat adapter; the selected `llama.cpp` profile runs an offline one-shot CLI against the managed GGUF path. Regression tests and CI pass, but this host has no Ollama or `llama-cli` runtime/model; live local-inference acceptance remains open. |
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
based on commits before `9a0f6fd` are likewise not current acceptance for this
source snapshot. They are preserved as history, not silently discarded or
promoted.
