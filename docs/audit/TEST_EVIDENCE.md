# Mordecai Test Evidence

**Evidence date:** 2026-12-14
**Starting commit:** `b19f85d969d2d6de8ce62f1eed02e2dac5a2d18f`

## Executed Evidence

| Check | Result | Evidence |
|---|---|---|
| Full Python pytest suite | PASS | `317 passed, 1 deprecation warning` |
| Android shell debug build | PASS | Gradle `BUILD SUCCESSFUL in 4s`, 36 up-to-date tasks |
| MCP stdlib suite | PASS | 16 tests passed in prior current baseline |
| API 35 emulator install/launch | PASS | Package `ai.mordecai.shell`, version `0.1.0`, `versionCode 1` |
| Emulator lifecycle | PASS | Welcome/settings/permissions/adb reverse/Start-Refresh-Stop/backend `/health` exercised |
| Documentation sync | PASS | `scripts/check_docs_sync.py` passed for implementation/documentation policy |
| Focused Android/API suite | PASS | `71 passed` in previous emulator validation |
| Compose API 35 emulator smoke | PASS | Latest APK cold-launched, navigation drawer opened, Chat sent `hello.`, and received a rule-based Mordecai reply with no crash marker |
| Android runtime/updater/model unit slices | PASS | Android debug assembly and focused unit suites passed, including 17 runtime, 9 updater and 28 managed-model tests where individually recorded |

## Evidence Not Claimed

- Termux-free standalone runtime installation.
- Chaquopy or other embedded CPython runtime compatibility.
- Real local model inference.
- Real cloud provider inference with credentials.
- Signed APK production release.
- GitHub in-app PackageInstaller update.
- Backend staged update/rollback.
- Real physical-device older-API matrix.
- Two-machine remote TLS/mTLS pairing.
- Independent specialist process/provider identities.

## Required Future Evidence

Each mandatory release gate needs a command or instrumentation result, artifact, and timestamp. Mock transports and unit tests may validate protocol logic but cannot substitute for real inference, real machine pairing or physical device acceptance.
