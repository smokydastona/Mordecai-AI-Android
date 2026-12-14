# Advanced Coding Agent Audit — 2026-12-13

> **HISTORICAL SNAPSHOT — NOT CURRENT AUTHORITY**
> This capability report predates later remediations and repository additions. Use [audit/CURRENT_STATUS.md](audit/CURRENT_STATUS.md) and [audit/CURRENT_STATUS.json](audit/CURRENT_STATUS.json) for current evidence.

Authoritative capability audit against `main` baseline
`98cf9cebdb1fad481a3b753f6993f97415e5f4e7` (HEAD == `origin/main` verified by
fetch at audit start). Statuses: **VERIFIED** (executed here),
**WORKING WITH LIMITATIONS**, **PARTIAL**, **BLOCKED** (environment),
**NOT IMPLEMENTED**, **FAILED**. Historical records in
`docs/HARNESS_EXECUTION_STATUS.md` describe earlier states (e.g. a
"mission branch" and an unattributed GitHub credential blocker) that no
longer apply: direct pushes to `main` succeed from this environment.

## Capability matrix

| Subsystem | Status | Evidence / limits |
|---|---|---|
| Resource catalogue (208) | VERIFIED | `len(resources.json["resources"]) == 208` executed; docs reconciled from stale "207" (pre-Qwen3-TTS). Licences/dispositions enforced by existing validator tests. |
| Repo intelligence (`repo_intel.py`) | WORKING WITH LIMITATIONS | Python `ast` precise; Kotlin/Java/TS/JS/Go/Rust/C/C++/C#/Swift/SQL/Shell/Ruby heuristic (definitions/imports/methods). Incremental content-hash index, corrupt-cache recovery, symlink-escape refusal, tests-aware impact. No tree-sitter/LSP/SCIP execution (probed only); cross-language deps are name matching — impact is labelled heuristic, never proof of safety. |
| Coding workflow (`workflow.py`) | WORKING WITH LIMITATIONS | 8-stage repair state machine, separation-of-duties verification, commit gate — all unit-tested. Added atomic checkpoint persistence, cancel/resume (completed steps never re-run), bounded retries. Not yet driven by the live chat runtime (no agent loop consumes it end-to-end). |
| Provider routing decisions (`routing.py`) | VERIFIED | Paid exclusion, capability filters, fallback order unit-tested. |
| Live provider execution (`routing.py`) | VERIFIED (stubbed server) / PARTIAL (real endpoints) | Real localhost HTTP round-trip (health + chat) executed in tests; fake-transport tests cover classification (auth/404/429/5xx/timeout/malformed), transient-only retry, paid refusal, SSRF/metadata refusal. No live third-party endpoint or local model server was available in this environment — real-endpoint verification is BLOCKED here, CI/localhost evidence only. |
| Runtime provider router (`providers.py`) | PARTIAL (CI-verified) | Failing/malformed remote provider now falls back to local rule-based with a recorded `failed_fallback` decision (previously: unhandled exception). OpenAI-compatible provider no longer claims streaming/tool-calling it does not implement. Full runtime tests cannot run on this phone (see Blockers); verified by CI on Ubuntu/Windows. |
| Agent tool-calling loop | NOT IMPLEMENTED (honestly labelled) | The chat runtime does not execute model tool calls; capabilities now say so. The sandboxed `SandboxRunner` + workflow gates exist for a future loop to drive. |
| Sandbox (`sandbox.py`) | WORKING WITH LIMITATIONS | argv allowlist, workspace confinement incl. `--flag=<path>` and `..`, env scrubbing, redaction incl. audit-log argv, timeouts, child rlimits. Opt-in bwrap wrapping built (no bwrap on this device; fallback recorded honestly). `python3 -c` under policy is arbitrary in-workspace code — the allowlist is not an OS sandbox. |
| Verification levels (`verification.py`) | VERIFIED | Collection ≠ execution enforced in code/tests; unchanged this session. |
| Knowledge store (`knowledge.py`) | VERIFIED | SQLite hybrid lexical/vector, provenance/dedup/TTL — existing tests pass. |
| Voice profiles (6× Qwen3-TTS VoiceDesign) | PARTIAL | Profiles registered (existing commit); **no audio synthesis executed** this session — accent quality claims remain unverified by design (`accent_guaranteed=False`). Piper baseline unchanged. |
| AndroidHarness plugin (9 tools) | VERIFIED | `python3 -m unittest test_server`: 13 tests OK on-device. Read-only honesty contract preserved; no new tools added (none had real implementations ready). |
| Android shell | VERIFIED (emulator) / PARTIAL (real hardware) | `minSdk = 29` — Android 8/9 explicitly unsupported. Shell builds are CI-verified (JDK 17 / SDK 35); API 35/x86_64 emulator install, launch, permissions, adb reverse and backend lifecycle were verified locally. Real attached-device acceptance remains separate infrastructure evidence. |
| Remote Linux delegation / pairing | NOT IMPLEMENTED | No pairing, remote task assignment, or authenticated transport exists; localhost-only service is the current boundary. Documented here rather than implied. |
| Self-improvement promotion | WORKING WITH LIMITATIONS | Existing policy-gated propose/apply/test flow untouched this session; audit-log redaction hardening applies to the shared sandbox runner. |

## Defects repaired this session

1. **Runtime chat had no provider fallback** — a configured-but-down remote
   provider failed the whole turn. Now falls back to local rule-based with a
   classified `failed_fallback` decision record.
2. **Provider capability inflation** — `openai-compatible` advertised
   streaming + tool-calling that Mordecai never uses. Corrected to `False`.
3. **Malformed provider payloads crashed with `KeyError`** — now classified
   `malformed-response` errors.
4. **Sandbox audit log persisted raw argv** (secrets in arguments) — redacted.
5. **`--flag=<path>` confinement bypass** — path probes unwrapped before the
   workspace check; bare `..` also checked.
6. **Corrupt repo-index cache crashed indexing** (`TypeError` on malformed
   records) — now skipped and re-parsed; power-loss mid-save on older phones
   degrades to a re-index.
7. **Symlinked directories could escape the indexed root** — refused.
8. **Workflow tasks were memory-only** — process death lost plans/evidence;
   checkpoint persistence + resume semantics added.
9. **Catalogue count drift (208 vs 207)** — reconciled to the executed count.

## Blockers (environment, not code)

- **On-device full-suite execution**: this phone's Python 3.14 (Android
  platform) has no installable `pydantic-core` (no Android wheels; source
  build fails at link time). Stdlib-only suites (engineering, plugin,
  docs-sync) run on-device; FastAPI/pydantic-dependent tests run in CI
  (Ubuntu/Windows, Python 3.12). Recorded as BLOCKED-locally, not passed.
- **Real provider endpoints / local inference**: no credentials, no local
  model server or weights in this environment. Localhost-stub evidence only.
- **Physical-device Android verification**: install/launch not exercised
  this session; CI build + manifest inspection only.
- **Voice synthesis**: no TTS engine/models available on-device here.

## Recommended implementation order (next)

1. Agent tool-calling loop driven by `workflow` + `SandboxRunner`
   (makes the capability flags truthful upgrades, not downgrades).
2. Tree-sitter-backed extraction behind the existing probe (when a
   lightweight wheel/binary is viable on Android), LSP/SCIP later.
3. Real-endpoint provider verification (Ollama/llama.cpp on a host,
   one free-tier hosted provider) recorded with latency evidence.
4. Bubblewrap execution test on a Linux host where bwrap exists.
5. Authenticated remote-delegation design + implementation (pairing,
   scopes, checkpoint sync) — still NOT IMPLEMENTED above.
6. Qwen3-TTS sample generation on server-class hardware; accent judged
   from audio, never from the prompt text.
