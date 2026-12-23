# Mordecai Engineering — AndroidHarness Plugin

A universal engineering integration between **AndroidHarness** and
**Mordecai** (`ai.mordecai.shell` + FastAPI backend). It exposes the
host-independent Mordecai engineering core (repository intelligence,
coding operations, patch application, verification, APK engineering,
toolchain management, Android device lab, task management, specialist
orchestration) through MCP, CLI, and host adapters.

The read-only **diagnostics** capability is retained as a specialist
module: it gives the agent evidence-backed visibility into Mordecai so
defects can be found, reproduced, and repaired fast — without ever
dressing up an unrun check as a pass.

## What it exposes

An MCP server (`mcp/server.py`, Python standard library only — no
dependencies to install) with a registry-backed tool surface. The table below lists representative tools; `tools/list` is generated from the canonical registry and excludes disabled capabilities:

| Tool | Live source |
|------|-------------|
| `mordecai_health` | `GET /health` |
| `mordecai_config` | `GET /api/status`, `GET /api/runtime/capabilities` (secret-looking keys redacted) |
| `mordecai_providers` | `GET /api/runtime/provider-health`, `/api/runtime/provider-registry`, `/api/local-models`, `/api/voice/engines` |
| `mordecai_api_surface` | `GET /openapi.json` enumeration |
| `mordecai_policy` | `GET /api/policy/audits`; optional `probe=true` executes a real loopback `/api/fetch` that SSRF policy must deny |
| `mordecai_logs` | `GET /api/events`, `/api/proxy/logs`, `/api/runtime/latency` |
| `mordecai_repo_tests` | git state, `compileall`, `pytest --collect-only`, optional docs-sync test run (in the Mordecai checkout) |
| `mordecai_vulnerability_cve_lookup` | Read-only NVD CVE lookup; no exploitability or payload claim |
| `mordecai_vulnerability_assessment` | Exact-device advisory applicability; no exploitability claim |
| `mordecai_root_assessment` | Read-only root and recovery assessment |
| `mordecai_root_platform_tools` | Read-only adb/fastboot discovery; no mutation |
| `mordecai_root_procedures` | Registered procedure inventory; disabled procedures remain blocked |
| `mordecai_root_artifact_verify` | Verify staged artifact SHA-256; no flashing |
| `mordecai_apktool_method_context` | Bounded read-only Smali method text and invocation evidence |
| `mordecai_samsung_firmware_reference` | Read-only exact SM-X520/SM-G990B firmware catalog lookup; no exploit or mutation |
| `mordecai_device` | `getprop`, `/proc/meminfo`, `pm` presence of `ai.mordecai.shell`/`com.termux`, debug APK + `aapt2` badging |
| `mordecai_repair_plan` | Re-runs decisive checks; emits evidence-cited recommendations and an explicit *insufficient-evidence* list |
| `mordecai_repo_blast_radius` | Read-only reverse-dependency impact closure with heuristic confidence and `[cite:path:start-end]` edge provenance |
| `mordecai_engineering_stop_status` | Read-only global engineering stop-switch status |
| `mordecai_engineering_stop` | Mutating operator-confirmed global engineering stop; requires `confirmed=true` |
| `mordecai_engineering_resume` | Mutating operator-confirmed stop-switch clear; requires `confirmed=true` |

Plus the `mordecai-diagnostics` skill (`skills/mordecai-diagnostics/SKILL.md`)
teaching the agent the diagnostic flow and the reporting vocabulary
(VERIFIED / WORKING WITH LIMITATIONS / PARTIAL / BLOCKED / NOT IMPLEMENTED).
The skill is retained as a specialist module of the `mordecai-plugin`
plugin.

## Honesty contract

- Every result carries `status: verified | blocked | error` **and** the
  verbatim evidence behind it.
- `verified` is emitted only when the check ran and matched the documented
  expectation.
- `blocked` (backend unreachable, repo missing, binary absent) is never
  reported as success.
- Provider/model/engine registration is reported exactly as served and is
  **never** claimed as proof that inference/synthesis/transcription works.
- Mutating, device, package, remote-worker, and deployment tools require
  explicit authorization, scoped credentials, and where configured a separate
  approval record. Tools without real handlers are disabled and not advertised.

## Configuration

| Env var | Default | Meaning |
|---------|---------|---------|
| `MORDECAI_BASE_URL` | `http://127.0.0.1:8000` | Backend base URL |
| `MORDECAI_REPO_DIR` | auto-detect (cwd, `cwd/mordecai`, harness workspace) | Mordecai checkout for repo/device checks |
| `MORDECAI_ENGINEERING_API_TOKEN` | unset | Optional bearer token sent to mutating engineering/chat backend routes |

The `base_url` argument is not accepted. Configure `MORDECAI_BASE_URL` as loopback HTTP or add an exact host to `MORDECAI_PAIRED_HTTPS_HOSTS` for paired HTTPS. Coding, repository, provider, diff, and verification tools call Mordecai through the authenticated backend contract; remote-worker tools remain blocked until pairing exists.

## Lifecycle and Compatibility

The repository has a repository-owned lifecycle policy at `lifecycle-policy.json`.
`scripts/validate_androidharness_plugin.py` validates manifest semver/freshness,
MCP protocol and tool-schema/registry dispatch, Python runtime compatibility,
release metadata and explicit blocked/approval states. The dedicated
`.github/workflows/androidharness-plugin.yml` workflow runs it on a weekly schedule
and by manual dispatch, plus MCP and pytest coverage.

The pinned source and upstream compatibility record is
`upstream-compatibility.json`. It records `BLOCKED` until live AndroidHarness
plugin-manager inspect/install evidence exists. The compatibility script does
not install, update or mutate a plugin and never converts repository checks into
an upstream acceptance claim.

```bash
python scripts/validate_androidharness_plugin.py
python scripts/androidharness_plugin_compat.py --json
```

## Install (AndroidHarness)

Install from this source (owner/repo `smokydastona/Mordecai-AI-Android`,
plugin root = this directory) via the Plugins page / `app_plugins`
inspect→install flow, or point the MCP client at `mcp/server.py` directly
with `python3`.

## Self-test

```bash
cd mcp && python3 -m unittest test_server -v
```

The tests spawn the real server over stdio JSON-RPC against a stub
Mordecai backend and a closed port, proving both the `verified` paths
(including secret redaction and the policy-probe interpretation) and the
`blocked` paths.

## Layout

```
plugin.json                       plugin manifest (skills + MCP stdio server)
skills/mordecai-diagnostics/      SKILL.md — diagnostic workflow & honesty rules
mcp/server.py                     MCP diagnostics server (stdlib only)
mcp/test_server.py                stdio self-tests against a stub backend
```
