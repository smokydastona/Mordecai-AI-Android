# Mordecai Harness Defect Register

> **HISTORICAL SNAPSHOT — NOT CURRENT AUTHORITY**
> Defects below are retained with their original evidence and repair state. Use [audit/CURRENT_STATUS.md](audit/CURRENT_STATUS.md) and [audit/CURRENT_STATUS.json](audit/CURRENT_STATUS.json) for the consolidated current verdict.

Severity: **Critical** (blocks a claimed supported configuration) >
**High** > **Medium** > **Low** > **Environment** (harness-device limitation,
not a project defect — recorded so it is never mistaken for one, and never
used to excuse a project defect).

Every defect: severity, evidence, reproduction, repair, test, final status.

## D-001 — Documentation Sync Gate failure at HEAD (5690385)

- **Severity:** High (CI red; blocks the `android-shell` and `test` jobs,
  which both `needs: docs-sync`).
- **Evidence:** `python3 scripts/check_docs_sync.py` exits 1 listing
  `CHANGELOG.md` / `README.md` missing; changed-files list in
  `docs/HARNESS_EXECUTION_STATUS.md` Gate 1.
- **Reproduction:** checkout `5690385`, run `python scripts/check_docs_sync.py`.
- **Root cause:** the hardening commit shipped implementation changes
  without the changelog/README updates the gate requires. Gate logic in
  `scripts/check_docs_sync.py::validate_docs_sync` is correct.
- **Repair:** proper CHANGELOG + README + `docs/` updates describing the
  commit (this branch); gate untouched.
- **Test:** `tests/test_docs_sync.py` (4 passed locally); CI docs-sync job
  on the PR.
- **Status:** FIXED and VERIFIED in CI — Documentation Sync Gate ✅ on main @ `f220df2` (run `49063577722`) and again @ `ec36d54` (run `49064744129`).

## D-002 — Full Python suite cannot install/run on Android arm64 harness Python

- **Severity:** Environment (not a project defect). CI (ubuntu/windows,
  Python 3.12) is the supported verification path and installs fine there.
- **Evidence:** `pip install -e .[dev]` fails building `pydantic-core`:
  maturin/rustc build scripts for `serde_core`, `libc`, `proc-macro2` exit 1;
  `clang` driver itself is broken in the harness prefix
  (`error: expected absolute path: "-cc1"`); no Android wheel exists for
  pydantic-core (index offers only `0.0.1` placeholder); manylinux cp314
  wheel needs `libc.so.6` and `linux-gnu` suffix vs this interpreter's
  `linux-android` suffix/`android-24-arm64_v8a` platform tag.
- **Reproduction:** on this device: `python3 -m pip install -e .[dev]`.
- **Repair:** none in-project (project already documents Termux+proot for
  on-phone installs). Verification moves to CI.
- **Test:** `python -m pytest -q` in CI `test` job (166 tests).
- **Status:** BLOCKED (environment); re-verify in CI.

## D-003 — System Gradle cannot start on this device

- **Severity:** Environment.
- **Evidence:** `gradle --version` → `Failed to load native library
  'libnative-platform.so' for Linux aarch64`.
- **Repair (workaround, no project change):** use the checked-in wrapper
  (Gradle 8.9) with `-Dorg.gradle.native=false`.
- **Status:** WORKAROUND VERIFIED — wrapper `assembleDebug` BUILD SUCCESSFUL (Gate 3).

## D-004 — Wrapper/build env defaults point at nonexistent Termux paths

- **Severity:** Environment (three stacked issues found while building):
  1. `./gradlew` → Permission denied (shared storage is mounted noexec);
     workaround: `sh gradlew`.
  2. Wrapper tried lock files under `/data/data/com.termux/files/home/.gradle`;
     workaround: explicit `GRADLE_USER_HOME=$HARNESS_SCRATCH/gradle-home`.
  3. JVM `java.io.tmpdir` set to nonexistent `/data/data/com.termux/files/usr/tmp`;
     workaround: `TMPDIR` + `-Djava.io.tmpdir=$HARNESS_SCRATCH/tmp`.
  4. Passing `-Pandroid.aapt2FromMavenOverride=aapt2` (bare name) made every
     AAR resource transform fail with "Expected file collection to contain
     exactly one file"; the absolute path `$PREFIX/bin/aapt2` works.
- **Status:** WORKAROUNDS APPLIED and VERIFIED by the successful build
  (`HARNESS_EXECUTION_STATUS.md` Gate 3). No project files changed for these;
  `local.properties` is gitignored.

## D-005 — Android SDK license gate

- **Severity:** Process. `android_sdk_install` had provided platform 35 but
  no accepted license file; AGP will not download/verify packages without it.
- **Repair:** user explicitly accepted the Android SDK License in-session;
  license hash files written under `$ANDROID_HOME/licenses` (never committed).
- **Status:** RESOLVED (user-approved, this device only).

## D-006 — Older-Android support declared minSdk 29 only

- **Severity:** Medium (scope limitation, honestly declared).
- **Evidence:** `minSdk = 29`, `targetSdk = 35`, `compileSdk = 35` in
  `android-shell/build.gradle.kts`. Foreground-service types
  (`dataSync|microphone`), `POST_NOTIFICATIONS`, and modern accessibility
  APIs are used by the shell.
- **Repair:** none yet — deliberately NOT lowering minSdk to fake support.
  A real port needs a per-API audit (FGS restrictions per Android version,
  permission model changes at 33/34, backup/data-extraction rules below 31)
  and a device matrix. Tracked as future work; current supported floor is
  Android 10 (API 29).
- **Status:** OPEN (documented limitation, not a hidden defect).

## D-007 — No GitHub credentials in harness environment

- **Severity:** Environment/process. `doctor --github` → token fail.
- **Impact:** cannot push `harness/mission-completion` or open a PR, so
  GitHub Actions cannot independently verify this branch.
- **Repair:** user action — Settings → GitHub → add personal access token.
- **Status:** RESOLVED 2026-12-13 — token configured; `f220df2` pushed to `harness/mission-completion` and fast-forwarded to `main`; CI run `49063577722` executed (Docs Gate ✅, Android Build ✅, tests 161/162 — see D-011).

## D-008 — APK install/launch not exercised

- **Severity:** Medium (verification gap).
- **Evidence:** Shizuku not installed, no Wireless ADB, privileged shell not
  ready (`env_status`); no install route was available in-session.
- **Repair:** once an APK exists, install via user-approved phone control
  or manually from the built artifact, then launch + logcat check.
- **Status:** BLOCKED (device access); build/static verification only.

## D-009 — Local-model and voice features unverified end-to-end

- **Severity:** Medium (verification gap, features exist as code + installer
  paths).
- **Evidence:** no llama.cpp binary/model weights, no Whisper/Piper weights
  in this environment; `LocalModelService` and voice catalog code present
  but no inference was executed in this session. Rule-based fallback must
  not be reported as local inference.
- **Repair:** run the documented Phase-1 installer on a Termux/proot device
  profile, download a starter model, and record latency/memory evidence.
- **Status:** NOT VERIFIED (see test matrix).

## D-011 — `test_events_and_proxy_logs_endpoints` depended on live api.github.com

- **Severity:** High for CI (fails the `test` job on both OSes and, downstream,
  the Debug Smoke Bundle workflow); root cause split between test and code.
- **Evidence:** CI run `49063577722` (`f220df2` on main): Documentation Sync
  Gate ✅, Android Shell Build ✅, Lint/Test/Smoke 161 passed / 1 failed on
  ubuntu-latest and windows-latest — `tests/test_api.py:893:
  assert any(event["category"] == "proxy" ...)` is False. Debug Smoke Bundle
  (`49063577755`) failed at "Generate debug bundle" because its `bash -e`
  script runs pytest and propagates the exit code.
- **Reproduction:** CI logs above; mechanism by inspection — the test posted
  `github search fastapi` chat with **no** MockTransport (unlike the sibling
  tests at `tests/test_api.py:332,497,537,598` and `test_proxy_allowlist.py`),
  so it made a real api.github.com request from shared-runner IPs (rate-limit
  403), and `SafeHttpClient._request` called `raise_for_status()` **before**
  the only success-path `append_event(category="proxy")` — failed upstream
  calls left a gate proxy record but no proxy event, unlike the policy-deny
  and rate-limit paths which always emit events.
- **Repair:** (1) test now installs the standard hermetic MockTransport
  returning a GitHub-search-shaped payload — assertions unchanged;
  (2) `_request` catches `httpx.HTTPStatusError`, appends the `proxy` event
  with the upstream status, then re-raises. No behavior change for callers.
- **Test:** CI `Lint, Test, and Smoke` on ubuntu+windows (162 tests) and the
  Debug Smoke Bundle workflow; local `compileall` + docs-sync tests pass
  (full suite remains un-runnable on this Android harness, D-002).
- **Status:** FIXED and VERIFIED — CI run `49064744129` on main @ `ec36d54` fully green: Documentation Sync Gate ✅, Lint/Test/Smoke ✅ (ubuntu + windows), Android Shell Build ✅ + release asset ✅; Debug Smoke Bundle run `49064744175` ✅.

## D-013 — Plugin install token born expired (device clock skew)

- **Severity:** Environment (blocks in-harness plugin installation only).
- **Evidence:** `app_plugins inspect` of
  `smokydastona/Mordecai-AI-Android/tree/main/androidharness-mordecai-plugin`
  correctly identifies mordecai-diagnostics 0.1.0 (skill + MCP server,
  python runtime), but both install attempts returned "That token has
  expired" immediately. Token `exp` = 1794139113 (2026-11-08) while device
  epoch is 1797137161 (2026-12-13): the device clock is ~35 days ahead of
  the token-issuing service, so tokens arrive already expired.
- **Impact:** the plugin cannot be installed via `app_plugins` from this
  device until the clock skew is corrected or the user installs it from
  the Plugins page. The plugin itself is unaffected: it is committed on
  `main`, its 13 self-tests pass, and it runs standalone over stdio.
- **Status:** BLOCKED (environment clock); plugin verified standalone.

## D-012 — Debug Smoke Bundle failed on Maven Central 429 (transient)

- **Severity:** Environment/Low.
- **Evidence:** run `49065829941` @ `00ca988` (docs-only commit): "Generate
  debug bundle" step failed resolving Gradle plugin dependencies —
  `Could not GET https://repo.maven.apache.org/... Received status code 429`.
  The same commit's CI workflow (`49065830002`) succeeded, and the previous
  smoke run (`49064744175`) was green.
- **Repair:** none in-project; re-run on next push. If 429s recur, add
  Gradle dependency-cache/retry configuration to `.github/workflows/debug-smoke.yml`.
- **Status:** OPEN (transient infra flake; watch next run).

## D-010 — `docs/IMPLEMENTATION_STATUS.md` test table is stale

- **Severity:** Low.
- **Evidence:** its table lists all test groups as FAIL from an earlier
  no-package-installed state, while the same file's defect section already
  records several FIXED items; Gate 2 above supersedes it with measured
  results (compileall PASS, docs-sync 4/4, remainder BLOCKED-locally).
- **Repair:** this register + `HARNESS_EXECUTION_STATUS.md` are now the
  canonical evidence; IMPLEMENTATION_STATUS should be regenerated from CI
  output after the push.
- **Status:** OPEN (cosmetic/docs hygiene).

## D-2026-001 — `ai.mordecai.shell` NOT installed on target device

- **Severity:** Environment (blocks Phases 2–9 entirely; not a project defect).
- **Evidence:** `pm list packages ai.mordecai.shell` → no match among 310
  installed packages. `grep -i mordecai` over full package list → 0 matches.
  No `/data/app/` or `/data/data/` mordecai directory accessible. No APK
  artifact exists in `android-shell/build/` (directory does not exist).
- **Impact:** APK launch, runtime, UI, chat, profiles, files, terminal,
  voice, performance, and security testing are all BLOCKED on this device
  until an APK is built and installed. No user data exists to preserve.
- **Reproduction:** `pm list packages | grep -i mordecai` → empty.
- **Repair:** Build `:android-shell:assembleDebug`, then install via
  user-approved phone control (Shizuku/adb/manual) — this is a new
  installation, not a replacement.
- **Test:** After install, re-run `pm list packages ai.mordecai.shell` →
  found=true; then launch + logcat check.
- **Status:** BLOCKED (no APK available to install; install route needs
  user approval).

## D-2026-002 — Mordecai backend NOT running on 127.0.0.1:8000

- **Severity:** Environment (blocks all backend-dependent plugin tools and
  Phase 4+ chat testing).
- **Evidence:** `mordecai_health` → status=blocked,
  `URLError: [Errno 111] Connection refused` at `http://127.0.0.1:8000/health`.
  `mordecai_android_environment` and `mordecai_android_project_detect` both
  return blocked for the same reason. Port 8000 is not listening.
- **Impact:** All `mordecai_*` backend tools (config, providers, api_surface,
  policy, logs, repair_plan backend portion, provider_execution_probe,
  skills_catalog, plugin_runtime, measured_models, model_resource_fit) are
  BLOCKED — not claimed working.
- **Reproduction:** `curl http://127.0.0.1:8000/health` → connection refused.
- **Repair:** Start the backend via Termux+proot (`scripts/start.sh`) or
  local Python execution path on the target profile.
- **Test:** `mordecai_health` returns status=verified with `{"status": "ok"}`.
- **Status:** BLOCKED (no backend process running; no Termux app installed).

## D-2026-003 — `mordecai_repo_tests` repo_dir default does not resolve workspace root

- **Severity:** Minor (plugin usability; verified workaround exists).
- **Evidence:** Calling `mordecai_repo_tests` with `repo_dir="."` from
  `mordecai-plugin/mcp/` searches `.`, `None`, `cwd`, `cwd/mordecai` — none
  of which is the Mordecai checkout root. Returns blocked with
  `"Mordecai repository not found"`. Passing the explicit absolute path
  `/data/user/0/com.androidharness.app/files/github-projects/Mordecai-AI-Android-3272da07`
  works: compileall exit 0, git status clean.
- **Impact:** Plugin users must know the absolute repo path; `.` from any
  subdirectory does not auto-resolve.
- **Reproduction:** `mordecai_repo_tests({"repo_dir": "."})` from
  `mordecai-plugin/mcp/` → blocked.
- **Repair:** Enhance `_default_repo_dir()` to walk up from cwd looking for
  `.git` + `pyproject.toml` / `settings.gradle.kts` markers, or at minimum
  check the parent directory of the plugin root.
- **Test:** `mordecai_repo_tests` with `repo_dir="."` from any subdirectory
  of the Mordecai checkout returns verified, not blocked.
- **Status:** OPEN (plugin improvement candidate).

## D-2026-004 — Shizuku shell lacks `setsid`, blocking `find`/`ls` on /data paths

- **Severity:** Environment (harness limitation, not a project defect).
- **Evidence:** `shell access="shizuku"` running `find /data -name "*.apk"`
  fails with `failed to launch: Cannot run program "/system/bin/setsid":
  error=13, Permission denied`. Simple commands (`pm list packages`,
  `getprop`, `cat /proc/meminfo`, `df -h`) work fine.
- **Impact:** Cannot enumerate APK files under `/data/app/` or data dirs
  under `/data/data/` via Shizuku shell. Package presence confirmed via `pm`
  instead.
- **Reproduction:** `find /data -name "*.apk"` via shizuku → Permission denied.
- **Repair:** Use `pm list packages` and `dumpsys package` for package
  inspection instead of filesystem enumeration.
- **Status:** WORKAROUND (pm/dumpsys sufficient for package checks).

