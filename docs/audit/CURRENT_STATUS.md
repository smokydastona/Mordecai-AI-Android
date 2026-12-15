# Mordecai Consolidated Current Status

**Status:** NOT RELEASE READY
**Audited source commit:** `9f51a0b66b417aaaa2c69800b2e39c96bf99b099`
**Branch:** `main`
**As of:** 2026-12-15

This is the canonical evidence summary for the audited source snapshot.
Machine-readable authority: [CURRENT_STATUS.json](CURRENT_STATUS.json). The
repository inventory and runtime map are
[here](../transformation/REPOSITORY_INVENTORY.md),
[here](../transformation/DEPENDENCY_GRAPH.md), and
[here](../transformation/RUNTIME_ARCHITECTURE.md). Older audit reports remain
historical unless explicitly reconciled below.

## Executed evidence for this source snapshot

| Gate | Status | Evidence |
|---|---|---|
| Full Python pytest suite | VERIFIED | `.venv\Scripts\python.exe -m pytest -q`: **402 passed, 1 skipped, 1 Starlette deprecation warning**. Re-run after code commit `0037d82`; subsequent source changes in the audited snapshot were documentation-only. |
| Documentation synchronization | VERIFIED | `.venv\Scripts\python.exe scripts\check_docs_sync.py`: passed after the inventory and current-status documentation changes. |
| Android JVM unit tests and APK build | BLOCKED LOCALLY | `.\gradlew.bat :android-shell:testDebugUnitTest :android-shell:assembleDebug` cannot start because this environment has no configured Android SDK. No current-source Gradle result is claimed. |
| GitHub CI on audited source | FAILED | Run `49431138236` on `9f51a0b`: docs and Android APK assembly passed; Linux had two Python test failures and Windows had one. The failures came from `/bin/false` and `.venv/Scripts/python.exe` test assumptions; both are corrected in the pending source change, with CI rerun required. |
| Debug Smoke on audited source | FAILED | Run `49431138135`: the generated bundle recorded failed checks, but the upload step was skipped because it lacked `if: always()`. The workflow change adds unconditional artifact collection; rerun required. |
| Android unit-test CI at audited source | NOT RUN BY WORKFLOW | `.github/workflows/ci.yml` assembled the debug APK but did not invoke `:android-shell:testDebugUnitTest`; the pending workflow change adds that gate. |
| Android instrumentation | NOT RUN | One instrumentation test file exists; the current CI workflow does not run connected-device tests. |
| Live backend/device/provider/release acceptance | NOT RUN FOR THIS SNAPSHOT | Historical results are not carried forward as current evidence. |
| Tracked-file inventory and route/destination counts | VERIFIED BY SOURCE COUNT | 404 tracked files; 163 `.py`, 58 `.kt`, 49 Python test modules; 159 explicit `@app` decorators in `main.py`; 17 Compose destinations. Scope and counting limitations are documented in the inventory. |

The full Python suite passed locally on Windows, but the authoritative GitHub
matrix failed on the audited source snapshot. The failures were traced to
platform-specific test fixtures, not production behavior, and corrected in the
pending change; the matrix rerun has not completed. Android Gradle validation
is an environment blocker locally; the GitHub Android APK assembly passed,
while Android JVM tests were not yet part of that workflow.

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

## Open software findings

| ID | Status | Finding |
|---|---|---|
| AUD-A01 | OPEN | Completion still needs a persisted, task-linked successful verification record on every path to `completed`. |
| AUD-A02 | OPEN | Process-death recovery and no-duplicate execution need end-to-end execution evidence. |
| AUD-A03 | PARTIAL | The registered tool surface exceeds the implemented coding-loop handlers; only supported handlers are offered to specialists. |
| AUD-A04 | OPEN | Verifier role checks do not prove an independent verifier process/provider identity. |
| AUD-A05 | OPEN | Ollama discovery/probing is separate from chat routing; a selected Ollama/llama profile can resolve to rule-based chat rather than real local inference. |
| AUD-A06 | OPEN | Host isolation claims require executed host-specific evidence. |
| AUD-A07 | OPEN | Interactive terminal process/output/time-limit behavior needs focused Android and backend validation. |
| AUD-A08 | OPEN | Android `ExecutionRouter` has no discovered production call site; its full-installation flag is unused. |
| AUD-A09 | OPEN | Android file confinement uses a canonical-path string prefix instead of path-component containment. |
| AUD-A10 | OPEN | Android sandbox execution reads output streams before applying timeout/output limits; limits are therefore not effective bounds. |
| AUD-A11 | OPEN | Android JVM and instrumentation tests are not run by current CI; local Gradle validation is blocked by the missing SDK. |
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
live-device results are historical. The earlier status snapshot at `d842874`
and all audit reports based on older commits are likewise not current acceptance
for `9f51a0b`. They are preserved as history, not silently discarded or
promoted.
