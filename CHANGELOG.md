# Changelog

## Unreleased

### Added

- **Unlock Intelligence Subsystem (research-only)**: Added `src/mordecai/unlock_intel/` with device profiles carrying per-field source and confidence, capability profiles, and evidence-backed feasibility assessment with contradiction detection. This subsystem is research/assessment only: it does not unlock, flash, or modify any device, and universal capability data is kept separate from reference-device (Galaxy S10e) content in `docs/mode-b-automation.md`.
- **Backend Hardening — State Store Integrity**: `StateStore` no longer truncates keyed records (memory, goals, routines were silently dropped when files exceeded `max_log_entries`); only append-style logs are truncated, and writes are fsynced before the atomic rename. Regression tests cover the truncation and persistence paths.
- **Backend Hardening — SSRF And Streaming Proxy**: Outbound policy now blocks loopback, private, link-local, and reserved destinations even when a host is allowlisted (exempting only operator-configured home-automation hosts), and the safe proxy streams responses under a configurable `max_response_bytes` cap (new setting) instead of buffering unbounded bodies.
- **Android Shell Network Security**: The shell manifest now sets `usesCleartextTraffic=false` with a `network_security_config.xml` permitting cleartext only to loopback (`127.0.0.1`/`localhost`), and `android:allowBackup=false`, so the localhost backend stays reachable while other cleartext and backup extraction are denied.
- **Harness Execution Records**: Added `docs/HARNESS_EXECUTION_STATUS.md`, `docs/HARNESS_DEFECT_REGISTER.md`, and `docs/HARNESS_DEVICE_TEST_MATRIX.md` as the persistent, evidence-backed mission registers (environment audit, defect severity/reproduction/repair/test status, and per-profile device test matrix). Features are only marked VERIFIED with recorded command output; unexecuted checks are recorded as BLOCKED, not passed.
- **Mordecai Diagnostics Plugin for AndroidHarness**: Added `androidharness-mordecai-plugin/` — a read-only diagnostics/development integration (not a chat connector) consisting of a stdlib-only MCP stdio server (`mcp/server.py`) with nine tools (`mordecai_health`, `mordecai_config`, `mordecai_providers`, `mordecai_api_surface`, `mordecai_policy`, `mordecai_logs`, `mordecai_repo_tests`, `mordecai_device`, `mordecai_repair_plan`), the `mordecai-diagnostics` skill, and 13 stdlib self-tests against a stub backend. Every tool returns `verified|blocked|error` with verbatim evidence: health/config/providers/surface/logs read the live backend endpoints, the policy tool can execute a real loopback SSRF probe that must be denied, repo checks report git/compileall/pytest-collection exactly as run, and the repair plan only recommends actions for findings it actually observed (unmeasured areas are listed as insufficient evidence). Provider registration is never reported as proof of live inference.

- **Documentation Sync Gate Repair**: The `5690385` hardening commit changed implementation files without updating `CHANGELOG.md` or `README.md`, failing the Documentation Sync Gate. This entry (and the matching README/docs updates) repairs that properly; the gate itself is unchanged and not weakened.
- **Brooklyn/New York Voices (Qwen3-TTS VoiceDesign)**: Added `mordecai.engineering.voices` with six switchable profiles — male and female × authentic Brooklyn (operator-supplied instructions, the default), general NYC, and classic New York — for Qwen3-TTS 1.7B VoiceDesign (Apache-2.0 code and weights, verified upstream; BF16 weights ~3.57 GiB so deployment is server/quantized-host class, with Piper remaining the on-phone baseline), plus Kokoro-82M (Apache-2.0, 82M preset voices) as the phone-class alternative. Profiles are wired into `VoiceService.catalog()/engines()` (`voice_design` summary, honest importable-package probing) and the local-model registry as disabled-by-default, operator-approval-gated entries; every profile records `accent_guaranteed=False` — a VoiceDesign instruction steers the voice but cannot guarantee an authentic accent, which must be judged from generated samples. Catalogue updated to 208 resources (Qwen3-TTS added, Kokoro re-audited).
- **Advanced Software Engineering Subsystem (Phases 1–10)**: New stdlib-only `mordecai.engineering` package — 207-resource vetted catalogue with licence-status/disposition enforcement (`scripts/audit_resources.py`, offline + `--remote` GitHub drift report); incremental repository intelligence (ast + heuristic multi-language symbols, import/call graphs, test-to-source mapping, change impact, budgeted context selection; optional tree-sitter/ast-grep/ripgrep probing); specialist-role coding workflow with an 8-stage repair state machine and separation-of-duties verification; model-independent routing (rule-based/Ollama/llama.cpp/OpenAI-compatible/hosted profiles, health-aware fallback, paid providers excluded unless explicitly allowed — never silent-paid); SQLite hybrid lexical+vector knowledge store with provenance/dedup/TTL/export; argv-allowlisted sandbox runner (workspace confinement, env scrubbing, secret redaction, timeouts, audit JSONL, honest namespace-backend probe); levelled verification (pytest collection is never reported as execution) with benchmark regression checks; AndroidHarness plugin-contract validator (implementation + executable tests + risk/approval per advertised tool, SSRF guard); propose-only continuous discovery (no auto-promotion). Exposed via read-only `/api/engineering/*` endpoints and `python -m mordecai.engineering`. 38 new tests in `tests/test_engineering_*.py` pass on-device; see `docs/advanced-engineering.md` for integration decisions and limitations.
- **Rebase note**: This subsystem was rebased onto the newer `origin/main` (which added the `androidharness-mordecai-plugin/` diagnostics bundle and backend hardening); both CHANGELOG entries are preserved.

- **Policy-Gated Home Automation Provider**: Added first-class Home Assistant and direct Philips Hue integration through a new `provider.home-automation` tool family. The runtime now exposes `home.list_entities`, `home.list_scenes`, `home.toggle_light`, and `home.activate_scene`, normalizes backend responses into stable entity and scene records, and keeps state-changing actions behind explicit confirmation metadata plus safe-mode denial.
- **Android Shell Coordinator And Startup State**: Added `ShellState`, `ShellCoordinator`, and `StartupOrchestrator` so the Android shell now maintains one shared runtime/status snapshot, performs bounded backend startup recovery through a dedicated startup flow, and lets the main activity, settings screen, boot receiver, foreground shell service, and accessibility overlay path consume coordinated shell state instead of recomputing it independently.
- **Android Shell Voice/Transport Seams**: Added `VoiceSessionController` to centralize the shared background voice-session lifecycle used by both `MordecaiShellService` and `MordecaiAccessibilityService`, and split shell transport into `ShellBackendClient` for localhost HTTP calls plus `RuntimeCommandGateway` for Termux runtime commands while keeping `BackendSupervisor` as a compatibility facade.
- **Android Shell Refactor Design Note**: Added `docs/android-shell-refactor-plan.md` to capture a concrete `ShellCoordinator` plus `StartupOrchestrator` plan, the exact duplicated voice-session responsibilities across `MordecaiShellService` and `MordecaiAccessibilityService`, and a Stratos-inspired cleanup direction for operator-driven updates, typed shell config, and explicit shell/backend contract boundaries.
- **Built-In Observability Expansion**: Added persistent policy-audit records, provider-health snapshots, request-latency tracking, planner execution timelines, filtered proxy-log queries, candidate test-output retrieval, and Mode B Android diagnostics for battery, logcat, process-memory, and thermal captures. The dashboard now surfaces these diagnostics directly through dedicated operator panels.
- **Android Shell Welcome Flow And Settings Screen**: The native shell app now opens with a first-run welcome screen, walks operators through explicit microphone, notification, and accessibility permission popups, and adds a settings cog that opens a dedicated in-app settings screen for backend config, shell toggles, permission review, a permissions/status summary card, and AI provider/model routing for cloud and local OpenAI-compatible endpoints.
- **Plan History And Richer Perception Metadata**: Generated planner runs are now persisted as operator-visible plan history and exposed through `GET /api/agent/plans` and `GET /api/agent/plans/{plan_id}`. Android perception snapshots now support focused-node metadata and notification action metadata, and the dashboard now shows historical planner runs, allows selecting an individual saved plan record for full inspection, and keeps the permanent avatar surface visible alongside the operator controls.
- **Operator Dashboard Surfaces And Shell Producers**: The dashboard now exposes live Android perception snapshots, planner/operator controls, and active voice-session inspection and event injection. The Android shell now continuously streams accessibility-derived perception updates and wake/command transcript events into the new backend endpoints, including playback-finished and interruption state updates for background voice sessions.
- **Planner Loop, Perception Ingestion, And Voice Session Orchestration**: Added a real planner/agent layer on top of the existing tool registry and long-term memory retrieval. The runtime now exposes `POST /api/agent/plan` for structured plan generation and execution, `POST /api/android/perception` plus latest/history endpoints for structured screen/app context ingestion, and background voice session APIs under `/api/voice/sessions/*` with wake-word detection, partial/final transcript handling, interruption tracking, and persisted session state.
- **Structured Long-Term Memory**: Added persistent assistant memory records for preferences, projects, tasks, contacts, facts, and episodes. The runtime now exposes `GET /api/memory/records`, `POST /api/memory/records`, and `POST /api/memory/search` for operator-visible memory persistence and retrieval, and chat context now includes retrieved long-term memory instead of only recent conversation turns.
- **Voice Ecosystem Catalog API**: Added a structured, policy-aware open-source voice repository catalog to the runtime and dashboard. `GET /api/voice/catalog` now exposes categorized repositories across TTS, cloning, ASR, pipelines, training, enhancement, multimodal audio, and master indexes, while `GET /api/voice/engines` now includes catalog summary counts and a recommended baseline/expansion stack.
- **Voice Catalog Filtering And Bundles**: `GET /api/voice/catalog` now supports filtering by query, category, runtime fit, integration tier, approval requirement, and runtime-supported status. The local model registry now promotes additional voice integrations for `whisper.cpp` and `sherpa-onnx`, plus phone-oriented voice install bundles with explicit operator-acknowledgement gates for policy-sensitive manifests.
- **Voice Install Controls And whisper.cpp Path**: The dashboard now exposes bundle details and an approval-acknowledgement toggle for gated voice bundles. Archive-backed installs such as `sherpa-onnx` now extract into managed setup directories with helper notes, and the voice runtime now supports an explicit `whisper.cpp` transcription provider beside the existing Whisper CLI path.
- **Dashboard Transcription And sherpa-onnx Execution**: The dashboard now exposes operator transcription controls with provider selection, while the voice runtime now includes a real `sherpa-onnx` offline transcription path backed by the extracted sherpa manifest emitted during bundle install.
- **Voice Runtime APIs**: Implemented local voice execution endpoints with explicit operator-visible behavior: `GET /api/voice/engines`, `POST /api/voice/synthesize` (Piper), and `POST /api/voice/transcribe` (Whisper CLI). The runtime now validates input, writes generated audio/transcript outputs under the data directory, and returns clear failures when binaries or model assets are missing.
- **Voice Model Ecosystem Index**: Added a curated open-source AI voice model index to `voice/README.md` covering TTS, voice-cloning, and audio-generation repositories (Awesome AI Voice, WhisperSpeech, Kokoro, XTTS v2, Bark, Piper, Fish Speech, Dia, F5-TTS, Parler-TTS, OmniVoice), plus practical integration guidance for Mordecai.
- **Mode B Ecosystem Resources**: Comprehensive GitHub index added to `docs/mode-b-automation.md` cataloging 20+ device tree, kernel, recovery, rooting, and flashing tool repositories. Includes critical path (ExtremeXT device tree + Magisk + TWRP), alternatives (SHRP, KernelSU, Heimdall), and reference resources (security research, TrustZone).
- **Mode B Rooted Shell Automation**: Extended `AndroidController` with rooted shell actions (getprop, settings queries, dumpsys, process queries) gated behind `enable_mode_b=True` configuration flag. All Mode B commands require explicit policy enforcement and operator approval. Added comprehensive input validation and command injection prevention.
- **Mode B Recovery State API**: New `GET /api/android/mode-b/state` endpoint queries recovery-layer initialization state written by custom device tree during boot. Returns bootloader status, ro.secure, build fingerprint, system-as-root detection, and Magisk presence.
- **Mode B Action Endpoint**: New `POST /api/android/mode-b/action` endpoint executes privileged rooted shell commands with policy enforcement. Actions include: `mode_b_get_property`, `mode_b_get_setting`, `mode_b_query_battery`, `mode_b_query_display`, `mode_b_query_processes`.
- **Mode B Documentation**: New `docs/mode-b-automation.md` provides comprehensive two-tier automation architecture guide covering rooted Magisk layer and custom TWRP recovery tree integration for Galaxy S10e reference device. Includes safety boundaries, operational checklists, and build instructions for custom device tree.
- **Config Extension**: Added `enable_mode_b` boolean setting to control Mode B automation access at runtime.

### Fixed

- **Intermittent ubuntu CI failure in `test_proxy_enforces_response_size_cap` (CI-caught)**: The policy SSRF check resolves allowlisted hostnames via live `getaddrinfo` even in MockTransport tests. On the ubuntu (Python 3.12) runner the resolution intermittently surfaced an IPv4-mapped IPv6 candidate (`::ffff:<public-v4>`), and Python ≤3.12 `ipaddress` flags the whole mapped range as private — so an allowlisted public host was denied before the response-cap logic ran (windows and earlier runs passed on identical code). `_ssrf_block_reason` now unwraps mapped candidates and judges the embedded IPv4 (mapped-private still blocked, mapped-public allowed, all versions), the proxy allowlist tests pin DNS hermetically, and `test_policy.py` gained mapped-public/mapped-private regression tests.
- **Windows CI collection failure in the sandbox module (CI-caught)**: `mordecai.engineering.sandbox` imported the unix-only `resource` module unconditionally, so test collection failed on Windows runners (`ModuleNotFoundError: No module named 'resource'`). The import is now guarded (`resource = None` where absent), `preexec_fn` rlimits are only wired where supported (Windows raises on them), and allowlist matching strips a trailing `.exe` so `python.exe` matches the `python` entry. Sandbox execution tests use `sys.executable` instead of assuming a `python3` binary. Regression test reloads the module with `resource` blocked.
- **Editable install broken by `pyproject.toml` package-data shape (CI-caught)**: The engineering subsystem's catalogue registration used an unquoted dotted key (`mordecai.engineering = ["resources.json"]`), which TOML parses as a nested table under package `mordecai`; setuptools then rejects it (`tool.setuptools.package-data.mordecai must be array`) and `pip install -e .` fails before any test runs. The key is now quoted (`"mordecai.engineering" = [...]`, matching the existing quoted `package-dir` keys), with a regression test asserting the parsed shape.
- **Flaky `test_events_and_proxy_logs_endpoints` (live-network dependency)**: The test posted a chat that performs a `github search`, which made a real request to `api.github.com` with no mocked transport. On shared CI egress IPs GitHub rate-limits (403), the request failed before any proxy event was recorded, and the events assertion failed on both ubuntu-latest and windows-latest (161 passed / 1 failed in CI run `49063577722`; the Debug Smoke Bundle failure was downstream of the same pytest exit code). The test now uses the same hermetic `MockTransport` pattern as the other proxy tests, and `SafeHttpClient._request` now appends a `proxy` runtime event when the upstream returns an HTTP error status before re-raising — failed upstream calls are observable just like policy-denied and rate-limited ones. Assertions are unchanged.

### Changed

- **Node.js 24 floor across CI**: Audited every pinned GitHub Action's declared runtime in its upstream `action.yml` — checkout@v5, setup-python@v6, setup-java@v5, setup-android@v4, upload-artifact@v7, and codeql-action@v4 all natively run on Node 24, but `actions/download-artifact@v5` declared Node 20 (v6 also Node 20; v7+ Node 24). Upgraded it to `@v8` (verified `runs.using: node24`, inputs backward-compatible), kept `FORCE_JAVASCRIPT_ACTIONS_TO_NODE24: true` in all workflows as a belt-and-braces env, added a `.nvmrc` pinning Node 24 for local JS tooling, and added `tests/test_node24_workflows.py` guarding the floor against regressions. Mordecai has no JS application code (`package.json`/`.js`), so Node surface is CI action runtimes only; the on-device harness toolchain already provides Node v26.
- The runtime configuration now supports explicit home-automation backend settings for Home Assistant and Philips Hue, including per-backend host allowlists, explicit entity and scene allowlists, backend selection mode, and a dedicated timeout and confirmation setting. The safe proxy now supports generic JSON requests, including `PUT`, so local Hue CLIP v2 control still flows through the outbound policy gate instead of bypassing the proxy layer.
- The shipped `start.sh` launcher now waits for the backend `/health` endpoint before reporting success and prints the recent backend log tail if startup fails, so Termux installs surface actionable runtime startup errors instead of repeated blind connection failures during the smoke check.
- The portable installer now tries a targeted `llama-cli` plus `llama-server` build before falling back to the broader default `llama.cpp` build, which reduces phone install time on current upstream checkouts while preserving compatibility with older layouts.
- The portable installer now upgrades `pip` and `wheel` while constraining `setuptools<82`, matching the current CPU-only `torch` wheel requirement used by the local voice/runtime bootstrap so reruns no longer fail `pip check` after voice packages are installed.
- The outbound policy now treats signed Hugging Face/Xet download query parameters as download metadata on the approved model-host allowlist, preventing false personal-data blocks during managed local-model bundle installs while keeping general personal-data query and payload protections intact.
- The portable `proot-setup.sh` installer now installs `ccache` before configuring `llama.cpp`, which removes the avoidable compiler-cache warning during local runtime bootstrap and improves repeat build performance on reruns.
- The default outbound allowlist and first-boot verifier now include `cas-bridge.xethub.hf.co`, matching the current Hugging Face redirect path used by managed local-model bundle downloads during Termux or proot installs.
- The Phase 1 installer now enables the upstream `llama.cpp` server-backed CLI build while keeping its embedded web UI off, then resolves the usable front-end defensively by preferring `llama-cli`, accepting `llama-run` or legacy `main`, and making one explicit `llama-cli` target build attempt before failing when an upstream checkout still omits the expected binary.
- The default phone starter GGUF now downloads from the public official `Qwen/Qwen2.5-3B-Instruct-GGUF` repository instead of an auth-gated mirror, so fresh installs no longer fail with `401 Unauthorized` while fetching the chat model bundle.
- The portable phone installer now configures `llama.cpp` with `GGML_NATIVE=OFF` and `LLAMA_OPENSSL=OFF` so proot builds do not waste time on failing `-mcpu=native` ARM feature probes or optional OpenSSL discovery for disabled HTTPS paths.
- The Android shell CI build now stamps each workflow run with a monotonically increasing APK `versionCode` derived from `github.run_number` plus a commit-tagged `versionName`, so phone-side APK update checks can rely on real version progression instead of a static manifest version.
- The Phase 1 installer now checks the installed Android shell package version before reinstalling the APK, compares it to the downloaded APK version when `aapt` is available, falls back to installed-vs-downloaded APK hash comparison, and skips the install prompt entirely when the payload is unchanged.
- The Phase 1 installer now forces the CPU-only PyTorch index for the Linux runtime generally, not just `x86_64`, so ARM/ARM64 Termux plus proot installs do not drift into unsupported NVIDIA CUDA dependency chains such as `nvidia-cusparselt-cu13`.
- The Phase 1 installer now writes its smoke-check artifact as JSON at `data/logs/install-verification-report.json`, failed smoke checks automatically include the tail of `backend.log`, and each report now records a UTC timestamp plus the installer version and checkout commit so verification runs can be correlated across reruns.
- The Phase 1 post-install smoke check now preserves an already-running backend instead of stopping it unconditionally, and it now asserts deeper runtime API shape by probing `/api/runtime/provider-registry` and `/api/voice/engines` in addition to `/api/status`.
- The Phase 1 installer now repairs a broken `backend/` checkout in place by removing an invalid work tree and recloning it, and it now performs a post-install smoke check that starts the backend once, probes `/api/status`, verifies the managed local-runtime commands are visible on `PATH`, and shuts the process back down.
- The Phase 1 installer now recreates missing runtime subdirectories on every run and repairs a broken `tools/llama.cpp` checkout in place by removing the damaged checkout/build tree and recloning it before falling back to full force reinstall.
- The Phase 1 installer now preinstalls CPU-only PyTorch on Linux `x86_64` before installing `openai-whisper`, preventing pip from drifting into unsupported CUDA/NVIDIA wheel sets during phone-runtime bootstrap.
- The Phase 1 installer now supports `MORDECAI_FORCE_REINSTALL=true`, which wipes only the backend checkout, runtime environment, copied scripts, and managed tools while preserving models, logs, cache, and state under `data/`.
- The installer now verifies the Python runtime with `pip check` and import smoke tests, verifies local runtime tool dependencies such as `ffmpeg` and `cmake`, and verifies that the default phone-starter model assets were actually downloaded before declaring install success.
- The Phase 1 `proot-distro` installer now builds `llama.cpp` without hard-coding a single CMake target and normalizes either `bin/llama-cli` or the older `bin/main` output to Mordecai's managed `tools/bin/llama-cli` path.
- Outbound networking now rejects commerce-oriented endpoints and blocks requests that contain personal-data fields or values, even when the destination host is on the allowlist.
- Android control now blocks direct `tap`, `swipe`, and `type` input injection so the runtime cannot drive checkout flows or enter personal/payment data through arbitrary UI automation.
- Android shell Kotlin sources now keep the wake-phrase callback wiring, speech partial-result handling, and dedicated settings companion constants in a compile-safe shape so CI `:android-shell:assembleDebug` no longer fails on duplicate declarations or invalid lambda invocation syntax.
- Android shell perception producers now attach richer structured context when available, including focused-node details and notification action titles extracted from notification events.
- `AndroidController.perform()` now supports explicit app and notification/navigation actions for planning workflows: `back`, `home`, `recents`, `show_notifications`, `show_quick_settings`, and allowlisted `open_app`, while direct `tap`/`swipe`/`type` injection is policy-blocked.
- Planner tool selection now expands beyond repo and web tools into Android app-launch and notification/navigation workflows when `android.control` is available.
- `AndroidController.perform()` now logs errors and provides detailed failure context for debugging.
- Input validation now enforces coordinate bounds (0-2000), swipe duration limits (100-5000ms), and character whitelisting for text input.

- enforce self-improvement test gating on every apply path, including manual promotion of sandbox candidates
- expand self-improvement protected-path coverage to core execution and provider surfaces
- surface state store corruption and save failures as explicit runtime errors instead of silent fallbacks
- decouple runtime composition from the FastAPI entrypoint through a dedicated bootstrap module
- compile all shipped Python packages and build wheel plus sdist artifacts in CI

All notable changes to Mordecai-AI-Android are documented in this file.

## 2026-05-08 (Continued)

### Fixed

- **CRITICAL**: Self-improvement test runner now captures detailed error information instead of silently marking tests as failed. Added comprehensive exception handling, timeout detection (30s), and environment validation to `_run_tests()`.
- **CRITICAL**: StateStore now uses atomic file writes with temporary file + rename pattern to prevent data loss under concurrent access (TOCTOU race condition fixed).
- **HIGH**: The `android-shell-latest` release job now stages the built APK to a deterministic artifact path and checks out repository context before invoking `gh`, fixing the failing release publication step in CI.
- **HIGH**: Follow-up docs sync now explicitly records the Android shell rolling-release path-resolution workflow behavior so `.github`-only CI fixes satisfy the repository documentation gate.
- **CRITICAL**: Avatar emotion classification now uses comprehensive token scoring across all emotions instead of early return pattern that fell back to neutral 30% of the time.
- **HIGH**: Workspace directory is now automatically created during config initialization instead of failing with validation error.
- **HIGH**: Exception handling in FastAPI endpoints now properly preserves and re-raises system exceptions (KeyboardInterrupt, SystemExit) instead of masking them as HTTP 500 errors.
- **HIGH**: Policy engine's `protected_paths` now uses immutable `frozenset` instead of mutable `set` to prevent runtime modification.
- **HIGH**: OpenAI provider configuration now validates all three required fields (api_key, base_url, model) at startup and logs detailed warning about missing fields instead of silent fallback.
- **MEDIUM**: Git subprocess calls now use `errors='replace'` to handle binary output gracefully instead of crashing on decode errors.
- **MEDIUM**: LocalModelService now returns consistent boolean type for `model_available` field instead of mixed bool/None.

## 2026-05-08

### Added

- Android-safe watchdog fallback that uses the standard library for resource reporting when `psutil` is unavailable.
- Phase 1 installer now provisions and uses a `proot-distro` Ubuntu runtime layer for backend dependency installation and execution on Android.
- Phase 1 installer now replaces a previously created Android-native virtual environment with a `proot-distro` Linux virtual environment automatically.
- Phase 1 installer now retries `proot-distro` rootfs installs from a locally downloaded rootfs archive when the default host fails.
- Phase 1 installer now sets `PD_OVERRIDE_TARBALL_SHA256` during tarball URL overrides so `proot-distro` fallback installs do not abort under `set -u`.
- Phase 1 installer now falls back by downloading the rootfs archive itself with `curl --http1.1`, verifying the plugin SHA-256, and handing `proot-distro` a local `file://` tarball when the default host fails.
- Phase 1 installer now generates and defaults to a pinned `ubuntu-24.04` `proot-distro` profile so phone installs do not follow the moving upstream Ubuntu alias.
- The pinned `ubuntu-24.04` profile now follows Canonical `cloud-images.ubuntu.com/noble/<serial>` root tarballs with known arm64 and armhf checksums instead of a generic Ubuntu Base URL pattern.
- Local model registry now includes default `llama.cpp` and `llamafile` chat profiles, and docs now clarify that Mordecai does not bundle model weights onto the phone by default.
- Mordecai now ships a policy-gated managed local model asset layer, including a `phone-starter` bundle for Qwen2.5 3B GGUF plus Piper voice files, dashboard/API installation controls, and an opt-in Termux installer hook via `MORDECAI_INSTALL_DEFAULT_MODELS=true`.
- The Termux installer now downloads the default local model bundle automatically, downloads the rolling `android-shell-latest` APK release asset automatically, and installs the shell app through silent root install or the Android package installer when running on standard phones.
- Mordecai now includes a dedicated debugging guide with a top-5-by-scenario matrix for phone, backend, and network failures, and the Termux installer now supports an optional `MORDECAI_INSTALL_DEBUG_TOOLKIT=true` path that installs backend and network debugging tools into the Linux runtime.
- The one-command Termux installer now provisions the default phone-supported local model runtime binaries by default, building `llama.cpp` and installing `openai-whisper` plus `piper-tts` so the bundled phone-starter assets are actually runnable after install.
- Mordecai now exposes formal provider and tool contract exports through new runtime endpoints and `python -m mordecai.runtime_contracts`, and the portable phone install now includes a `scripts/first_boot.sh` verifier that exports those contracts, starts the dashboard, saves the policy report, and verifies the baseline proxy allowlist.

- Permanent avatar assets under `assets/avatar/` plus backend avatar state and dashboard rendering.
- Android shell voice command loop with one-shot speech capture, backend chat dispatch, TTS reply playback, notification action entrypoint, and quick-settings tile support.
- Dashboard memory browser panel backed by the existing `/api/memory` endpoint.
- Persisted goals and routines with API endpoints, status counters, and dashboard panels.
- Local model registry exposure through `/api/local-models` and runtime capabilities, with dashboard visibility for configured Whisper, Piper, cloud, and local chat profiles.
- Android accessibility service, lock-screen accessibility overlay, setup actions, and overlay-backed voice command delegation in the shell app.
- Restricted accessibility action set for overlay buttons and local voice commands, covering back, home, recents, notifications, quick settings, and center-screen tap.
- Fixed Android shell accessibility resource linking by replacing `android:flags` with `android:accessibilityFlags` in the accessibility service config.
- Fixed Android shell rolling release publication by resolving the downloaded APK path dynamically before calling `gh release create`.
- Accessibility overlay is now rendered as a compact top-corner card with constrained width and shorter content so it no longer blocks a large part of the phone screen.
- Policy-enforced self-improvement diff filters for hidden persistence and boot-time autostart patterns.
- Generic Android setup guidance in `docs/android_setup.md` and proxy configuration guidance in `net_proxy/config.md`.
- Native Android shell app under `android-shell/` with a WebView dashboard, foreground supervision service, Termux command bridge, wake-phrase listening, and root-gated advanced mode controls.
- Checked-in Gradle wrapper and root Android build files so the native shell can build from a clean repository checkout.
- Phase 1 portable Termux backend contract docs in `docs/phase1-contract.md`, `docs/phase1-install.md`, and `docs/modeA-vs-modeB.md`.
- Canonical Termux lifecycle scripts for install, start, stop, update, and optional boot integration under `scripts/`.

### Changed

- Packaging now installs `psutil` only on supported non-Android platforms, allowing the Termux Phase 1 backend install to complete on Android.
- Phase 1 Termux lifecycle scripts now launch and update the backend through the Linux `proot-distro` layer instead of Android-native Python.
- Phase 1 Termux lifecycle scripts now default to the pinned `ubuntu-24.04` profile, while still allowing `MORDECAI_PROOT_DISTRO` overrides for other distros.
- README now documents automatic replacement of a previously created Android-native virtual environment during Phase 1 reinstalls.
- Architecture, persona, roadmap, Mode A versus Mode B, and Phase 1 install docs now document the first-boot workflow, formal runtime contracts, and the split between the public portable install path and the advanced rooted-device path.

- Avatar profile wiring now discovers every SVG under `assets/avatar/`, keeps a stable preferred display order, and exposes the full asset set through `/api/avatar` instead of a fixed seven-frame list.
- Project positioning now frames Mordecai as a multi-phone Android runtime, with the Galaxy S10e retained as an advanced reference device instead of the implied default target.
- Documentation sync rules now treat the Android shell module and root Gradle files as first-class implementation surface.
- CI and debug-smoke workflows now build the Android shell debug APK through the Gradle wrapper and publish Android build artifacts.
- Android workflows now use `android-actions/setup-android@v4` package installation directly instead of a manual `sdkmanager --licenses` pipe that failed under GitHub Actions `pipefail`.
- `gradlew` is now tracked as executable and Linux workflows apply `chmod +x ./gradlew` before Android builds, fixing wrapper permission failures on GitHub runners.
- The Android shell module now includes `androidx.lifecycle:lifecycle-service`, fixing `LifecycleService` and service-scope compilation failures in CI.
- CI now uses `actions/upload-artifact@v7` and `github/codeql-action@v4`, and the CodeQL workflow opts into Node 24 to remove current action deprecation warnings.
- Runtime settings now define explicit install, data, log, host, port, mode, and advanced-capability flags instead of relying on the process working directory alone.
- Mode A now binds the backend to `127.0.0.1` by default and hides Android control tools from the registry unless explicitly enabled.
- `sandbox/proot-setup.sh` now delegates to the public installer in `scripts/proot-setup.sh`.
- README, architecture docs, sandbox docs, S10e setup docs, and `.env.example` now reflect the Phase 1 Termux contract.

### Added

- Observable architecture foundations for a unified event bus, self-describing tool registry, and replaceable provider contracts.
- New architecture and roadmap documents for the modular Android-native operating-layer direction.
- Structured tool execution engine with runtime context, permission verification, validation, retries, timeout handling, cooperative cancellation, and execution telemetry.
- Runtime trace and capability-inspection endpoints, including provider capability matrices and tool sandbox metadata.
- First concrete tool-provider package for Android control, git operations, local LLM execution, and cloud LLM execution.
- Dedicated self-mod enforcement tests for policy protection, tool contracts, sandbox apply/rollback, and proxy allowlists.
- Tool-execution API endpoint with structured runtime failure responses.
- High-risk shell and accessibility providers with the same execution taxonomy as the rest of the runtime.
- Persisted tool execution history surfaced through runtime trace responses and the dashboard.

### Changed

- README positioning now emphasizes Mordecai as an Android-native AI operating layer rather than a generic assistant.
- Runtime components now expose direct tool execution and capability discovery from the modular runtime layer.
- Provider routing now selects against declared provider capabilities and emits observable routing events.
- `docs/architecture.md` and new `docs/persona.md` now act as the architectural and behavioral constitution for Mordecai.
- The dashboard now includes a direct tool runner and execution-history surface for operator-driven debugging.

### Added

- Initial Mordecai policy-bound FastAPI runtime with guarded outbound networking, dashboard, git backup, Android control hooks, and sandboxed self-improvement.
- Runtime diagnostics including events, proxy logs, improvement backups, and rollback support.
- GitHub Actions CI, CodeQL, and debug-bundle workflows with artifact upload.
- Canonical S10e AI OS repository structure: `docs/`, `android/`, `sandbox/`, `mordecai_core/`, `self_mod/`, `net_proxy/`, and `voice/`.
- Canonical executable modules for `mordecai_core`, `self_mod`, `net_proxy`, and `voice`.
- Android ADB preflight script, sandbox Dockerfile and environment manifests, and validation coverage for the canonical structure.

### Changed

- Repository README now reflects the repo as the canonical home of the Galaxy S10e AI OS project.
- Packaging now exports the canonical top-level packages and includes YAML-backed proxy configuration.
- CI now runs on pushes to `main`, CodeQL supports manual dispatch, and the debug smoke bundle runs on pushes as well.

### Quality

- Full local test suite passing: `16 passed`.