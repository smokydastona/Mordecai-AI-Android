# Runtime Architecture

**Source snapshot:** `7aa056278a764627a259a412384b05dfb6b67279`
**Release verdict:** NOT RELEASE READY. This document distinguishes
source-implemented behavior from executed and externally accepted behavior.

## Deployment and startup

The backend entry point is `mordecai.main:create_app()` (served with Uvicorn).
`create_app()` obtains `RuntimeComponents` from `mordecai_core.runtime`, creates
the FastAPI application services, and attaches stateful services to `app.state`.
The backend includes API/dashboard routes, runtime health/lifecycle, terminal,
device/worker, model/provider, voice, and engineering surfaces.

The Android shell is a separate app. `MordecaiApp` presents Compose destinations
and uses `ShellBackendClient` for HTTP/JSON requests. Its default backend address
is loopback. `StartupOrchestrator` first checks health; if unavailable, it may
start the Termux runtime only when auto-start is enabled and Termux is detected.
Otherwise startup is reported as degraded, not healthy.

The Android onboarding describes the full app-managed runtime as blocked.
Backend `RuntimeLifecycle.manifest()` returns `acceptanceStatus: BLOCKED`, and
`install()` cannot install a runtime until a verified Android-compatible
package exists. This infrastructure is not evidence that native CPython or a
full Mordecai backend is packaged in the APK.

## Request and state flow

1. Android screens call `ShellBackendClient` or local Android components.
2. FastAPI routes validate request models and dispatch to runtime, provider,
   engineering, device, terminal, or other service objects.
3. `MordecaiRuntime` and `ModelGateway` select provider capabilities through
   `ProviderRouter`; outbound requests are expected to use the configured safe
   proxy/policy path rather than bypassing allowlists.
4. Engineering routes use persisted task/checkpoint services, coding tools,
   repository context, snapshots, rollback, and verification adapters.
5. `StateStore` persists conversation, events, provider health, memories,
   candidate records, plans, voice sessions, and other collections as JSON files
   under the configured state directory. Coding task checkpoints have their own
   versioned persistence path. Terminal process/session state is persisted to
   internal storage (`filesDir/terminal-sessions.json`) by `TerminalSessionManager`
   and restored across backend process restart and service recreation via a
   stable session ID.
6. Backend provider credentials use encrypted storage; Android provider
   credentials use Android Keystore-backed encryption. Secret values are not
   intended to be returned by status endpoints.

7. Local model management tracks installed model versions. `ModelProfile`
   carries `version`, `installed_at`, and `checksum_sha256`; `LocalModelRegistry.mark_installed()`
   records installation metadata after a successful asset download, and
   `installed_models()` lists profiles with a recorded version. `ManagedModelAsset`
   carries an optional `version` field that flows into the registry on install.
   Downloads support `DownloadProgress` with per-chunk byte tracking, cancellation,
   and temp-file cleanup on cancel or error.

8. Credential transport: `MORDECAI_OPENAI_API_KEY_B64` is the ephemeral transport
   from `TermuxCommandClient` to `scripts/start.sh`. It is not interpolated into
   shell command strings (avoiding shell injection) and is never exported as a
   plaintext environment variable to the backend runtime. `start.sh` decodes it
   and persists it to app-private `.env` (mode 600), unsets the B64 variable, and
   the backend reads `MORDECAI_OPENAI_API_KEY` from `.env` via pydantic-settings
   `env_file`.

## Coding and verification path

The coding agent is governed by tool descriptors, task permissions, workspace
confinement, snapshot/rollback, command execution, and verification records.
Task transitions use the validated lifecycle; the verifier-role guard prevents
operator transitions to `completed`.

Provider tools derive from registered schemas and are filtered by specialist
role and task permissions. The current loop includes bounded, workspace-
confined read-only tools for repository trees, multi-file reads, relevance-
ranked source context with citations, literal documentation search, literal
reference search, metadata, project manifests, and sandbox capability
reporting, and fixed-argument Git status/diff/log/branch inspection. Repository context is capped at 12,000 excerpt characters.
Documentation search scans up to 100 indexed documentation files, reads at
most 64,000 characters from each, and returns at most 20 snippets. Dependency
inspection parses PEP 621, npm, and root requirements manifests, with a 12-file
and 256,000-byte-per-file cap; unsupported formats and unresolved entries are
reported rather than silently interpreted. Git inspection uses the allowlisted
`SandboxRunner`, never accepts model-provided argv, disables network and
global/system Git configuration, suppresses optional index locks and external
diff/text conversion, and uses a timeout of at most 10 seconds. Status, diff, log, and
branch output are individually bounded; failures such as a missing repository
or unavailable `HEAD` are surfaced. These read tools are gated by file-read
permission and specialist grants. Other registered tools remain hidden until
their handlers and authorization paths are implemented; AUD-A03 remains
partial. The sandbox now sets its truncation flag only when a stream exceeds
its configured limit.

Every completion path now also requires persisted, task-linked verification
records with successful execution/build level, zero exit status, no timeout,
and a verifier approval audit entry. Each new verification attempt clears the
prior records, and completion requires every record in the current attempt to
pass; test collection, failed runs, and evidence linked to another task do not
qualify. Legacy completed checkpoints without valid completion evidence are
downgraded to blocked and rewritten. These are software-enforced controls;
independent verifier process/provider identity remains open under AUD-A04.

Registry startup now detects interrupted execution, testing, repair, review,
and verification tasks, persists them as paused, and records the recovery
event. A completed step remains complete after process death; an in-progress
step is reset to pending only on resume and may replay tool operations. This is
at-least-once recovery for arbitrary side effects, not exactly-once execution.
Subprocess-death and scripted-provider end-to-end regression tests cover the
recovery path and real project verification; live-provider acceptance remains
open. See [MASTER_EXECUTION_CHECKLIST.md](MASTER_EXECUTION_CHECKLIST.md),
task T1-003 and finding AUD-A04.

## Provider and model boundaries

Provider catalogs, health probes, model metadata, and routing preferences are
capability/discovery surfaces, not inference evidence. The chat router includes
rule-based, OpenAI-compatible, Ollama, and `llama.cpp` providers. Ollama chat
and discovery are restricted to numeric loopback endpoints; the dedicated
local transport does not use environment proxies or follow redirects. The
selected `llama.cpp` profile runs `llama-cli` with the managed GGUF path, offline
mode, a single conversational turn, a bounded generation-token count, a
configurable timeout, and bounded stdout/stderr capture. The process receives
no `LLAMA_ARG_*` overrides or `HF_TOKEN`; no model is downloaded or service
started implicitly. Explicitly selected providers fail visibly when
unavailable, and automatic/local-only fallback to rule-based chat remains
recorded with the actual responder named. Live Ollama or `llama.cpp` inference
has not been accepted; genuine local inference, authorized live cloud
inference, cancellation, and fallback acceptance remain open.

The shared safe HTTP client rejects prohibited private/loopback destinations.
Ollama local inference uses a separate, deliberately scoped loopback-only
transport; it does not weaken the shared outbound policy.

## Android execution and UI boundaries

- The shell exposes 17 Compose destinations. Some are status or profile views,
  not end-to-end workflows; for example, `AgentsScreen` lists defined profiles
  rather than independently executing specialists, and `ProjectsScreen` shows
  repository telemetry rather than project lifecycle controls.
- The visible terminal uses an Android terminal component and app-private
  workspace. The backend `TerminalService` accepts only the `android-sandbox`
  profile and rejects managed-runtime, paired-device, and cloud-provider
  sessions without their authorization infrastructure.
- `ExecutionRouter` exists in Android source but has no discovered production
  call site. Its `fullInstallationEnabled` argument is currently unused; the
  managed runtime backend remains blocked. Do not treat the router as proof of
  integrated backend selection.
- The Files screen resolves both reads and writes
  through `WorkspaceFileResolver`, which checks canonical path components and
  rejects absolute paths, traversal outside the workspace, and symlink escapes.
  Focused tests cover sibling-prefix collision and symlink escapes; they passed
  in CI run `49447206209`. This does not claim broader file-surface or device
  acceptance.
- Android sandbox command execution drains stdout and stderr concurrently into
  independent 10,000,000-byte buffers, waits for the configured process timeout
  before joining output readers, forcibly terminates timed-out commands, and
  reports output-capture failures. `ProcessOutputCaptureUnitTest` covers
  concurrent stream capture, per-stream caps, and timeout termination; the
  Android JVM test task passed in CI run `49447206209`. Real device execution
  remains a separate acceptance gate.

These are source-review findings, not claims that a device exploit or live
incident occurred. Android Gradle validation is currently blocked locally by
the absent SDK; CI runs JVM unit tests and assembles the APK, but does not run
device instrumentation.

## Operational and release evidence

The repository includes backend tests, Android JVM/instrumentation tests,
documentation synchronization, Android APK assembly, and Python Linux/Windows
CI. CI run `49447206209` passed the documentation gate, Linux and Windows Python
3.12 jobs, source/wheel builds, smoke import/app creation, Android JVM tests/APK
assembly, and release-asset publication for source commit `70999aa`. Linux
pytest reported 428 passed tests and one warning. Debug Smoke run `49447206219`
generated and uploaded the diagnostic bundle and Android shell APK. Historical
emulator/build reports are not automatically evidence for the current source
commit.

Still separate from software-only checks are real packaged-runtime installation,
genuine local and authorized cloud inference, production signing and trusted
updater execution, independent verifier acceptance, two-machine TLS worker
acceptance, and the supported physical-device matrix. The canonical status
document records current evidence and blocked gates:
[CURRENT_STATUS.md](../audit/CURRENT_STATUS.md).
