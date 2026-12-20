# Mordecai Harness Device Test Matrix

> **Date:** 2026-12-20
> **Device:** Samsung SM-G970W, Android 12 (API 31), arm64-v8a
> **Branch:** main @ a4339fe

Legend: ✅ VERIFIED · ⚠️ PARTIAL · 🚫 BLOCKED · ⬜ NOT RUN / NOT IMPLEMENTED

VERIFIED = the check actually ran on this device with recorded output.
BLOCKED = the profile/tooling needed was unavailable — never read BLOCKED as passed.

---

## Profiles

| # | Profile | minSdk fit | Backend fit | Notes |
|---|---------|------------|-------------|-------|
| P1 | This harness device: Android 12 / API 31, arm64-v8a, 5.5 GB RAM | ✅ API 31 ≥ 29 | ⚠️ Python 3.14 Android (no pydantic-core wheel) | Build host + docs/compile verification |
| P2 | Android 10–11 (API 29–30), arm64, low-memory (2–3 GB) | ✅ declared floor | Termux+proot required | Needs physical/CI device farm check |
| P3 | Android 8–9 (API 26–28) | 🚫 below minSdk 29 | — | Not supported today; do not claim |
| P4 | Android 13–15 (API 33–35), arm64 | ✅ targetSdk 35 | Termux+proot required | CI builds against SDK 35 |
| P5 | Linux arm64 (no Android shell) | n/a | ✅ pip install path (CI-like) | Backend-only use |
| P6 | Linux x86_64 | n/a | ✅ CI ubuntu-latest | Authoritative backend CI |
| P7 | Windows x86_64 | n/a | ✅ CI windows-latest | Authoritative backend CI |

---

## Checks per profile — Phase 0–1 (Device & Plugin)

| Check | P1 (this device) | P2 | P3 | P4 | P5/P6/P7 (CI) |
|-------|------------------|----|----|----|----------------|
| Device identification (getprop) | ✅ SM-G970W, API 31, arm64-v8a | ⬜ | ⬜ | ⬜ | ⬜ |
| RAM/storage inventory | ✅ 5.6GB total, 1.6GB avail, 82GB free | ⬜ | ⬜ | ⬜ | ⬜ |
| `ai.mordecai.shell` installed | ❌ NOT INSTALLED (verified via pm) | ⬜ | ⬜ | ⬜ | ⬜ |
| Backend running | ❌ NOT RUNNING (connection refused) | ⬜ | ⬜ | ⬜ | ⬜ |
| Plugin loaded (MCP server) | ✅ v1.0.0, 87 tools, stdio | ⬜ | ⬜ | ⬜ | ⬜ |
| Plugin self-tests | ✅ 16/16 PASS | ⬜ | ⬜ | ⬜ | ⬜ |
| `mordecai_device` tool | ✅ VERIFIED (device+APK inventory) | ⬜ | ⬜ | ⬜ | ⬜ |
| `mordecai_toolchain_detect` | ✅ VERIFIED (16 toolchains) | ⬜ | ⬜ | ⬜ | ⬜ |
| `mordecai_git_status` | ✅ VERIFIED (clean tree, main) | ⬜ | ⬜ | ⬜ | ⬜ |
| `mordecai_repo_tests` | ⚠️ PARTIAL (compileall PASS, pytest blocked) | ⬜ | ⬜ | ⬜ | ✅ CI test job |
| `mordecai_health` | ✅ CORRECTLY BLOCKED (no backend) | ⬜ | ⬜ | ⬜ | ✅ CI smoke |
| Backend-dependent plugin tools | 🚫 BLOCKED (no backend) | ⬜ | ⬜ | ⬜ | ⬜ |

---

## Checks per profile — Phase 2–4 (APK Launch & Runtime)

| Check | P1 (this device) | P2 | P3 | P4 | P5/P6/P7 (CI) |
|-------|------------------|----|----|----|----------------|
| APK install | 🚫 BLOCKED (no APK to install) | ⬜ | ⬜ | ⬜ | n/a |
| Cold startup time | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | n/a |
| Warm startup time | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | n/a |
| Backend auto-start | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | n/a |
| Process lifecycle | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | n/a |
| Background/foreground | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | n/a |
| Screen rotation | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | n/a |
| Screen lock/unlock | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | n/a |
| Backend restart/recovery | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | n/a |

---

## Checks per profile — Phase 3 (UI Testing)

| Screen | P1 (this device) | P2 | P3 | P4 | Notes |
|--------|------------------|----|----|----|-------|
| Onboarding | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Dashboard | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Chat interface | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Profile selection | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Mordecai avatar | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Morticia avatar | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Provider configuration | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Model selection | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Settings | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Memory/conversation history | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Voice interface | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Local model management | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Coding interface | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Repository/workspace screens | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| File browser/editor | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Terminal | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Task management | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Plugin integration | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |
| Error/recovery states | 🚫 BLOCKED | ⬜ | ⬜ | ⬜ | No APK |

---

## Checks per profile — Phase 5–9 (Backend, Providers, Coding, Files, Security, Performance)

| Check | P1 (this device) | CI |
|-------|------------------|----|
| Backend /health | 🚫 BLOCKED (no backend) | ✅ CI smoke |
| Chat request/response | 🚫 BLOCKED | ✅ CI (pydantic-dependent) |
| Streaming | 🚫 BLOCKED | ✅ CI |
| Provider: mordecai | 🚫 BLOCKED | ✅ CI |
| Provider: morticia | 🚫 BLOCKED | ✅ CI |
| Provider connectivity | 🚫 BLOCKED | ✅ CI |
| Actual inference | 🚫 BLOCKED (no creds) | ⬜ |
| Coding workflow | 🚫 BLOCKED | ✅ CI |
| File read/write | 🚫 BLOCKED | ✅ CI |
| Terminal execution | 🚫 BLOCKED | ✅ CI |
| Path traversal protection | 🚫 BLOCKED | ✅ CI |
| Voice STT/TTS | 🚫 BLOCKED | ⬜ |
| Local model execution | 🚫 BLOCKED | ⬜ |
| Cold startup | 🚫 BLOCKED | ⬜ |
| Memory/CPU usage | 🚫 BLOCKED | ⬜ |
| Crash/ANR evidence | 🚫 BLOCKED | ⬜ |

---

## Rules for Updating This Matrix

1. A cell flips to ✅ only with the exact command and output pasted into `docs/HARNESS_EXECUTION_STATUS.md`.
2. Failed checks stay visible with the failing output quoted — never deleted, never reworded into passes.
3. BLOCKED cells require explicit documentation of the blocker (missing APK, missing backend, missing credentials, etc.).
4. When CI runs for this branch, update P6/P7 cells from the Actions run.
