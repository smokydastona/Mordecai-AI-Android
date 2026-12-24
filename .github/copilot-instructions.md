# Copilot Instructions — Mordecai

This repository is a **policy-bound AI runtime** for supported Android phones, with the Galaxy S10e kept as an advanced reference profile.

It provides:

- A FastAPI dashboard and API
- A guarded outbound network surface
- Sandbox-first self-improvement candidates
- Git-backed backups and reversibility
- Optional Android automation hooks behind explicit configuration

Non-negotiables:

- Do not bypass the policy layer for network, git, Android control, or self-improvement features.
- Do not add hidden persistence, hidden startup behavior, or silent self-replication.
- Do not let self-improvement modify safety, policy, config, or override mechanisms.
- Prefer transparent failure reporting over silent fallbacks.

## Where things live

- `android-shell/` — native Android shell app and supervision layer
- `src/mordecai/` — runtime code
- `tests/` — validation for API, policy, and future runtime behavior
- `prompts/` — system prompt and identity configuration
- `scripts/` — local startup and target-device bootstrap helpers
- `mordepi/build-image/` — Raspberry Pi and garden (Mordeflori) image generation- `.mordecai/` — runtime state, candidate sandboxes, backups, request logs

## Runtime constraints

- Self-improvement must remain reversible and test-gated.
- Android control must remain opt-in and allowlist based.
- Outbound networking must flow through the safe proxy / allowlist model.
- Git pushes must remain disabled by default unless explicitly enabled.

## Implementation Standards

- Build complete features only. No placeholders, TODOs, or stub handlers.
- Keep behavior explicit and debuggable.
- Every new feature should have a validation path: tests, smoke checks, or both.
- Every failure path should preserve enough state to explain what happened.

## Workflow After Every Code Change

1) Run diagnostics first
   - Check workspace diagnostics for touched files.
   - Run the narrowest executable validation for the touched slice.

2) Update connected docs and templates
  - `CHANGELOG.md`
   - `README.md`
  - `docs/*` for architecture, setup, persona, or operational surface changes
   - `prompts/system_prompt.txt` when identity or directives change
   - `.github/*` when workflows, templates, or debugging processes change
   - Animation changes must update `scripts/animation/animation_registry.json`, run `scripts/animation/validate_all.py`, and preserve the CI animation gate before Android compilation.
   - Release publication (`.github/workflows/release.yml`) is gated on CI green for the target commit, `scripts/check_docs_sync.py`, Ed25519 manifest signature verification before publish, and manual approval (`confirm_deploy == yes`) in a `production` environment — do not bypass these gates.

3) Re-validate after fixes
   - Re-run diagnostics.
   - Re-run the same focused executable check.

4) Keep the repo shippable
   - Do not commit generated state from `.mordecai/`, `.pytest_cache/`, `.venv/`, or `*.egg-info/`.
   - Do not leave broken workflows in `.github/workflows/`.
  - Do not push implementation changes without updating `CHANGELOG.md`, `README.md`, and relevant files under `docs/`.
   - During the requested transformation, maintain `docs/transformation/MASTER_EXECUTION_CHECKLIST.md`; record exact evidence and keep historical, software-only, and live acceptance results distinct.

## Direct Main Implementation

- Implementation work is performed directly on `main`; do not create feature or transformation branches.
- Commit tested logical units to `main` and push them before moving to the next phase.
- Full runtime, local inference, terminal PTY, remote pairing, signed updater and AndroidHarness claims require execution evidence; never use mock or compile-only success as a release gate.

## Push Discipline

- Every completed pushed change must update `CHANGELOG.md`.
- Every completed pushed change that affects runtime behavior, tooling, workflows, setup, or architecture must update `README.md` and at least one relevant file under `docs/`.
- Workflow or repository process changes must also update `.github/copilot-instructions.md`.
- CI enforces this through `scripts/check_docs_sync.py` and the `Documentation Sync Gate` job in `.github/workflows/ci.yml`.
- The CI workflow also republishes a rolling `android-shell-latest` GitHub release asset from `main` so Termux installs have a stable APK URL; keep the release step aligned with the staged shell artifact name if the Android module output changes.
- The Android shell CI build must provision Python 3.12 and install `.[dev]` before Gradle because `validateAvatarAssets` imports Pillow and NumPy during `preBuild`.
- The Android shell CI build must run `:android-shell:testDebugUnitTest` before APK assembly. Debug Smoke diagnostic workflows must preserve pytest, app-smoke and Gradle output files and upload them with `if: always()` on failure; never stop before artifact collection at a redirected command.
- The CI release-publication job must resolve the downloaded Android shell APK path from the artifact directory before invoking `gh release create`, because `download-artifact` can preserve upload subdirectories.
- The Android shell CI build must keep stamping monotonic APK version metadata into the Gradle build from `mordepi/VERSION` plus the workflow run number so phone-side APK update checks can trust `versionCode` and `versionName` across pushes.
- Build target parity must read `mordepi/VERSION`; the parity job may use `if: always()` to report failures, but it must fail when MordePi, Android shell, or Python prerequisites are skipped or unsuccessful. The MordePi image workflow must reject tag or manual versions that differ from the canonical version and publish tagged images through the authenticated GitHub CLI.
- The Mordeflori Garden workflow (`.github/workflows/build-mordeflori-image.yml`) builds in `garden` mode only. It resolves the canonical version from `mordepi/VERSION`, rejects tag/manual versions that differ, and publishes tagged `v*` releases through the authenticated GitHub CLI. PRs and manual dispatches upload diagnostic artifacts instead of publishing releases.

## Root and Privilege Access Policy

- Mordecai must operate normally without root and must not imply that root is required for baseline Mode A features.
- Before any privileged-root workflow, Mordecai must inventory cataloged options for the exact device: existing UID-0/root binaries, Magisk or KernelSU presence, Shizuku/wireless ADB, official OEM unlock policy, vendor recovery/fastboot routes and independently corroborated public research.
- Mordecai must not download, stage, reconstruct, execute or patch exploit payloads. It must not flash firmware, unlock bootloaders, write boot/recovery partitions or erase userdata without a separate external destructive-operation approval flow.
- A pop-up or equivalent explicit confirmation must show the route, irreversible risks and mutation status before the workflow proceeds. Silent, inferred or preselected acceptance is prohibited.
- Destructive operation procedures must be registered individually, bound to exact device/procedure/artifact/partition context, journaled, expiring and locally confirmed. AI models, plugins and remote workers may not authorize or execute them.
- Official unlock and firmware operations may be implemented only for independently verified exact-device procedures. No procedure is supported solely from a compile or simulated test.
- Root detection never proves bootloader state, and bootloader unlockability must remain exact-model and evidence-based.

## Impact Radius Checklists

- Policy changes (`src/mordecai/policy.py`, `src/mordecai/config.py`)
  - Confirm protected paths still cover safety-critical modules.
  - Confirm allowed-domain behavior is documented and tested.

- Proxy / network changes (`src/mordecai/proxy.py`, `src/mordecai/providers.py`)
  - Confirm outbound requests still respect allowlists and rate limits.
  - Confirm errors are logged and surfaced to API clients.

- Self-improvement changes (`src/mordecai/self_improvement.py`, `tests/**`)
  - Confirm candidates remain sandboxed.
  - Confirm protected paths cannot be applied.
  - Confirm test execution still gates live promotion.

- API / dashboard changes (`src/mordecai/main.py`, `src/mordecai/dashboard.py`, `src/mordecai/models.py`)
  - Confirm endpoints still serialize correctly.
  - Confirm the dashboard reflects current API fields.
  - Confirm tests cover changed routes or contracts.

- Android shell changes (`android-shell/**`)
  - Confirm the shell still targets the localhost backend contract.
  - Confirm wake-phrase and foreground-service behavior remain explicit and debuggable.
  - Confirm advanced-mode controls stay gated behind root detection and do not bypass backend policy.

- Android control changes (`src/mordecai/android_control.py`)
  - Confirm unsafe commands remain blocked by policy.
  - Confirm package allowlists still apply.

## CI-first default

- Android JVM failure annotations: ci.yml emits full Gradle/Kotlin error lines (no truncation) as ::error annotations. Read check-run annotations when the Android shell JVM test step fails.
- CI error annotations: the Android JVM summarizer uses case-insensitive grep for `error`, `exception`, `caused by`, `failed`, `e:`, `unresolved`, `cannot`, `mismatch`, `keyword` in Gradle output.
- Kotlin compile fix: `ReleaseManifest.kt` uses `optObject` instead of keyword `object`; `RuntimeHealthMonitor.kt` uses `ScheduledFuture<*>`; `Ed25519RuntimeSignatureVerifier.kt` uses `toInt()` for Byte comparison and 1-arg `MessageDigest.update`.
- Kotlin compile errors: `ci.yml` emits `::error` annotations for `^e: ` lines from `:android-shell:compileDebugKotlin`; read check-run annotations when the Android shell build fails.
- Release manifest contract (`scripts/release/generate_manifest.py`, `ReleaseManifest.kt`, `UpdateManager.kt`, `.github/workflows/release.yml`): the generator, parser, and release workflow must emit one shared `mordecai-release/v1` schema where `RuntimeAssetInfo` carries `assetName`, `downloadUrl`, `assetSize`, and `assetSha256`. Keep the generator CLI, the parser validation, and the release.yml invocation aligned when any of them change.
- Gradle output capture: the Android JVM test step redirects output to `gradle-test-output.txt` and the following step turns `FAILED`, `What went wrong`, `Execution failed`, `Caused by`, and `Exception` lines into check-run `::error` annotations.
- Android JVM failures: `ci.yml` emits `::error title=Android Shell JVM Test failure::...` annotations for `FAILED`, `What went wrong`, `Execution failed`, `Caused by`, and `Exception` lines from Gradle output. Read check-run annotations when the Android shell JVM test step fails.
- Keep the Android JVM test command literal in `ci.yml`; `tests/test_canonical_structure.py` asserts the exact string. Put any summarizing logic in a separate step.
- Test failure reporting: failing Python and Android JVM test lines are written to `$GITHUB_STEP_SUMMARY`. Read the job summary first when diagnosing CI test failures.
- Treat GitHub Actions as the authoritative clean build.
- If CI fails, inspect logs, reproduce locally when possible, and fix the root cause before moving on.
- Preserve debugging artifacts on failure when workflows support uploads.
- Keep CI compile and package validation aligned with the full shipped Python package surface, not just `src/` and `tests/`.
- Prefer first-party or current major-version GitHub Actions when they remove fragile shell glue, especially around Android SDK setup and license handling.
- For cross-platform wrapper scripts, preserve executable bits in git and add defensive CI bootstrap steps when Windows-authored commits can strip them.
- Keep workflow actions on supported major versions before deprecation windows force upgrades under incident conditions.
- Node.js floor is 24 everywhere: every pinned GitHub Action major must natively declare a Node 24+ runtime in its upstream `action.yml` (verified 2026-12-13 for checkout/setup-python/setup-java/setup-android/upload-artifact/download-artifact/codeql-action — `download-artifact` was upgraded v5→v8 for this), keep `FORCE_JAVASCRIPT_ACTIONS_TO_NODE24: true` as a belt-and-braces env, and keep `.nvmrc` pinning Node 24 for any local JS tooling. `tests/test_node24_workflows.py` enforces the floor; a new action requires an upstream runtime audit before it is added.
- AndroidHarness plugin lifecycle validation must preserve the `mordecai-plugin` identity and existing `mordecai-plugin/` root. New lifecycle workflows may validate manifests/MCP/Python compatibility and generate evidence artifacts, but must never install or mutate an installed plugin, bypass host approval, or fabricate upstream plugin-manager acceptance.

## CI Repair Notes

- **PersonalityMode import:** `src/mordecai/_config_pydantic_v1.py` must export `PersonalityMode` and `PersonalityModeConfig` classes; `src/mordecai/engineering/voices.py` imports them from that module. The `PersonalityConfig` requires `default_mode` and `modes` fields.
- **Build target parity:** `mordepi/VERSION` is the canonical version source (`version: 1.0.0`). All CI targets (Ubuntu, Windows, APK, MordePi) must derive their version from `mordepi/VERSION`. The `parity-check` job in `.github/workflows/ci.yml` uses `mordepi/parity_check.sh` and must not use `if: always()` to conceal failed or skipped prerequisite builds.

## Common commands

- Install: `python -m pip install -e .[dev]`
- Test: `.venv/Scripts/python.exe -m pytest -q`
- Run app: `./scripts/start_server.ps1`
- Direct app server: `.venv/Scripts/python.exe -m uvicorn mordecai.main:app --reload`
- Build Android shell: `./gradlew.bat :android-shell:assembleDebug`

