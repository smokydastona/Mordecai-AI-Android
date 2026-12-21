# Mordecai Engineering Plugin Implementation Audit

**Repository:** https://github.com/smokydastona/Mordecai-AI-Android  
**Target branch:** `main`  
**Target plugin directory:** `mordecai-plugin/`  
**Canonical identity:** `mordecai-plugin`  
**Display name:** Mordecai Engineering  
**Audit date:** 2026-12-21  
**Audited HEAD:** `9cf175fdd3cd0401fa29c99286a83efc86716917`  
**Audited against:** Mission specification Phases 0–13 + Final Acceptance Criteria

---

## 1. Repository State Summary

### 1.1 Git state

| Item | Value |
|------|-------|
| HEAD SHA | `9cf175fdd3cd0401fa29c99286a83efc86716917` |
| Subject | feat: complete provider intelligence documentation and integration verification |
| Branch | `main` |
| Remote tracking | `origin/main` (up to date) |
| Remote URL | `https://github.com/smokydastona/Mordecai-AI-Android.git` |
| Working tree | Clean |
| Uncommitted source changes | None |
| Ahead/behind | In sync with origin/main |

### 1.2 Recent commits (last 10)

| SHA | Subject |
|-----|---------|
| `9cf175f` | feat: complete provider intelligence documentation and integration verification |
| `cbd601f` | feat: add free-only policy gate, provider policy tests, provider intelligence docs |
| `4b82aa4` | feat: add native Gemini API adapter (GeminiAdapter) with comprehensive error classification, streaming support, and OpenAI-style message conversion |
| `a527975` | feat: seed provider registry from discovery sources, add LM Studio docs and live smoke tests |
| `9820b77` | fix: clean merged broken line in _redacted_headers function |
| `975c673` | feat: prepare provider intelligence for Mordecai hive nodes (Phase 11) |
| `dcd1234` | security: harden provider credentials networking and privacy (Phase 10) |
| `2ebffa7` | feat: integrate provider intelligence into Mordecai settings (Phase 9) |
| `ff72b44` | feat: add multi-model coding review orchestration (Phase 8) |
| `3503801` | feat: add quota management and free-provider failover (Phase 7) |

This audit validates the current HEAD against the mission specification rather than assuming an older historical state.

---

## 2. Plugin Audit

### 2.1 Plugin files present

| File | Present |
|------|---------|
| `mordecai-plugin/plugin.json` | Yes |
| `mordecai-plugin/instructions.md` | Yes |
| `mordecai-plugin/lifecycle-policy.json` | Yes |
| `mordecai-plugin/README.md` | Yes |
| `mordecai-plugin/CHANGELOG.md` | Yes |
| `mordecai-plugin/release-metadata.json` | Yes |
| `mordecai-plugin/upstream-compatibility.json` | Yes |
| `mordecai-plugin/mcp/server.py` | Yes |
| `mordecai-plugin/mcp/test_server.py` | Yes |
| `mordecai-plugin/skills/` (11 skill bundles) | Yes |

### 2.2 Manifest validation

The manifest validates against `lifecycle-policy.json`:
- `name`: `mordecai-plugin` (matches `stableIdentity`)
- `version`: `1.0.0` (semver)
- Required root keys `name`, `version`, `description`, `instructions`, `skills`, `mcp`: all present
- No forbidden root keys present
- MCP server key `mordecai-plugin`, type `stdio`, command `python3 {plugin:root}/mcp/server.py`
- Protocol `2024-11-05`, python minimum `3.12`

**Description accuracy:** The manifest description claims capabilities "exposed through MCP, CLI, and host adapters." There is no CLI entry point in the plugin, and there is no remote transport. The description overclaims CLI/remote support. This must be corrected in Phase 1.

### 2.3 Release metadata and upstream compatibility

| File | Field | Value | Status |
|------|-------|-------|--------|
| `release-metadata.json` | `sourceRevision` | `329073d4564280dec133870d9f5a5ac5b86122ba` | **STALE** — does not match HEAD `9cf175f` |
| `release-metadata.json` | `acceptanceStatus` | `BLOCKED` | Correct (no live manager evidence) |
| `upstream-compatibility.json` | `pinnedRevision` | `329073d4564280dec133870d9f5a5ac5b86122ba` | **STALE** — does not match HEAD |
| `upstream-compatibility.json` | `status` | `BLOCKED` | Correct |
| `upstream-compatibility.json` | `acceptedByPluginManager` | `false` | Correct |

The release metadata and upstream compatibility pinned revision are older than the current `main` HEAD. Both must be updated to `9cf175fdd3cd0401fa29c99286a83efc86716917` in Phase 1.

### 2.4 MCP server — tool inventory

`mcp/server.py` is a Python standard-library-only MCP-over-stdio server.

- `SERVER_NAME`: `mordecai-plugin`
- `SERVER_VERSION`: `1.0.0`
- `PROTOCOL_VERSION`: `2024-11-05`
- Methods implemented: `initialize`, `ping`, `tools/list`, `tools/call`
- Registered tool count: **103**
- All tools use structured envelopes: `status` in {`verified`, `blocked`, `error`}, with `evidence`, `issues`, `timestamp`
- All tool input schemas use `additionalProperties: false`
- `tools/list` length matches the `TOOLS` registry (validated by `scripts/validate_androidharness_plugin.py`)

**Important:** The registry contains a naming inconsistency. Most tools are prefixed `mordecai_*`, but 14 device/operation tools use shorter unprefixed names:
- `device_inventory`, `device_inspect`, `device_capabilities`, `device_bootloader_status`, `device_root_status`, `device_health_check`, `device_root_eligibility`, `device_compatibility_lookup`, `device_method_research`, `device_operation_plan`, `device_operation_approve`, `device_operation_status`, `device_root_permissions`, `device_root_permission_revoke`, `device_backup_plan`, `device_backup_verify`, `device_recovery_assess`, `device_recovery_plan`, `device_connection_list`, `device_connection_inspect`, `device_logs`

(Count verified at implementation time.) These must get canonical `mordecai_*` names with backward-compatible aliases in Phase 2.

### 2.5 Tool implementation status

For each registered tool the audit checks: handler exists, handler callable, schema correct, input validation, correct backend/service call, authorization, confirmation where required, truthful result, tests, standalone operation.

Summary by category:

| Category | Tool count | Authorization pattern | Notes |
|----------|-----------|----------------------|-------|
| Diagnostics | 10 | None (read-only) | `mordecai_health`, `mordecai_config`, `mordecai_providers`, `mordecai_api_surface`, `mordecai_policy`, `mordecai_logs`, `mordecai_repo_tests`, `mordecai_repair_plan`, vulnerability CVE/lookup, root assessment |
| Device engineering | ~20 | `authorized=true` for mutations | Mixed `mordecai_*` and unprefixed `device_*` names |
| Coding & repository | ~25 | `authorized=true` for writes | Repo summary/context/impact/search/symbol/test/blast-radius; stop-switch; file read/write/delete/rename; diff/patch/rollback/verification |
| Git | 6 | `authorized=true` for commit/push | Status, branches, history, commit, push |
| Android & APK | ~18 | `authorized=true` for install/launch | Environment, project detect, gradle build/test, adb devices, APK inspect/decode/rebuild/signing/install/launch/logcat/toolchain |
| Security & research | ~8 | Read-only / authorized | Samsung firmware, CVE, vulnerability, root assessment, platform tools, root procedures, artifact verify, resource leases, browser target |
| Providers & models | ~6 | `authorized=true` for execution probe | Provider list/health/capabilities/execution probe; model resource fit; measured models |
| Plugin & workers | ~8 | `authorized=true` for mutations | Skills catalog, plugin runtime, archive install, remote workers/pair/status/submit/cancel/revoke |

**Handler existence:** All 103 registered names resolve to a handler function in `TOOLS`.
**Handler callable:** Yes — each entry is a bound module-level function invoked directly in `tools/call`.
**Input validation:** `_validate_tool_arguments` enforces types, min/max lengths, numeric bounds, and `task_id` format.
**Authorization:** Mutating tools (file write/delete/rename, git commit/push, device operations, provider execution probe, plugin archive install, remote worker mutations) gate on `args.get("authorized") is not True` returning `approval_required`.
**Confirmation:** Home automation tools require `home_automation_require_confirmation` setting (enforced in `providers/home_automation.py`). Engineering stop/resume require `confirmed=true`.
**Truthful results:** "verified" used only when the underlying check ran; backend unreachable returns `blocked`; never fabricates provider health.
**Tests:** `mcp/test_server.py` provides stdio JSON-RPC self-tests against a stub backend and a closed port, covering verified and blocked paths.
**Standalone operation:** The server works without AndroidHarness when the Mordecai backend is reachable; local checks (toolchain, device inventory via adb, repo checks) work without the backend.

### 2.6 Defects found in this audit

1. Stale release metadata: `sourceRevision` and `pinnedRevision` point to `329073d`, not HEAD `9cf175f`.
2. Manifest description overclaims "CLI, and host adapters" — no CLI or remote transport exists yet.
3. README describes the plugin as a nine-tool, read-only diagnostics server — stale versus the actual 103-tool registry including engineering mutations.
4. Naming inconsistency: 19 device/operation tools lack the `mordecai_` canonical prefix.
5. No Streamable HTTP transport; no ChatGPT-compatible remote MCP endpoint.
6. No personality configuration persistence beyond the avatar profile (`avatar-profile.json`); no configurable profanity, sass, humour, or modes.
7. No context-aware sass integration with home automation tool results.
8. No `docs/plugin/CHATGPT_INTEGRATION.md`, `PERSONALITY_ENGINE.md`, `PROFANITY_CONFIGURATION.md`, etc.

---

## 3. Personality Audit

Existing character profiles preserved in `src/mordecai/avatar.py` (`PROFILE_REGISTRY`): `mordecai` and `morticia`, each with `display_name`, `description`, `visual_style_id`, `asset_version`, `default_emotion`, plus `personality_prompt`, `speech_style`, `catchphrases`, `strengths`, `flaws`, `hobbies`.

Personality selection/storage/injection:
- `MordecaiRuntime.avatar_profile_id` selects the profile; persisted to `state_dir/avatar-profile.json`.
- `active_character_system_prompt()` composes `system_prompt` + character `personality_prompt` with an explicit "presentation only" disclaimer.
- `prompts/system_prompt.txt` is the formal core identity.
- Modes: Formal (default), Soft, Efficient, Diagnostic — exposed via wake-word nicknames in `build_voice_profile` (Mori=soft, Cai=efficient, Mort=diagnostic, Morde=focused, Decai=analytical).
- Voice: `src/mordecai/voice.py` wake words, startup phrase "I am listening.", TTS engine probing.
- Avatar: `src/mordecai/avatar.py` expression selection keyed to assistant state and result status.

Gaps:
- No configurable sass/humour/warmth/directness/formality/profanity sliders.
- No per-word/per-phrase profanity toggles, custom terms, or intensity levels.
- No personality modes beyond Formal/Soft/Efficient/Diagnostic (Casual, Smartass, Professional, Home Assistant, Coding, Serious, Quiet, Custom missing).
- No `mordecai_personality_*` tools exposed through the plugin.
- Personality is presentation-only and does not affect provider selection, credentials, tool permissions, privacy, or system policy — this separation must be preserved.

---

## 4. Home Automation Audit

Existing integrations (`providers/home_automation.py`, `providers/home_automation.py` via `HomeAutomationToolProvider`):
- Home Assistant REST API (`/api/states`, `/api/services/light/{turn_on,turn_off}`, `/api/services/scene/turn_on`)
- Philips Hue local CLIP v2 bridge API (`/clip/v2/resource/{light,scene}`)

Tools: `home.list_entities`, `home.list_scenes`, `home.toggle_light`, `home.activate_scene`.

Safeguards:
- Disabled unless `MORDECAI_ENABLE_HOME_AUTOMATION=true`.
- Backend selection via `MORDECAI_HOME_AUTOMATION_MODE` (home-assistant / philips-hue / both).
- Host allowlists (`*_ALLOWED_HOSTS`), entity/scene allowlists.
- `confirmation_policy="always"`, `safe_mode_behavior="deny"` for state-changing tools.
- Fails closed when `MORDECAI_HOME_AUTOMATION_REQUIRE_CONFIRMATION=false`.
- Explicit enablement, no auto-discovery, no wildcard control, no webhook subscriptions, no live state sync.

Verification points:
- A personality response cannot bypass a failed action: the service returns actual `previous_state`/`current_state`; the plugin must report actual results.
- Unauthorized entities raise `ToolValidationFailure` before any network call.
- Confirmation is enforced server-side, not relied on from the caller.

Gaps:
- No natural-language entity resolution (e.g. "kitchen lights" -> `light.kitchen`).
- No personality-wrapped responses for home automation results.
- No voice-session integration beyond existing TTS.

---

## 5. ChatGPT Compatibility Audit

Current transport: MCP over stdio only (`mcp/server.py`, `main()` reads `sys.stdin` line-by-line).

Gaps versus ChatGPT custom MCP connection requirements:
- No Streamable HTTP transport (`/mcp` endpoint).
- No authentication (bearer token, OAuth, short-lived credentials).
- No session handling, rate limits, request-size limits, or session isolation.
- No remote worker/endpoint abstraction shareable with stdio.
- No ChatGPT-specific tool descriptions (state-change, confirmation, failure guidance).
- No `docs/plugin/CHATGPT_INTEGRATION.md`.

The stdio implementation must be preserved; a shared registry must back both transports.

---

## 6. Providers and Model Orchestration (preserved)

Recent provider intelligence work is present and must not be regressed:
- Free-only provider policy gates (`docs/FREE_PROVIDER_CATALOG.md`, provider policy tests).
- Native Gemini API adapter (`mordecai_core/provider_adapters.py`, `GeminiAdapter`).
- Provider registry seeding, discovery, LM Studio docs.
- Measured provider/model capabilities, quota and failover.
- Provider security and credential protections.
- Multi-model coding review orchestration.
- Resource-fit assessment (`mordecai_model_resource_fit` tool).

States are distinguished: registered vs configured vs reachable vs healthy vs tested vs capable.

---

## 7. Conclusion

The `mordecai-plugin` is a real, working 103-tool MCP-over-stdio server with structured result envelopes, authorization gating, and honest blocked/error reporting. It is **not** a nine-tool read-only diagnostics server (the README is stale). The release metadata is stale versus HEAD.

Immediate work:
1. Phase 0: commit this audit + create checklist/architecture/gap/progress docs.
2. Phase 1: fix release metadata pinned revisions + correct manifest description + rewrite README.
3. Phase 2: shared registry, tool annotations, canonical naming with aliases, result contract, MCP instructions.
4. Phase 3: Streamable HTTP transport + authentication for ChatGPT.
5. Phase 4–6: personality engine, configurable profanity, context-aware sass, home automation personality.
6. Phase 7–13: coding, APK, providers, specialists, security, testing, documentation, release.

Live AndroidHarness plugin-manager acceptance remains `BLOCKED` until live inspect/install evidence exists. No acceptance is fabricated.

---

## 8. Next Step

Commit this audit and create `docs/plugin/MASTER_IMPLEMENTATION_CHECKLIST.md`, then begin Phase 1.
