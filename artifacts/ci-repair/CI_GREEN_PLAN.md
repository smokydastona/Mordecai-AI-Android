# CI Green Repair Plan

## Baseline

- Repository: `smokydastona/Mordecai-AI-Android`
- Branch: `main`
- Baseline and current remote SHA at resume: `841b32f9a979f7b5c4f8c43a47a36975a359d780`
- Canonical version: `1.0.0`
- Working tree contained no pre-existing edits before this repair.

## Workflow inventory

- `.github/workflows/ci.yml`: documentation sync, MordePi validation, Android shell build, four Ubuntu/Windows Python matrix combinations, parity gate, release asset publication.
- `.github/workflows/debug-smoke.yml`: Python test/app smoke, Gradle version, Android debug APK, diagnostic bundle.
- `.github/workflows/androidharness-plugin.yml`: plugin manifest, MCP tests, lifecycle tests, compatibility evidence.
- `.github/workflows/build-mordepi-image.yml`: tag/PR/manual Raspberry Pi image build, checksum, QEMU command, release/artifact output.
- `.github/workflows/build-mordeflori-image.yml`: tag/PR/manual Garden image build, QEMU command, release/artifact output.
- `.github/workflows/codeql.yml`: Python CodeQL analysis.
- `.github/workflows/release.yml`: manual signed production release gates.

## Discovered failures at baseline

1. **ROOT_CAUSE** — Python 3.12 collection failure in all four Python matrix jobs and Debug Smoke. `repo_intel.py` called `Path.rglob("*", recurse_symlinks=False)`, but that keyword is unavailable on Python 3.12. The correction is `os.walk(followlinks=False)` with deterministic sorting and existing containment checks.
2. **ROOT_CAUSE** — Android Shell Build Kotlin compilation failure in `ScreenshotManager.kt`: Java-style `|`, an out-of-range integer literal, and `OutputStream.write(Byte)` overload usage.
3. **DOWNSTREAM** — Build Target Parity failed because MordePi, Android, and Python prerequisites failed.
4. **UNVERIFIED** — Full remote verification for the repaired SHA remains pending after push.
5. **ENVIRONMENTAL** — Local Android build is constrained by the ARM64 host cache containing x86_64 AAPT2; remote Ubuntu CI remains the authoritative Android build environment.

## Repairs and dependencies

- Python traversal repair must land before Python collection, app smoke, and parity can pass.
- ScreenshotManager compilation repair must land before Android JVM tests, APK assembly, Debug Smoke, and parity can pass.
- Documentation updates must accompany implementation changes because `scripts/check_docs_sync.py` requires `CHANGELOG.md`, `README.md`, and a `docs/` file.
- After local focused verification, commit and push the repair. Re-query Actions runs for the exact pushed SHA and repair any remaining repository-controlled failures.

## Files requiring modification

- `src/mordecai/engineering/repository/repo_intel.py`
- `tests/test_repo_intel_traversal.py`
- `android-shell/src/main/java/ai/mordecai/shell/observation/ScreenshotManager.kt`
- `CHANGELOG.md`
- `README.md`
- `docs/ci-workflow-remediation.md`

## Local verification

- `python -m pytest -q tests/test_repo_intel_traversal.py tests/test_engineering_repo_intel.py`
- `python -m pytest -q tests/test_api.py tests/test_runtime_v1_contract.py`
- `python -m compileall src mordecai_core providers self_mod net_proxy voice tests`
- `python scripts/check_docs_sync.py`
- `./gradlew :android-shell:compileDebugKotlin`
- `./gradlew :android-shell:testDebugUnitTest`
- `./gradlew :android-shell:assembleDebug`

The local Android wrapper can start with the cached Gradle distribution, but the available ARM64 environment cannot run the cached x86_64 AAPT2 binary. This does not validate or invalidate the remote Ubuntu build.

## Remote verification requirements

- Exact pushed SHA must have completed successful CI and Debug Smoke workflows.
- All applicable jobs must be accounted for: docs sync, MordePi validation, Android Shell Build, four Python matrix jobs, parity, and Debug Smoke Bundle.
- Plugin Lifecycle must remain successful.
- CodeQL is applicable to push and must be inspected if a run is created.
- Tag-only image and manual release workflows are not required for this ordinary `main` push; do not create tags or releases.
- Verify `Mordecai_Engineering` APK and debug-bundle artifacts for applicable jobs.

## Acceptance criteria

- Python 3.12 collection no longer raises the `Path.rglob` keyword TypeError.
- Traversal remains deterministic, avoids directory symlink cycles, skips broken/escaping symlinks, and preserves regular-file indexing.
- ScreenshotManager compiles with correct Kotlin bitwise operations, ARGB literal typing, and output byte writes.
- Focused and adjacent tests pass where the local environment supports them.
- Documentation sync passes.
- Final remote SHA matches local HEAD and all applicable GitHub jobs conclude `success` or an explicitly justified skip.

## Checkpoints

- Checkpoint A: Python traversal and regression tests.
- Checkpoint B: Android compilation repair.
- Checkpoint C: documentation synchronization and pushed integration repair.
- Checkpoint D: exact-SHA remote CI verification and any follow-up fixes.

## External blockers

- None established. Local ARM64 AAPT2 incompatibility is an environment limitation; remote CI is available and must be used for authoritative Android verification.
