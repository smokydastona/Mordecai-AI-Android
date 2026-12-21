# Mordecai Engineering Plugin — Progress

**Plugin:** `mordecai-plugin` (Mordecai Engineering)  
**Baseline HEAD:** `9cf175fdd3cd0401fa29c99286a83efc86716917`

## Phase states

| Phase | State | Commit | Remote verified | Test evidence |
|-------|-------|--------|-----------------|---------------|
| 0 — Fresh audit | phase_complete | a7d07cb | Yes | validation verified, 23 tests OK |
| 1 — Identity, manifest, docs | phase_complete | c22a8ab | Yes | validation verified, 23 tests OK |
| 2 — MCP server modernization | ready_to_commit | — | — | validation verified, 23 tests OK |
| 3 — ChatGPT remote MCP | pending | — | — | — |
| 4 — Personality engine + profanity | pending | — | — | — |
| 5 — Context-aware sass | pending | — | — | — |
| 6 — Home automation personality | pending | — | — | — |
| 7 — Coding and engineering | pending | — | — | — |
| 8 — APK engineering | pending | — | — | — |
| 9 — Providers and models | pending | — | — | — |
| 10 — Specialists and workers | pending | — | — | — |
| 11 — Security and authorization | pending | — | — | — |
| 12 — Testing and validation | pending | — | — | — |
| 13 — Documentation and release | pending | — | — | — |

## Current work

Phase 2 (MCP server modernization) complete:
- New `mordecai-plugin/mcp/registry.py`: single authoritative, transport-independent tool registry
  - canonical name + backward-compatible aliases per tool
  - input schemas, handler refs, permissions, risk level, confirmation policy
  - read_only/destructive/idempotent/network_facing classification + MCP annotations
  - structured result envelope (verified/blocked/error/partial/approval_required/not_run)
- `server.py` refactored to build from the registry; `device_*` unprefixed names remain as aliases
- `initialize` returns meaningful server instructions
- `scripts/validate_androidharness_plugin.py` updated to check the registry
- Validation: verified, 0 errors; 23 stdio self-tests OK

Next: commit Phase 2, push, verify remote, then begin Phase 3 (ChatGPT Streamable HTTP).
