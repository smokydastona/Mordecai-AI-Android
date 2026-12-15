# Runtime Architecture

**Source snapshot:** `d9d59a1` (current Android sandbox change is pending validation)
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
   versioned persistence path. Terminal process/session state is in memory and
   is not durable across backend process restart.
6. Backend provider credentials use encrypted storage; Android provider
   credentials use Android Keystore-backed encryption. Secret values are not
   intended to be returned by status endpoints.

## Coding and verification path

The coding agent is governed by tool descriptors, task permissions, workspace
confinement, snapshot/rollback, command execution, and verification records.
Task transitions use the validated lifecycle; the verifier-role guard prevents
operator transitions to `completed`.

The role guard is not yet a complete completion proof. Persisted successful
verification evidence is not yet a mandatory invariant on every path to
`completed`, and separate verifier process/provider identity has not been
accepted. See [MASTER_EXECUTION_CHECKLIST.md](MASTER_EXECUTION_CHECKLIST.md),
tasks T1-002 and T1-003.

## Provider and model boundaries

Provider catalogs, health probes, model metadata, and routing preferences are
capability/discovery surfaces, not inference evidence. The audited runtime
router catalogs rule-based and OpenAI-compatible providers; Ollama discovery
and probing are separate from chat routing. A selected Ollama/llama profile can
still resolve to rule-based chat, so configured local-model presence must not be
reported as real local inference. Genuine local inference, authorized live
cloud inference, cancellation, and fallback acceptance remain open.

The shared safe HTTP client rejects prohibited private/loopback destinations.
Local inference must not be implemented by weakening or bypassing that network
policy; it needs a deliberately scoped local transport and separate tests.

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
- The Files screen confines local writes using a canonical-path string prefix.
  That check is not path-component-aware and can accept sibling paths sharing
  the workspace prefix; this requires a path-confinement fix and regression
  coverage before the file surface is accepted.
- The current working-tree Android sandbox change drains stdout and stderr concurrently
  into independent 10 MB bounded buffers, waits for the configured process
  timeout before joining output readers, forcibly terminates timed-out commands,
  and reports output-capture failures. Focused JVM tests cover concurrent stream
  capture, output caps, and timeout termination; this change still needs CI
  execution because the local environment has no configured Android SDK.

These are source-review findings, not claims that a device exploit or live
incident occurred. Android Gradle validation is currently blocked locally by
the absent SDK; the current CI workflow assembles the APK but does not run JVM
unit tests or device instrumentation.

## Operational and release evidence

The repository includes backend tests, Android JVM/instrumentation tests,
documentation synchronization, Android APK assembly, and Python Linux/Windows
CI. CI run `49434299342` passed the documentation gate, Linux and Windows
Python jobs, Android JVM tests/APK assembly, and release-asset publication for
source commit `d9d59a1`. Debug Smoke run `49434299176` generated and uploaded
the diagnostic bundle and Android shell APK. The new bounded-process-capture
tests are not part of that source snapshot and remain pending CI execution.
Historical emulator/build reports are not automatically evidence for the
current source commit.

Still separate from software-only checks are real packaged-runtime installation,
genuine local and authorized cloud inference, production signing and trusted
updater execution, independent verifier acceptance, two-machine TLS worker
acceptance, and the supported physical-device matrix. The canonical status
document records current evidence and blocked gates:
[CURRENT_STATUS.md](../audit/CURRENT_STATUS.md).
