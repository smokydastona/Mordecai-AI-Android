# Mordecai Engineering Plugin — Gap Analysis

**Plugin:** `mordecai-plugin` (Mordecai Engineering)  
**Baseline HEAD:** `9cf175fdd3cd0401fa29c99286a83efc86716917`  
**Purpose:** Document gaps between the current implementation and the mission target state. Gaps are tracked per phase; status is updated as work completes.

Classifications used throughout:
- `IMPLEMENTED_AND_TESTED`
- `IMPLEMENTED_NOT_FULLY_TESTED`
- `PARTIALLY_IMPLEMENTED`
- `BLOCKED`
- `NOT_IMPLEMENTED`

---

## 1. Plugin identity, manifest, documentation

| Item | Current | Target | Gap | Status |
|------|---------|--------|-----|--------|
| Manifest description | Claims "MCP, CLI, and host adapters" | Accurate; no CLI/remote claims until implemented | Remove CLI/remote overclaim | PARTIALLY_IMPLEMENTED |
| Release metadata sourceRevision | `329073d...` (stale) | `9cf175f...` (HEAD) | Update to HEAD | PARTIALLY_IMPLEMENTED |
| Upstream compatibility pinnedRevision | `329073d...` (stale) | `9cf175f...` (HEAD) | Update to HEAD | PARTIALLY_IMPLEMENTED |
| README | Describes nine-tool read-only diagnostics server | Describes actual 103-tool plugin with engineering mutations | Rewrite README | PARTIALLY_IMPLEMENTED |
| Diagnostics skill | Present as specialist module | Retained | None | IMPLEMENTED_AND_TESTED |

## 2. MCP server modernization

| Item | Current | Target | Gap | Status |
|------|---------|--------|-----|--------|
| Shared transport-independent registry | Stdio-only registry in server.py | Shared registry backing stdio + HTTP | Extract shared registry | NOT_IMPLEMENTED |
| Tool annotations | Not present | read-only/destructive/idempotent/network-facing | Add annotations | NOT_IMPLEMENTED |
| Canonical naming | Mixed `mordecai_*` and unprefixed `device_*` | Consistent canonical + aliases | Add aliases, document deprecated | NOT_IMPLEMENTED |
| Result contract | verified/blocked/error | + partial/approval_required/not_run; evidence+issues+timestamp+task id | Extend envelope | NOT_IMPLEMENTED |
| MCP instructions | Minimal | Capabilities, tool selection, security, approval, long-running, verification, failure | Expand instructions | NOT_IMPLEMENTED |

## 3. ChatGPT remote MCP

| Item | Current | Target | Gap | Status |
|------|---------|--------|-----|--------|
| Streamable HTTP transport | None | `/mcp` endpoint, official protocol | Implement | NOT_IMPLEMENTED |
| Authentication | None | Bearer token / OAuth 2.0 / OIDC; short-lived, scoped, rotation, revocation | Implement | NOT_IMPLEMENTED |
| TLS, rate limits, size limits, session isolation | None | Required for remote endpoint | Implement | NOT_IMPLEMENTED |
| ChatGPT-specific tool descriptions | Generic | State-change, confirmation, failure guidance | Add | NOT_IMPLEMENTED |
| CHATGPT_INTEGRATION.md | None | Required | Write | NOT_IMPLEMENTED |
| Live ChatGPT acceptance | Not tested | Recorded only when tested | BLOCKED until tested | BLOCKED |

## 4. Personality engine

| Item | Current | Target | Gap | Status |
|------|---------|--------|-----|--------|
| mordecai/morticia profiles | Present, independent | Preserved, extended | None for profiles | IMPLEMENTED_AND_TESTED |
| Personality config persistence | avatar-profile.json only | Full settings model (sass, sarcasm, humour, warmth, directness, formality, profanity, intensity, catchphrase frequency, response length, task seriousness, voice expressiveness) | Implement | NOT_IMPLEMENTED |
| Configurable profanity vocabulary | None | Per-word/phrase toggle, custom terms, categories, intensity, import/export, reset | Implement | NOT_IMPLEMENTED |
| Personality modes | Formal, Soft, Efficient, Diagnostic | + Casual, Smartass, Professional, Home Assistant, Coding, Serious, Quiet, Custom | Implement | NOT_IMPLEMENTED |
| Personality presets | None | Classic Mordecai, Full Smartass, Friendly Neighbour, Professional, Morticia Unfiltered, Silent Operator | Implement | NOT_IMPLEMENTED |
| Personality tools | None | `mordecai_personality_get`, `update`, `set_mode`, `get_vocabulary`, `update_vocabulary`, `add_term`, `remove_term`, `reset` | Implement | NOT_IMPLEMENTED |
| Prompt composition | system + personality_prompt | Core + character + mode + values + vocabulary + context + seriousness + security | Implement | NOT_IMPLEMENTED |

## 5. Context-aware sass

| Item | Current | Target | Gap | Status |
|------|---------|--------|-----|--------|
| Routine-action humour | None | Brief humour after verified success | Implement | NOT_IMPLEMENTED |
| Failure not concealed | Honest backend errors | Personality wraps failure + next step | Implement | NOT_IMPLEMENTED |
| Sass suppression in serious ops | None | Emergency/security/data-loss/destructive/financial/medical | Implement | NOT_IMPLEMENTED |
| User control commands | None | "Be serious", "Stop swearing", "Less attitude", etc. | Implement | NOT_IMPLEMENTED |

## 6. Home automation personality

| Item | Current | Target | Gap | Status |
|------|---------|--------|-----|--------|
| HA + Hue integrations | Present (entities, scenes, toggle, activate) | Preserved | None | IMPLEMENTED_AND_TESTED |
| NL entity resolution | None | "kitchen lights" -> allowlisted `light.kitchen` | Implement | NOT_IMPLEMENTED |
| Personality-wrapped HA responses | None | Response reflects actual verified result | Implement | NOT_IMPLEMENTED |
| Voice-session integration | Existing TTS/wake words | Short spoken responses; respect profanity/quiet mode | Integrate | NOT_IMPLEMENTED |

## 7. Coding and engineering

| Item | Current | Target | Gap | Status |
|------|---------|--------|-----|--------|
| Repository intelligence | Present (summary/context/impact/search/symbol/test/blast-radius) | Exposed + validated | Validate | PARTIALLY_IMPLEMENTED |
| Source engineering | Present (read/write/delete/rename/patch/rollback/verify) | Protected uncommitted changes; formatting/lint/static analysis | Extend | PARTIALLY_IMPLEMENTED |
| Project detection | Present | Android/Kotlin/Java/Flutter/Dart/Python/JS/TS/Rust/Go/C/C++/CMake/Ninja | Validate claims | PARTIALLY_IMPLEMENTED |
| Git | status/branches/history/commit/push | Authorization for mutations; no force-push; no silent discard | Validate | PARTIALLY_IMPLEMENTED |

## 8. APK engineering

| Item | Current | Target | Gap | Status |
|------|---------|--------|-----|--------|
| APK inspection/decode/rebuild/verify | Present | Full authorized capability incl. signing, alignment, install | Validate tooling detection | PARTIALLY_IMPLEMENTED |
| Optional tooling detection (Apktool, JADX, AAPT2, etc.) | Present via toolchain_detect | Honest missing-tooling reporting | Validate | PARTIALLY_IMPLEMENTED |

## 9. Providers and model orchestration

| Item | Current | Target | Gap | Status |
|------|---------|--------|-----|--------|
| Free-only policy, registry, Gemini adapter, discovery, quota, failover, credentials, multi-model review | Present | Preserved, no regression | None | IMPLEMENTED_AND_TESTED |
| State distinction (registered/configured/reachable/healthy/tested/capable) | Documented | Exposed accurately | Validate | PARTIALLY_IMPLEMENTED |
| Personality provider-independence | N/A | Same config across models | Implement | NOT_IMPLEMENTED |

## 10. Specialists and distributed workers

| Item | Current | Target | Gap | Status |
|------|---------|--------|-----|--------|
| Specialist architecture | Present | Defined responsibilities/tools/permissions/context/outputs/verification | Validate | PARTIALLY_IMPLEMENTED |
| Worker pairing/revocation | Present | Preserved | None | IMPLEMENTED_AND_TESTED |
| Functional without workers | N/A | Required | Validate | PARTIALLY_IMPLEMENTED |

## 11. Security and authorization

| Item | Current | Target | Gap | Status |
|------|---------|--------|-----|--------|
| Central enforcement at service boundary | authorized=true gating | No reliance on caller booleans/prompts | Extend | PARTIALLY_IMPLEMENTED |
| Risk classifications | Implicit | Explicit read-only/low/high/destructive/remote/device/HA | Define | NOT_IMPLEMENTED |
| Remote MCP security | N/A | Auth/TLS/scoped/rate/size/session/redaction/audit/revocation/shutdown | Implement | NOT_IMPLEMENTED |
| Prompt-injection protection | Partial | Repo files, webpages, logs, tool output | Extend | NOT_IMPLEMENTED |
| Stop switch, sandbox, rollback, protected paths | Present | Preserved, not weakened | None | IMPLEMENTED_AND_TESTED |

## 12. Testing and validation

| Item | Current | Target | Gap | Status |
|------|---------|--------|-----|--------|
| Plugin tests (test_server.py) | Present, stdio + stub backend | Full 103-tool + new tools + aliases + invalid inputs + auth | Extend | PARTIALLY_IMPLEMENTED |
| ChatGPT MCP validation | None | MCP Inspector + ChatGPT where available | Implement | NOT_IMPLEMENTED |
| Personality tests | None | Both profiles, all modes, profanity, persistence, voice | Implement | NOT_IMPLEMENTED |
| Home automation tests | None | Mocks/safe env; no real devices without auth | Implement | NOT_IMPLEMENTED |
| Coding end-to-end tests | None | Edit/build/test/verify/rollback/git auth | Implement | NOT_IMPLEMENTED |
| Security tests | None | Auth bypass, escalation, injection, SSRF, traversal, secrets | Implement | NOT_IMPLEMENTED |

## 13. Documentation and release

| Document | Current | Target | Gap | Status |
|----------|---------|--------|-----|--------|
| README.md | Stale (nine-tool read-only) | Actual capabilities | Rewrite | PARTIALLY_IMPLEMENTED |
| instructions.md | Present | Accurate | Update | PARTIALLY_IMPLEMENTED |
| CHANGELOG.md | Present (through 1.0.0) | Record phases | Update | PARTIALLY_IMPLEMENTED |
| All docs/plugin docs | Partial/stale | Complete set | Write/update | PARTIALLY_IMPLEMENTED |
| FINAL_ACCEPTANCE_REPORT.md | Present (stale) | Real classifications + commit hashes + remote verification | Write | NOT_IMPLEMENTED |

---

## Overall

The baseline is a genuine, working 103-tool MCP-over-stdio plugin with honest result reporting and authorization gating. The largest gaps are: ChatGPT Streamable HTTP transport + authentication, the personality engine with configurable profanity, context-aware sass, and the accompanying documentation/tests. No acceptance is claimed until live evidence exists.
