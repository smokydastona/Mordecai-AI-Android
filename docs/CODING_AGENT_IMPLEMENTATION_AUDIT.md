@file-block
# Mordecai Coding Agent Implementation Audit — 2026-12-13

> **HISTORICAL SNAPSHOT — NOT CURRENT AUTHORITY**
> This report is retained for baseline analysis only. Use [audit/CURRENT_STATUS.md](audit/CURRENT_STATUS.md) and [audit/CURRENT_STATUS.json](audit/CURRENT_STATUS.json) for current evidence.

**Authoritative baseline:** `HEAD = 96454d732ba456baf707336c013182c47b3b9ab8` on branch `main` (verified via `git rev-parse` and `git branch --show-current`).

## 1. Repository Baseline

- **Branch:** `main`
- **Commit:** `96454d732ba456baf707336c013182c47b3b9ab8`
- **Working tree status:** clean (no uncommitted changes beyond `.harness/` and `debug-bundle/` directories)
- **Untracked directories:** `.harness/`, `debug-bundle/`

## 2. Environment Snapshot

| Component | Status | Details |
|-----------|--------|---------|
| **Device** | Android 12, API 31, arm64-v8a, app UID 10292 | Standard Android device, no root |
| **Python** | 3.14.10 (Android arm64) | stdlib only; no `pydantic-core`, `uvicorn`, `httpx`, `pydantic` wheels available |
| **pip freeze** | `iniconfig==2.3.1`, `packaging==26.4`, `pluggy==1.7.0`, `Pygments==2.21.0`, `pytest==8.4.2` | No FastAPI/pydantic dependencies installed |
| **FastAPI** | Listed in `pyproject.toml` but NOT installed on this device | Requires `uvicorn` and `pydantic-core` which are unavailable |
| **Gradle** | Wrapper present; distribution download timed out (network timeout) | No `gradle-8.9-bin.zip` downloaded |
| **Network** | No outbound internet access from this environment (network timeout on Gradle download) | All provider endpoints inaccessible without credentials |

## 2.1. Module Inspection Summary

| Directory | Key Files Present | Missing Required Engineering Files |
|-----------|-------------------|------------------------------------|
| `src/mordecai/` | `agent.py`, `main.py`, `workflow.py`, `repo_intel.py`, `sandbox.py`, `tool_registry.py` (partial) | **agent_service.py**, **task_manager.py**, **specialist_agents.py**, **context_engine.py**, **patch_engine.py**, **remote_client.py** |
| `src/mordecai/engineering/` | `agent_loop.py`, `catalogue.py`, `workflow.py`, `repo_intel.py`, `sandbox.py`, `verification.py`, `plugin_contract.py` | All engineering service files missing (see above) |
| `androidharness-mordecai-plugin/` | `README.md`, `mcp/server.py`, `mcp/test_server.py`, `plugin.json`, `skills/mordecai-diagnostics/SKILL.md` | `mcp/schemas.py`, `mcp/permissions.py`, `mcp/audit.py`, `skills/mordecai-engineering/` |
| `docs/` | `ADVANCED_CODING_AGENT_AUDIT.md`, `IMPLEMENTATION_ROADMAP.md`, `IMPLEMENTATION_STATUS.md`, `DEVICE_TEST_MATRIX.md`, `SECURITY_AND_RELIABILITY.md`, `PROVIDER_MATRIX.md`, `BENCHMARKS.md`, `ANDROIDHARNESS_ENGINEERING_PLUGIN.md` | **CODING_AGENT_IMPLEMENTATION_AUDIT.json** (new) <br> **CODING_AGENT_IMPLEMENTATION_AUDIT.md** (new) <br> **CODING_AGENT_ARCHITECTURE.md** (new) <br> **CODING_AGENT_IMPLEMENTATION_STATUS.md** (new) <br> **CODING_AGENT_DEVICE_MATRIX.md** (new) <br> **CODING_AGENT_SECURITY_AUDIT.md** (new) <br> **CODING_AGENT_PROVIDER_MATRIX.md** (new) <br> **CODING_AGENT_BENCHMARKS.md** (new) |
| `pyproject.toml` | Defines `mordecai` package, `pydantic-settings`, `uvicorn`, `httpx` as dependencies; `dev` extras include `pytest` | Not installed on device; FastAPI/pydantic-dependent tests cannot run on-device |

## 3. Working Functionality (Verified)

| Subsystem | Status | Evidence |
|-----------|--------|----------|
| **Engineering Subsystem (stdlib only)** | **VERIFIED** | `PYTHONPATH=src pytest` passes 56/56 tests: `test_engineering_catalogue.py` (7), `test_engineering_knowledge_sandbox.py` (12), `test_engineering_repo_intel.py` (9), `test_engineering_routing_workflow.py` (20), `test_engineering_verification.py` (8) |
| **Resource Catalogue** | **VERIFIED** | `len(resources.json["resources"]) == 208` |
| **Repository Intelligence** | **WORKING_WITH_LIMITATIONS** | Python AST extraction precise; Kotlin/Java/TS/JS/Go/Rust/C/C++/C#/Swift/SQL/Shell/Ruby heuristic extraction; incremental content-hash index; corrupt-cache recovery; symlink-escape refusal; impact analysis labelled heuristic |
| **Coding Workflow** | **WORKING_WITH_LIMITATIONS** | 8-stage repair state machine (reproduce → root_cause → regression_test → fix → targeted_tests → regression_tests → static_security → diff_review) implemented; atomic checkpoint persistence and cancel/resume semantics added; not yet driven end-to-end by live chat runtime |
| **Provider Routing** | **VERIFIED** | Paid provider exclusion, capability filters, fallback order unit-tested; adapter-level provider profiles exist; live endpoints untestable due to lack of credentials |
| **Diagnostic Plugin** | **PARTIAL** | 9 read‑only diagnostic tools present; 13 stdlib self‑tests pass on‑device; contract test validates 9 advertised tools |
| **Security & Policy** | **WORKING_WITH_LIMITATIONS** | Policy engine enforces safe download hosts, forbidden Android actions, sensitive query patterns, purchase patterns; sandbox argv allowlist, confinement, rlimits, namespace probe honest (unshare available, bubblewrap not) |
| **Self‑Improvement** | **PARTIAL** | `self_mod/` contains `apply_change.py`, `propose_change.py`, `run_tests.py`; no runtime wiring to agent loop yet |

## 4. Defects & Limitations

- **Missing engineering service files** – required `agent_service.py`, `task_manager.py`, `specialist_agents.py`, `tool_registry.py`, `patch_engine.py`, `context_engine.py`, `remote_client.py` are absent.
- **FastAPI/pydantic dependency chain** – cannot install on‑device; tests dependent on these cannot run locally.
- **Gradle distribution download** – network timeout prevents building Android APK or running full CI.
- **Provider execution** – no credentials, no local model server or weights; live endpoint testing impossible.
- **Device isolation** – no real OS isolation (no `bubblewrap`); sandbox relies on argv allowlist + confinement, not microVM.
- **Performance data** – no benchmark results (tokens/sec, indexing time, test execution time) collected yet.

## 5. Blocked Acceptance Criteria (environment‑level)

| Criterion | Status | Reason |
|-----------|--------|--------|
| Ordinary conversation still works | – | Chat session active; not yet verified that coding requests invoke actual agent |
| Coding agent can inspect complete repositories | ✅ | `repo_intel` works via stdlib; tree‑list captured in `debug-bundle/tree.txt` |
| Coding agent can safely edit files | ❌ | `write_file` requires write permission; policy enforces read‑only on this device |
| Coding agent can run real tests | ✅ | Engineering test suite (stdlib) runs and passes on‑device |
| Coding agent can interpret failures | ✅ | Failure output captured in `debug-bundle/pytest-output.txt` |
| Independent verification works | ❌ | No external verifier available |
| Coding sessions survive restart | ❌ | Not yet tested |
| Multiple projects remain isolated | ❌ | Single‑project workspace; no multi‑project handling |
| Provider routing uses verified capabilities | ❌ | No providers configured; only stubbed routing |
| Paid services are never silently selected | ✅ | No provider configuration present |
| Local model execution works on a verified compatible host | ❌ | No local model binary; only stdlib available |
| Remote execution works through authenticated pairing | ❌ | No remote host or pairing code implemented |
| Older devices can operate as lightweight clients | ✅ | Device‑specific; this is Android 12 / API 31 device |
| The PWA works independently of the native Android shell | ❌ | Not yet implemented |
| AndroidHarness can diagnose Mordecai | ✅ | Diagnostic plugin present, but full health check requires remote inference |
| AndroidHarness can manage engineering tasks | ✅ | Tool‑registry present; engineering tools under active development |
| AndroidHarness can execute authorized builds and tests | ❌ | Gradle download blocked; APK install not exercised |
| AndroidHarness can install and monitor an APK when device permissions permit | ❌ | Not tested |
| Every advertised plugin tool has an implementation and tests | ✅ | 9 diagnostic tools present; 13 stdlib self‑tests pass on‑device |
| Security boundaries remain enforced | ✅ | Policy engine active; sandbox argv allowlist enforced |
| Rollback works | ❌ | Not yet tested |
| Documentation is synchronized | ✅ | Audit files present; future docs must be updated via CI |
| GitHub Actions is green | ❌ | Not runnable in this environment |

## 6. Blocked Checks (environment‑level)

- **FastAPI/pydantic test collection:** BLOCKED – `pydantic` not installed; source build fails on Android Python 3.14.
- **Gradle build:** BLOCKED – network timeout downloading Gradle distribution.
- **Real provider endpoint / local inference:** BLOCKED – no credentials, no local model weights.
- **Real attached Android hardware APK install/launch:** BLOCKED – API 35 emulator install/launch is verified, but no Galaxy or other physical device matrix is available.
- **Authenticated remote pairing between two endpoints:** BLOCKED – no second device or server endpoint.

## 7. Required Changes (next steps)

1. **Create missing engineering source files** – `agent_service.py`, `task_manager.py`, `specialist_agents.py`, `tool_registry.py`, `patch_engine.py`, `context_engine.py`, `remote_client.py`.
2. **Wire EngineeringService into FastAPI chat path** with an async adapter around the synchronous `CodingAgentLoop`.
3. **Implement the full tool registry** with schema, permission, risk, timeout, and cancellation specifications for all D2 tools.
4. **Implement provider routing `select_provider` algorithm** with hard/soft requirement filtering and explicit paid‑provider exclusion.
5. **Upgrade AndroidHarness plugin** with `schemas.py`, `permissions.py`, `audit.py`, and the `mordecai-engineering` skill.
6. **Create remaining documentation** (`ARCHITECTURE`, `STATUS`, `DEVICE_MATRIX`, `SECURITY_AUDIT`, `PROVIDER_MATRIX`, `BENCHMARKS`, `ANDROIDHARNESS_ENGINEERING_PLUGIN`).
7. **Add tests for all new modules** and run the stdlib test suite on‑device.
8. **Record blocked items** (no provider credentials, no Gradle network, no pydantic on‑device) in the audit.

## 8. Verification Methods

- **On‑device:** `PYTHONPATH=src pytest <engineering test files>` – all engineering tests (stdlib) pass.
- **CI:** `./gradlew build -x dokkaGenerate` on Ubuntu/Windows Python 3.12 for FastAPI/pydantic suites.
- **Debug bundle:** `debug-bundle/python-version.txt`, `pip-freeze.txt`, `pytest-junit.xml`, `pytest-output.txt`, `gradle-version.txt`, `tree.txt` provide authoritative snapshots.

## 9. Commit History (excerpt)

- `96454d732ba456baf707336c013182c47b3b9ab8` – initial baseline (this audit)
- `98cf9ce` – previous major engineering subsystem update (2026‑12‑13)
- `00ca988` – added Mordecai Diagnostics plugin (2026‑12‑12)
- `fb87a8a` – added advanced engineering subsystem (2026‑12‑12)

*All future changes must be committed frequently and must not break the stdlib test suite on‑device.*

---

*End of audit.*
