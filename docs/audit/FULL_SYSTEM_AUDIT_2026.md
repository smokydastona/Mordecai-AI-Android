# Full System Audit Report — Mordecai-AI-Android

Date: 2026-05-01
Scope: Entire workspace (14,434 files; 1,157 non-generated)
Auditor: AndroidHarness automated deep audit
Mode: Maximum scrutiny, zero-trust

## 1. Overall Health Score: 58/100

Release Readiness: **NOT READY**

## 2. Top 25 Highest-Risk Findings

1. **[CRITICAL][Runtime] Python 3.14 incompatibility** — pydantic/fastapi ConfigError blocks `test_api.py` and `test_runtime_v1_contract.py` collection. Affected: tests/test_api.py, tests/test_runtime_v1_contract.py. Root cause: no version pin enforcement locally; CI uses 3.12 only.
2. **[CRITICAL][Runtime] Missing libssl.so.4** — cryptography import fails; blocks secure credentials tests. Affected: tests/test_secure_credentials.py, mordecai_core/security.py.
3. **[CRITICAL][Config] Gradle wrapper missing** — `./gradlew` not present; installed Gradle 9.9.4 cannot resolve AGP 8.7.3 offline. Affected: android-shell build, CI.
4. **[HIGH][Architecture] Duplicated engineering/* shims** — src/mordecai/engineering mirrors top-level modules; risk of drift. Affected: src/mordecai/engineering/, src/mordecai/.
5. **[HIGH][Functional] Backend terminateSession no-ops** — CloudProviderBackend, ManagedRuntimeBackend, PairedDeviceBackend implement terminateSession as `= Unit`. Affected: android-shell backend/*.kt.
6. **[HIGH][Runtime] Unchecked thread dereference** — ScreenshotManager.captureThread!! without lifecycle guard. Affected: android-shell/observation/ScreenshotManager.kt:120.
7. **[HIGH][Runtime] Null dereferences at input boundary** — KeyboardInputBackend uses action.elementId!! and action.matchBy!! without validation. Affected: android-shell/input/KeyboardInputBackend.kt:82.
8. **[HIGH][Config] Version mismatch** — Gradle default 0.1.0/1 vs pyproject 1.0.0. Affected: android-shell/build.gradle.kts, pyproject.toml.
9. **[HIGH][Config] Two public-key BuildConfig fields** — MORDECAI_RELEASE_PUBLIC_KEY_BASE64 vs MORDECAI_RELEASE_ED25519_PUBLIC_KEY_BASE64. Affected: android-shell/build.gradle.kts.
10. **[HIGH][Security] Subprocess env copy** — os.environ.copy() into local model process may leak secrets. Affected: mordecai_core/provider_contracts.py:258.
11. **[MEDIUM][Architecture] Exception handlers swallow errors** — numerous `pass` in except blocks across mordecai_core and src. Affected: multiple.
12. **[MEDIUM][Docs] Overstated capabilities** — docs imply native backend exists; NativeRuntimeProvisioning reports FAILED/BLOCKED. Affected: docs/.
13. **[MEDIUM][Build] Minification disabled in release** — larger APK, no obfuscation. Affected: android-shell/build.gradle.kts.
14. **[MEDIUM][Config] local.properties committed** — environment-specific SDK path. Affected: local.properties.
15. **[MEDIUM][Config] sandbox/requirements.txt out of sync** with pyproject. Affected: sandbox/requirements.txt.
16. **[MEDIUM][Test] No coverage gates** — no pytest-cov/jacoco thresholds. Affected: CI.
17. **[MEDIUM][Test] Thin Android instrumented tests** — single MordecaiComposeUiTest. Affected: android-shell/src/androidTest.
18. **[MEDIUM][Runtime] get_settings cache invalidation** — cached settings may stale in long-running processes. Affected: src/mordecai/config.py.
19. **[MEDIUM][Architecture] Provider subsystem fragmentation** — 8 provider_* files plus providers.py/pool/gateway. Affected: mordecai_core/provider_*, src/mordecai/providers.py.
20. **[LOW][Runtime] Embedded Python swallows chmod failures** — TermuxCommandClient except OSError: pass. Affected: android-shell/terminal/TermuxCommandClient.kt:95.
21. **[LOW][Architecture] No-op override stubs** in terminal/editor/speech components reduce observability.
22. **[LOW][Docs] Audit docs proliferation** — 40+ audit files; treat CURRENT_STATUS as canonical.
23. **[LOW][Build] validateAvatarAssets preBuild requires Python** — local builds fail without script.
24. **[LOW][CI] Node 24 forced on all workflows** — unusual; verify action compatibility.
25. **[LOW][CI] Android release publishes debug APK as release asset** — naming inconsistency.

## 3. Most Fragile Systems
- Python runtime environment (version/libssl)
- Gradle/Android build (wrapper, SDK path)
- Backend session lifecycle (no-op terminate)
- Provider subsystem (fragmentation)

## 4. Hidden Defects
- Backend terminateSession no-ops appear implemented but do nothing.
- ScreenshotManager thread dereference appears safe but unguarded.
- Settings cache may serve stale values.

## 5. Architectural Risk Summary
Layer violations: engineering/* duplicates. Tight coupling: provider fragmentation. Poor separation: mordecai_core vs src/mordecai.

## 6. Technical Debt Summary
Duplicated modules, swallowed exceptions, no coverage gates, disabled minification, missing tests.

## 7. Production Failure Predictions
- Python 3.14 deployments crash on import.
- Android builds fail without wrapper/SDK.
- Session leaks from no-op terminate.
- Secret leakage via subprocess env.

## 8. Security Risk Summary
- Subprocess env copy may leak secrets.
- Disabled minification.
- No hardcoded secrets found (good).

## 9. Missing or Incomplete Features
- Native Android Python backend (reported FAILED/BLOCKED).
- Backend session termination.
- Input null validation.

## 10. Recommended Fix Order
1. Restore Python 3.12 + libssl.
2. Restore Gradle wrapper + SDK.
3. Fix backend terminateSession.
4. Fix null dereferences.
5. Consolidate engineering shims.
6. Fix version/config inconsistencies.
7. Add coverage gates.
8. Fix docs overstatement.

---

# Remediation Roadmap

## PHASE 0 — BLOCKERS
- R0.1 Restore Python 3.12 runtime and libssl. Affected: environment. Complexity: SMALL. Risk: tests cannot run.
- R0.2 Restore Gradle wrapper and SDK path. Affected: android-shell. Complexity: MEDIUM.
- R0.3 Fix backend terminateSession no-ops. Affected: backend/*.kt. Complexity: MEDIUM.

## PHASE 1 — SYSTEM STABILIZATION
- R1.1 Fix null dereferences in ScreenshotManager and KeyboardInputBackend.
- R1.2 Fix version mismatch and public-key fields.
- R1.3 Sync sandbox requirements.
- R1.4 Remove committed local.properties (add to gitignore).
- R1.5 Fix subprocess env secret leakage.

## PHASE 2 — ARCHITECTURAL REPAIR
- R2.1 Consolidate engineering/* shims.
- R2.2 Consolidate provider subsystem.
- R2.3 Replace swallowed exceptions with logging.
- R2.4 Enable minification.

## PHASE 3 — QUALITY IMPROVEMENTS
- R3.1 Add coverage gates.
- R3.2 Expand Android tests.
- R3.3 Fix docs overstatement.
- R3.4 Consolidate audit docs.

## PHASE 4 — RELEASE PREPARATION
- R4.1 Full test run.
- R4.2 Lint/static analysis.
- R4.3 Documentation verification.
- R4.4 Final sign-off.

---

# Master Execution Order

| Task ID | Priority | Effort | Blocked By | Unblocks |
|---|---|---|---|---|
| T01 | CRITICAL | SMALL | none | T02,T03 |
| T02 | CRITICAL | MEDIUM | T01 | T04 |
| T03 | CRITICAL | MEDIUM | none | T05 |
| T04 | HIGH | SMALL | T02 | T06 |
| T05 | HIGH | MEDIUM | T03 | T07 |
| T06 | MEDIUM | SMALL | T04 | T08 |
| T07 | MEDIUM | LARGE | T05 | T09 |
| T08 | LOW | SMALL | T06 | T10 |
| T09 | MEDIUM | MEDIUM | T07 | T10 |
| T10 | LOW | MEDIUM | T08,T09 | release |

# Root Cause Analysis (CRITICAL/HIGH)

## Python 3.14 incompatibility
- Immediate: pydantic metadata inference fails under 3.14.
- Underlying: no version constraint enforcement in dev env.
- Architectural: runtime assumes 3.12 only.
- Process: no local env parity check.
- Prevention: pin python-version in dev container; add version check in CI.

## Missing libssl
- Immediate: cryptography native lib missing.
- Underlying: package installation incomplete.
- Architectural: native dep not declared.
- Process: no env verification.
- Prevention: add libssl to setup script.

## Gradle wrapper missing
- Immediate: gradlew absent.
- Underlying: wrapper not committed.
- Architectural: build not reproducible.
- Process: CI uses installed gradle.
- Prevention: commit wrapper.

## Backend terminateSession no-ops
- Immediate: methods are Unit.
- Underlying: incomplete implementation.
- Architectural: session lifecycle not designed.
- Process: no interface contract tests.
- Prevention: add contract tests.

# Success Criteria
- Zero unresolved critical defects.
- Zero broken imports.
- Zero failing tests.
- Zero unresolved config errors.
- No undocumented runtime dependencies.
- No orphaned modules.
- No placeholder implementations.
- Python 3.12 + libssl available.
- Gradle wrapper present.
- Coverage gates pass.
