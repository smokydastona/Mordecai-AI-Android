# Mordecai Implementation Status

> **HISTORICAL SNAPSHOT — NOT CURRENT AUTHORITY**
> Use [audit/CURRENT_STATUS.md](audit/CURRENT_STATUS.md) and [audit/CURRENT_STATUS.json](audit/CURRENT_STATUS.json) for current evidence.

## Repository Baseline
- **Cloned from:** https://github.com/smokydastona/Mordecai-AI-Android
- **Branch:** main
- **Python version:** 3.14.10 on Android arm64-v8a
- **Backend:** FastAPI (uvicorn)
- **Android shell:** Kotlin module in android-shell/

## Feature Inventory

### Python Backend (src/mordecai/)

| Feature | Status | Notes |
|---------|--------|-------|
| Configuration (`config.py`) | PARTIAL | Settings model complete, `get_settings()` cached, but `ensure_state_dirs()` needs verification for atomicity. |
| Chat & conversation management (`main.py`) | WORKING | FastAPI app created with `/api/chat`, `/api/voice/...` endpoints, backend routing through `build_runtime()`. |
| Provider registry (`provider_contracts.py`) | WORKING | ProviderCatalog with `choose()`, `_rank()`, capabilities system. |
| Local model runtime (`local_models.py`) | PARTIAL | `LocalModelService` defined, but no actual model binaries; needs Ollama/llama.cpp integration. |
| Tool registry & execution (`tool_registry.py`) | PARTIAL | ToolExecutionRequest/Result defined; handlers registered from providers; policy enforcement in place. |
| Policy engine (`policy.py`) | WORKING | Comprehensive policy: safe download hosts, forbidden Android actions, sensitive query/field/value patterns, purchase patterns. |
| State store (`store.py`) | WORKING | Full CRUD for conversation, proxy log, candidates, events, backups, tool executions, goals, routines, memory, perception, voice sessions, plans, policy audits, provider health, request latency. Uses `frozenset` for protected paths. |
| Proxy (`proxy.py`) | PARTIAL | `SafeHttpClient` with rate limiting (max_requests_per_minute), policy-aware URL validation, SSRF protection via `_is_safe_download_query_parameter()`. DNS resolution currently fails in this environment (external network blocked). |
| Voice (`voice.py`, `voice_sessions.py`) | PARTIAL | `VoiceService`, `VoiceSessionService` defined; piper/whisper references exist; no actual model binaries. |
| Self-improvement (`self_improvement.py`) | PARTIAL | `SelfImprovementManager` defined; applies changes in sandbox; test-gated promotion; backup before modifications. |
| Runtime contracts (`runtime_contracts.py`) | WORKING | `provider_registry_snapshot()`, `tool_manifest_snapshot()`. |
| Git tools (`git_tools.py`) | PARTIAL | `GitService` defined; `backup()` method exists but not tested in this environment. |
| Home automation (`home_automation.py`) | PARTIAL | `HomeAutomationService` defined with Home Assistant + Philips Hue backends; requires configured URLs and tokens. |
| Android control (`android_control.py`) | PARTIAL | `AndroidController` defined; Termux/ADB integration; Mode B gating via `MORDECAI_ENABLE_ANDROID_CONTROL`. |
| Perception (`perception.py`) | PARTIAL | `PerceptionService` defined; emotion classification exists. |
| Planner (`planner.py`) | PARTIAL | `PlannerService` defined. |

### Android Application (android-shell/)

| Feature | Status | Notes |
|---------|--------|-------|
| Application startup | WORKING | MainActivity + MordecaiShellService + MordecaiTileService defined. |
| Backend connection | VERIFIED on API 35 emulator | `BackendSupervisor.kt` connects to `http://127.0.0.1:8000`; adb reverse and Chrome `/health` reached the live backend, and Start/Refresh/Stop lifecycle controls were exercised. |
| Backend health monitoring | PARTIAL | RuntimeCommandGateway.kt / ShellBackendClient.kt defined; no health check result consumption. |
| Dashboard presentation | PARTIAL | dashboard.py has HTML template with voice/text inputs; not compiled into APK. |
| Configuration interface | PARTIAL | SettingsActivity.kt defined; MORDECAI_ env vars. |
| Runtime status | PARTIAL | AndroidDiagnosticRecord + android_diagnostics endpoints defined. |
| Voice controls | PARTIAL | SpeechCommandProcessor.kt, SpeechOutput.kt defined; wake word detection not implemented. |
| Wake phrase behavior | BLOCKED | No wake word model installed; requires external model. |
| Foreground service | PARTIAL | MordecaiShellService.kt extends Service; lifecycle methods defined. |
| Termux integration | PARTIAL | TermuxCommandClient.kt defined; command protocol over socket/ADB. |
| Accessibility integration | PARTIAL | MordecaiAccessibilityService.kt defined; uiautomator dump path. |
| Permission management | PARTIAL | AndroidManifest.xml has permissions; need review for necessity and scope. |
| Notifications | PARTIAL | Tile service defined. |
| Recovery from backend failure | BLOCKED | Retry logic exists but not tested. |
| Connection retry | PARTIAL | Exponential backoff not verified. |
| Android version compatibility | PARTIAL | minSdkVersion not checked against all APIs used. |

### Provider Integrations

| Provider | Status | Notes |
|----------|--------|-------|
| Ollama | BLOCKED | No binary or model available in this environment. |
| llama.cpp | BLOCKED | No CLI build; installer script exists in scripts/. |
| llamafile | DOCS-ONLY | Referenced in README but no code. |
| Local speech recognition (whisper) | BLOCKED | No model weights; references in voice/. |
| Local speech synthesis (piper) | BLOCKED | No model weights; references in voice/. |
| OpenAI cloud provider | DOCS-ONLY | CloudLLMToolProvider has validation but no API key configured. |

### Memory & Persistence

| Feature | Status | Notes |
|---------|--------|-------|
| Conversation history persistence | WORKING | StateStore writes conversation.json under state_dir. |
| Persistent user-approved memory | WORKING | MemoryRecord model + store supports categories: preference, project, contact, task, fact, episode. |
| Project knowledge | WORKING | RoutineRecord + GoalRecord persisted. |
| Retrieved documents | PARTIAL | No document retrieval pipeline implemented. |
| Temporary working context | PARTIAL | In-memory only during request; not persisted across restarts. |
| Execution & audit history | WORKING | ToolExecutionRecord + policy audit records persisted. |

### Tests

| Test suite | Status | Notes |
|------------|--------|-------|
| Python test collection | FAIL | 14 errors during collection: `ModuleNotFoundError: No module named 'mordecai'` and `No module named 'httpx'` (httpx installed now, but mordecai package not importable). |
| API tests | FAIL | Requires mordecai package installed + httpx. |
| Policy tests | FAIL | Same import error. |
| Provider router tests | FAIL | Same import error. |
| Proxy allowlist tests | FAIL | Same import error. |
| Store tests | FAIL | Same import error. |
| Tool contract tests | FAIL | Same import error. |
| Mode B Android control tests | FAIL | Same import error. |
| Architecture foundations tests | FAIL | Same import error. |
| Self-improvement tests | FAIL | Same import error. |
| Sandbox apply tests | FAIL | Same import error. |
| Runtime tool history tests | FAIL | Same import error. |
| Canonical structure tests | FAIL | Same import error. |
| Config tests | FAIL | Same import error. |

### Critical Defects (ranked)

1. **Python package not installed (BLOCKED on Android runtime)** — `pip install -e .` fails here because pydantic-core (Rust) has no Android/arm64 wheels and its build needs `libunwind`, which this environment lacks (both `maturin` and `pydantic-core` builds fail). **Status: BLOCKED in this environment; works on desktop/CI Linux** (`pip install -e .[dev]`). Next verification: run CI (`.github/workflows/ci.yml` test job) or a desktop Linux host.
2. **DNS resolution / external network blocked (environment)** — this sandbox blocks outbound DNS. Mitigated in code: `policy._ssrf_block_reason` allows-on-resolution-failure (honest connection errors), and tests use `MockTransport`. **Status: PARTIAL.**
3. **Mode A vs Mode B contradictions — FIXED (docs + code data)** — `docs/mode-b-automation.md` now carries a scope note: S10e content is reference-device-only. Universal data lives in `src/mordecai/unlock_intel/capability_profiles.py`. **Status: FIXED.**
4. **Self-improvement test-gate — VERIFIED PRESENT** — `apply_candidate()` enforces `tests_passed is True` (lines 91–94); `create_candidate` auto-apply re-checks via `apply_candidate`. **Status: WORKING (static-verified; runtime test BLOCKED by #1).**
5. **AndroidManifest security — FIXED** — `usesCleartextTraffic` now `false` with `network_security_config.xml` permitting cleartext only to `127.0.0.1`/`localhost`; `allowBackup` now `false`. Exported components reviewed (MainActivity launcher exported=true is correct; services/receivers exported=false except accessibility/tile which require it with permissions). **Status: FIXED.**
6. **StateStore truncation data-loss — FIXED** — `_save()` previously truncated *every* file to `max_log_entries`, silently dropping keyed records (memory/goals/routines). Now `truncate=` kwarg, only append-logs (`truncate=True`); writes fsync before rename. Regression tests added. **Status: FIXED.**
7. **SSRF gaps — FIXED (partial)** — `validate_url` now blocks loopback/private/link-local/reserved destinations (IP literals + resolved hostnames) even when allowlisted, exempting only operator-configured home-automation hosts. Full DNS-rebinding pinning remains out of scope.
8. **Unbounded response buffering — FIXED** — proxy `_request` streams with `max_response_bytes` cap (new setting, default 10 MB); `download_file` already capped via `max_bytes`.
9. **Sync-in-async blocking + O(N) latency reads — FIXED (hot path)** — latency middleware appends via `asyncio.to_thread`; `/api/runtime/latency` reads the file once and summarizes in memory. Remaining handlers still call sync store methods directly (documented follow-up; brief for small JSON files).
10. **Voice models missing (BLOCKED)** — piper/whisper/sherpa-onnx have no model weights here; catalog/manager code exists. Next verification: install a managed bundle on device.
11. **watchdog.py base class** — confirmed fine: `_PsutilBackend`/`_FallbackBackend` implement the abstract methods; selection logic correct. **Status: WORKING.**
12. **Git operations** — `GitService.backup` code-reviewed (add/commit/push with error surfacing); end-to-end run still needs a writable repo + tests (#1). **Status: PARTIAL.**

## Verification Methods

- **Backend health:** `curl http://127.0.0.1:8000/api/runtime/status` → should return JSON with provider/tool status.
- **Provider discovery:** `python3 -c "from mordecai.core.provider_contracts import ProviderCatalog; c = ProviderCatalog(); print(c.available_providers())"` (after package install).
- **Tool execution:** `python3 -c "from mordecai.tool_registry import ToolRegistry; ..."` (requires runtime setup).
- **State store:** Write/read conversation.json; verify atomicity under concurrent access.
- **Android shell build:** `./gradlew assembleDebug` from android-shell/ (requires Java/JDK).

## Acceptance Criteria (Phase 0)

- [ ] Python package `mordecai` importable from workspace
- [ ] FastAPI backend starts and `/api/health` responds
- [ ] Provider registry discovers at least "rule-based" local provider
- [ ] Tool registry registers at least local-llm.chat and shell.run manifests
- [ ] StateStore read/write of conversation.json works
- [ ] Android shell module compiles (Gradle check)
- [ ] No critical TODOs/FIXMEs remaining in core files
- [ ] docs/IMPLEMENTATION_STATUS.md created
- [ ] docs/ARCHITECTURE.md matches actual code structure
- [ ] docs/IMPLEMENTATION_ROADMAP.md lists remaining phases

## Advanced Engineering Programme (Phases 1–12) — this delivery

Implemented on `main` in `src/mordecai/engineering/` (stdlib-only, no new
dependencies, no vendored upstream code). Detail + limitations:
`docs/advanced-engineering.md`.

| Phase | Deliverable | Status |
|---|---|---|
| 1 | 208-resource catalogue (`resources.json`; authoritative count, reconciled 2026-12-13 — older "207" predated the Qwen3-TTS entry) + vetting validator + `scripts/audit_resources.py` (offline / `--remote`) | DONE — catalogue validates clean |
| 2 | `repo_intel.py`: incremental index, Python `ast` + heuristic multi-lang symbols, deps/call graph, test mapping, impact, context selection | DONE — 38-test battery incl. real-repo smoke |
| 3 | `workflow.py`: specialist roles, evidence store, 8-stage repair machine, separation-of-duties verify, commit gate | DONE |
| 4 | `routing.py`: local/ollama/llama.cpp/OpenAI-compat/hosted profiles, health, never-silent-paid routing, device-fit estimator | DONE (adapter-level; on-device tok/s benchmark still future work) |
| 5 | `knowledge.py`: SQLite hybrid retrieval, provenance, dedup, TTL, export/delete | DONE |
| 6 | `sandbox.py`: argv allowlist, confinement, redaction, audit, timeouts, rlimits, namespace probe | DONE — note: this harness host has `unshare` but no bubblewrap; probe reports truthfully |
| 7 | `verification.py`: levelled evidence, pytest classifier (collection≠execution), benchmark regressions | DONE |
| 8 | Android/Linux deployment | PARTIAL — existing shell/installer paths unchanged; host delegation represented by routing profiles, authenticated pairing transport not claimed |
| 9 | `plugin_contract.py`: manifest contract (impl+tests+risk+approval), SSRF/redaction helpers | DONE — validated against the live in-repo `androidharness-mordecai-plugin/` bundle (9 tools callable; its 13 self-tests pass on-device) after rebase onto newer `origin/main` |
| 10 | `discovery.py`: staleness/drift → experiment proposals, `auto_promote=False` hard-coded | DONE |
| 11 | Acceptance evidence | PARTIAL — repo indexing/navigation/multi-file context, secure execution, persistent knowledge, plugin contract all test-verified on-device; local-inference benchmark + APK/device runtime + CI-for-this-commit remain external verifications |
| 12 | Docs/tests/commit | DONE — this commit on `main`; final SHA in commit message / `git log` |

New tests: `tests/test_engineering_*.py` (38 passed on-device, Python 3.14,
Android arm64). Pre-existing pydantic-dependent suite still cannot collect in
this Android harness (defect #1 above) — CI on ubuntu remains authoritative
for it; the engineering subsystem was kept stdlib-only so its evidence does
not depend on that.
