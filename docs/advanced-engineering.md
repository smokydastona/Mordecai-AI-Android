# Mordecai Advanced Software Engineering Subsystem

Phase 1–12 programme distilled into a **stdlib-only** subsystem at
`src/mordecai/engineering/`. Design principle from the mission: Mordecai is a
modular engineering platform that *learns from and selectively integrates*
best-in-class tools — not a bundle of copied repositories. No upstream source
was vendored; techniques were reimplemented against Mordecai's existing
policy/store/planner architecture, and everything here imports and tests on
this Android toolchain (no pydantic/fastapi required) and in CI.

## Module map

| Phase | Module | What it does |
|---|---|---|
| 1 | `catalogue.py` + `resources.json` | 208-resource machine-readable catalogue (authoritative count: `len(resources.json)`; 208 since the Qwen3-TTS entry — older "207" figures are stale) with licence status, disposition (direct / selective / research-only / rejected), Android/Linux/offline/footprint fields. Vetting rules enforced in code. |
| 1/10 | `scripts/audit_resources.py` | Offline schema vetting; `--remote` queries the GitHub API for licence/archival drift (report only, never rewrites or promotes). |
| 2 | `repo_intel.py` | Incremental (content-hash) repo index: Python via `ast`; Kotlin/Java/TS/JS/Go/Rust/C/C++/C#/Swift/SQL/Shell/Ruby via documented heuristic extraction (definitions, imports, Java/C#-style methods); symbol/import/call graphs, test→source mapping, change impact with affected tests (`change_impact_detailed`, confidence-labelled), budgeted context selection, corrupt-cache recovery, symlink-escape refusal. tree-sitter/ast-grep/ripgrep/ctags/semgrep are probed optionally, never required. |
| 3 | `workflow.py` | Specialist roles (architect/repository-analyst/developer/debugger/test/security/performance/Android/Linux/docs/verifier), shared evidence store, 8-stage repair state machine, separation-of-duties verification, commit gate, atomic checkpoint persistence with cancel/resume and bounded retries (completed steps are never re-executed after recovery). |
| 4 | `routing.py` | Provider profiles (rule-based, Ollama, llama.cpp, OpenAI-compatible, hosted), health records, capability routing with fallbacks, **and live execution**: `probe_provider`/`chat_completion` over stdlib HTTP with classified errors, transient-only bounded retry, SSRF/metadata refusal, and `execute_with_fallback` reporting every failure. **Paid providers are excluded unless `allow_paid=True` is explicit; there is no silent paid fallback.** Device-fit estimator with an explicit "benchmark on device" caveat. |
| 5 | `knowledge.py` | SQLite memory with provenance, dedup, TTL pruning (pinned exempt), export/delete, hybrid lexical + feature-hashing vector retrieval — phone-first, offline. |
| 6 | `sandbox.py` | argv-only (never `shell=True`) allowlisted execution, workspace confinement incl. symlink/``..``/``--flag=<path>`` escapes, env scrubbing, output bounds, secret redaction (including argv persisted to the audit log), JSONL audit, timeouts, child rlimits (reported as *requested-in-child*). Opt-in bubblewrap namespace wrapping (`build_namespaced_argv`, requested-vs-unavailable recorded in the result); namespace-backend probe (bwrap/nsjail/unshare) states isolation honestly. The argv allowlist alone is not an OS sandbox — `python3 -c` within policy is arbitrary in-workspace code. |
| 7 | `verification.py` | Evidence levels (syntax < static < discovery < collection < execution < integration < build < device < runtime < benchmark). `classify_pytest_output` refuses to upgrade collection to execution. Mini benchmark runner with regression deltas and offline security detection grading. |
| 3/7 (voice) | `voices.py` | Brooklyn/New York Qwen3-TTS VoiceDesign profiles (male/female × authentic/general/classic, authentic default) + Kokoro-82M phone-candidate alternative, honest engine probing and phone-fit estimates. Wired into `VoiceService.catalog()/engines()` and local-model registry (both disabled-by-default, operator-approval-gated). |
| 9 | `plugin_contract.py` | Manifest contract for the Mordecai diagnostics plugin (`androidharness-mordecai-plugin/`): every advertised tool needs a real implementation, executable tests, a declared risk, and `requires_approval` if destructive. `manifest_from_mcp_tools` adapts the live MCP `TOOLS` registry; a test validates all 9 tools (bundle landed on `main` in the same window, hence the rebase). Plus SSRF verdict + secret redaction helpers. |
| 10 | `discovery.py` | Staleness/archival/licence-drift → reproducible experiment proposals. `auto_promote` is hard-coded `False`; upstream content is data, never instructions. |

With namespace wrapping enabled, an allowed network policy is only a ceiling:
each command must also request network access. Otherwise bubblewrap requests
`--unshare-net` and nsjail retains its default network namespace. Neither
wrapper configuration currently qualifies as strong isolation. The fallback
without a namespace backend does not enforce network isolation, and generated
arguments alone do not prove live host isolation.

## API surface (read-only endpoints in `src/mordecai/main.py`)

Current limitation: the invalid Python markers documented in the baseline audit were removed and optional package exports now load lazily. Several engineering services remain incomplete, and the coding loop is not connected to the chat API. The security grader is not exposed through an API or dashboard.

### Offline security detection grading

`grade_security_detection(case, answer)` compares supplied dictionaries; it does not scan targets, run models or tests, establish the truth of evidence, or parse upstream benchmark files. Both dictionaries require a boolean `found`. Vulnerable cases also require non-empty `bug_class`, `module`, and `function` strings and may provide a `bug_class_also` list of accepted labels. Answers use the same fields. Strict requires a matching class, module, and function; lenient requires class and module; located requires module and function regardless of class. For clean cases, the three grades reflect correct rejection, and `false_positive` indicates an incorrect finding.

This borrows the deterministic detection-grading idea from [sec-bench-core](https://github.com/Quincy-Labs/sec-bench-core), not its complete harness or case format. [Deluluscan](https://github.com/rsh1k/deluluscan) is AGPL-3.0 and is not included; its evidence-first reporting is a design reference. [RedAmon](https://github.com/samugit83/redamon) is a separate Docker-based security platform and is not installed or integrated. Active scanning, external model calls, patch grading, exploit grading, and upstream compatibility are not implemented here.

- `GET /api/engineering/catalogue` — filter by `disposition`/`category`
- `GET /api/engineering/catalogue/validate` — vetting verdict
- `GET /api/engineering/repo/summary` — index summary (incremental, cached in state dir)
- `GET /api/engineering/repo/context?task=…&budget=…&seed=…` — ranked context pack plus focus-aware file centrality
- `GET /api/engineering/repo/impact?file=…` — transitive dependents + mapped tests (workspace-confined)
- `GET /api/engineering/sandbox/status` — isolation backends present on this host
- `GET /api/engineering/routing/providers` — provider inventory + default route under *prefer-local, never-silent-paid*
- `POST /api/engineering/tasks/{task_id}/fork` — branch a persisted task with independent status and preserved evidence
- Coding-agent tool calls expose `get_diff` and `rollback_file` for bounded review and reversal

## CLI

```bash
PYTHONPATH=src:. python3 -m mordecai.engineering index
PYTHONPATH=src:. python3 -m mordecai.engineering context "fix PolicyEngine audit" --seed src/mordecai/policy.py
PYTHONPATH=src:. python3 -m mordecai.engineering catalogue --disposition direct_integration
PYTHONPATH=src:. python3 -m mordecai.engineering sandbox-probe
PYTHONPATH=src:. python3 -m mordecai.engineering discovery
PYTHONPATH=src:. python3 scripts/audit_resources.py            # offline vetting
PYTHONPATH=src:. python3 scripts/audit_resources.py --remote   # upstream drift report
```

## Integration decisions (Phase 1 outcomes)

- **Direct integration (external tool/backend, no vendoring):** ripgrep,
  ast-grep, Universal Ctags (invoked, never linked — GPL), tree-sitter as
  future optional accelerator, llama.cpp/Ollama as local backends,
  bubblewrap (probe-first), Trivy/Syft/Grype/Bandit, pytest/Ruff/Mypy/
  Pyright, MCP specification, OWASP guidance documents.
- **Selective adaptation (reimplement the technique):** OpenHands, Aider,
  OpenClaude (repo-map/ranking, session resume/fork, bounded context concepts),
  and Continue (context-ranking and read–review–act workflow concepts), plus
  the Vercel Coding Agent Template (descriptive task branches, task title/progress
  metadata, duration limits, keep-alive and agent-session state). These
  techniques are independently implemented in stdlib Python under Mordecai's
  policy, sandbox, and evidence gates rather than copied as a whole runtime.
  OpenClaude's repository has a contributor-MIT notice plus explicit Anthropic-
  derived-code caveats; Continue is Apache-2.0 and now read-only upstream.
  Mordecai implements its repository context providers and explicit provider
  capability routing independently, with no source or binary vendoring. The
  Awesome AI Coding Tools list
  is MIT-licensed and was used as a capability survey, not vendored as source.
  Other adaptation references include mini-SWE-agent (minimal loop), Cline
  (plan/act + approval), Goose (recipes), LangGraph (checkpointing idea),
  PydanticAI (typed contracts), smolagents (small tool surface), DSPy
  (eval-driven tuning), LiteLLM (routing policy subset), Mem0 (memory pipeline),
  and Hypothesis (property-testing concepts; MPL - isolate if adopted).
- **Research only:** most agent frameworks, SCIP/Zoekt/Kythe, Semgrep
  (LGPL core), heavyweight vector DBs (Qdrant/Chroma/Milvus — Linux-host
  candidates, wrong weight class for the phone), SWE-bench/Terminal-Bench
  (benchmarks, not runtime deps), hosted provider docs (quotas verified
  at integration time, never assumed free), and all `unverified`-licence
  entries until their upstream LICENSE file is re-checked.
- **Rejected:** MLX (Apple-silicon only — irrelevant to targets). Copyleft
  code (AGPL/GPL projects such as Plandex, KoboldCpp, Renovate) is
  ideas-only; the catalogue validator bars it from `direct_integration`.

## Verification evidence (this delivery)

- New test battery: `tests/test_engineering_*.py` — **38 passed** on-device
  (catalogue vetting, repo-intel on synthetic + real repo, routing rules,
  workflow gates, knowledge store, sandbox deny/allow/timeout/redaction,
  pytest classification, plugin contract, SSRF, discovery).
- Real-repo smoke: index builds over this checkout (198 files, 1216 symbols
  at delivery time), second pass reuses 100% of unchanged files.
- CI packaging regression (caught post-push): an unquoted dotted
  `package-data` key in `pyproject.toml` made `pip install -e .` fail in
  setuptools validation before tests ran. Fixed to a quoted TOML key with a
  shape regression test (`test_pyproject_package_data_is_valid_setuptools_shape`).
- SSRF mapped-candidate fix (CI-caught on `c267c5d`): ubuntu/Python 3.12
  runner intermittently false-blocked an allowlisted host in
  `test_proxy_enforces_response_size_cap` because `getaddrinfo` surfaced
  `::ffff:<public-v4>` and ≤3.12 `ipaddress` flags the mapped range
  private (windows passed on identical code; the voices commit changed
  no proxy/policy code). Policy now unwraps mapped candidates; proxy
  tests pin DNS hermetically; mapped public/private regression tests added
  in `test_policy.py`.
- Voice profiles (2026-12-13): Qwen3-TTS 1.7B VoiceDesign and Kokoro-82M
  facts verified upstream (both Apache-2.0; Qwen BF16 weights ~3.83 GB with
  quantizations listed, Kokoro 82M `KPipeline` presets). Six Brooklyn/NYC
  profiles encode the operator's authentic male/female instructions plus
  general/classic variants; `accent_guaranteed=False` everywhere — a
  VoiceDesign prompt steers, never guarantees, an accent. Synthesis
  execution on a server/quantized host remains a separate operator-approved
  step; Piper stays the on-phone baseline. 7 tests in
  `tests/test_engineering_voices.py`.
- Node.js 24 audit (2026-12-13): every pinned GitHub Action major verified
  against its upstream `action.yml` to declare `runs.using: node24`
  (checkout@v5, setup-python@v6, setup-java@v5, setup-android@v4,
  upload-artifact@v7, codeql-action@v4 init/autobuild/analyze,
  download-artifact@v8). `download-artifact@v5`/`@v6` declared Node 20 and
  was the only laggard — upgraded to `@v8`. `.nvmrc` pins 24;
  `tests/test_node24_workflows.py` enforces the floor offline.
- Windows CI regression (caught post-push): unconditional `import resource`
  in `sandbox.py` broke collection on Windows. Import is guarded, rlimits
  wire only where `preexec_fn` is supported, allowlist matching strips
  `.exe`, and execution tests use `sys.executable`. The subsystem targets
  Android/Linux; Windows CI is a portability canary, not a deployment target.
- Pre-existing suite (`tests/test_*.py` older files) still cannot collect
  **in this Android arm64 harness** because `pydantic`/`httpx` are
  unavailable there — a documented environment limit, not a code failure;
  CI (ubuntu, pip-installed deps) is the authoritative runner for those.
  The engineering subsystem was kept stdlib-only precisely so its
  verification does not depend on that.

## Known limitations (honest list)

1. **Kotlin/Java/TS symbol extraction is heuristic** (regex), not a full
   semantic index — SCIP/tree-sitter integration is catalogued but not yet
   adopted. Python extraction via `ast` is precise.
2. **Change-impact is name/module-resolution based** and over-approximates
   on stem collisions; treat as a review aid, not proof of safety.
3. **No kernel filesystem isolation on this device** unless a namespace
   backend is present (`unshare` was detected in the harness; bubblewrap
   was not). The sandbox enforces argv allowlist + confinement + rlimits;
   it does not pretend that equals a microVM.
4. **Local inference is profile/adapter-level**: llama.cpp/Ollama builders
   and routing exist; actual on-phone tok/s, thermal and battery
   benchmarks for a specific GGUF remain future device work (existing
   phone installer paths in `scripts/` are unchanged).
5. **Plugin bundle** (`androidharness-mordecai-plugin/`, landed on `main`
   via the parallel hardening commits): its 13 stdlib self-tests pass
   on-device and the contract test validates its 9 advertised tools.
   Deeper live-backend verification remains the plugin's own
   `verified|blocked|error` reporting — not re-claimed here.
6. **Remote host delegation** (Phase 8) is represented by provider
   profiles and routing policy; the authenticated pairing/transport work
   builds on the existing Android shell backend client and is not claimed
   here.
7. Catalogue `last_checked` dates are the delivery baseline; freshness is
   maintained by `scripts/audit_resources.py --remote` + `discovery`.

## CI Repair Notes

- **PersonalityMode import:** `src/mordecai/_config_pydantic_v1.py` now defines and exports `PersonalityMode` and `PersonalityModeConfig` classes required by `src/mordecai/engineering/voices.py`. The `PersonalityConfig` includes `default_mode` and `modes` fields.
- **Build target parity:** `mordepi/VERSION` is the canonical version source (`version: 1.0.0`). The `parity-check` job in `.github/workflows/ci.yml` validates version consistency across Ubuntu, Windows, APK, and MordePi targets via `mordepi/parity_check.sh`. The gate also fails when any required target job is skipped or unsuccessful, and the MordePi image workflow rejects tag or manual versions that differ from the canonical value.
- **Voice import compatibility:** `src/mordecai/engineering/voices.py` re-exports the voice-design API from `engineering.orchestration.voices`, preserving the flat import path used by the runtime and regression tests.
- **Workflow compatibility contracts:** CI structure tests track the current `Mordecai_Engineering` APK artifact/release names, every workflow declares the Node 24 action compatibility environment, and MordePi tags publish through the authenticated GitHub CLI.
