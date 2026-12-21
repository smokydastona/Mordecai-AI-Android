# Mordecai Engineering Plugin — Master Implementation Checklist

**Plugin:** `mordecai-plugin` (Mordecai Engineering)  
**Branch:** `main`  
**Baseline HEAD:** `9cf175fdd3cd0401fa29c99286a83efc86716917`  
**Status:** Phase 0 audit complete; Phase 1 pending

Each phase is executed, tested, committed, pushed, and remotely verified before the next begins. A phase is `phase_complete` only after the remote commit is verified.

## Phase 0 — Fresh repository & plugin audit

- [x] Fetch remote, inspect HEAD, branch, working tree, staged/unstaged/untracked
- [x] Inspect every file under `mordecai-plugin/` (manifest, MCP server, tests, schemas, dispatch, skills, instructions, changelog, lifecycle policy, release metadata, upstream compatibility, README)
- [x] Tool-by-tool inventory: handler exists, callable, schema correct, input validation, correct backend call, authorization, confirmation, truthful result, tests, standalone operation
- [x] Personality audit (profiles, prompt composition, modes, voice, TTS, avatar, settings persistence)
- [x] Home automation audit (HA + Hue providers, allowlists, confirmation, response handling, voice integration)
- [x] ChatGPT compatibility audit (stdio transport, initialization, discovery, auth, schemas, remote worker)
- [x] Write `docs/plugin/IMPLEMENTATION_AUDIT.md` (actual source, not historical descriptions)
- [x] Write `docs/plugin/MASTER_IMPLEMENTATION_CHECKLIST.md`
- [x] Write `docs/plugin/ARCHITECTURE.md`
- [x] Write `docs/plugin/GAP_ANALYSIS.md`
- [x] Write `docs/plugin/PROGRESS.md`
- [ ] Run phase tests + regression tests + formatting/lint/type checks
- [ ] Inspect complete diff, git status, secrets, unrelated changes
- [ ] Update PROGRESS.md, commit, push to origin/main, verify remote commit
- [ ] State: `remote_verified` -> `phase_complete`

## Phase 1 — Plugin identity, manifest, documentation reconciliation

- [ ] Validate `plugin.json` (name, version, description, instructions, skills, MCP config, referenced file existence)
- [ ] Correct description to drop unsubstantiated CLI/remote-transport claims
- [ ] Update `release-metadata.json` `sourceRevision` to `9cf175f...`
- [ ] Update `upstream-compatibility.json` `pinnedRevision` to `9cf175f...`
- [ ] Keep acceptanceStatus BLOCKED until live evidence
- [ ] Rewrite README: actual capability categories, real tool inventory, backend deps, local execution, external tools, authorization, AndroidHarness + generic MCP + ChatGPT integration, personality, home automation, known limitations
- [ ] Retain diagnostics skill as specialist module
- [ ] Phase tests + regression + lint + type checks
- [ ] Commit + push + remote verify

## Phase 2 — MCP server modernization

- [ ] Shared transport-independent MCP server implementation
- [ ] One authoritative tool registry (canonical name, aliases, description, schema, handler, permissions, risk, approval, read/write, host compatibility, result contract)
- [ ] Tool annotations (read-only / destructive / idempotent / network-facing); never mark mutating as read-only
- [ ] Naming consistency: canonical `mordecai_*` names + backward-compatible aliases for unprefixed `device_*` names; document deprecated names; test old clients
- [ ] Result contract: verified/blocked/error/partial/approval_required/not_run; includes tool name, status, summary, timestamp, evidence, issues, task id
- [ ] Never report success based solely on HTTP 200
- [ ] MCP server instructions (capabilities, tool selection, security, approval, long-running behavior, verification, failure reporting)
- [ ] Phase tests + regression + lint + type checks
- [ ] Commit + push + remote verify

## Phase 3 — ChatGPT remote MCP compatibility

- [ ] Keep MCP stdio transport
- [ ] Add MCP Streamable HTTP transport (`/mcp`), official protocol contracts
- [ ] Share registry, handlers, schemas, authorization, permissions, result contracts, task persistence, audit logging between transports
- [ ] MCP initialization, session handling, tool listing, tool calls, notifications, headers, JSON-RPC errors, graceful termination
- [ ] Bounded request/response sizes, timeouts, concurrent requests, cancellation
- [ ] Authentication: OAuth 2.0/OIDC where practical; bearer token for private deployments; short-lived credentials, scoped permissions, rotation, revocation, per-user identity, audit trails
- [ ] Never embed HA/GitHub/provider/admin secrets in manifest; never return secrets in tool output
- [ ] Remote HTTPS deployment and private local deployment (secure tunnel) documented
- [ ] No claim that local stdio is directly accessible to ChatGPT web
- [ ] ChatGPT-specific tool descriptions (when to call, required args, state change, confirmation, result meaning, failure guidance)
- [ ] Read-only tools separated from write/execution tools; high-risk disabled until enabled+authorized
- [ ] Validate 15 ChatGPT engineering use cases
- [ ] Write `docs/plugin/CHATGPT_INTEGRATION.md`
- [ ] Phase tests + regression + lint + type checks
- [ ] Commit + push + remote verify

## Phase 4 — Personality engine upgrade + configurable profanity

- [ ] Preserve `mordecai` and `morticia` independent profiles (no merge, no removal)
- [ ] Personality configuration model: Character, Sass, Sarcasm, Humour, Warmth, Directness, Formality, Profanity, Profanity intensity, Catchphrase frequency, Response length, Task seriousness, Voice expressiveness
- [ ] Documented, validated, versioned, backward-compatible config schema
- [ ] Persist per user/profile; avoid global shared settings where profiles differ
- [ ] Preserve modes Formal/Soft/Efficient/Diagnostic; add Casual, Smartass, Professional, Home Assistant, Coding, Serious, Quiet, Custom
- [ ] Personality presets: Classic Mordecai, Full Smartass, Friendly Neighbour, Professional, Morticia Unfiltered, Silent Operator (editable, not hard-coded identities)
- [ ] Configurable profanity vocabulary: enable/disable global, per-word toggle, per-phrase toggle, add custom, remove custom, edit, categories, intensity, import/export, reset
- [ ] Global disable overrides every individual setting; intensity must not override an explicit disabled term
- [ ] Per-character vocabulary settings; persist across conversations/restarts
- [ ] Effective vocabulary delivered to the model; inspectable/editable via authorized plugin tools
- [ ] Safe bounded text validation; never corrupt code, identifiers, logs, paths, quoted source
- [ ] Profanity controls conversational language only; never tool args, code, file contents, shell commands, logs, user input, technical quotations
- [ ] Personality tools: `mordecai_personality_get`, `list_profiles`, `update`, `set_mode`, `get_vocabulary`, `update_vocabulary`, `add_term`, `remove_term`, `reset`
- [ ] Personality change must not grant additional tool permissions
- [ ] Prompt composition: core identity + character + mode + configured values + vocabulary + context + task seriousness + security policies; no contradictory personas; personality never overrides security
- [ ] Apply consistently across text chat, voice chat, HA responses, general conversation, coding, task summaries
- [ ] Phase tests + regression + lint + type checks
- [ ] Commit + push + remote verify

## Phase 5 — Context-aware sass and task execution

- [ ] Routine low-risk actions: brief humorous response allowed (execute first, verify, then respond)
- [ ] Never claim success before the operation succeeds
- [ ] Failed actions: personality must not conceal failure; failure + next step clear
- [ ] Reduce/disable sass for emergencies, security incidents, data loss, device recovery, destructive ops, financial, medical/safety, serious personal, failed builds/critical incidents
- [ ] User commands: "Be serious", "Stop swearing", "Less attitude", "Turn the sass up", "Professional personality", "No jokes while coding" — applied immediately when authorized
- [ ] Response policy priority: task completion > truthfulness > safety > clarity > personality
- [ ] Phase tests + regression + lint + type checks
- [ ] Commit + push + remote verify

## Phase 6 — Home automation personality integration

- [ ] Preserve HA + Hue integrations (entity list, scene list, light toggle, scene activation, allowlists, confirmation, policy-gated network)
- [ ] Natural-language command interpretation ("turn the kitchen lights on", "make it movie time", "are any lights still on")
- [ ] Resolve NL references against allowlisted entities; ambiguous -> one concise clarification
- [ ] Never assume entity authorized because it exists in HA
- [ ] Personality response after verified action reflects actual result
- [ ] Integrate with existing wake-word/voice-session architecture; no second voice engine
- [ ] Short natural spoken responses; respect disabled profanity / professional/quiet mode
- [ ] Distinguish supported vs unsupported entity types/services/integrations
- [ ] Phase tests + regression + lint + type checks
- [ ] Commit + push + remote verify

## Phase 7 — Coding and engineering capability upgrade

- [ ] Reuse `src/mordecai/engineering/` services (coding agent, task registry, tool registry, repo indexing, context engine, patch engine, sandbox, verification, snapshots, specialist orchestration, workers)
- [ ] Repository intelligence: summary, file search, symbol lookup, dependency analysis, test discovery, context, change impact, blast radius
- [ ] Source engineering: read, multi-file changes, create, modify, rename, delete with approval, patch preview/apply, format, lint, static analysis, build, test, independent verification, rollback
- [ ] Protect uncommitted user changes
- [ ] Project detection: Android Gradle, Kotlin, Java, Flutter, Dart, Python, JS, TS, Rust, Go, C/C++, CMake, Ninja, mixed-language
- [ ] Engineering workflow: understand -> inspect -> context -> plan -> approve -> change -> review diff -> tests -> regression -> verify -> evidence -> report
- [ ] Git: status, branches, history, diff, commit, push, recovery; authorization for mutations; no force-push by default; never silently discard changes
- [ ] Phase tests + regression + lint + type checks
- [ ] Commit + push + remote verify

## Phase 8 — APK engineering

- [ ] Reuse `src/mordecai/apktool_service.py` and existing APK modules
- [ ] APK inspection, SHA-256, package metadata, manifest, permissions, DEX, native libs/ABI, resources, signing cert
- [ ] APK decoding, Smali analysis, resource modification, manifest modification, rebuilding, alignment, signing, signature verification
- [ ] Runtime install on authorized devices, crash/log inspection
- [ ] Detect optional tooling: Apktool, JADX, AAPT2, smali, baksmali, apksigner, zipalign
- [ ] Never claim original source recovery from decompiled APK; preserve original; keep modified APKs separate; never expose private signing keys
- [ ] Authorization for install and disruptive ops
- [ ] Phase tests + regression + lint + type checks
- [ ] Commit + push + remote verify

## Phase 9 — Providers and model orchestration

- [ ] Preserve free-only policy, provider registry, native Gemini adapter, discovery, capability metadata, quota, failover, credential protections, network security, multi-model review, resource-fit
- [ ] Distinguish registered vs configured vs reachable vs healthy vs tested vs capable
- [ ] No mandatory paid provider/API; local/free-compatible models usable
- [ ] Model routing by task type, capabilities, context window, tool support, hardware, health, quota, policy, cost
- [ ] Personality provider-independent; same config across compatible models
- [ ] Phase tests + regression + lint + type checks
- [ ] Commit + push + remote verify

## Phase 10 — Specialists and distributed workers

- [ ] Preserve/improve: architect, repo analyst, developer, debugger, tester, security reviewer, performance engineer, Android engineer, APK engineer, provider specialist, release engineer, independent verifier, coordinator
- [ ] Each specialist: responsibilities, tools, scoped permissions, context, expected outputs, verification
- [ ] Preserve worker pairing/revocation; improve scheduling by capabilities/resources
- [ ] Plugin functional without connected workers
- [ ] No worker gains more permission than its task
- [ ] Phase tests + regression + lint + type checks
- [ ] Commit + push + remote verify

## Phase 11 — Security and authorization

- [ ] Central enforcement at service boundary (not personality prompts, skill instructions, model promises, host descriptions, caller booleans)
- [ ] Risk classifications: read-only, low-risk mutation, high-risk mutation, destructive, remote execution, device, home automation
- [ ] Explicit approval for appropriate state-changing actions
- [ ] Remote MCP: auth, TLS, scoped authorization, rate limits, size limits, session isolation, secret redaction, audit records, revocation, safe shutdown
- [ ] Prompt-injection protection in repo files, webpages, device logs, tool output
- [ ] Preserve HA allowlists; model cannot expand its own authority; personality cannot pressure user into dangerous approval
- [ ] Preserve stop switch, sandbox, protected paths, patch validation, rollback, network allowlists, worker auth, device approvals
- [ ] Phase tests + regression + lint + type checks
- [ ] Commit + push + remote verify

## Phase 12 — Full testing and cross-host validation

- [ ] Plugin validation: manifest, identity, release metadata, lifecycle, skill discovery, MCP startup, tool registry, all 103 baseline tools, new tools, aliases, invalid inputs, authorization, approval, error handling
- [ ] ChatGPT MCP validation: Streamable HTTP startup, init, tool listing, tool calls, auth, unauthorized calls, sessions, concurrency, long-running, errors, annotations, read/write
- [ ] MCP Inspector + actual ChatGPT connection testing where available
- [ ] Personality tests: both profiles, every mode, independent settings, sass, humour, profanity disabled/enabled, per-word disable/enable, custom phrases, deletion, profile switching, persistence, isolation, serious-context suppression, voice consistency
- [ ] Vocabulary never modifies code/tool args/technical data
- [ ] Home automation tests (mocks/safe env): entity/scene list, toggle, activate, unauthorized entities, missing confirmation, failed backend, ambiguous names, verified state, personality after success/failure, profanity disabled, serious mode
- [ ] Coding tests end-to-end: analysis, context, editing, patch preview/apply, build, test, verify, diff, rollback, git auth
- [ ] Security tests: auth bypass, permission escalation, prompt injection, SSRF, path traversal, symlink escape, secret leakage, malformed MCP, archive traversal, command injection, unauthorized HA/device ops, worker revocation, stop-switch
- [ ] Evidence per test: command, environment, version, timestamp, exit code, result, logs, artifacts, limitations
- [ ] Never mark blocked/skipped tests as passed
- [ ] Phase tests + regression + lint + type checks
- [ ] Commit + push + remote verify

## Phase 13 — Documentation and release

- [ ] Update README.md, instructions.md, CHANGELOG.md
- [ ] Update docs/plugin: IMPLEMENTATION_AUDIT.md, MASTER_IMPLEMENTATION_CHECKLIST.md, ARCHITECTURE.md, GAP_ANALYSIS.md, PROGRESS.md, CHATGPT_INTEGRATION.md, PERSONALITY_ENGINE.md, PROFANITY_CONFIGURATION.md, HOME_ASSISTANT_PERSONALITY.md, CODING_CAPABILITIES.md, APK_ENGINEERING.md, SECURITY.md, PERMISSIONS.md, TROUBLESHOOTING.md, FINAL_ACCEPTANCE_REPORT.md
- [ ] No fabricated claims (ChatGPT acceptance without evidence, complete personality without persistence/tests, HA beyond actual tools, complete APK engineering when only decode/rebuild, model inference from registration)
- [ ] Phase tests + regression + lint + type checks
- [ ] Commit + push + remote verify
- [ ] Write FINAL_ACCEPTANCE_REPORT.md with classifications (IMPLEMENTED_AND_TESTED / IMPLEMENTED_NOT_FULLY_TESTED / PARTIALLY_IMPLEMENTED / BLOCKED / NOT_IMPLEMENTED)
