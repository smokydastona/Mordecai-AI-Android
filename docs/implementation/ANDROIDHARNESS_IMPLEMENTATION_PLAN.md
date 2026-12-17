# MORDECAI AI — IMPLEMENTATION PLAN

## Overview

This document converts every confirmed audit finding into an actionable implementation task with dependencies, implementation order, status tracking, and acceptance criteria.

**Starting Commit SHA:** `5690385`
**Current Branch:** `main`
**Audit File:** `docs/audit/ANDROIDHARNESS_FULL_SYSTEM_AUDIT.md`

## Traceability Matrix

| Finding ID | Severity | Implementation Task | Status | Depends On | Acceptance Criteria |
|------------|----------|-------------------|--------|------------|-------------------|
| F001 | P0 | Fix provider permission validation | PENDING | None | All OpenAI config fields validated before provider selection |
| F002 | P0 | Fix GitHub backup permission validation | PENDING | F001 | `allow_git_push` properly checked before push operations |
| F003 | P1 | Fix terminal session lifecycle management | IN PROGRESS | None | Terminal sessions survive app restarts; proper cleanup on termination |
| F004 | P2 | Complete provider architecture | PENDING | F001 | All supported providers registered with correct capabilities |
| F005 | P1 | Fix Android execution architecture | PENDING | F001 | Standard Mode works without local model; Full Install Mode initializes correctly |
| F006 | P0 | Security and permission hardening | PENDING | F001 | Consistent permission validation across all interfaces |
| F007 | P2 | Performance and device compatibility | PENDING | F005 | Resource-aware rendering; efficient UI on low-end devices |

## Phase-by-Phase Implementation

### Phase 0 — Baseline and Audit (COMPLETED)

| Task | Status | Completion Evidence |
|------|--------|-------------------|
| Repository baseline established | COMPLETED | Working tree clean on `main`; starting SHA `5690385` |
| File inventory completed | COMPLETED | 187 files catalogued across all modules |
| Baseline audit documentation | COMPLETED | `docs/audit/ANDROIDHARNESS_FULL_SYSTEM_AUDIT.md` created |
| Implementation roadmap | COMPLETED | This document created |

### Phase 1 — Critical Correctness Fixes (IN PROGRESS)

#### Task 1.1: Fix provider permission validation (F001)

**Affected Files:** `src/mordecai/providers.py`  
**Root Cause:** `_preferred_provider_name()` incorrectly evaluates incomplete OpenAI configuration  
**Implementation Steps:**
1. Fix `_preferred_provider_name()` to validate all required fields before returning provider name
2. Add explicit validation for each required field (api_key, base_url, model)
3. Add unit tests for provider selection logic

**Acceptance Criteria:**
- Provider router returns `rule-based` when OpenAI config is incomplete
- Provider router returns `openai-compatible` only when all fields present
- Unit tests pass for all configuration scenarios

**Status:** PENDING  
**Tests:** `tests/test_provider_router.py`

#### Task 1.2: Fix GitHub backup permission validation (F002)

**Affected Files:** `src/mordecai/main.py`, `src/mordecai/git_tools.py`  
**Root Cause:** `git_backup` endpoint checks `settings.allow_git_push` incorrectly  
**Implementation Steps:**
1. Fix `git_backup` endpoint permission check logic
2. Add proper permission validation for push operations
3. Add tests for push permission scenarios

**Acceptance Criteria:**
- Push operations blocked when `allow_git_push` is `False`
- Push operations allowed when `allow_git_push` is `True`
- Tests verify both scenarios

**Status:** PENDING  
**Depends On:** Task 1.1  
**Tests:** `tests/test_policy.py`, `tests/test_tool_contracts.py`

#### Task 1.3: Fix terminal session lifecycle management (F003)

**Affected Files:** `android-shell/src/main/java/ai/mordecai/shell/BackendSupervisor.kt`, `android-shell/src/main/java/ai/mordecai/shell/coordinator/ShellCoordinator.kt`, `android-shell/src/main/java/ai/mordecai/shell/MainActivity.kt`  
**Root Cause:** Terminal session state management inconsistent; missing process cleanup  
**Implementation Steps:**
1. Implement persistent session state storage
2. Add proper session cleanup on application termination
3. Add session recovery logic on application restart
4. Add Android instrumentation tests for session lifecycle

**Acceptance Criteria:**
- Terminal sessions persist across app restarts
- Process cleanup on termination verified
- Session recovery works after abnormal termination
- Tests pass for session lifecycle scenarios

**Status:** IN PROGRESS  
**Tests:** Android instrumentation tests in `android-shell/src/test/`

#### Task 1.4: Fix health check validation (F004)

**Affected Files:** `android-shell/src/main/java/ai/mordecai/shell/BackendSupervisor.kt`, `src/mordecai/runtime.py`  
**Root Cause:** Health check only checks connection attempt success, not actual connectivity  
**Implementation Steps:**
1. Implement actual connectivity validation with retry logic
2. Add timeout handling for health check operations
3. Add proper error propagation for failed health checks

**Acceptance Criteria:**
- Health checks validate actual backend connectivity
- Retry logic with configurable timeout
- Error messages provide actionable failure information

**Status:** PENDING  
**Tests:** `tests/test_api.py`, Android instrumentation tests

### Phase 2 — Runtime and Terminal

#### Task 2.1: Implement managed runtime installation

**Affected Files:** `scripts/proot-setup.sh`, `scripts/start.sh`, `scripts/stop.sh`, `scripts/update.sh`  
**Root Cause:** Managed runtime installation lacks integrity verification and version management  
**Implementation Steps:**
1. Add integrity verification for runtime downloads
2. Implement version management system
3. Add runtime health checks
4. Implement installation rollback capability

**Acceptance Criteria:**
- Runtime downloads verified against SHA-256
- Version management tracks installed runtime version
- Health checks report runtime status accurately
- Rollback restores previous working state

**Status:** PENDING  
**Tests:** Script integration tests

#### Task 2.2: Implement persistent terminal sessions

**Affected Files:** `android-shell/src/main/java/ai/mordecai/shell/coordinator/ShellCoordinator.kt`  
**Root Cause:** Terminal sessions lost on app termination  
**Implementation Steps:**
1. Persist session state to device storage
2. Restore sessions on application restart
3. Implement session cleanup for orphaned processes

**Acceptance Criteria:**
- Sessions survive app restarts
- Orphaned processes cleaned up on startup
- Session restoration verified through tests

**Status:** PENDING  
**Depends On:** Task 1.3  
**Tests:** Android instrumentation tests

#### Task 2.3: Implement runtime health monitoring

**Affected Files:** `src/mordecai/runtime.py`, `android-shell/src/main/java/ai/mordecai/shell/BackendSupervisor.kt`  
**Root Cause:** Runtime health monitoring incomplete  
**Implementation Steps:**
1. Implement health check endpoint for runtime
2. Add runtime status reporting to dashboard
3. Implement automatic recovery for failed runtime components

**Acceptance Criteria:**
- Runtime health endpoint returns accurate status
- Dashboard displays runtime health
- Automatic recovery tested for component failures

**Status:** PENDING  
**Tests:** `tests/test_api.py`, Android instrumentation tests

### Phase 3 — Coding AI Engine

#### Task 3.1: Complete provider architecture

**Affected Files:** `src/mordecai/providers.py`, `providers/*.py`, `mordecai_core/provider_contracts.py`  
**Root Cause:** Incomplete provider registration and capability metadata  
**Implementation Steps:**
1. Register all supported providers with correct capabilities
2. Implement model discovery for supported providers
3. Add streaming response support for all providers
4. Implement cancellation and timeout handling
5. Add rate-limit handling with retry policies

**Acceptance Criteria:**
- All providers properly registered
- Model discovery works for supported providers
- Streaming responses functional
- Cancellation and timeout tested
- Rate-limit handling verified

**Status:** PENDING  
**Depends On:** Task 1.1  
**Tests:** `tests/test_provider_router.py`

#### Task 3.2: Implement tool registry with sandboxing

**Affected Files:** `mordecai_core/tool_registry.py`, `providers/*.py`  
**Root Cause:** Tool registry lacks proper sandboxing and permission enforcement  
**Implementation Steps:**
1. Implement sandbox profiles for tool execution
2. Add permission enforcement for all tool operations
3. Implement input validation for tool arguments
4. Add output validation for tool results

**Acceptance Criteria:**
- All tools execute within sandbox profiles
- Permission enforcement verified for destructive operations
- Input validation rejects malformed arguments
- Output validation prevents data leakage

**Status:** PENDING  
**Tests:** `tests/test_tool_contracts.py`

#### Task 3.3: Implement independent verification layer

**Affected Files:** `src/mordecai/self_improvement.py`, `src/mordecai/planner.py`  
**Root Cause:** No independent verification of agent-generated code  
**Implementation Steps:**
1. Implement separate verification context for code changes
2. Add deterministic validation for tool execution results
3. Implement regression risk assessment
4. Add acceptance criteria checking

**Acceptance Criteria:**
- Independent verification context separate from code generation
- Deterministic validation of code changes
- Regression risk assessment implemented
- Acceptance criteria checked before acceptance

**Status:** PENDING  
**Tests:** `tests/test_self_improvement.py`

#### Task 3.4: Implement task persistence and recovery

**Affected Files:** `src/mordecai/store.py`, `src/mordecai/agent.py`  
**Root Cause:** Task state not persisted; recovery after interruption missing  
**Implementation Steps:**
1. Implement persistent task identifiers
2. Add task-state storage with checkpoints
3. Implement idempotency keys for safe retries
4. Add uncertain-operation tracking

**Acceptance Criteria:**
- Tasks survive application restarts
- Checkpoint recovery verified
- Idempotent retries safe for non-destructive operations
- Uncertain operations flagged for user review

**Status:** PENDING  
**Tests:** `tests/test_store.py`, `tests/test_agent.py`

### Phase 4 — Android Workstation UI

#### Task 4.1: Complete application navigation

**Affected Files:** `android-shell/src/main/java/ai/mordecai/shell/MainActivity.kt`  
**Root Cause:** Navigation flow incomplete  
**Implementation Steps:**
1. Implement all required navigation destinations
2. Add proper back stack management
3. Implement deep linking for direct navigation

**Acceptance Criteria:**
- All navigation destinations accessible
- Back stack managed correctly
- Deep linking functional

**Status:** PENDING  
**Tests:** Android instrumentation tests

#### Task 4.2: Implement coding workspace

**Affected Files:** `android-shell/src/main/java/ai/mordecai/shell/`  
**Root Cause:** Coding workspace components missing  
**Implementation Steps:**
1. Implement repository browser
2. Implement file editor with syntax highlighting
3. Integrate terminal into workspace
4. Implement task manager panel

**Acceptance Criteria:**
- Repository browser displays file structure
- File editor supports basic editing operations
- Terminal integrated into workspace
- Task manager displays active and completed tasks

**Status:** PENDING  
**Tests:** Android instrumentation tests

#### Task 4.3: Complete onboarding flow

**Affected Files:** `android-shell/src/main/java/ai/mordecai/shell/MainActivity.kt`  
**Root Cause:** Onboarding experience incomplete  
**Implementation Steps:**
1. Create onboarding screens explaining Standard Mode and Full Install Mode
2. Add provider setup flow
3. Add GitHub connection setup
4. Add security and permissions explanation

**Acceptance Criteria:**
- Onboarding explains all key concepts
- Provider setup flows complete end-to-end
- GitHub connection verified during setup
- Security permissions clearly explained

**Status:** PENDING  
**Tests:** Android instrumentation tests

### Phase 5 — GitHub Release System

#### Task 5.1: Implement canonical manifest contract

**Affected Files:** `scripts/`, `src/mordecai/`  
**Root Cause:** Release manifest format not standardized  
**Implementation Steps:**
1. Define versioned manifest schema (mordecai-release/v2)
2. Implement manifest generator
3. Implement manifest validation
4. Add contract tests

**Acceptance Criteria:**
- Manifest schema documented and versioned
- Generator produces valid manifests
- Validation rejects malformed manifests
- Contract tests pass

**Status:** PENDING  
**Tests:** `tests/test_release.py`

#### Task 5.2: Implement signature verification

**Affected Files:** `src/mordecai/`  
**Root Cause:** No APK signature verification  
**Implementation Steps:**
1. Implement Ed25519 signature verification
2. Add APK digest verification
3. Add replay and stale-release protection

**Acceptance Criteria:**
- Signature verification using Ed25519
- APK digest verified before installation
- Replay attacks prevented
- Stale releases rejected

**Status:** PENDING  
**Tests:** Security tests

#### Task 5.3: Implement release channel management

**Affected Files:** `src/mordecai/config.py`, `scripts/update.sh`  
**Root Cause:** No release channel support  
**Implementation Steps:**
1. Add stable, beta, and prerelease channel support
2. Implement channel selection UI
3. Add default stable channel behavior

**Acceptance Criteria:**
- Users can select release channel
- Default channel is stable
- Channel switching validated

**Status:** PENDING  
**Tests:** Configuration tests

### Phase 6 — AndroidHarness Integration

#### Task 6.1: Validate upstream compatibility

**Affected Files:** `androidharness-mordecai-plugin/`  
**Root Cause:** Plugin compatibility with AndroidHarness unverified  
**Implementation Steps:**
1. Audit AndroidHarness upstream interfaces
2. Verify plugin metadata schema
3. Check entry points and tool definitions

**Acceptance Criteria:**
- Plugin metadata matches AndroidHarness schema
- Entry points verified
- Tool definitions match expected interfaces

**Status:** BLOCKED (requires AndroidHarness upstream access)  
**Tests:** Plugin compatibility tests

#### Task 6.2: Complete plugin diagnostics

**Affected Files:** `androidharness-mordecai-plugin/`  
**Root Cause:** Plugin diagnostics incomplete  
**Implementation Steps:**
1. Implement Mordecai installation discovery
2. Add runtime health inspection
3. Add provider configuration inspection (without exposing secrets)
4. Add diagnostic report generation

**Acceptance Criteria:**
- Installation discovery works
- Runtime health inspected without secrets exposure
- Diagnostic reports generated
- Authorized maintenance actions verified

**Status:** PENDING  
**Tests:** Plugin unit tests

#### Task 6.3: Synchronize version metadata

**Affected Files:** `gradle.properties`, `pyproject.toml`, plugin metadata  
**Root Cause:** Plugin and APK versions not synchronized  
**Implementation Steps:**
1. Add plugin version metadata
2. Add compatible Mordecai version metadata
3. Implement compatibility checks
4. Add automated packaging

**Acceptance Criteria:**
- Plugin version matches APK version
- Compatibility checks validate version alignment
- Packaging automated for releases

**Status:** PENDING  
**Tests:** Version synchronization tests

### Phase 7 — Security, Performance and Acceptance

#### Task 7.1: Complete security review

**Affected Files:** All source files  
**Root Cause:** Security review incomplete  
**Implementation Steps:**
1. Review authentication and authorization flows
2. Audit API-key storage and handling
3. Review file access and terminal execution
4. Audit network requests and TLS configuration

**Acceptance Criteria:**
- All security findings documented and remediated or explicitly blocked
- Credentials never exposed in logs or diagnostics
- TLS used for all network requests
- Permission enforcement verified

**Status:** PENDING  
**Tests:** Security tests

#### Task 7.2: Run regression tests

**Affected Files:** `tests/`  
**Root Cause:** Test coverage incomplete  
**Implementation Steps:**
1. Run full Python test suite
2. Fix any failing tests
3. Add missing test coverage

**Acceptance Criteria:**
- All Python tests pass
- Android instrumentation tests pass
- No regressions introduced

**Status:** PENDING  
**Tests:** All existing test files

#### Task 7.3: Run end-to-end acceptance workflows

**Affected Files:** All  
**Root Cause:** End-to-end testing incomplete  
**Implementation Steps:**
1. Execute Workflow A (Coding task)
2. Execute Workflow B (Terminal)
3. Execute Workflow C (Full Install Mode)
4. Execute Workflow D (GitHub updater)
5. Execute Workflow E (AndroidHarness plugin)

**Acceptance Criteria:**
- All workflows complete successfully
- Results documented
- Blockers identified and recorded

**Status:** BLOCKED (requires physical device access)  
**Tests:** End-to-end test scripts

### Phase 8 — Final Release Readiness

#### Task 8.1: Final verification

**Affected Files:** All  
**Root Cause:** Final state not verified  
**Implementation Steps:**
1. Verify clean Git status
2. Verify all commits pushed to origin/main
3. Run complete regression suite
4. Build release APK
5. Validate release metadata and plugin package

**Acceptance Criteria:**
- Git status clean
- All commits pushed
- All tests pass
- Release APK built successfully
- Release metadata validated

**Status:** PENDING  
**Tests:** Final verification tests

## Acceptance Criteria Summary

| Area | Status | Evidence |
|------|--------|----------|
| Repository inventory and audit | COMPLETED | `docs/audit/ANDROIDHARNESS_FULL_SYSTEM_AUDIT.md` |
| Coding AI engine | PENDING | No working multi-file coding workflow |
| Providers | PENDING | Only rule-based provider functional |
| Tool registry | PENDING | Limited tool coverage |
| Repository intelligence | PENDING | No semantic indexing implemented |
| Terminal | PARTIAL | Basic shell execution; session management incomplete |
| Runtime | PENDING | Managed runtime not implemented |
| Android execution | PENDING | Standard Mode not fully functional |
| GitHub updates | PENDING | No signature verification or release channels |
| AndroidHarness plugin | BLOCKED | Upstream compatibility unverified |
| Security review | PENDING | Critical findings unresolved |
| Testing | PARTIAL | Basic tests exist but cannot run due to missing dependencies |
| Physical device testing | BLOCKED | No physical device access |

## Next Immediate Actions

1. **Fix provider permission validation** (Task 1.1) — highest priority, unblocks all provider-related work
2. **Fix GitHub backup permission validation** (Task 1.2) — critical for update system
3. **Fix terminal session lifecycle** (Task 1.3) — core terminal feature
4. **Fix health check validation** (Task 1.4) — runtime health monitoring
5. **Install Python dependencies** — required for running tests
6. **Install Android SDK** — required for Android builds
