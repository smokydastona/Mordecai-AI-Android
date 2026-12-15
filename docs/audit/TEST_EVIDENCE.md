# Mordecai Test Evidence

**Source baseline:** `2772066` (tool-registry evidence below includes uncommitted working-tree changes)
**Evidence date:** 2026-12-14

## Executed

| Check | Command | Result |
|---|---|---|
| Python suite | `.venv/Scripts/python.exe -m pytest -q` | 400 passed, 1 skipped, 1 warning |
| Registry-derived agent tool contracts | `.venv/Scripts/python.exe -m pytest -q tests\test_engineering_permissions.py tests\test_engineering_routing_workflow.py` | 45 passed |
| Documentation sync before README/doc reconciliation | `python scripts/check_docs_sync.py` | FAILED: README.md missing from the prior implementation commit's documentation set; rerun after the follow-up commit |
| Focused sandbox/API slice | `pytest tests/test_engineering_knowledge_sandbox.py tests/test_engineering_routing_workflow.py tests/test_api.py` | 111 passed |
| Task lifecycle slice | `pytest tests/test_engineering_routing_workflow.py tests/test_engineering_permissions.py tests/test_engineering_verification.py tests/test_api.py` | 112 passed |
| Coding agent tool slice | `pytest tests/test_engineering_permissions.py tests/test_engineering_routing_workflow.py tests/test_patch_engine.py tests/test_snapshot_store.py` | 49 passed |
| Canonical task lifecycle slice | `pytest tests/test_engineering_routing_workflow.py tests/test_remote_worker.py tests/test_engineering_permissions.py tests/test_api.py` | 104 passed |
| Authoritative tool registry slice | `pytest tests/test_engineering_permissions.py tests/test_specialist_identity.py tests/test_engineering_routing_workflow.py` | 47 passed |
| Transactional snapshot slice | `pytest tests/test_snapshot_store.py tests/test_engineering_permissions.py tests/test_patch_engine.py tests/test_engineering_routing_workflow.py` | 52 passed |
| Verification evidence slice | `pytest tests/test_engineering_verification.py tests/test_engineering_routing_workflow.py tests/test_engineering_permissions.py` | 56 passed |
| Sandbox capability probe | `python -c` sandbox probe on Windows host | Docker present; no bwrap/nsjail/unshare; active `windows-restricted`; strongly isolated false |
| Android unit/APK build | `gradlew.bat :android-shell:testDebugUnitTest :android-shell:assembleDebug` | BUILD SUCCESSFUL |
| Python package build | `python -m build --sdist --wheel` | PASS: wheel and sdist built |
| Emulator device | `adb devices -l` | `emulator-5554` online |
| APK metadata | `aapt dump badging` | `ai.mordecai.shell`, 0.1.0, versionCode 1 |

## Not Claimed

- No live backend `/health` result was executed at the final audit point.
- No real local/cloud inference was executed.
- No physical-device install/launch/logcat matrix was executed.
- No signed release or real PackageInstaller acceptance was executed.
- No two-machine TLS/mTLS worker execution was executed.
- No live installed AndroidHarness plugin-manager acceptance was executed.
- No accessibility/font-scale/tablet/older-device matrix was executed.

## Evidence Integrity

Unit and compile results validate implementation behavior only where explicitly stated. They do not substitute for real runtime, inference, physical-device or remote-machine acceptance.
