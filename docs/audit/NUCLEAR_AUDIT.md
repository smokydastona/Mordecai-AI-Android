# Mordecai Nuclear System Audit

## 2026-12-14 Transformation Baseline

**Starting commit:** `b19f85d969d2d6de8ce62f1eed02e2dac5a2d18f`
**Branch:** `transformation/nuclear-standalone-audit`
**Verdict:** NOT RELEASE READY

The repository passes 305 Python tests and a local API 35 APK emulator lifecycle, but those facts do not satisfy the standalone Android product gate. The decisive blockers are a mandatory Termux/proot runtime chain, plaintext and shell-interpolated credentials, no signed in-app update/rollback implementation, no managed Android runtime state machine, XML/Activity-only UI, unproven real inference, unproven independent specialist/verifier execution, unproven two-machine pairing and no physical-device compatibility matrix.

See `FINDINGS_REGISTER.md`, `IMPLEMENTATION_ROADMAP.md`, `TEST_EVIDENCE.md`, `CURRENT_STATUS.md` and `CURRENT_STATUS.json` for the current evidence-backed transformation state.

## Earlier Historical Audit

> **HISTORICAL SNAPSHOT — NOT CURRENT AUTHORITY**
> Use [CURRENT_STATUS.md](CURRENT_STATUS.md) and [CURRENT_STATUS.json](CURRENT_STATUS.json) for the consolidated baseline, current test counts and release verdict.

## Baseline

- Branch: `main`
- Audit start HEAD: `c07c2187c21ef2f1f93aed164f64819eb1e9821e`
- Implementation commit: `9c589ca`
- Python: `3.12.10`
- Java: `21.0.13.1`
- Gradle wrapper: `8.9`
- Repository files matching implementation/documentation scope: `1632`
- Worktree: canonical runtime and tests already contain unrelated in-progress modifications; they were not overwritten.
- Android SDK root: not present at `C:\Users\smoky\AppData\Local\Android\Sdk` during the baseline.
- Android shell target SDK/build tools: CI uses API 35 and build-tools 35.0.0.
- Local JDK issue: Gradle initially reported stale JDK 21.0.12 path; the active shell JDK 21.0.13.10002 path exists.

## Executed Baseline

| Check | Result | Evidence |
|---|---|---|
| `python -m compileall -q src mordecai_core providers self_mod net_proxy voice tests` | PASS | No output and exit 0 |
| `.venv\Scripts\python.exe -m pytest -q` | PASS | `240 passed, 1 warning` |
| AndroidHarness unittest discovery | PASS | `13 tests OK`; one unclosed socket/resource warning |
| Python `build --sdist --wheel` | PASS after installing `build` | Source/wheel build command installed and rerun |
| Android shell assemble | BLOCKED | Gradle reported stale JDK path; no Android SDK root in this Windows environment |
| GitHub Actions on `c07c218` | FAILED | Run IDs `49209297747` and `49209297737`; exact job failure requires rerun log extraction |

## Confirmed Findings

See `FINDINGS.json` for machine-readable detail.

### CRITICAL

- `NUC-001` Chat/session isolation: API accepts `session_id`, but conversation history is shared.
- `NUC-002` Unauthorized/plugin transport: MCP accepts arbitrary base URLs, follows redirects, and has no response-size cap.

### HIGH

- `NUC-003` Verification false completion: compileall alone is promoted to task verification.
- `NUC-004` Rollback not durable: write snapshots exist only in the live agent-loop object.
- `NUC-005` Corrupt task checkpoints are silently quarantined without operator-visible task health.
- `NUC-006` Sandbox status and execution backend can disagree; namespace isolation claims are not bounded by the actual wrapper.

### MEDIUM

- `NUC-007` `TaskWorkflow` protocol omits `record_event()` and drifted from concrete registry behavior.
- `NUC-008` MCP limits are not schema-bounded and the plugin exposes diagnostics only rather than the requested coding-task interface.
- `NUC-009` Runtime cache lifecycle can leave shared components and runtime caches out of sync after cache invalidation.

## Architectural Notes

- `MordecaiRuntime` and FastAPI should share a canonical composition boundary, but shared caches can be independently invalidated.
- Coding task execution is persistent, but file snapshots and verification evidence are not yet sufficient for restart-safe rollback or honest completion.
- AndroidHarness currently uses a generic urllib HTTP path and needs a separate, strict paired transport contract.

## Environmental Limitations

- Physical Android API/device matrix cannot be claimed without an attached device/emulator.
- Linux worker pairing cannot be claimed until paired transport and a remote worker process exist and are exercised.
- The local Android SDK/physical device evidence is missing, so APK build success is not a claim of installation success.
