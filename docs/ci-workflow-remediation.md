# CI remediation: avatar validation dependencies

Failures found: pytest collection failed on missing `PIL`; Android `preBuild` (`scripts/check_avatar_assets.py`) needs Pillow and NumPy but the Android job had no Python setup; docs-sync gate lacked README/CHANGELOG/docs updates; Kotlin daemon logs were committed.

Fixes: Pillow and NumPy in the `dev` extra; Python 3.12 + `pip install -e .[dev]` in the Android Shell Build job; `.kotlin/` ignored and logs removed; debug print removed.

Acceptance: Docs Sync, Linux/Windows tests, Android JVM tests, avatar validation, APK assembly and Debug Smoke are green in GitHub Actions.

## Job-summary failure reporting

The Python pytest step and the Android shell JVM test step now append their failing-test lines and log tails to `$GITHUB_STEP_SUMMARY`. Both still fail the job on any test failure; the summary only makes the cause readable from the Actions UI and API without downloading the large raw log.

## Android JVM test step kept literal

The `Run Android shell JVM unit tests` step must remain the literal `./gradlew :android-shell:testDebugUnitTest` because `tests/test_canonical_structure.py` asserts that exact string. Failure summarization lives in a separate `if: failure()` step so the test command itself is unchanged.

## CI test regression fixes (2026-12-18)

- `src/mordecai/orchestrator.py` passes `session_id` to `_build_context`; updated the test stub in `tests/test_runtime_architecture.py`.
- `scripts/proot-setup.sh` installs with `pm install -r`; updated `tests/test_canonical_structure.py` accordingly.
- `src/mordecai/providers.py` raises `ProviderError` for an unconfigured user-selected cloud profile instead of silently degrading to rule-based.
- `src/mordecai/config.py` defaults `allowed_android_packages` to include `ai.mordecai.shell` so the planner emits the `android.control open_app` step.

## Android JVM failure annotations (2026-12-18)

The `Summarize Android shell JVM test failures` step now also emits `::error title=Android Shell JVM Test failure::...` workflow commands for `FAILED`, `What went wrong`, `Execution failed`, `Caused by`, and `Exception` lines from the Gradle output. These become check-run annotations readable from the Actions UI and API without downloading the full log.

## Android JVM Gradle output capture (2026-12-18)

The `Run Android shell JVM unit tests` step keeps the literal command asserted by `tests/test_canonical_structure.py` while redirecting output to `gradle-test-output.txt`. The following summarize step turns `FAILED`, `What went wrong`, `Execution failed`, `Caused by`, and `Exception` lines into check-run `::error` annotations.

## Kotlin compile error annotations (2026-12-18)

The Android JVM failure summarizer now also emits `::error` annotations for Gradle output lines matching `^e: ` (Kotlin compiler errors) and `error:`, so `:android-shell:compileDebugKotlin` failures identify the offending file and message directly in the Checks API.

## Kotlin compile fixes (2026-12-18)

- `android-shell/.../update/ReleaseManifest.kt`: read `runtimeCompatibility` via `optObject(...)` (nullable) with an Elvis throw, since `object` is a Kotlin keyword.
- `android-shell/.../runtime/RuntimeHealthMonitor.kt`: replace Java wildcard `ScheduledFuture<?>?` with Kotlin `ScheduledFuture<*>?`.
- `android-shell/.../runtime/Ed25519RuntimeSignatureVerifier.kt`: compare `Byte` values with `toInt()`; use the 1-arg `MessageDigest.update(byte[])` overload.

## Remaining Kotlin compile fixes (2026-12-18)

- `android-shell/.../update/StrictJsonObject.kt`: renamed `fun object(key)` to `fun obj(key)` since `object` is a Kotlin keyword.
- `android-shell/.../runtime/Ed25519RuntimeSignatureVerifier.kt`: use `ByteBuffer.wrap()` for `MessageDigest.update` calls since `ByteArray` does not match the `byte[]` overload.

## Broader CI error annotation patterns (2026-12-18)

The Android JVM failure summarizer now greps case-insensitively for `error`, `exception`, `caused by`, `failed`, `e:`, `unresolved`, `cannot`, `mismatch`, and `keyword` in Gradle output, emitting each match as a check-run `::error` annotation. This catches Kotlin compiler errors regardless of exact formatting.

## Remaining Kotlin compile fixes (2026-12-18)

- `android-shell/build.gradle.kts`: added missing `buildConfigField("String", "RELEASE_CHANNEL", "\"stable\"")` referenced by `UpdateManager.kt`.
- `android-shell/.../update/StrictJsonObject.kt`: replaced `JSONObject.toMap()` with manual key iteration since `toMap` is unavailable.
- `android-shell/.../runtime/Ed25519RuntimeSignatureVerifier.kt`: feed `MessageDigest` byte-by-byte via `update(byte)` since neither `ByteArray` nor `ByteBuffer` matches the `update` overloads.

## Test compilation fix (2026-12-18)

- `android-shell/.../runtime/RuntimeSupervisor.kt`: class and `checkHealth`/`recover` methods are now `open` so `FakeSupervisor` in `RuntimeNewComponentsUnitTest.kt` can extend and override them.

## Test override fixes (2026-12-18)

- `android-shell/.../runtime/RuntimeNewComponentsUnitTest.kt`: `FakeSupervisor.checkHealth` now declares `timeoutMillis: Int = 5_000` to match the base class; `FakeSupervisor.recover` no longer repeats the `stopAction` default value.

## Test override return type fix (2026-12-18)

- `android-shell/.../runtime/RuntimeNewComponentsUnitTest.kt`: `FakeSupervisor.checkHealth` now returns imported `Health` type to match `RuntimeSupervisor.checkHealth` signature exactly.

## Test override return type fix (2026-12-18)

- `android-shell/.../runtime/RuntimeNewComponentsUnitTest.kt`: `FakeSupervisor.checkHealth` now uses fully qualified `RuntimeSupervisor.Health` in the return type to match the base class signature exactly.

## Test override return type inference fix (2026-12-18)

- `android-shell/.../runtime/RuntimeNewComponentsUnitTest.kt`: `FakeSupervisor.checkHealth` now omits the explicit return type, letting Kotlin infer it from the `RuntimeSupervisor.Health(...)` constructor expression, which matches the base class signature exactly.

## Full error annotation lines (2026-12-18)

The Android JVM failure summarizer now emits full Gradle output lines (no 180-char truncation) as check-run `::error` annotations, so complete Kotlin compiler error messages are visible in the Checks API.

## Override default parameter fix (2026-12-18)

- `android-shell/.../runtime/RuntimeNewComponentsUnitTest.kt`: removed `= 5_000` default from `FakeSupervisor.checkHealth` override parameter since Kotlin forbids default values in overriding functions.

## Robolectric test runner fix (2026-12-18)

- `android-shell/.../observation/ObservationUnitTest.kt`: added `@RunWith(RobolectricTestRunner::class)` so Android framework classes (Bitmap, Canvas, Paint) work in JVM unit tests. Robolectric 4.14.1 was already a test dependency but was not applied.

## VisualComparator test fixes under Robolectric (2026-12-18)

- `android-shell/.../observation/ObservationUnitTest.kt`: replaced `Canvas.drawColor()` with `Bitmap.eraseColor()` and `Canvas.drawRect()` with `Bitmap.setPixel()` loops. Increased ignore-region test difference from 10x10 (1%, at threshold) to 20x20 (4%, above threshold) so `areIdentical` correctly returns false without the ignore region.

## Repository intelligence symlink safety (2026-12-23)

- `src/mordecai/engineering/repository/repo_intel.py`: `_iter_source_files()` now walks the tree with `os.walk(followlinks=False)`. The previous `root.rglob("*", recurse_symlinks=False)` used a Python 3.13-only keyword, which broke Python 3.12 collection with `TypeError: Path.rglob() got an unexpected keyword argument 'recurse_symlinks'`, and plain `root.rglob("*")` followed symlinks during repository indexing, which could traverse symlink cycles and hang the crawl indefinitely. Unchanged files still reuse cached symbols keyed by sha256, so the incremental index remains valid after this change.

## Starlette version constraint (2026-12-23)

- `pyproject.toml`: Added `starlette>=0.28,<3.0` to the runtime dependencies. Starlette 0.27.0 (pinned by FastAPI 0.99.1) passed `app=` as a keyword argument to `httpx.Client.__init__`, which httpx 0.28+ removed, causing `TestClient` to fail with `TypeError` in every API test. Constraining starlette to `>=0.28,<3.0` lets pip resolve a version whose `TestClient` passes the `app` argument positionally and remains compatible with the project's httpx range.

## ScreenshotManager Kotlin compilation repair (2026-12-24)

- `android-shell/.../observation/ScreenshotManager.kt`: replaced Java-style `|` with Kotlin's `or` function for ARGB channel composition, converted `0x80000000` with `.toInt()` for the declared `Int` parameter, and passed palette channel values as integers because `OutputStream.write` does not accept `Byte` in the Kotlin call site. These changes repair compilation without claiming that the source's intentionally minimal GIF/LZW encoder is a complete production encoder.
