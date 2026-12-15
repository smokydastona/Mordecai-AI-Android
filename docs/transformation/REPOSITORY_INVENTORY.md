# Repository Inventory

**Snapshot commit:** `9f51a0b66b417aaaa2c69800b2e39c96bf99b099`
**Branch:** `main`
**Date:** 2026-12-14
**Scope:** Tracked repository files at the snapshot commit. Existing untracked
`.vscode/` and `artifacts/` content is excluded and preserved.

## Repository size and layout

`git ls-files` reports **404 tracked files**. Counts below are file counts, not
lines of code. The repository-index and decomposition tools do not produce a
reliable full-repository LOC total for this mixed `src/` plus multi-package
layout, so no LOC total is asserted.

| Top-level path | Tracked files | Contents |
|---|---:|---|
| `docs/` | 76 | Architecture, operations, audits, design, validation, and historical evidence |
| `src/` | 75 | FastAPI application, policy, integrations, engineering workflow, and runtime services |
| `android-shell/` | 72 | Compose Android app, Android services, JVM tests, and instrumentation test |
| `tests/` | 49 | Python backend tests |
| `androidharness-mordecai-plugin/` | 21 | Plugin manifest, skill, MCP diagnostics server, and lifecycle assets |
| `mordecai_core/` | 18 | Runtime composition, contracts, registry, models, and safety primitives |
| `scripts/` | 13 | Local startup, validation, and device/bootstrap scripts |
| `debug-bundle/` | 12 | Tracked diagnostic support files; not counted as source modules |
| `assets/` | 12 | Bundled static assets |
| `.github/` | 11 | CI, release, lifecycle workflows, and repository instructions |
| `providers/` | 8 | Provider adapters and provider support |
| `self_mod/` | 6 | Self-improvement support |
| `voice/` | 5 | Voice services |
| `net_proxy/` | 5 | Outbound proxy and network policy support |
| `sandbox/` | 5 | Sandbox support |
| `gradle/` | 2 | Gradle wrapper configuration |
| `android/` | 2 | Android support assets |
| `prompts/` | 1 | System prompt |
| Repository root | 11 | Python/Gradle manifests, launchers, README, changelog, and environment example |

| Tracked extension | Files |
|---|---:|
| `.py` | 163 |
| `.md` | 100 |
| `.kt` | 58 |
| `.xml` | 13 |
| `.txt` | 13 |
| `.json` | 12 |
| `.svg` | 12 |
| `.yml` | 9 |
| `.sh` | 7 |
| `.kts` | 3 |
| `.properties` | 2 |
| `.ps1` | 2 |
| Other extensions and extensionless files | 8 |

The Python project packages declared by [pyproject.toml](../../pyproject.toml)
are `mordecai`, `mordecai.engineering`, `mordecai_core` and its `tools`,
`models`, and `safety` subpackages, `providers`, `self_mod`, `net_proxy`, and
`voice`. The Android Gradle build includes `:android-shell`.

## Runtime and build manifests

### Python backend

- Minimum interpreter: Python `>=3.12`.
- Runtime dependencies: `cryptography >=44,<47`, `fastapi >=0.115,<1`,
  `httpx >=0.28,<1`, `psutil >=6.1,<7` outside Android, `pyyaml >=6,<7`,
  `pydantic-settings >=2.6,<3`, and `uvicorn >=0.32,<1`.
- Development extra: `pytest >=8.3,<9`.
- CI runs Python 3.12 on Ubuntu and Windows, compiles the package surface,
  builds sdist/wheel distributions, runs pytest, and smoke-imports `create_app`.

### Android shell

- One Android application module: `:android-shell`.
- Android Gradle Plugin `8.7.3`, Kotlin `2.0.21`, JDK/JVM target 17.
- `compileSdk`/`targetSdk` 35; `minSdk` 26.
- Main libraries include AndroidX, Compose Material 3, Navigation Compose,
  Rosemoe editor, Termux terminal view/emulator, ZXing, and coroutines-test,
  Robolectric, and JUnit for unit tests.
- CI currently assembles the debug APK but does **not** invoke
  `:android-shell:testDebugUnitTest`. The eight tracked Android tests comprise
  seven JVM test files and one instrumentation test file; the instrumentation
  test is not run by the current CI workflow either.
- Local Gradle validation is blocked in the current environment because no
  Android SDK location is configured. This is not a compile or test result.

### Other tracked execution surfaces

- `.github/workflows/ci.yml` contains documentation-sync, Android APK build and
  rolling-release publication, plus the Python Linux/Windows matrix.
- The AndroidHarness diagnostics plugin is a separate MCP server surface. Its
  lifecycle workflow validates compatibility and artifacts; it does not install
  or mutate a host-installed plugin.
- `.env.example`, Gradle release environment variables, and repository
  instructions describe configuration boundaries; no secret values are included
  in this inventory.

## API and app surface counts

- `src/mordecai/main.py` contains **159 explicit `@app` route decorators**.
  This is a source count, not a claim about a dynamically registered runtime
  route table.
- The Compose navigation inventory contains **17 destinations**.
- The Python test directory contains **49 tracked Python test modules**.
- Android unit and instrumentation test files total **8**.

## Analyzer evidence and limitations

- A repository index run, with local state, build/cache directories,
  `.vscode/`, and `artifacts/` excluded, indexed **387 files and 2,942 symbols**.
  It found 163 Python files and 61 Kotlin/Gradle-Kotlin files. Kotlin parsing and
  cross-component dependency extraction were heuristic; the index is a search
  aid, not a complete semantic graph.
- Tree-sitter was unavailable during that run. Cross-component edges were
  checked against source for the runtime relationships documented in
  [DEPENDENCY_GRAPH.md](DEPENDENCY_GRAPH.md).
- The decomposition helper's Python profile reported **294 LOC, 8 files, 3
  modules, and 99% of project code outside discovered modules**. That result is
  rejected as a whole-repository size estimate: its discovered-module boundary
  does not represent this repository's `src/mordecai` and multiple top-level
  Python packages. It is not substituted with a hand-computed LOC estimate.
- Counts are reproducible from tracked files; runtime behavior, dependency
  reachability, and external acceptance require separate evidence.

## Evidence references

- [Current status](../audit/CURRENT_STATUS.md)
- [Transformation checklist](MASTER_EXECUTION_CHECKLIST.md)
- [Dependency graph](DEPENDENCY_GRAPH.md)
- [Runtime architecture](RUNTIME_ARCHITECTURE.md)
