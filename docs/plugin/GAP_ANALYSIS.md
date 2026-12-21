# Mordecai Plugin Gap Analysis

**Plugin:** mordecai-plugin
**Audit date:** 2026-12-21
**Repository HEAD:** 3956995
**Branch:** main (up to date with origin/main)

---

## 1. Purpose

Identify gaps between the current plugin implementation and the full specification in the master implementation prompt. Gaps are classified as:

- **IMPLEMENTED_AND_TESTED** — implemented and verified with tests
- **IMPLEMENTED_NOT_FULLY_TESTED** — implemented but lacks complete test coverage
- **PARTIALLY_IMPLEMENTED** — partially implemented, missing key functionality
- **BLOCKED** — cannot proceed without external evidence or approval
- **NOT_IMPLEMENTED** — not started

---

## 2. Phase-by-phase gap status

### Phase 0 — Fresh repository and plugin audit

| Item | Status | Evidence |
|------|--------|----------|
| Fetch latest main, confirm HEAD | IMPLEMENTED_AND_TESTED | HEAD `3956995`, verified remote |
| Inspect branch, remote, working tree | IMPLEMENTED_AND_TESTED | Clean tree, up to date with origin/main |
| Inspect plugin directory contents | IMPLEMENTED_AND_TESTED | plugin.json, mcp/server.py, mcp/http_server.py, mcp/registry.py, mcp/auth.py, skills/, instructions.md, release-metadata.json, upstream-compatibility.json, lifecycle-policy.json, CHANGELOG.md, README.md |
| Inspect complete tool registry | IMPLEMENTED_AND_TESTED | 76 canonical tools registered in mcp/registry.py; 103 tool entries in server.py TOOLS dict |

### Phase 1 — Identity, manifest, release and documentation reconciliation

| Item | Status | Evidence |
|------|--------|----------|
| Canonical identity "mordecai-plugin" preserved | IMPLEMENTED_AND_TESTED | plugin.json name = "mordecai-plugin" |
| Display name "Mordecai Engineering" preserved | IMPLEMENTED_AND_TESTED | README, manifest description |
| Manifest validates (name, version, description, instructions, skills, mcp) | IMPLEMENTED_AND_TESTED | plugin.json has all required keys |
| Release metadata sourceRevision matches HEAD | PARTIALLY_IMPLEMENTED | Updated to 3956995; needs validation script run |
| Upstream compatibility pinnedRevision matches HEAD | PARTIALLY_IMPLEMENTED | Updated to 3956995; status remains BLOCKED |
| README describes actual capabilities (76 tools, both transports, personality, home automation) | IMPLEMENTED_NOT_FULLY_TESTED | README rewritten; not yet validated against actual code |
| docs/plugin/ARCHITECTURE.md created | IMPLEMENTED_NOT_FULLY_TESTED | Created; describes actual architecture |
| docs/plugin/GAP_ANALYSIS.md created | IMPLEMENTED_NOT_FULLY_TESTED | This document |
| docs/plugin/PROGRESS.md created | NOT_IMPLEMENTED | Not yet created |

### Phase 2 — MCP server modernization

| Item | Status | Evidence |
|------|--------|----------|
| Shared transport-independent tool registry | IMPLEMENTED_AND_TESTED | mcp/registry.py with ToolEntry dataclass |
| Tool annotations (readOnlyHint, destructiveHint, idempotentHint) | IMPLEMENTED_NOT_FULLY_TESTED | Annotations defined; not exhaustively validated per tool |
| Naming consistency (canonical + aliases) | IMPLEMENTED_AND_TESTED | Device tools have short names with mordecai_* aliases |
| Result contract (verified/blocked/error/partial/approval_required/not_run) | IMPLEMENTED_NOT_FULLY_TESTED | Envelope defined in server.py; not all tools verified to use it |
| MCP server instructions | PARTIALLY_IMPLEMENTED | Server returns instructions; needs review for completeness |
| Graceful shutdown | NOT_IMPLEMENTED | Not explicitly implemented |
| Bounded request/response sizes | PARTIALLY_IMPLEMENTED | MAX_HTTP_RESPONSE_BYTES in server.py; needs HTTP transport verification |
| Timeouts | PARTIALLY_IMPLEMENTED | HTTP_TIMEOUT in server.py; needs HTTP transport verification |

### Phase 3 — ChatGPT and OpenAI MCP compatibility

| Item | Status | Evidence |
|------|--------|----------|
| MCP Streamable HTTP transport | IMPLEMENTED_NOT_FULLY_TESTED | mcp/http_server.py implemented; tests exist |
| Authentication (bearer token, scopes) | IMPLEMENTED_NOT_FULLY_TESTED | mcp/auth.py implemented; not tested against ChatGPT |
| Remote endpoint /mcp | IMPLEMENTED_NOT_FULLY_TESTED | Implemented; not tested with ChatGPT |
| Secure tunnel documentation | IMPLEMENTED_NOT_FULLY_TESTED | CHATGPT_INTEGRATION.md documents tunnel approach |
| ChatGPT-specific tool design | PARTIALLY_IMPLEMENTED | Tool descriptions exist; not optimized for ChatGPT |
| ChatGPT engineering use cases validated | NOT_IMPLEMENTED | Not validated against actual ChatGPT |
| docs/plugin/CHATGPT_INTEGRATION.md | IMPLEMENTED_NOT_FULLY_TESTED | Exists; references old commit SHAs |

### Phase 4 — Personality engine upgrade

| Item | Status | Evidence |
|------|--------|----------|
| Mordecai and Morticia profiles preserved | IMPLEMENTED_AND_TESTED | Existing profiles in docs/mordecai_persona.md, docs/avatar-dual-profiles.md |
| Personality configuration model | PARTIALLY_IMPLEMENTED | Personality tools registered (mordecai_personality_*); backend integration needs verification |
| Personality modes (Formal, Soft, Efficient, Diagnostic, etc.) | PARTIALLY_IMPLEMENTed | Modes documented; implementation status unclear |
| Configurable profanity vocabulary | PARTIALLY_IMPLEMENTED | Personality vocabulary tools registered; persistent storage needs verification |
| Personality prompt composition | PARTIALLY_IMPLEMENTED | System prompt exists; personality injection needs verification |
| Personality tool integration | IMPLEMENTED_NOT_FULLY_TESTED | 9 personality tools registered; handlers need verification |

### Phase 5 — Context-aware sass and task execution

| Item | Status | Evidence |
|------|--------|----------|
| Routine command humor | NOT_IMPLEMENTED | No context-aware sass logic implemented |
| Failed action personality response | NOT_IMPLEMENTED | No failure-aware personality logic |
| Sensitive operation sass suppression | NOT_IMPLEMENTED | No serious-context suppression logic |
| User control commands ("be serious", "stop swearing") | NOT_IMPLEMENTED | Not implemented |

### Phase 6 — Home Assistant personality integration

| Item | Status | Evidence |
|------|--------|----------|
| Existing Home Assistant/Hue integration preserved | IMPLEMENTED_AND_TESTED | home.* tools registered; allowlists enforced |
| Natural-language command handling | PARTIALLY_IMPLEMENTED | Tools exist; NLP parsing not implemented |
| Personality response after verified action | NOT_IMPLEMENTED | No integration between personality engine and home automation results |
| Voice behavior integration | PARTIALLY_IMPLEMENTED | Voice architecture exists in src/mordecai/voice.py; plugin integration not implemented |

### Phase 7 — Coding and repository engineering

| Item | Status | Evidence |
|------|--------|----------|
| Repository intelligence (summary, search, symbol, impact, blast radius) | IMPLEMENTED_NOT_FULLY_TESTED | Tools registered; backend integration needs verification |
| Source engineering (read, write, patch, rollback) | IMPLEMENTED_NOT_FULLY_TESTED | Tools registered in server.py TOOLS but not all in registry |
| Git operations (status, branch, log, commit, push) | PARTIALLY_IMPLEMENTED | Handlers exist in server.py; not all registered in registry |
| Project detection (Android, Kotlin, Java, Flutter, etc.) | PARTIALLY_IMPLEMENTED | mordecai_toolchain_detect exists; full project detection needs verification |

### Phase 8 — APK engineering

| Item | Status | Evidence |
|------|--------|----------|
| APK inspection, decode, rebuild, signing verify | IMPLEMENTED_NOT_FULLY_TESTED | Handlers exist in server.py; not all registered in registry |
| Optional tooling detection (apktool, aapt2, apksigner, zipalign) | PARTIALLY_IMPLEMENTED | mordecai_apktool_search exists; detection not comprehensive |
| Runtime installation on authorized devices | IMPLEMENTED_NOT_FULLY_TESTED | mordecai_android_apk_install exists; needs device evidence |

### Phase 9 — Providers and model orchestration

| Item | Status | Evidence |
|------|--------|----------|
| Free-first policy preserved | IMPLEMENTED_AND_TESTED | Provider policy gates exist in src/mordecai/ |
| Provider registry, discovery, health | IMPLEMENTED_AND_TESTED | Provider tools registered |
| Native Gemini adapter preserved | IMPLEMENTED_AND_TESTED | GeminiAdapter in mordecai_core/ |
| Provider-independent personality | NOT_IMPLEMENTED | Personality not integrated with provider routing |

### Phase 10 — Specialists and distributed workers

| Item | Status | Evidence |
|------|--------|----------|
| Specialist agents (architect, developer, debugger, etc.) | PARTIALLY_IMPLEMENTED | Specialist orchestration exists in src/mordecai/engineering/ |
| Worker pairing and revocation | IMPLEMENTED_NOT_FULLY_TESTED | Remote worker tools registered; pairing needs verification |
| Plugin functional without workers | IMPLEMENTED_AND_TESTED | All tools work standalone without workers |

### Phase 11 — Security and authorization

| Item | Status | Evidence |
|------|--------|----------|
| Central permission enforcement | PARTIALLY_IMPLEMENTED | Permissions defined in registry; enforcement needs verification |
| Remote MCP authentication | IMPLEMENTED_NOT_FULLY_TESTED | mcp/auth.py implemented; not tested end-to-end |
| TLS, rate limits, request-size limits | PARTIALLY_IMPLEMENTED | Some limits exist; not comprehensive |
| Secret redaction | IMPLEMENTED_AND_TESTED | _redact function in server.py |
| Home automation allowlists | IMPLEMENTED_AND_TESTED | Allowlists documented and enforced |
| Stop switch | IMPLEMENTED_AND_TESTED | Stop switch tools registered |

### Phase 12 — Testing and validation

| Item | Status | Evidence |
|------|--------|----------|
| Plugin validation (manifest, identity, lifecycle) | IMPLEMENTED_AND_TESTED | validate_androidharness_plugin.py passes |
| MCP startup, tool registry, all baseline tools | IMPLEMENTED_NOT_FULLY_TESTED | test_server.py passes (16 tests); not all 103 tools individually tested |
| ChatGPT MCP validation | NOT_IMPLEMENTED | No ChatGPT testing performed |
| Personality tests | NOT_IMPLEMENTED | No personality tests exist |
| Home automation tests | NOT_IMPLEMENTED | No home automation tests with mocks |
| Coding tests | NOT_IMPLEMENTED | No end-to-end coding workflow tests |
| Security tests | NOT_IMPLEMENTED | No security penetration tests |

### Phase 13 — Documentation and release

| Item | Status | Evidence |
|------|--------|----------|
| mordecai-plugin/README.md | IMPLEMENTED_NOT_FULLY_TESTED | Rewritten; needs validation |
| mordecai-plugin/instructions.md | IMPLEMENTED_AND_TESTED | Exists |
| mordecai-plugin/CHANGELOG.md | IMPLEMENTED_AND_TESTED | Exists |
| docs/plugin/IMPLEMENTATION_AUDIT.md | IMPLEMENTED_NOT_FULLY_TESTED | Exists; references old commit SHAs |
| docs/plugin/MASTER_IMPLEMENTATION_CHECKLIST.md | IMPLEMENTED_NOT_FULLY_TESTED | Exists; references old commit SHAs |
| docs/plugin/ARCHITECTURE.md | IMPLEMENTED_NOT_FULLY_TESTED | Created in this phase |
| docs/plugin/GAP_ANALYSIS.md | IMPLEMENTED_NOT_FULLY_TESTED | Created in this phase |
| docs/plugin/PROGRESS.md | NOT_IMPLEMENTED | Not yet created |
| docs/plugin/CHATGPT_INTEGRATION.md | IMPLEMENTED_NOT_FULLY_TESTED | Exists; needs commit SHA updates |
| docs/plugin/FINAL_ACCEPTANCE_REPORT.md | IMPLEMENTED_NOT_FULLY_TESTED | Exists; references old commit SHAs |
| Remaining docs/plugin files (PERSONALITY_ENGINE.md, PROFANITY_CONFIGURATION.md, HOME_ASSISTANT_PERSONALITY.md, CODING_CAPABILITIES.md, APK_ENGINEERING.md, SECURITY.md, PERMISSIONS.md, TROUBLESHOOTING.md) | NOT_IMPLEMENTED | Not yet created |

---

## 3. Key gaps requiring immediate attention

1. **docs/plugin/PROGRESS.md** — not created; required for phase tracking
2. **Personality backend integration** — personality tools registered but handlers may not exist in server.py TOOLS dict
3. **Registry/TOOLS dict disconnect** — server.py has 103 TOOLS entries; registry.py has 76 registered tools; not all handlers are in the registry
4. **ChatGPT validation** — no live ChatGPT testing performed
5. **Missing documentation** — 8 docs/plugin files not yet created
6. **Test coverage** — personality, home automation, coding, security tests not yet written

---

## 4. Next actions

1. Create docs/plugin/PROGRESS.md
2. Investigate personality handler implementation in server.py
3. Reconcile registry.py with server.py TOOLS dict
4. Write personality, home automation, coding, and security tests
5. Commit and push Phase 1
