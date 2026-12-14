# Mordecai Harness Device Test Matrix

Profiles below are the mission's compatibility targets. **VERIFIED** means
the row's check actually ran on that profile with recorded output.
**BLOCKED** means the profile/tooling needed to run it was unavailable —
never read BLOCKED as passed.

Legend: ✅ VERIFIED · ⚠️ PARTIAL · 🚫 BLOCKED · ⬜ NOT RUN / NOT IMPLEMENTED

## Profiles

| # | Profile | minSdk fit | Backend fit | Notes |
|---|---------|------------|-------------|-------|
| P1 | This harness device: Android 12 / API 31, arm64-v8a, 5.5 GB RAM | ✅ API 31 ≥ 29 | ⚠️ Python 3.14 Android (no pydantic-core wheel) | Build host + docs/compile verification |
| P2 | Android 10–11 (API 29–30), arm64, low-memory (2–3 GB) | ✅ declared floor | Termux+proot required | Needs physical/CI device farm check |
| P3 | Android 8–9 (API 26–28) | 🚫 below minSdk 29 | — | Not supported today (D-006); do not claim |
| P4 | Android 13–15 (API 33–35), arm64 | ✅ targetSdk 35 | Termux+proot required | CI builds against SDK 35 |
| P5 | Linux arm64 (no Android shell) | n/a | ✅ pip install path (CI-like) | Backend-only use |
| P6 | Linux x86_64 | n/a | ✅ CI ubuntu-latest | Authoritative backend CI |
| P7 | Windows x86_64 | n/a | ✅ CI windows-latest | Authoritative backend CI (`.ps1` scripts untested here) |

## Checks per profile

| Check | P1 (this device) | P2 | P3 | P4 | P5/P6/P7 (CI) |
|-------|------------------|----|----|----|----------------|
| `compileall` (Python) | ✅ PASS | ⬜ | ⬜ | ⬜ | ✅ via CI `test` job |
| Docs-sync gate | ✅ 4/4 unit tests + HEAD failure reproduced/fixed | ⬜ | ⬜ | ⬜ | ✅ CI `docs-sync` job (pending push, D-007) |
| Full pytest (166 tests) | 🚫 BLOCKED — pydantic-core uninstallable here (D-002) | ⬜ (needs Termux-proot python) | ⬜ | ⬜ | ✅ CI `test` job (pending push) |
| Backend `/health` + API smoke | 🚫 BLOCKED (same deps) | ⬜ | ⬜ | ⬜ | ✅ CI smoke import (pending push) |
| `:android-shell:assembleDebug` | ✅ BUILD SUCCESSFUL (2m 18s, Gate 3) | ⬜ | 🚫 APK won't install (minSdk) | ✅ CI `android-shell` job builds SDK 35 | n/a |
| APK manifest/metadata (`aapt2 dump badging`, `apksigner verify`) | ✅ `ai.mordecai.shell` vc1/vn0.1.0 min29 target35 compile35; v2 signature verifies | ⬜ | ⬜ | ⬜ | ⬜ |
| APK install + launch + logcat | 🚫 BLOCKED — Shizuku unavailable for `pm install` (D-008); manual install pending | ⬜ | 🚫 | ⬜ | n/a |
| Termux + proot backend install (`scripts/*.sh`) | 🚫 no Termux app here; `bash -n` syntax ✅ 6/6 | ⬜ | ⬜ | ⬜ | n/a |
| Local LLM inference (llama.cpp + model) | 🚫 no binary/weights (D-009) | ⬜ low-memory risk | ⬜ | ⬜ | ⬜ |
| Cloud provider chat | 🚫 no credentials configured | ⬜ | ⬜ | ⬜ | ⬜ |
| Voice STT/TTS/wake-word | 🚫 no weights/hardware path (D-009) | ⬜ | ⬜ | ⬜ | ⬜ |
| Shizuku / Wireless ADB control modes | 🚫 not present here | ⬜ | ⬜ | ⬜ | n/a |
| Root procedure execution foundation | ✅ compile/test; mutation adapters disabled | ⬜ | ⬜ | ⬜ | n/a |
| Physical bootloader unlock | 🚫 no authorized test hardware/procedure evidence | ⬜ | ⬜ | ⬜ | n/a |
| Physical partition/firmware flash | 🚫 no authorized test hardware/artifact evidence | ⬜ | ⬜ | ⬜ | n/a |
| Root mode | 🚫 not granted here | ⬜ | ⬜ | ⬜ | n/a |

## Rules for updating this matrix

1. A cell flips to ✅ only with the exact command and output pasted into
   `docs/HARNESS_EXECUTION_STATUS.md`.
2. Failed checks stay visible with the failing output quoted — never
   deleted, never reworded into passes.
3. When CI runs for this branch, update P6/P7 cells from the Actions run
   (job names: `Documentation Sync Gate`, `Android Shell Build`,
   `Lint, Test, and Smoke`) and link the run.
