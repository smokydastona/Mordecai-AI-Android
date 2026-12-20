# Mordecai Harness Execution Status

> **Session date:** 2026-12-20
> **Branch:** main @ a4339fe
> **Working tree:** Clean
> **Device:** Samsung SM-G970W, Android 12 (API 31), arm64-v8a

Persistent, evidence-backed record for the Mordecai live-device testing mission.
A feature is only **VERIFIED** when the cited command was actually run and its output recorded. Anything not executed is **BLOCKED**, never passed.

Companion files: `docs/live-device-baseline.md`, `docs/HARNESS_DEVICE_TEST_MATRIX.md`, `docs/HARNESS_DEFECT_REGISTER.md`.

---

## Environment (measured 2026-12-20, this device)

| Item | Value | Source |
|------|-------|--------|
| Android | 12 (API 31), `arm64-v8a` | `getprop ro.build.version.*`, `ro.product.cpu.abi` |
| Device | Samsung SM-G970W | `getprop ro.product.model` |
| RAM / storage | 5,597,724 kB total (~1.6 GB available); 82 GB free on /data | `/proc/meminfo`, `df -h /data` |
| Python | 3.14.10 (android platform) | `python3 --version` |
| Java | OpenJDK 21.0.13.1 | `java -version` |
| Gradle | Wrapper 8.9; system Gradle fails (`libnative-platform.so` load error) | `gradle/wrapper/gradle-wrapper.properties` |
| Git | 2.56.1; GitHub token configured | `git --version`, `env_status` |
| Shizuku | Running, granted, UID 2000 | `env_status` |
| Direct root | Not available | `env_status` |
| Device Owner | NOT_INSTALLED | `env_status` |
| All files access | Granted | `env_status` |
| ADB binary | NOT found in toolchain | `mordecai_toolchain_detect` |
| aapt2 / apksigner | Not currently available (via android_sdk_install if needed) | `env_status` package list |

---

## Repository Baseline

- **Commit:** a4339fe ("fix: resolve remaining Android Shell Build CI failures")
- **Branch:** main
- **Remote:** github.com/smokydastona/Mordecai-AI-Android.git
- **Ahead/behind origin:** 0 / 0
- **Working tree:** Clean (0 changed files)
- **GitHub auth:** Configured (push/PR available)

---

## Phase Zero — Device Connection & Installation Inspection

| Check | Status | Evidence |
|-------|--------|----------|
| Device identified | ✅ VERIFIED | Samsung SM-G970W, Android 12/API 31, arm64-v8a |
| `ai.mordecai.shell` installed | ❌ NOT INSTALLED | `pm list packages ai.mordecai.shell` → no match among 310 packages |
| App data locations | NOT APPLICABLE | No app installed |
| Backend running | ❌ NOT RUNNING | `http://127.0.0.1:8000/health` → Connection refused |
| Plugin loaded | ✅ VERIFIED | `mordecai-plugin/mcp/server.py` v1.0.0, 87 MCP tools |
| Plugin self-tests | ✅ 16/16 PASS | `python3 -m unittest test_server -v` (from `mordecai-plugin/mcp/`) |

**Key finding:** The Mordecai application is NOT installed on this device. The mission premise of a pre-installed APK is not reflected in the current device state. No user data exists to preserve.

---

## Phase One — Plugin Verification

| Tool | Status | Evidence |
|------|--------|----------|
| `mordecai_device` | ✅ VERIFIED | Device inventory: SM-G970W, API 31, arm64-v8a, 5.6GB RAM; `ai.mordecai.shell` found=false |
| `mordecai_toolchain_detect` | ✅ VERIFIED | 16 toolchains: Java 21, Gradle, Python 3.14, Node v26, Rust 1.100, git 2.56.1, clang/gcc/g++; adb/cmake/ninja/go NOT found |
| `mordecai_repo_tests` | ⚠️ PARTIAL | compileall exit 0 (PASS); pytest collection exit 2 (45 errors, missing pydantic/FastAPI on Android Python) |
| `mordecai_git_status` | ✅ VERIFIED | Clean tree, main branch, remote configured |
| `mordecai_git_branch` | ✅ VERIFIED | Branch info retrieved |
| `mordecai_health` | ✅ CORRECTLY BLOCKED | Backend unreachable → status=blocked, not claimed healthy |
| `mordecai_config` | 🚫 BLOCKED | Backend unreachable |
| `mordecai_providers` | 🚫 BLOCKED | Backend unreachable |
| `mordecai_api_surface` | 🚫 BLOCKED | Backend unreachable |
| `mordecai_policy` | 🚫 BLOCKED | Backend unreachable |
| `mordecai_logs` | 🚫 BLOCKED | Backend unreachable |
| `mordecai_repair_plan` | 🚫 BLOCKED (backend part) | Backend unreachable; repo part would work with correct repo_dir |
| `mordecai_android_environment` | 🚫 BLOCKED | Backend unreachable |
| `mordecai_android_project_detect` | 🚫 BLOCKED | Backend unreachable |
| Sensitive tool authorization | ✅ VERIFIED | Tools requiring `authorized: true` return `approval_required` when not authorized |

**Plugin defects found during Phase One:**
1. `_default_repo_dir()` does not find the Mordecai checkout when `repo_dir="."` is passed from `mordecai-plugin/mcp/` — searches `.`, `None`, `cwd`, `cwd/mordecai` but not the workspace root. Must pass explicit absolute repo_dir. (Not a defect per se — documentation should note this.)

---

## Phase Two — APK Launch & Runtime

| Check | Status | Blocker |
|-------|--------|---------|
| APK install check | 🚫 BLOCKED | No APK installed |
| Cold/warm startup | 🚫 BLOCKED | No APK installed |
| Backend auto-start | 🚫 BLOCKED | No APK installed |
| Process lifecycle | 🚫 BLOCKED | No APK installed |
| Background/foreground | 🚫 BLOCKED | No APK installed |

---

## Phase Three — UI Testing

| Screen | Status | Blocker |
|--------|--------|---------|
| Onboarding | 🚫 BLOCKED | No APK installed |
| Dashboard | 🚫 BLOCKED | No APK installed |
| Chat | 🚫 BLOCKED | No APK installed |
| Profile selection | 🚫 BLOCKED | No APK installed |
| Settings | 🚫 BLOCKED | No APK installed |
| All other screens | 🚫 BLOCKED | No APK installed |

---

## Phase Four — Backend & Chat

| Check | Status | Blocker |
|-------|--------|---------|
| Backend health | 🚫 BLOCKED | Backend not running |
| Chat request/response | 🚫 BLOCKED | No APK, no backend |
| Streaming | 🚫 BLOCKED | No backend |
| Profile: mordecai | 🚫 BLOCKED | No APK |
| Profile: morticia | 🚫 BLOCKED | No APK |

---

## Phase Five — Providers

| Check | Status | Blocker |
|-------|--------|---------|
| Provider connectivity | 🚫 BLOCKED | No backend |
| Actual inference | 🚫 BLOCKED | No backend, no credentials |
| Provider switching | 🚫 BLOCKED | No backend |

---

## Phase Six — Coding Assistant

| Check | Status | Blocker |
|-------|--------|---------|
| Repo open/inspect | 🚫 BLOCKED | No APK |
| Code generation | 🚫 BLOCKED | No backend |
| Change apply/rollback | 🚫 BLOCKED | No APK |
| Test execution | 🚫 BLOCKED | No APK |

---

## Phase Seven — Files, Terminal & Security

| Check | Status | Blocker |
|-------|--------|---------|
| Workspace selection | 🚫 BLOCKED | No APK |
| File read/write | 🚫 BLOCKED | No APK |
| Terminal execution | 🚫 BLOCKED | No APK |
| Path traversal protection | 🚫 BLOCKED | No APK |
| Snapshot/rollback | 🚫 BLOCKED | No APK |

---

## Phase Eight — Voice, Local Models & Device

| Check | Status | Blocker |
|-------|--------|---------|
| Voice input/STT | 🚫 BLOCKED | No APK, no model weights |
| TTS | 🚫 BLOCKED | No APK, no model weights |
| Local model inventory | 🚫 BLOCKED | No backend |
| Model execution | 🚫 BLOCKED | No backend, no model weights |

---

## Phase Nine — Performance & Security

| Measurement | Status | Blocker |
|-------------|--------|---------|
| Cold startup time | 🚫 BLOCKED | No APK installed |
| Warm startup time | 🚫 BLOCKED | No APK installed |
| Memory usage | 🚫 BLOCKED | No APK installed |
| Chat latency | 🚫 BLOCKED | No backend |
| Permission inspection | 🚫 BLOCKED | No APK installed |
| Secret storage | 🚫 BLOCKED | No APK installed |
| Network security config | 🚫 BLOCKED | No APK installed |

---

## Phase Ten — Fix, Retest & Improve

| Defect ID | Severity | Status | Evidence |
|-----------|----------|--------|----------|
| D-2026-001 | Environment | BLOCKED | `ai.mordecai.shell` not installed on device |
| D-2026-002 | Environment | BLOCKED | Backend not running on 127.0.0.1:8000 |
| D-2026-003 | Environment | PARTIAL | pytest collection blocked on Android Python (missing pydantic/FastAPI) — runs in CI instead |

---

## Phase Eleven — APK Update & Regression

| Check | Status | Blocker |
|-------|--------|---------|
| APK build from source | NOT YET ATTEMPTED | `:android-shell:assembleDebug` not run this session |
| APK install | 🚫 BLOCKED | No install route available (Shizuku/adb not usable for install) |
| APK version verification | 🚫 BLOCKED | No APK installed |

---

## Git Status for This Session

| Item | Value |
|------|-------|
| Branch | main |
| HEAD | a4339fe |
| Uncommitted changes | 0 |
| Push capability | Available (GitHub token configured) |
