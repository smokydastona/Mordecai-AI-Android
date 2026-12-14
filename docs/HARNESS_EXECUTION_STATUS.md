# Mordecai Harness Execution Status

> **HISTORICAL SNAPSHOT — NOT CURRENT AUTHORITY**
> The device and workflow evidence below is retained as an earlier mission record. Use [audit/CURRENT_STATUS.md](audit/CURRENT_STATUS.md) and [audit/CURRENT_STATUS.json](audit/CURRENT_STATUS.json) for current evidence.

Persistent, evidence-backed record for the Android Harness mission
("COMPLETE, INSTALL, TEST AND CONTINUOUSLY IMPROVE MORDECAI").
A feature is only **VERIFIED** when the cited command was actually run and
its output recorded. Anything not executed is **BLOCKED**, never passed.

Companion files: `docs/HARNESS_DEFECT_REGISTER.md`,
`docs/HARNESS_DEVICE_TEST_MATRIX.md`.

## Environment (measured 2026-12-12, this device)

| Item | Value | Source |
|------|-------|--------|
| Android | 12 (API 31), `arm64-v8a` | `getprop ro.build.version.*`, `ro.product.cpu.abi` |
| RAM / storage | 5466 MB total (~1.3 GB available at audit); 103 GB free on shared storage | `/proc/meminfo`, `df -h` |
| Python | 3.14.10 (`sys.platform = android`, platform tag `android-24-arm64_v8a`) | `python3 --version`, `sysconfig.get_platform()` |
| Java | OpenJDK 21.0.13 (project/CI target: JDK 17, source/target 17) | `java -version` |
| Android SDK | platform `android-35` + `android.jar` present under harness prefix; aapt2 2.20 (aarch64), D8 9.2.4-dev present | `ls $HOME/android-sdk/platforms`, `aapt2 version`, `d8 --version` |
| Gradle | Wrapper pins Gradle 8.9; system Gradle fails here (`Failed to load native library 'libnative-platform.so'`) — wrapper + `-Dorg.gradle.native=false` is the route | `gradle/wrapper/gradle-wrapper.properties`, build log |
| Git | present; GitHub token **not configured** (`doctor --github`: token fail) — push/PR unavailable until user adds token in Settings → GitHub | `doctor` |
| Shizuku / root / Wireless ADB | Not installed / not checked / none; privileged shell not ready | `env_status` |
| Termux (device app) | Not present in this harness environment; backend path is Termux+proot on the target phone, CI Ubuntu for verification | `env_status` |
| Network | PyPI reachable via pip index; `https://pypi.org` HTTP 200 | `curl -sI https://pypi.org/simple/pydantic-core/` |
| C toolchain | `clang` driver broken in harness prefix: `clang t.c` → `error: expected absolute path: "-cc1"`; absolute `clang-21` links only with `-L<prefix>/lib` (libunwind search path) | direct compile probes |

## Repository baseline

- Commit at mission start: `5690385ee573349cca774c5407472815c1eb4309`
  ("Harden backend reliability/security and add Unlock Intelligence subsystem"), branch `main`, clean tree.
- Mission branch: `harness/mission-completion`.
- No prior mission work was found in saved progress (clean tree, no HARNESS docs, no memory notes) — this run starts from the baseline above.

## Gate 1 — Documentation Sync Gate (the CI failure at HEAD)

Reproduced locally:

```
$ python3 scripts/check_docs_sync.py; echo EXIT:$?
CHANGELOG.md must be updated whenever implementation or process files change.
README.md must be updated whenever implementation or process files change.
Changed files:
- android-shell/src/main/AndroidManifest.xml
- android-shell/src/main/res/xml/network_security_config.xml
- docs/IMPLEMENTATION_ROADMAP.md
- docs/IMPLEMENTATION_STATUS.md
- docs/architecture.md
- docs/cross-repo-integration.md
- docs/mode-b-automation.md
- src/mordecai/config.py
- src/mordecai/main.py
- src/mordecai/policy.py
- src/mordecai/proxy.py
- src/mordecai/store.py
- src/mordecai/unlock_intel/... (5 files)
- tests/test_policy.py, tests/test_proxy_allowlist.py, tests/test_store.py, tests/test_unlock_intel.py
EXIT:1
```

Root cause: commit `5690385` changed 21 implementation/test files and several
`docs/` files but touched neither `CHANGELOG.md` nor `README.md`, which
`scripts/check_docs_sync.py::validate_docs_sync` requires whenever
implementation files change. The gate itself is correct and was **not**
weakened.

Repair (this branch): CHANGELOG entries describing the `5690385` changes
(Unlock Intelligence, StateStore truncation fix, SSRF/proxy hardening,
Android network security), a matching README paragraph, and these HARNESS
registers under `docs/`. Local validation of the repaired diff is recorded
below once committed (`check_docs_sync.py` compares `HEAD^...HEAD`, so it
is meaningful after commit, and in CI against the base branch).

## Gate 2 — Python backend

| Check | Command | Result |
|-------|---------|--------|
| Compilation | `python3 -m compileall -q src mordecai_core providers self_mod net_proxy voice tests` | **PASS** (`COMPILE_OK`) |
| Docs-sync unit tests | `python3 -m pytest tests/test_docs_sync.py -q` | **PASS** (4 passed) |
| Shell scripts syntax | `bash -n scripts/*.sh` (first_boot, proot-setup, start, stop, termux_boot, update) | **PASS** (6/6) |
| Full test suite (166 tests) | `python3 -m pytest tests/ -q` | **BLOCKED on this device** — 15 test modules fail collection: `ModuleNotFoundError: No module named 'mordecai'`/FastAPI/pydantic. `pip install -e .[dev]` fails building `pydantic-core` (maturin/rustc build scripts die with the broken `clang` driver, see Environment). No Android/arm64 wheel for pydantic-core exists on the index (only a `0.0.1` placeholder); the manylinux cp314 aarch64 wheel is glibc-linked (`NEEDED libc.so.6`, suffix `linux-gnu` vs this interpreter's `linux-android`) and cannot load. This is a harness-device limitation, not a project defect: the same install is the documented CI path (`.github/workflows/ci.yml`, ubuntu/windows + Python 3.12). |
| Backend `/health` smoke | `python3 -c "from mordecai.main import create_app"` (CI smoke) | **BLOCKED on this device** for the same dependency reason; must be re-run in CI / Termux-proot and recorded there. Not claimed working. |
| GitHub Actions CI on `main` @ `f220df2` (run `49063577722`) | push to main, 2026-12-13 | **Documentation Sync Gate ✅ PASS** (the D-001 repair works in CI); **Android Shell Build ✅ PASS** (+ release asset publish); **Lint/Test/Smoke: 161 passed, 1 failed** on both ubuntu-latest and windows-latest — `test_events_and_proxy_logs_endpoints` (D-011, fixed in the next commit); Debug Smoke Bundle workflow failed only because its `bash -e` bundle step propagates that same pytest exit code. **After the D-011 fix (`ec36d54`), CI run `49064744129` is FULLY GREEN** (all 5 jobs ✅) and Debug Smoke Bundle run `49064744175` ✅. The follow-up docs commit `00ca988` also passed CI (run `49065830002` success); its Debug Smoke Bundle run `49065829941` failed on Maven Central HTTP 429 rate-limiting during Gradle plugin resolution (D-012, transient infra, not code). |

Test inventory: 166 `def test_` across 16 files (`tests/test_api.py` 43,
`test_mode_b_android_control.py` 22, `test_canonical_structure.py` 18,
`test_architecture_foundations.py` 15, `test_policy.py` 15,
`test_unlock_intel.py` 8, `test_proxy_allowlist.py` 8, `test_store.py` 7,
`test_tool_contracts.py` 6, `test_docs_sync.py` 4, `test_config.py` 3,
`test_policy_protection.py` 3, `test_runtime_tool_history.py` 2,
`test_sandbox_apply.py` 2, `test_self_improvement.py` 9,
`test_provider_router.py` 1). Only the 4 docs-sync tests are collectible
without pydantic/FastAPI.

## Gate 3 — Android shell build

**PASS (build + static verification on this device, 2026-12-12).**

Command (environment workarounds in D-003/D-004 applied; SDK license
accepted by the user in-session, D-005):

```
sh gradlew :android-shell:assembleDebug \
  -Pandroid.aapt2FromMavenOverride="$PREFIX/bin/aapt2" \
  --no-daemon -Djava.io.tmpdir="$HARNESS_SCRATCH/tmp" \
  -Dorg.gradle.jvmargs=-Xmx1536m -Dorg.gradle.workers.max=2 \
  -Dorg.gradle.native=false -Dorg.gradle.vfs.watch=false \
  -Dkotlin.compiler.execution.strategy=in-process
→ BUILD SUCCESSFUL in 2m 18s (36 actionable tasks: 23 executed, 13 up-to-date)
```

Notes from the log: Kotlin compiled with 3 deprecation warnings
(`AccessibilityNodeInfo.recycle()` ×2 in `MordecaiAccessibilityService.kt:271,293`;
`FLAG_SHOW_WHEN_LOCKED` in `MordecaiOverlay.kt:39`) — warnings only, no errors.
An earlier attempt failed on AAR resource transforms because the aapt2
override was passed as the bare name `aapt2` instead of the absolute path;
fixed by passing `$PREFIX/bin/aapt2` (see D-004).

Artifact verification:

```
android-shell/build/outputs/apk/debug/android-shell-debug.apk
  size: 13,376,195 bytes
  sha256: 568a89a8664ba2367da30a2a33bce03db249dd7c7b60efc8f1e74b7043d40915

$ aapt2 dump badging android-shell-debug.apk
package: name='ai.mordecai.shell' versionCode='1' versionName='0.1.0'
         platformBuildVersionCode='35' compileSdkVersion='35'
minSdkVersion:'29'  targetSdkVersion:'35'
uses-permission: INTERNET, RECORD_AUDIO, POST_NOTIFICATIONS,
  RECEIVE_BOOT_COMPLETED, FOREGROUND_SERVICE,
  FOREGROUND_SERVICE_MICROPHONE, com.termux.permission.RUN_COMMAND
application-label:'Mordecai Shell'

$ apksigner verify --verbose --print-certs android-shell-debug.apk
Verifies — v2 scheme: true; 1 signer (Android Debug, RSA 2048)
```

Install/launch on this phone: **BLOCKED** — `pm install` via the privileged
shell returned "Shizuku is unavailable" (not installed/running, D-008).
The APK above is at
`mordecai/android-shell/build/outputs/apk/debug/android-shell-debug.apk`
in the workspace and can be installed manually or once Shizuku/adb is
available; launch/logcat verification remains open.

## Gate 4 — Mordecai Diagnostics plugin for AndroidHarness (`androidharness-mordecai-plugin/`)

Read-only MCP diagnostics integration (skill + stdlib MCP server). Self-tests:
`python3 -m unittest test_server` in `androidharness-mordecai-plugin/mcp/` →
**13/13 OK** (stub-backend verified paths incl. secret redaction and policy-probe
interpretation; closed-port blocked paths). Live smoke on this device (2026-12-13):
`mordecai_health` → **blocked** (no backend listening — correctly not claimed healthy);
`mordecai_repo_tests` → compileall exit 0, pytest collection exit 2 with
`ModuleNotFoundError: mordecai` evidence (status=error, not a pass);
`mordecai_device` → verified inventory (SM-G970W, Android 12/API 31, arm64-v8a;
`ai.mordecai.shell` and `com.termux` **not installed**; debug APK present in
workspace with aapt2 badging). A self-test caught and fixed one honesty bug
pre-release: an explicit `repo_dir` that is not a Mordecai checkout must report
blocked for that path, never silently substitute another checkout.
Installation via `app_plugins` is **BLOCKED by environment clock skew**
(D-013): inspect identifies the plugin correctly, but install tokens are
born expired (device clock ~35 days ahead of the issuing service). The
plugin is committed on `main` @ `0cb9d67` and verified standalone;
install it from the Plugins page once the clock/token issue is resolved:
`https://github.com/smokydastona/Mordecai-AI-Android/tree/main/androidharness-mordecai-plugin`.

## Feature classification (evidence-based)

| Feature | Class | Evidence / blocker |
|---------|-------|--------------------|
| Docs-sync gate logic | VERIFIED (local) | 4/4 `test_docs_sync.py` + reproduction of the HEAD failure above |
| Python compilation (all packages) | VERIFIED (local) | `compileall` clean |
| Backend API/chat/tools/policy/store tests | VERIFIED via CI (162/162 at `ec36d54`, run `49064744129`) | pydantic-core cannot install on Android/Python 3.14 harness; CI `test` job (ubuntu+windows, Python 3.12) is the evidence |
| Android shell APK build | VERIFIED (this device) | `assembleDebug` BUILD SUCCESSFUL; badging + apksigner verified (Gate 3) |
| APK install/launch on device | BLOCKED | Shizuku unavailable for `pm install`; manual install of the verified APK still needed (D-008) |
| Local LLM inference (llama.cpp) | NOT VERIFIED | No model binaries present; installer/build path exists but was not executed end-to-end here |
| Cloud provider execution | NOT VERIFIED | No provider credentials configured in this environment |
| Voice (Whisper/Piper/wake-word) | NOT VERIFIED | No voice model weights present; mic/TTS hardware path not exercised |
| Termux/proot backend install | NOT VERIFIED | No Termux app in harness env; scripts pass `bash -n` only |
| Self-improvement apply/rollback | PARTIAL (code-reviewed, tests BLOCKED here) | `tests/test_self_improvement.py` + `test_sandbox_apply.py` exist (11 tests) but need pydantic to run; CI must confirm |
| Older Android (8/9/10) support | NOT IMPLEMENTED | `minSdk = 29` in `android-shell/build.gradle.kts`; lowering it without a per-API audit would be false support (see Defect D-006) |

## What remains blocked on the user / external state

1. **GitHub token** — no token configured, so branch push and PR creation
   (and therefore GitHub Actions CI as independent verification) are
   impossible from this environment. Action: Settings → GitHub, add token.
2. **Phone control / install route** — installing and launching the APK on
   a physical device needs Shizuku/adb or manual install of the built APK.
3. **Provider credentials / model downloads** — cloud LLM and local model
   verification need credentials and/or a multi-hundred-MB model download
   on the target profile.

---

## Addendum — 2026-12-13 implementation session (supersedes stale entries above)

The sections above are a historical record of the earlier mission run
(baseline `5690385`, a `harness/mission-completion` branch, and a GitHub
credential blocker). **That blocker no longer applies**: direct pushes to
`main` succeed from this environment, verified this session by
`git fetch` showing `HEAD == origin/main == 98cf9ce` before work began.

Current authoritative audit: `docs/ADVANCED_CODING_AGENT_AUDIT.md`
(capability matrix, defects repaired, blockers). Headline current state:

- Catalogue: **208** resources (executed count; older "207" figures stale).
- Stdlib suites executed on-device this session: engineering tests and
  plugin self-tests (13) green; FastAPI/pydantic-dependent tests are
  BLOCKED on this phone's Python (no Android `pydantic-core` wheels) and
  run in CI instead — never recorded as locally passed.
- Direct-to-`main` commits only; no mission branch, no PRs.
