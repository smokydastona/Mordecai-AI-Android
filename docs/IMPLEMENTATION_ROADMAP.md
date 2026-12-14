# Mordecai Implementation Roadmap

> **HISTORICAL SNAPSHOT — NOT CURRENT AUTHORITY**
> Use [audit/CURRENT_STATUS.md](audit/CURRENT_STATUS.md) and [audit/CURRENT_STATUS.json](audit/CURRENT_STATUS.json) for current release gates.

## Phases (per Mission 20)

### Phase 0 — Audit and baseline (COMPLETED)
- [x] Inspect entire repository.
- [x] Establish baseline tests and builds.
- [x] Create implementation inventory (`docs/IMPLEMENTATION_STATUS.md`).
- [x] Identify critical defects and architecture gaps.

### Phase 1 — Reliability foundations
**Goal:** Configuration, persistence, error handling, logging, lifecycle, API contracts, concurrency.

| Task | Status | Verification |
|------|--------|--------------|
| Configure `Settings` with env vars; auto-create dirs | WORKING | `get_settings()` returns valid config; directories created by `ensure_state_dirs()`. |
| Persistence: StateStore atomic writes via temp-file+rename | FIXED (security-and-reliability) | Concurrent test passes; no TOCTOU race. |
| Error handling: timeouts, binary output, detailed messages | FIXED | `_run_with_timeout()`, `ToolTimeout` exceptions, graceful degradation. |
| Logging & audit trails | PARTIAL | Policy audit records appended to state_dir/policy_audits.json. |
| Concurrency safety | FIXED | Atomic file operations prevent lost updates under concurrent access. |
| Config validation early | PARTIAL | Missing optional fields logged as warnings; incomplete configs rejected. |

### Phase 2 — Core AI runtime
**Goal:** Provider registry, local model runtime, cloud provider integration, model routing, conversation management, agent orchestration.

| Task | Status | Verification |
|------|--------|--------------|
| Provider discovery (`ProviderRouter`) | WORKING | `choose(requirements)` selects "rule-based" local provider for chat; ranks candidates by `(local, tool_calling, max_context)`. |
| Local LLM tool (`LocalLLMToolProvider.chat`) | PARTIAL | Requires `prefer_local=True`, min context window; raises ContextOverflow if exceeded. |
| Cloud LLM tool (`CloudLLMToolProvider.chat`) | PARTIAL | Requires OpenAI API key + base URL + model configured in router settings; raises `ProviderUnavailable` otherwise. |
| Model metadata / catalog | BLOCKED | No actual model binaries installed; requires Ollama/llama.cpp/whisper.cpp/sherpa-onnx manifests. |
| Conversation management (`ChatRequest/Response`, MemoryRecord) | WORKING | Chat flow sends message → provider → reply; memory_count returned. |
| Agent orchestration (`SelfImprovementManager`, `AgentPlanRequest`) | PARTIAL | Sandboxed candidate creation, test-gated promotion, diff review. |
| Tool execution (`ToolExecutionRequest/Result`, timeout/retry) | WORKING | ThreadPoolExecutor with 1 worker, 10s default timeout, configurable retries. |
| Permission enforcement (`PolicyEngine.validate_command`) | WORKING | Blocks tap/swipe/type, purchase patterns, sensitive values, rate limits. |
| Network research pipeline | PARTIAL | Proxy allowlist, source metadata, deduplication; blocked by external network. |

### Phase 3 — Tools and permissions
**Goal:** Unified tool registry, execution contracts, policy enforcement, confirmation handling, audit history, cancellation.

| Task | Status | Verification |
|------|--------|--------------|
| Tool manifest registration (`registry.register(manifest, handler)`) | WORKING | RuntimeComponents registers all providers from `tool_registry.py`. |
| Execution planner distinguishes read-only/reversible/destructive/network/device-control | WORKING | `ToolHandler` signatures; `execution_recorder` persists results. |
| Confirmation requirements (`_require_confirmation_setting()`) | WORKING | Home automation actions require explicit confirmation unless disabled. |
| Cancellation & timeouts on tool calls | WORKING | `_run_with_timeout()` enforces per-tool timeout; `FutureTimeoutError` → `ToolTimeout`. |
| Retry policies | PARTIAL | Default max_retries=0; can be set per request. |
| Audit logs (`RuntimeEvent`, `policy_audit`) | WORKING | Every decision recorded in `policy_audits.json`; events streamed to `/api/proxy/logs`. |

### Phase 4 — Memory and research
**Goal:** Persistent memory, retrieval, research providers, provenance, cross-verification.

| Task | Status | Verification |
|------|--------|--------------|
| Long-term memory records (MemoryRecord) | WORKING | Categories persisted; searchable via `memory_search`. |
| Retrieval without overriding user instructions | PARTIAL | Source attribution required; vector fallback when embedding unavailable. |
| Research providers (web_fetch, web_search, dedupe, hashes) | PARTIAL | Blocked by DNS resolution failures in this environment; needs retry logic. |
| Source citation generation | PARTIAL | Passages extracted from pages; not yet integrated into API responses. |

### Phase 5 — Native Android shell
**Goal:** Backend supervision, native controls, lifecycle, permissions, Termux bridge, accessibility, dashboard integration.

| Task | Status | Verification |
|------|--------|--------------|
| Application startup & backend connection | WORKING | `MainActivity.kt` starts FastAPI app; `MordecaiShellService.kt` connects to http://127.0.0.1:8000. |
| Backend health monitoring | PARTIAL | Diagnostics endpoints `/api/android/diagnostics`, `/api/android/diagnostics/{category}`. |
| Dashboard presentation | PARTIAL | `dashboard.py` HTML template; not compiled into APK. |
| Configuration interface | PARTIAL | SettingsActivity.kt; MORDECAI_* env vars. |
| Runtime status | PARTIAL | `android_diagnostics` endpoint; no live status consumption. |
| Voice controls | PARTIAL | SpeechCommandProcessor.kt, SpeechOutput.kt defined; wake phrase behavior not verified. |
| Wake phrase detection | BLOCKED | No wake word model installed; requires external model. |
| Foreground service lifecycle | PARTIAL | Service lifecycle methods defined; foreground behavior untested. |
| Termux bridge | PARTIAL | TermuxCommandClient.kt; command protocol over socket/ADB. |
| Accessibility integration | PARTIAL | MordecaiAccessibilityService.kt; uiautomator dump path. |
| Permission management | PARTIAL | Manifest reviewed; exported components need security check. |
| Notifications | PARTIAL | Tile service defined. |
| Recovery from backend failure | BLOCKED | Retry logic exists but not tested. |
| Connection retry | PARTIAL | Exponential backoff not verified. |
| Android version compatibility | PARTIAL | minSdkVersion not checked against APIs used. |
| Security review (permissions, cleartext, backup, boot receiver, etc.) | IN PROGRESS | See `docs/security-and-reliability.md`. |

### Phase 6 — Voice
**Goal:** Speech recognition, synthesis, wake phrase, session lifecycle, local model integration.

| Task | Status | Verification |
|------|--------|--------------|
| Speech-to-text (ASR) | BLOCKED | Whisper CLI route exists; whisper.cpp/sherpa-onnx routes exist; no model weights. |
| Text-to-speech (TTS) | BLOCKED | Piper backend; model assets downloadable but opt-in. |
| Wake phrase detection | BLOCKED | No wake-word model; requires user configuration. |
| Voice activity handling | PARTIAL | Background voice-session orchestrator exists; interruption counts tracked. |
| Microphone state | PARTIAL | `SpeechCommandProcessor.kt` handles microphone; permission changes tracked. |
| Audio errors | PARTIAL | Stderr/stdout captured per call. |

### Phase 7 — Device intelligence
**Goal:** Device fingerprinting, root detection, diagnostics, unlock intelligence, evidence database.

| Task | Status | Verification |
|------|--------|--------------|
| Device profile (manufacturer, brand, model, codename, SoC, OS, build, patch level, bootloader, Verified Boot, AVB, OEM unlock) | PARTIAL | `RootDetector.kt` exists; no automated report generator. |
| Root detection | PARTIAL | `RootDetector.kt`; feasibility classification needed. |
| Unlock research (evidence-backed reports) | PARTIAL | `unlock_intel/` subsystem planned; no files yet. |
| Evidence collection | PARTIAL | `provider_health.json` tracks model availability; no public firmware research. |

### Phase 8 — Developer and self-improvement systems
**Goal:** Repository tools, sandboxed editing, candidate verification, Git integration, rollback.

| Task | Status | Verification |
|------|--------|--------------|
| Repository inspection (file/symbol search, dependency analysis) | WORKING | `build_runtime()` scans repo; tool registry built at runtime. |
| File/symbol search utilities | PARTIAL | `grep`, `search_files` available; no dedicated IDE plugin. |
| Sandboxed editing (apply_patch, multi_edit) | WORKING | Patches applied via `git commit`/`push` only after approval. |
| Candidate isolation (isolated workspaces, protected paths) | PARTIAL | Self-improvement manager creates isolated sandboxes. |
| Test-gated promotion | PARTIAL | Tests must pass before applying changes; currently enforced in code comments. |
| Rollback | PARTIAL | `git revert`/`git checkout` supported; no automated rollback script. |

### Phase 9 — Security and optimization
**Goal:** Full security audit, resource management, performance, reliability, privacy.

| Task | Status | Verification |
|------|--------|--------------|
| Authentication/authorization audit | PARTIAL | Policy engine covers auth; no token storage found. |
| Dependency vulnerabilities | PARTIAL | `pip list` shows missing packages (httpx, pydantic); needs install. |
| Resource management (CPU/memory thresholds) | WORKING | `max_cpu_percent=85`, `max_memory_mb=768`, `max_log_entries=500`. |
| Performance telemetry | PARTIAL | Latency records collected; no production metrics. |
| Privacy (secrets management, log redaction) | PARTIAL | Secrets in `.env` keys; none hardcoded. |
| Denial-of-service protection | PARTIAL | Rate limiting implemented; unbounded loops prevented. |
| Emergency stop | PARTIAL | Global emergency stop not yet wired up. |
| Secret exposure prevention | PARTIAL | WebView/JS bridges not inspected (no WebView module). |

### Phase 10 — Release readiness
**Goal:** CI/CD, Android APK build, package build, integration tests, installation validation, documentation reconciliation, final acceptance.

| Task | Status | Verification |
|------|--------|--------------|
| Full CI workflow functional | PARTIAL | `.github/workflows/ci.yml` exists; needs run validation. |
| Android APK build | BLOCKED | Gradle build fails due to missing JDK/RAM? Need Java SDK. |
| Package build | PARTIAL | pyproject.toml defines packages; `mordecai` not pip-installed. |
| Integration tests | PARTIAL | Many tests fail during collection due to import errors. |
| Installation smoke checks | PARTIAL | Termux/PRoot setup scripts exist; not executed. |
| Documentation sync | PARTIAL | docs updated; README may need update. |
| Final acceptance report | PENDING |

## Remaining Blockers

| # | Reason | Next Verification Step |
|---|--------|----------------------|
| 1 | **Python package not installed** — `src/mordecai/` not pip-installed; tests cannot collect. | Run `cd Mordecai-AI-Android && pip install -e .[dev]` then `python3 -c "import mordecai"`. |
| 2 | **DNS resolution / external network blocked** — proxy.py and proxy allowlist depend on external HTTP requests; environment prevents network access. | Implement offline mode or mock provider; verify `SafeHttpClient._request()` works locally. |
| 3 | **Mode A vs Mode B contradictions** — docs reference Galaxy S10e-specific recovery; device capability profiles needed. | Generalize `RootDetector.kt` and related to device-profile data; remove Galaxy S10e assumptions. |
| 4 | **Voice models missing** — piper/whisper/sherpa-onnx model weights absent; cannot verify voice functionality. | Install whisper.cpp/sherpa-onnx models; configure wake words. |
| 5 | **AndroidManifest security review** — need to verify exported components, cleartext traffic, backup settings. | Review `android-shell/src/main/AndroidManifest.xml`; ensure no cleartext exposure of localhost. |
| 6 | **Android version compatibility** — minSdkVersion not checked against APIs used. | Check `BuildConfig`/`minSdkVersion` usage across Kotlin files. |
| 7 | **Git operations not tested** — git_tools.GitService.backup() method not verified end-to-end. | Run `git pull`/commit push in a scratch branch; verify backup record. |
| 8 | **Self-improvement candidate promotion lacks test-gate** — security doc mentions fix but code may not enforce `tests_passed is True`. | Add assertion in `apply_change()` that candidate test suite passed. |
| 9 | **WebView/JS bridge security** — no WebView module present; inspect if any. | Search for WebView references; harden if found. |
| 10 | **Emergency stop wiring** — global kill/cancel not yet connected to agent loop. | Wire `subagent_stop`/`bg_kill` hooks into main loop. |

## Verification Method

- Run `pytest tests/ -v` after installing dependencies.
- Run `./gradlew assembleDebug` from android-shell/.
- Use `scripts/first_boot.sh` to verify first-boot contract.
- Query `/api/...` endpoints via browser or curl.
- Execute `python3 main.py --status` for runtime snapshot.

## Next Steps (Phase 1 completion)

1. Install Python dependencies: `pip install httpx pydantic pydantic-settings pyyaml uvicorn click`.
2. Install package: `cd Mordecai-AI-Android && pip install -e .[dev]`.
3. Fix DNS/network blockage: implement offline mode or use internal proxies.
4. Remove Galaxy S10e-specific assumptions in Mode A/B docs.
5. Verify AndroidManifest permissions and export scoping.
6. Build and run the FastAPI backend: `uvicorn run src/mordecai/main.py --reload`.
7. Run tests: `pytest tests/ -v`.
8. Validate proxy allowlist hosts reachable (Hugging Face, HF Co).
9. Compile Android shell: `./gradlew assembleDebug`.
