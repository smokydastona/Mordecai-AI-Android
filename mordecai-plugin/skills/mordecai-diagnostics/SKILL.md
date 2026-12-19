---
name: mordecai-diagnostics
description: Operate and diagnose the Mordecai AI runtime (health, config, provider routing, live API surface, policy, logs, repo/test state, Android device/APK state, engineering tasks, diffs, verification, and provider probes) using the mordecai-engineering MCP tools. Retained as a specialist module of the mordecai-engineering plugin. All mutations require Mordecai backend authorization; remote-worker tools fail closed until pairing exists.
---

# Mordecai Diagnostics (AndroidHarness plugin)

This skill drives the `mordecai-engineering` MCP server (bundled with the
`mordecai-engineering` plugin). It is a **diagnostics and development
integration, not a chat connector**: none of these tools send chat prompts or
execute tools inside Mordecai. They inspect.

## The honesty contract (non-negotiable)

Every tool returns an envelope: `status` ∈ {`verified`, `blocked`, `error`},
plus `evidence` (verbatim data), `summary`, and `issues`.

- `verified` — the check actually ran and produced the documented evidence
  (HTTP 200 with expected shape, subprocess exit 0, bytes read). Quote the
  evidence when you report it.
- `blocked` — the check **could not run** (backend unreachable at the base
  URL, repo not found, binary missing). Blocked is **not** a pass and **not**
  necessarily a failure of Mordecai — it usually means the target isn't up
  or isn't reachable from this environment. Say exactly that.
- `error` — the check ran and the result was unexpected. Report the payload.
- **Never upgrade a status.** If a tool says `blocked`, your report says
  "not verified (blocked: <reason>)". Never paraphrase blocked into healthy.
- **Registration ≠ execution.** Provider/model/engine listings
  (`mordecai_providers`) report what the backend *registers*. They do not
  prove inference, synthesis, or transcription works. Only an executed
  request proves execution, and this plugin deliberately performs none
  (except the explicit policy probe below).
- Secrets: config/log payloads are redacted by key name server-side. If you
  ever see a credential value in evidence, stop and warn — do not repeat it.

## Tools and when to use them

| Tool | What it really checks | Verified means |
|------|------------------------|----------------|
| `mordecai_health` | `GET /health` | HTTP 200 and `status=="ok"` from the live backend |
| `mordecai_config` | `GET /api/status`, `GET /api/runtime/capabilities` | Both 200; payload returned (secret keys redacted) |
| `mordecai_providers` | `GET /api/runtime/provider-health`, `/api/runtime/provider-registry`, `/api/local-models`, `/api/voice/engines` | Snapshots retrieved verbatim — registration only, see contract |
| `mordecai_api_surface` | `GET /openapi.json` | Live OpenAPI enumerated; every operation listed is actually served |
| `mordecai_policy` | `GET /api/policy/audits` (+ optional live probe) | Audit trail read. With `probe=true`: a real `POST /api/fetch` to `http://127.0.0.1:9/...` that the live SSRF policy must **deny** — `denied_as_expected` is the pass; `ALLOWED_LOOPBACK` is a critical finding |
| `mordecai_logs` | `GET /api/events`, `/api/proxy/logs`, `/api/runtime/latency` | Recent entries retrieved verbatim with counts |
| `mordecai_repo_tests` | Local checkout: git HEAD/branch/dirty, `compileall` over CI dirs, `pytest --collect-only`, optional `test_docs_sync.py` execution | Compile clean **and** collection succeeded **in this Python**. Collection failure (e.g. no pydantic on Android harness Python) is reported with tail evidence and is *not* a test failure |
| `mordecai_device` | This device: `getprop` release/sdk/abi/model, `/proc/meminfo`, `pm list packages` for `ai.mordecai.shell` + `com.termux`, debug-APK search + `aapt2 dump badging` if an APK exists | Inventory collected with per-sub-check evidence (absence reported, not hidden) |
| `mordecai_repair_plan` | Re-runs the decisive checks itself, then maps **observed** findings to actions | Each recommendation cites its finding; unmeasured areas are listed under `insufficient_evidence`, never guessed |

Configuration: `MORDECAI_BASE_URL` (default `http://127.0.0.1:8000`),
`MORDECAI_REPO_DIR` (auto-detected: env → cwd → cwd/mordecai → known
harness workspace). `base_url` is not accepted as a tool argument. `MORDECAI_PAIRED_HTTPS_HOSTS` may explicitly allow exact HTTPS hosts. `repo_dir` remains an optional local repository control.

## Standard diagnostic flow

1. `mordecai_health` first. If `blocked`, everything backend-shaped will be
   blocked too — say the backend isn't reachable from here and stop claiming
   anything about runtime state. (Common cause: backend runs in
   Termux/proot on the phone, this tool runs elsewhere.)
2. `mordecai_config` + `mordecai_providers` + `mordecai_api_surface` for the
   static picture. Compare the live OpenAPI surface against what a feature
   *needs* — if the operation isn't in the live surface, the feature does
   not exist at runtime, whatever the source tree contains.
3. `mordecai_policy` (with `probe=true` when runtime enforcement is the
   question) and `mordecai_logs` for behaviour evidence.
4. `mordecai_repo_tests` + `mordecai_device` for development state.
5. `mordecai_repair_plan` last — it re-checks and produces the action list.
   Present its recommendations with their findings; present
   `insufficient_evidence` as open questions, not as implied passes.

## Reporting format

For each area report exactly one of:

- **VERIFIED** — tool status `verified`; cite the decisive evidence field.
- **WORKING WITH LIMITATIONS** — verified, but evidence shows a limitation
  (e.g. provider registered with no model installed).
- **PARTIAL** — some endpoints/sub-checks verified, others blocked/error.
- **BLOCKED** — tool status `blocked`; give the concrete blocker.
- **NOT IMPLEMENTED** — the live API surface (OpenAPI) contains no such
  operation, or the tool reports the capability absent. Distinguish this
  from BLOCKED: not-implemented is a finding about Mordecai; blocked is a
  finding about reachability.

## Fixes

This plugin is read-only by design. When evidence points at a defect:

1. Reproduce with the specific tool again after the change.
2. Register the defect (Mordecai repo: `docs/HARNESS_DEFECT_REGISTER.md`)
   with severity, evidence, reproduction, repair, and test.
3. Never weaken a policy/test to make a diagnostic turn green; fix the
   underlying cause and let the tool re-verify.
