# CI remediation: avatar validation dependencies

Failures found: pytest collection failed on missing `PIL`; Android `preBuild` (`scripts/check_avatar_assets.py`) needs Pillow and NumPy but the Android job had no Python setup; docs-sync gate lacked README/CHANGELOG/docs updates; Kotlin daemon logs were committed.

Fixes: Pillow and NumPy in the `dev` extra; Python 3.12 + `pip install -e .[dev]` in the Android Shell Build job; `.kotlin/` ignored and logs removed; debug print removed.

Acceptance: Docs Sync, Linux/Windows tests, Android JVM tests, avatar validation, APK assembly and Debug Smoke are green in GitHub Actions.

## Job-summary failure reporting

The Python pytest step and the Android shell JVM test step now append their failing-test lines and log tails to `$GITHUB_STEP_SUMMARY`. Both still fail the job on any test failure; the summary only makes the cause readable from the Actions UI and API without downloading the large raw log.

## Android JVM test step kept literal

The `Run Android shell JVM unit tests` step must remain the literal `./gradlew :android-shell:testDebugUnitTest` because `tests/test_canonical_structure.py` asserts that exact string. Failure summarization lives in a separate `if: failure()` step so the test command itself is unchanged.
