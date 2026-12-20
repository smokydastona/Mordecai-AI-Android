# Mordecai Live Device Baseline — Phase Zero

> **Date:** 2026-12-20
> **Device:** Samsung SM-G970W (Galaxy S10 5G)
> **Workspace:** /data/user/0/com.androidharness.app/files/github-projects/Mordecai-AI-Android-3272da07
> **Branch:** main @ a4339fe
> **Mission:** Live installed APK testing, plugin improvement & continuous repair

---

## A. Device Identity

| Item | Value | Source / Command |
|------|-------|-----------------|
| Manufacturer | samsung | `getprop ro.product.manufacturer` |
| Model | SM-G970W | `getprop ro.product.model` |
| Android version | 12 | `getprop ro.build.version.release` |
| API level | 31 | `getprop ro.build.version.sdk` |
| CPU ABI | arm64-v8a | `getprop ro.product.cpu.abi` |
| Total RAM | 5,597,724 kB (~5.3 GB) | `/proc/meminfo` MemTotal |
| Available RAM | ~1.6 GB | `/proc/meminfo` MemAvailable |
| Storage (/data) | 109 GB total, 82 GB available | `df -h /data` |
| Shizuku | Running, granted, UID 2000 | `env_status` |
| Direct root | Not checked / not available | `env_status` |
| Device Owner | NOT_INSTALLED | `env_status` |
| All files access | Granted | `env_status` |
| ADB binary | NOT found in toolchain | `mordecai_toolchain_detect` |

---

## B. Mordecai Application — Installation State

**CRITICAL FINDING: `ai.mordecai.shell` is NOT installed on this device.**

| Check | Result | Evidence |
|-------|--------|----------|
| `pm list packages ai.mordecai.shell` | NOT FOUND (no output) | `pm list packages` among 310 packages — no match |
| `pm list packages` grep for "mordecai" | 0 matches | Full package list inspected |
| `/data/app/` listing | Permission denied via Shizuku (`setsid` not available) | `ls /data/app/` failed |
| `/data/data/` grep for "mordecai" | No match | `ls /data/data/` inspected |
| APK build artifact in workspace | None — `android-shell/build/` does not exist | `ls android-shell/build/` → "No build dir" |
| Previously built APK (historical) | `android-shell-debug.apk`, vc1/vn0.1.0, v2 signature | Historical record only; file no longer present |

**Implication:** The mission premise states the Mordecai APK is "already installed," but the device shows no such installation. No user data exists to preserve. Phases 2–4 (APK launch, runtime, UI, chat, profiles) are **BLOCKED** until an APK is built and installed.

---

## C. Mordecai Plugin — Installed State

| Item | Value | Source |
|------|-------|--------|
| Plugin ID | mordecai-plugin | `plugin.json` |
| Plugin version | 1.0.0 | `plugin.json` |
| MCP server | `mordecai-plugin/mcp/server.py` (2014 lines, stdlib only) | File read |
| Plugin root | `mordecai-plugin/` | `plugin.json` |
| Skills directory | `mordecai-plugin/skills/` (12 skills) | Directory listing |
| MCP protocol | JSON-RPC 2.0 over stdio, `2024-11-05` | `server.py` |
| Tool count | 87 MCP tools | `tools/list` verified |
| Self-tests | 16/16 PASS | `python3 -m unittest test_server -v` |
| Backend dependency | `MORDECAI_BASE_URL` defaults to `http://127.0.0.1:8000` | `server.py` |
| Honesty contract | status ∈ {verified, blocked, error, approval_required}; blocked is never a pass | `server.py` docstring |
| Secret redaction | API key/secret/token/password/credential keys redacted in payloads | `SECRET_KEY_RE`, `_redact()` |
| Sensitive tools | Require `authorized: true` | `server.py` handlers |

**Plugin tool categories verified working (local, no backend needed):**
- `mordecai_device` — device/APK inventory ✅ VERIFIED
- `mordecai_toolchain_detect` — 16 toolchains detected ✅ VERIFIED
- `mordecai_repo_tests` — compileall PASS, pytest collection blocked (deps) ⚠️ PARTIAL
- `mordecai_git_status` — clean tree, main branch ✅ VERIFIED
- `mordecai_git_branch` — branch info ✅ VERIFIED
- `mordecai_health` — blocked (no backend) ✅ CORRECTLY BLOCKED
- `mordecai_android_environment` — blocked (backend unreachable) ✅ CORRECTLY BLOCKED
- `mordecai_android_project_detect` — blocked (backend unreachable) ✅ CORRECTLY BLOCKED

**Plugin tool categories blocked (require backend at 127.0.0.1:8000):**
- `mordecai_config`, `mordecai_providers`, `mordecai_api_surface`, `mordecai_policy`, `mordecai_logs`
- `mordecai_provider_execution_probe`, `mordecai_skills_catalog`, `mordecai_plugin_runtime`, `mordecai_measured_models`, `mordecai_model_resource_fit`
- `mordecai_remote_workers`, `mordecai_remote_pair`, `mordecai_samsung_firmware_reference`

---

## D. Backend State

| Check | Result | Evidence |
|-------|--------|----------|
| `mordecai_health` at `http://127.0.0.1:8000/health` | BLOCKED — Connection refused | `URLError: [Errno 111] Connection refused` |
| Backend process | NOT running | Port 8000 not listening |
| Termux app | NOT present | `env_status` |
| proot backend | NOT installed | No Termux/proot path available |

---

## E. Git / Repository State

| Item | Value | Source |
|------|-------|--------|
| Branch | main | `git branch --show-current` |
| Commit SHA | a4339fe | `git log -1` |
| Commit subject | "fix: resolve remaining Android Shell Build CI failures" | `git log -1` |
| Working tree | Clean (0 changed files) | `git status --porcelain=v1` |
| Remote | github.com/smokydastona/Mordecai-AI-Android.git | `git remote get-url origin` |
| Ahead/behind | 0 / 0 | `git rev-list --left-right --count @{upstream}...HEAD` |
| GitHub authentication | Configured | `env_status` |

---

## F. Toolchain Availability

| Tool | Found | Path | Version |
|------|-------|------|---------|
| Java | Yes | `/data/data/com.androidharness.app/files/linux/lib/jvm/java-21-openjdk/bin/java` | 21.0.13.1 |
| javac | Yes | .../bin/javac | 21.0.13.1 |
| Gradle | Yes | `/data/user/0/com.androidharness.app/files/linux/bin/gradle` | (wrapper 8.9) |
| Python 3 | Yes | `/data/user/0/com.androidharness.app/files/linux/bin/python3` | 3.14.10 |
| Node.js | Yes | (toolchain) | v26.x |
| Rust / rustc | Yes | `/data/user/0/com.androidharness.app/files/linux/bin/rustc` | 1.100.1 |
| cargo | Yes | `/data/user/0/com.androidharness.app/files/linux/bin/cargo` | 1.100.1 |
| git | Yes | `/data/user/0/com.androidharness.app/files/linux/bin/git` | 2.56.1 |
| clang / gcc / g++ | Yes | toolchain | clang 21.1.8 |
| adb | **NOT found** | — | — |
| aapt2 | Available via android_sdk_install | — | — |
| cmake | **NOT found** | — | — |
| ninja | **NOT found** | — | — |
| go | **NOT found** | — | — |

---

## G. Baseline Summary — What Is Blocked

| Phase | Area | Status | Blocker |
|-------|------|--------|---------|
| Phase 0 | Device connection | ✅ VERIFIED | — |
| Phase 0 | Mordecai app installed | ❌ NOT INSTALLED | `ai.mordecai.shell` absent from device |
| Phase 1 | Plugin identity/tools | ✅ VERIFIED | — |
| Phase 1 | Plugin self-tests | ✅ 16/16 PASS | — |
| Phase 1 | Backend-dependent plugin tools | 🚫 BLOCKED | Backend not running on 127.0.0.1:8000 |
| Phase 2 | APK launch | 🚫 BLOCKED | No APK installed |
| Phase 3 | UI testing | 🚫 BLOCKED | No APK installed |
| Phase 4 | Chat/profiles | 🚫 BLOCKED | No APK installed, no backend |
| Phase 5 | Providers | 🚫 BLOCKED | No backend, no credentials |
| Phase 6 | Coding assistant | 🚫 BLOCKED | No APK, no backend |
| Phase 7 | Files/terminal | 🚫 BLOCKED | No APK installed |
| Phase 8 | Voice/local models | 🚫 BLOCKED | No APK, no models, no backend |
| Phase 9 | Performance/security | 🚫 BLOCKED | No running app |

---

## H. Next Steps

1. **Build the APK** from source (`:android-shell:assembleDebug`) — historically verified buildable on this device
2. **Install the APK** — needs user-approved phone control (Shizuku/adb or manual install)
3. **Start the backend** — needs Termux/proot or local Python execution path
4. **Run Phases 2–11** against the live installation
